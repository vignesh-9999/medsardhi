# Implementation plan

1. Initialize the repository, runtime, environment, and frontend scaffold.
2. Verify a live Gemini generation request.
3. Implement and test the FastAPI service.
4. Add the stateful LangGraph workflow.
5. Generate follow-up questions dynamically from the conversation.
6. Persist conversation turns.
7. Add regional-language translation.
8. Add voice input and transcription.
9. Synthesize and speak all patient-facing questions in the selected language.
10. Integrate Supabase PostgreSQL.
11. Persist LangGraph checkpoints in PostgreSQL.
12. Index the medical knowledge base in Qdrant.
13. Implement hybrid retrieval and reranking.
14. Assess patient information sufficiency and ask targeted questions when needed.
15. Assess evidence sufficiency and retrieve additional evidence when needed.
16. Add conditional reasoning and abstention when evidence is inadequate.
17. Extract text from uploaded reports with OCR.
18. Validate differential diagnoses against retrieved evidence.
19. Require doctor approval before publishing findings.
20. Connect a minimal React interface for language selection, interview, audio, reports, and status.
21. Verify security and run end-to-end synthetic-data tests.
22. Document the verified data flow and local operation.

Verify each stage before integration. The separately referenced master prompt was absent from the supplied request, so the initial layout follows the attached specification.
