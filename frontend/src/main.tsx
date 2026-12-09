import { useEffect, useRef, useState, type ChangeEvent, type FormEvent } from "react";
import { createRoot } from "react-dom/client";
import "./style.css";

type Language = "en" | "hi" | "ta" | "te";
type Interview = {
  id: string;
  revision: number;
  state: {
    language: Language;
    status: "awaiting_answer" | "awaiting_evidence" | "abstained";
    report_text?: string;
    history: { role: "question" | "answer"; text: string; acknowledgment?: string }[];
  };
};

const languages = { en: "English", hi: "हिन्दी", ta: "தமிழ்", te: "తెలుగు" };
const statuses = {
  awaiting_answer: "Awaiting your answer",
  awaiting_evidence: "Interview complete. Evidence review pending.",
  abstained: "Assessment stopped.",
};

async function request(path: string, options?: RequestInit) {
  const response = await fetch(path, options);
  if (!response.ok) {
    const error = await response.json().catch(() => null);
    throw new Error(typeof error?.detail === "string" ? error.detail : "The request failed. Try again.");
  }
  return response;
}

function postJson(path: string, data: object) {
  return request(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });
}

function App() {
  const [language, setLanguage] = useState<Language>("en");
  const [synthetic, setSynthetic] = useState(false);
  const [interview, setInterview] = useState<Interview>();
  const [answer, setAnswer] = useState("");
  const [symptom, setSymptom] = useState("");
  const [initialReport, setInitialReport] = useState<File>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [recording, setRecording] = useState(false);
  const audio = useRef<HTMLAudioElement>(null);
  const recorder = useRef<MediaRecorder | null>(null);
  const active = interview?.state.status === "awaiting_answer";
  const question = active ? interview?.state.history.at(-1) : undefined;
  const audioPath = active && interview
    ? `/interviews/${interview.id}/question-audio?revision=${interview.revision}`
    : undefined;

  useEffect(() => {
    const player = audio.current;
    if (audioPath && player) {
      player.play().catch(() => {});
    }
  }, [audioPath]);

  async function perform(action: () => Promise<void>) {
    setError("");
    setBusy(true);
    try {
      await action();
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : "The request failed.");
    } finally {
      setBusy(false);
    }
  }

  async function start(event: FormEvent) {
    event.preventDefault();
    await perform(async () => {
      if (initialReport && initialReport.size > 8_000_000) {
        throw new Error("Report exceeds 8 MB.");
      }
      const fields = { language, synthetic_data: String(synthetic), symptom };
      let response: Response;
      if (initialReport) {
        const data = new FormData();
        Object.entries(fields).forEach(([name, value]) => data.set(name, value));
        data.set("report", initialReport);
        response = await request("/interviews/with-report", { method: "POST", body: data });
      } else {
        response = await postJson("/interviews", { ...fields, synthetic_data: synthetic });
      }
      setInterview(await response.json());
      setInitialReport(undefined);
    });
  }

  async function send(event: FormEvent) {
    event.preventDefault();
    if (!interview || !answer.trim()) return;
    await perform(async () => {
      const response = await postJson(`/interviews/${interview.id}/answers`, {
        revision: interview.revision,
        answer,
      });
      setInterview(await response.json());
      setAnswer("");
    });
  }

  async function uploadReport(event: ChangeEvent<HTMLInputElement>) {
    const file = event.currentTarget.files?.[0];
    event.currentTarget.value = "";
    if (!file || !interview) return;
    await perform(async () => {
      if (file.size > 8_000_000) throw new Error("Report exceeds 8 MB.");
      const contentType = file.type || (
        file.name.toLowerCase().endsWith(".pdf") ? "application/pdf" : "application/octet-stream"
      );
      const response = await request(
        `/interviews/${interview.id}/report?revision=${interview.revision}`,
        { method: "PUT", headers: { "Content-Type": contentType }, body: file },
      );
      setInterview(await response.json());
    });
  }

  async function record() {
    if (recorder.current) {
      recorder.current.stop();
      return;
    }
    if (!interview) return;
    const interviewId = interview.id;
    await perform(async () => {
      if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) {
        throw new Error("Recording is unavailable in this browser.");
      }
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      try {
        const microphone = new MediaRecorder(stream);
        const chunks: Blob[] = [];
        microphone.ondataavailable = ({ data }) => {
          if (data.size) chunks.push(data);
        };
        microphone.onstop = () => {
          stream.getTracks().forEach((track) => track.stop());
          recorder.current = null;
          setRecording(false);
          void perform(async () => {
            const type = microphone.mimeType.split(";")[0];
            const response = await request(`/interviews/${interviewId}/transcript`, {
              method: "POST",
              headers: { "Content-Type": type },
              body: new Blob(chunks, { type }),
            });
            const { transcript } = await response.json();
            if (!transcript) throw new Error("No speech was detected.");
            setAnswer(transcript);
          });
        };
        audio.current?.pause();
        microphone.start();
        recorder.current = microphone;
        setRecording(true);
      } catch (failure) {
        stream.getTracks().forEach((track) => track.stop());
        throw failure;
      }
    });
  }

  async function listen() {
    const player = audio.current;
    if (!player) return;
    setError("");
    try {
      player.currentTime = 0;
      await player.play();
    } catch {
      setError("Question audio could not play. Try Listen again.");
    }
  }

  return (
    <main>
      <h1>MedSaarthi AI</h1>
      {!interview ? (
        <form onSubmit={start}>
          <label htmlFor="language">Assessment language</label>
          <select id="language" value={language} onChange={(event) => setLanguage(event.target.value as Language)}>
            {Object.entries(languages).map(([code, name]) => <option key={code} value={code}>{name}</option>)}
          </select>
          <label htmlFor="symptom">Symptoms (optional)</label>
          <textarea
            id="symptom"
            rows={3}
            maxLength={4000}
            value={symptom}
            onChange={(event) => setSymptom(event.target.value)}
          />
          <label htmlFor="initial-report">Synthetic medical report (optional)</label>
          <input
            id="initial-report"
            type="file"
            accept="application/pdf,image/png,image/jpeg"
            onChange={(event) => setInitialReport(event.target.files?.[0])}
            disabled={busy}
          />
          <label className="check">
            <input type="checkbox" checked={synthetic} onChange={(event) => setSynthetic(event.target.checked)} />
            I’m using synthetic data only
          </label>
          <button type="submit" disabled={!synthetic || busy}>{busy ? "Starting assessment…" : "Start assessment"}</button>
        </form>
      ) : (
        <>
          <p role="status">{busy ? "Processing…" : statuses[interview.state.status]}</p>
          {active && (
            <section aria-labelledby="current-question">
              <h2 id="current-question">Current question</h2>
              {question?.acknowledgment && <p lang={interview.state.language}>{question.acknowledgment}</p>}
              <p className="question" lang={interview.state.language}>{question?.text}</p>
              <audio ref={audio} src={audioPath} preload="none" />
              <div className="actions">
                <button type="button" className="secondary" onClick={() => void listen()} disabled={recording}>Listen / replay</button>
                <button type="button" className="secondary" onClick={() => {
                  if (audio.current) {
                    audio.current.pause();
                    audio.current.currentTime = 0;
                  }
                }}>Stop audio</button>
              </div>
              <form onSubmit={send}>
                <label htmlFor="answer">Your answer</label>
                <textarea id="answer" rows={4} maxLength={4000} value={answer} onChange={(event) => setAnswer(event.target.value)} />
                <div className="actions">
                  <button type="button" className="secondary" disabled={busy} onClick={() => void record()}>
                    {recording ? "Stop recording" : "Microphone"}
                  </button>
                  <button type="submit" disabled={busy || recording || !answer.trim()}>Send answer</button>
                </div>
              </form>
            </section>
          )}
          <section aria-labelledby="report">
            <h2 id="report">Medical report</h2>
            <label htmlFor="report-file">Upload a synthetic report (PDF, PNG, JPEG)</label>
            <input
              id="report-file"
              type="file"
              accept="application/pdf,image/png,image/jpeg"
              onChange={(event) => void uploadReport(event)}
              disabled={busy || recording}
            />
            {interview.state.report_text && (
              <details>
                <summary>Review extracted report text</summary>
                <pre className="report-text">{interview.state.report_text}</pre>
              </details>
            )}
          </section>
          <section aria-labelledby="history">
            <h2 id="history">Conversation history</h2>
            <ol lang={interview.state.language}>
              {interview.state.history.map((turn, index) => (
                <li key={index}>
                  <strong>{turn.role === "question" ? "Question" : "Answer"}</strong>{" "}
                  {turn.acknowledgment && <>{turn.acknowledgment} </>}{turn.text}
                </li>
              ))}
            </ol>
          </section>
        </>
      )}
      {error && <p className="error" role="alert">{error}</p>}
    </main>
  );
}

const container = document.getElementById("root");
if (!container) throw new Error("The React root element is missing.");
createRoot(container).render(<App />);
