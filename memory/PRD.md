# SOW Copilot — PRD

## Original problem statement
SOW Copilot turns every client meeting into a billable, on-template Statement of Work. Demo arc:
1. Open a client workspace (Honda) → master timeline shows meetings, doc uploads, SOW versions and topic changes.
2. Open a processed meeting → MoM, summary, action items, slide keyframes, inner timeline with decisions/discussions/slide-changes, transcript excerpts.
3. Type `Generate SOW` in chat → agent reads all client data, fills the template, produces a downloadable PDF.
4. Optional: Paste a Google Meet link → "Send Bot" simulates the Recall.ai → Groq → Bedrock pipeline live on screen.

## User choices (this session)
- **Scope**: UI-first with mocked Recall.ai + Groq + Bedrock; real Claude (Emergent LLM key) + real reportlab PDF generation.
- **Storage**: Filesystem (`/app/data/clients/<name>/`) for files + MongoDB connection wired (currently used for health/ping; metadata reads from filesystem).
- **PDF**: reportlab (no Anthropic skill).
- **Design**: Apple-like minimalist light theme with terracotta accent.

## Architecture
- **Backend** (`/app/backend`): FastAPI on `:8001` (`server.py` + `seed.py`). Filesystem source-of-truth for clients, master timeline, topic threads, meeting notes, transcripts, slide descriptions and SOW PDFs.
- **Frontend** (`/app/frontend`): React 18 + Tailwind 3, React Router 6, lucide-react icons, react-markdown, sonner toasts.
- **LLM**: Claude Sonnet 4.5 via `emergentintegrations` (`EMERGENT_LLM_KEY`).
- **PDF**: reportlab Platypus, with bold accent SOW typography.

## Implemented (May 2026)
- Clients list + new-client modal (cards with logo/accent + meeting count + brief).
- Honda + Patagonia seed clients (Honda has 3 fully-processed meetings — kickoff, design review, pricing alignment — with topic history Pricing $40 → $36 → $34/unit).
- Client workspace: header + Brief + 4 tabs (Timeline / Meetings / Topics / Docs).
- **Master Timeline**: vertical rail with iconified events (`meeting_added`, `doc_added`, `topic_update`, `sow_generated`, `client_created`); topic_update events show before/after diff chips. Clicking a meeting event jumps into meeting detail.
- **Meetings**: list view + detail view with MoM markdown, slide keyframe gallery (with real Unsplash imagery), inner timeline with kind-colored dots (decision/discussion/action/slide_change), and transcript excerpts with speakers + timestamps.
- **Topics**: per-topic chronological thread showing how decisions evolved across meetings.
- **Docs**: upload + list with file size and modified date; uploads append `doc_added` event.
- **Send Bot to Meeting modal**: dispatches a simulated pipeline that walks through stages (joining → recording → downloading → transcribing → extracting_slides → writing_notes → complete) every few seconds; the meeting detail page polls and renders live progress.
- **Chat Panel** (right-side, persistent): suggestion chips, real Claude responses with citation chips, "Generate SOW" intent recognized → real reportlab PDF generated → "Latest draft" pill + inline Download SOW button.
- **SOW PDF**: real PDF with parties table, accent serif title, sectioned headers, bullet lists, "NEEDS CLIENT CONFIRMATION" warning box for ambiguous items.
- **Versioning**: each generate appends `SOW_draft_v{n}.pdf` and a `sow_generated` event.

## Backlog (P0/P1/P2)
- **P1**: Real Recall.ai bot dispatch + webhook handler (currently simulated) — replace `simulate_pipeline()` with `pipeline.process_meeting()` calling Recall.ai, Groq Whisper, ffmpeg + OpenCV dedup, Bedrock vision/notes.
- **P1**: Email SOW (Resend or SendGrid) — one-click "Email SOW" button on the chat panel.
- **P1**: SOW diff v1 vs v2 — show topic changes that make SOW stale.
- **P2**: Replace filesystem-only metadata with MongoDB writes for clients/events (already wired; just persist).
- **P2**: Authentication (currently single-user).
- **P2**: Anthropic PDF skill route in addition to reportlab.

## Test status
- `/app/test_reports/iteration_1.json` — 13/13 backend pytest, 100% frontend flows. No blocking issues.

## How to run
- Backend: supervisor-managed (`sudo supervisorctl restart backend`). Listens on `:8001`. Env in `/app/backend/.env`.
- Frontend: supervisor-managed (`sudo supervisorctl restart frontend`). Listens on `:3000`, externally accessible via `REACT_APP_BACKEND_URL`.
