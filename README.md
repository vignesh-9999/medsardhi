# MedSaarthi AI

A synthetic-data prototype for regional-language clinical intake and doctor-reviewed assessments.

## Gemini setup

Create a key in [Google AI Studio](https://aistudio.google.com/apikey). Use a free-tier project. In `backend/.env`, paste the key after `GEMINI_API_KEY=`. Keep the key in that local file.

From the repository root, run:

```sh
.venv/bin/python backend/scripts/check_gemini.py
```

The script reads the backend configuration, sends a nonclinical prompt to Gemini's `generateContent` endpoint, and checks for generated text. It prints the model identifier on success and omits credentials and response bodies from diagnostics.

| Setting | Model |
| --- | --- |
| Reasoning and recorded audio input | `gemini-3.5-flash-lite` |
| Embeddings | `gemini-embedding-2` |
| Speech generation | `gemini-3.8-flash-lite-tts` |

Google lists these models under standard [free-tier pricing](https://aistudio.google.com/docs/pricing). Check the [active rate limits](https://aistudio.google.com/rate-limit) for the specific project.

## Local development

Use Python 3.11 or newer and Node 22 or 24 LTS. Start the API on port 8000.
From the project root run `npm --prefix frontend ci`, then
`npm --prefix frontend run dev`. Open `http://127.0.0.1:5173/` for the patient
interface. Vite forwards interview requests to the local API.

## Interview backend

From the repository root, start the local API:

```sh
.venv/bin/uvicorn backend.app.main:app --host 127.0.0.1
```

Open `http://127.0.0.1:8000/docs` to create an interview with
`{"language":"ta","synthetic_data":true}`. Languages are English (`en`),
Hindi (`hi`), Tamil (`ta`), and Telugu (`te`).

1. `POST /interviews` stores the selected language and opening question.
2. `POST /interviews/{id}/answers` takes an answer and the latest revision.
   LangGraph passes the complete transcript to Gemini. Gemini returns a structured
   decision to ask one question, finish collecting history, or abstain.
3. Successful turns update the SQLite transcript and revision together. Stale
   submissions receive HTTP 409. `GET /interviews/{id}` restores the transcript.
4. `GET /interviews/{id}/question-audio?revision=0` returns speech for the
   specified current question. Use the actual revision for each turn.
5. `POST /interviews/{id}/transcript` accepts synthetic audio as a raw request
   body with its audio Content-Type and returns text for review before submission.

History can reach `awaiting_evidence` when intake finishes. The current API stops
there until evidence retrieval is implemented. The development database is
`backend/interviews.sqlite3` or the path set in `MEDSAARTHI_INTERVIEW_DB`.
The local API is for synthetic testing only.

## Local PostgreSQL without a hosted account

On this Apple Silicon Mac, run `backend/scripts/start_local.sh` from the
repository root. It starts the private Unix-socket PostgreSQL instance and the
API on localhost. The cluster persists under the Git-ignored `.local-postgres/`
directory. It stores new interviews and LangGraph checkpoints together.
Earlier SQLite transcripts remain in their original database file.

For a fresh checkout on Apple Silicon, install the project-local binaries with
Node LTS before running the script:

```sh
npm --prefix .local-postgres install --no-save @embedded-postgres/darwin-arm64@18.6.0-beta.19
backend/scripts/start_local.sh
```

For a hosted Supabase project, set `SUPABASE_DATABASE_URL` in `backend/.env`
and use the direct Uvicorn command above. The hosted connection has not been tested.

## Symptoms and report OCR

On the patient website, choose a language and attach a synthetic PDF, PNG,
or JPEG up to 8 MB before starting. You can also enter symptoms. When you start,
Gemini OCR extracts the text first. The interview model receives that text and
any symptoms before it generates the first question.

You can upload or replace a report during the interview as well. If a question
is pending, Gemini uses the new report and conversation to replace that question.
Answered turns stay in the transcript. Review the extracted text under Medical
report. It is stored as unverified context and used in subsequent follow-ups.
Without a symptom or report, the interview starts with the general question.
