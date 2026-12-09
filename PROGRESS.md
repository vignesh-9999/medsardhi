# Progress

## 2026-12-09

- Identified an installed Apple Silicon Python 3.13 runtime and Node 22 LTS.
- Prepared a React, TypeScript, and Vite scaffold, FastAPI dependency manifest, and backend directories.
- Selected models based on published Gemini capabilities and standard free-tier pricing.
- Prepared a live generation check that uses a nonclinical prompt.
- Awaiting local Gemini credentials. Project-specific quotas and live connectivity remain unverified.
- Verified the production frontend build with Node 22 LTS and the FastAPI import in the project virtual environment.
- Confirmed Git ignores the private environment file, which is readable and writable only by its owner. The connectivity check found an empty API key and exited before making a network request.
- Verified live Gemini connectivity with a nonclinical generateContent request. gemini-3.5-flash-lite returned generated text using the locally configured key.
- Verified the FastAPI health endpoint, synthetic-data guard, two live Tamil interview turns, stale revision rejection, and SQLite transcript recovery after reopening the app.
- Verified live Tamil question audio generation and transcription using Gemini and a synthetic audio round trip.
- Pending Supabase project connection details for verified PostgreSQL integration and persistent LangGraph checkpoints.
- Installed project-local PostgreSQL for Apple Silicon and verified two live Tamil interview turns, PostgreSQL transcript recovery after reopening the app, and a durable LangGraph checkpoint row. Local PostgreSQL works without a hosted Supabase account.
- Built and started the patient-facing React interface. Verified the production build, homepage response, and successful interview creation through the Vite API proxy. Browser microphone permissions and playback remain unverified in the interface.
- Added symptom-first intake, explicit acknowledgments, and prompts that prioritize newly volunteered symptoms and one missing detail at a time.
- Added OCR upload for synthetic PDF, PNG, and JPEG reports. Verified extraction and persistence of printed values from a scanned PDF and PNG through the running website API, and rejection of malformed and stale uploads.
- Verified report-first generation through the running website and immediate replacement of an unanswered question on report upload. With only a synthetic report that mentioned right wrist pain, live Gemini asked when the pain began in both flows.
