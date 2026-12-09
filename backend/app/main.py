import json
from contextlib import asynccontextmanager
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import FastAPI, Form, HTTPException, Request, Response, UploadFile
from starlette.concurrency import run_in_threadpool
from pydantic import BaseModel, Field, StringConstraints

from .database import Database
from .gemini import GeminiError
from .interview import InterviewState, Language, LANGUAGE_NAMES, OPENING_QUESTIONS, builder
from .reports import REPORT_SIGNATURES, extract_report
from .voice import speak, transcribe


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.db = Database.from_config()
    with app.state.db.transaction() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS interviews (
                id TEXT PRIMARY KEY, revision INTEGER NOT NULL, state TEXT NOT NULL
            )
        """)
    with app.state.db.checkpointer() as saver:
        app.state.workflow = builder.compile(checkpointer=saver)
        yield


app = FastAPI(title="MedSaarthi AI", lifespan=lifespan)


class StartInterview(BaseModel):
    language: Language = "en"
    synthetic_data: bool
    symptom: Annotated[str, StringConstraints(strip_whitespace=True, max_length=4000)] = ""


class SubmitAnswer(BaseModel):
    revision: int = Field(ge=0)
    answer: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]


class InterviewView(BaseModel):
    id: UUID
    revision: int
    state: InterviewState


def load(database: Database, connection, interview_id: UUID, *, lock: bool = False) -> InterviewView:
    sql = "SELECT revision, state FROM interviews WHERE id = ?"
    if lock and database.postgres_url:
        sql += " FOR UPDATE"
    row = database.execute(connection, sql, (str(interview_id),)).fetchone()
    if row is None:
        raise HTTPException(404, "Interview not found.")
    return InterviewView(id=interview_id, revision=row[0], state=json.loads(row[1]))


def generate_follow_up(interview: InterviewView, request: Request) -> None:
    try:
        interview.state = request.app.state.workflow.invoke(
            interview.state, {"configurable": {"thread_id": str(interview.id)}}
        )
    except GeminiError as error:
        raise HTTPException(502, str(error)) from error


def save_revision(database: Database, db, interview: InterviewView) -> InterviewView:
    update = database.execute(
        db,
        "UPDATE interviews SET state = ?, revision = revision + 1 WHERE id = ? AND revision = ?",
        (json.dumps(interview.state), str(interview.id), interview.revision),
    )
    if update.rowcount != 1:
        raise HTTPException(409, "The interview has changed. Reload it and try again.")
    interview.revision += 1
    return interview


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


def create_interview(body: StartInterview, request: Request, report_text: str = "") -> InterviewView:
    if not body.synthetic_data:
        raise HTTPException(422, "Use synthetic data only.")

    state: InterviewState = {"language": body.language, "status": "awaiting_answer", "history": []}
    if body.symptom:
        state["history"].append({"role": "answer", "text": body.symptom})
    if report_text:
        state["report_text"] = report_text
    interview = InterviewView(id=uuid4(), revision=0, state=state)
    if body.symptom or report_text:
        generate_follow_up(interview, request)
    else:
        interview.state["history"].append({
            "role": "question", "text": OPENING_QUESTIONS[body.language],
        })
    database = request.app.state.db
    with database.transaction() as db:
        database.execute(
            db,
            "INSERT INTO interviews (id, revision, state) VALUES (?, ?, ?)",
            (str(interview.id), interview.revision, json.dumps(interview.state)),
        )
    return interview


@app.post("/interviews", status_code=201)
def start_interview(body: StartInterview, request: Request) -> InterviewView:
    return create_interview(body, request)


@app.post("/interviews/with-report", status_code=201)
def start_with_report(
    request: Request,
    report: UploadFile,
    synthetic_data: Annotated[bool, Form()],
    language: Annotated[Language, Form()] = "en",
    symptom: Annotated[str, Form(max_length=4000)] = "",
) -> InterviewView:
    if not synthetic_data:
        raise HTTPException(422, "Use synthetic data only.")
    body = StartInterview(language=language, synthetic_data=synthetic_data, symptom=symptom)
    text = read_report_text(
        report.file.read(REPORT_MAX_BYTES + 1), report.content_type or "",
    )
    return create_interview(body, request, report_text=text)


@app.get("/interviews/{interview_id}")
def read_interview(interview_id: UUID, request: Request) -> InterviewView:
    database = request.app.state.db
    with database.transaction() as db:
        return load(database, db, interview_id)


@app.post("/interviews/{interview_id}/answers")
def submit_answer(interview_id: UUID, body: SubmitAnswer, request: Request) -> InterviewView:
    database = request.app.state.db
    with database.transaction() as db:
        interview = load(database, db, interview_id, lock=True)
        if interview.revision != body.revision:
            raise HTTPException(409, "The interview has changed. Reload it and try again.")
        if interview.state["status"] != "awaiting_answer":
            raise HTTPException(409, "The interview is no longer accepting answers.")

        history = interview.state["history"]
        interview.state["history"] = [*history, {"role": "answer", "text": body.answer}]
        if sum(turn["role"] == "answer" for turn in history) >= 11:
            interview.state["status"] = "abstained"
        else:
            generate_follow_up(interview, request)
        return save_revision(database, db, interview)


def save_report(interview_id: UUID, revision: int, text: str, request: Request) -> InterviewView:
    database = request.app.state.db
    with database.transaction() as db:
        interview = load(database, db, interview_id, lock=True)
        if interview.revision != revision:
            raise HTTPException(409, "The interview has changed. Reload it and try again.")
        interview.state["report_text"] = text
        if interview.state["status"] == "awaiting_answer":
            # The report replaces the pending question. Answered turns stay in the transcript.
            interview.state["history"] = interview.state["history"][:-1]
            generate_follow_up(interview, request)
        return save_revision(database, db, interview)


REPORT_MAX_BYTES = 8_000_000


def read_report_text(document: bytes, content_type: str) -> str:
    mime_type = content_type.split(";", 1)[0].lower()
    signature = REPORT_SIGNATURES.get(mime_type)
    if signature is None:
        raise HTTPException(415, "Choose a PDF, PNG, or JPEG report.")
    if len(document) > REPORT_MAX_BYTES:
        raise HTTPException(413, "Report exceeds 8 MB.")
    if not document.startswith(signature):
        raise HTTPException(422, "The report does not match its file type.")
    try:
        text = extract_report(document, mime_type)
    except GeminiError as error:
        raise HTTPException(502, str(error)) from error
    if not text:
        raise HTTPException(422, "No readable text was found in the report.")
    return text


@app.put("/interviews/{interview_id}/report")
async def upload_report(
    interview_id: UUID, revision: Annotated[int, Field(ge=0)], request: Request,
) -> InterviewView:
    interview = await run_in_threadpool(read_interview, interview_id, request)
    if interview.revision != revision:
        raise HTTPException(409, "The interview has changed. Reload it and try again.")
    document = bytearray()
    async for chunk in request.stream():
        if len(document) + len(chunk) > REPORT_MAX_BYTES:
            raise HTTPException(413, "Report exceeds 8 MB.")
        document.extend(chunk)
    text = await run_in_threadpool(
        read_report_text, bytes(document), request.headers.get("content-type", ""),
    )
    return await run_in_threadpool(save_report, interview_id, revision, text, request)


@app.post("/interviews/{interview_id}/transcript")
async def transcribe_clip(interview_id: UUID, request: Request) -> dict[str, str]:
    interview = read_interview(interview_id, request)
    if interview.state["status"] != "awaiting_answer":
        raise HTTPException(409, "The interview is no longer accepting answers.")
    mime_type = request.headers.get("content-type", "").split(";", 1)[0].lower()
    if mime_type not in {"audio/wav", "audio/mpeg", "audio/ogg", "audio/webm", "audio/mp4"}:
        raise HTTPException(415, "Unsupported recording format.")
    audio = bytearray()
    async for chunk in request.stream():
        if len(audio) + len(chunk) > 2_000_000:
            raise HTTPException(413, "Recording exceeds 2 MB.")
        audio.extend(chunk)
    if not audio:
        raise HTTPException(422, "The recording is empty.")
    try:
        transcript = await run_in_threadpool(
            transcribe, bytes(audio), mime_type, LANGUAGE_NAMES[interview.state["language"]]
        )
    except GeminiError as error:
        raise HTTPException(502, str(error)) from error
    return {"transcript": transcript}


@app.get("/interviews/{interview_id}/question-audio")
def question_audio(interview_id: UUID, revision: int, request: Request) -> Response:
    interview = read_interview(interview_id, request)
    if interview.revision != revision or interview.state["status"] != "awaiting_answer":
        raise HTTPException(409, "There is no current question at that revision.")
    try:
        question = interview.state["history"][-1]
        spoken = " ".join(filter(None, [question.get("acknowledgment"), question["text"]]))
        audio = speak(spoken, LANGUAGE_NAMES[interview.state["language"]])
    except GeminiError as error:
        raise HTTPException(502, str(error)) from error
    return Response(content=audio, media_type="audio/wav", headers={"Cache-Control": "no-store"})
