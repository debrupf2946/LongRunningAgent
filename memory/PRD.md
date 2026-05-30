# SOW Copilot — PRD

## Original problem statement
SOW Copilot turns every client meeting into a billable, on-template Statement of Work. Demo arc:
1. Open a client workspace (Honda) → master timeline shows meetings, doc uploads, SOW versions and topic changes.
2. Open a processed meeting → MoM, summary, action items, **real slide keyframes** (from ffmpeg + OpenCV + Claude vision), inner timeline with decisions/discussions/slide-changes, transcript excerpts.
3. Type `Generate SOW` in chat → agent reads all client data, fills the template, produces a downloadable PDF.
4. Paste a Google Meet link → "Send Bot" dispatches a real Recall.ai bot; pipeline runs end-to-end live.

## User choices (this session)
- **Scope**: started UI-first; user then asked to wire real integrations.
- **Storage**: Filesystem (`/app/data/clients/<name>/`) source-of-truth + MongoDB wired (ping). All chat threads, SOWs, transcripts, keyframes, notes live on disk.
- **PDF**: reportlab.
- **Design**: Apple-like minimalist light theme with terracotta `#BF5745` accent.

## Architecture
- **Backend** (`/app/backend`): FastAPI on `:8001`. Modules:
  - `server.py` — routes (clients, timeline, topics, meetings, docs, chat threads, SOW PDFs, keyframes, webhook, reprocess)
  - `recall.py` — async Recall.ai client (create_bot, retrieve_bot, extract_media_urls, download_to_file)
  - `pipeline.py` — `process_meeting(client, id)` runs Recall download → Groq Whisper → ffmpeg keyframes + OpenCV dedup → Claude vision per kept frame → Claude notes/events generation → write notes.md/slides.json/timeline.json → append master-timeline + topic-thread events
  - `seed.py` — seeds Honda (3 meetings, pricing topic history $40 → $36 → $34) + Patagonia
- **Frontend** (`/app/frontend`): React 18 + Tailwind 3 + lucide + react-markdown + sonner. Routes: `/clients`, `/clients/:name`.
- **LLM**: Claude Sonnet 4.5 via `emergentintegrations`. Vision via the same client (`ImageContent`).
- **Real integrations** (live, with keys provided by user): Recall.ai (`us-west-2`), Groq Whisper-large-v3, Claude Sonnet 4.5 (text + vision). PDF via reportlab.

## Implemented (May 2026)
- Clients list + new-client modal.
- Honda + Patagonia seeded; Honda has 3 working sessions + 1 real recorded demo (`2026-05-30__134229`) with actual screen-share slides.
- Client workspace: header + Brief + 4 tabs (Timeline / Meetings / Topics / Docs) + persistent right-side **Chat Panel**.
- **Master Timeline**: vertical rail with iconified events; topic-update events show before/after diff chips; clicking a meeting event jumps into meeting detail.
- **Meetings**: list + detail view with MoM markdown, **real slide keyframes served from disk** (with stock-image fallback for seed data), inner timeline with kind-colored dots, transcript excerpts. Live "ProcessingStages" view while pipeline runs; friendly "Pipeline error" card with humanized Recall sub-codes (e.g. `meeting_requires_sign_in`).
- **Topics**: per-topic chronological thread.
- **Docs**: upload + list.
- **Send Bot to Meeting**: real Recall.ai create_bot → background `_watch_and_process` polls bot status every 10s; on `done` triggers the real pipeline. Resilient `call_ended` handling.
- **Chat Panel — threaded**:
  - **Threads** persist on filesystem at `clients/{name}/chat/threads/{thread_id}.json`.
  - Thread switcher dropdown shows title (auto-derived from first user message), relative time, message count, last preview.
  - **+ New Thread** button.
  - Hover-to-delete on each thread.
  - Auto-loads the most recent thread on workspace open.
- **SOW Versioning**:
  - Each `Generate SOW` writes `SOW_draft_v{n+1}.pdf` (n = max existing version) — never overwrites prior versions.
  - Chat panel shows "Latest draft" pill + collapsible "Show N older drafts" with all historical PDFs downloadable.
  - Each SOW generation appends a `sow_generated` event to the master timeline.
- **SOW PDF**: real reportlab PDF with parties table, accent serif title, sectioned headers, bullets, "NEEDS CLIENT CONFIRMATION" warning box.

## Iteration history
- **Iter 1** (UI-first MVP): all 13 backend tests + 100% frontend flows passing.
- **Iter 2** (real Recall.ai + Groq + Claude): verified end-to-end with a real Google Meet recording — Groq transcribed audio, ffmpeg+OpenCV extracted 4 unique keyframes from a screen-shared Honda deck, Claude vision described each, Claude wrote real MoM.
- **Iter 3** (threaded chat + SOW versioning): 19/21 tests passed, found + fixed CRITICAL SOW versioning bug (`len()+1` collisions → now uses `max()+1`).

## Backlog
- **P1**: Email SOW (Resend) — one-click final demo beat.
- **P1**: SOW v(n-1) vs v(n) diff highlighter ("Pricing is stale — regenerate?").
- **P2**: Persist client/timeline metadata in MongoDB in addition to filesystem (auto-recovery + querying).
- **P2**: Auth (single-user today).
- **P2**: Inner timeline video scrubber that plays the actual `video.mp4` at the event timestamp.
- **P3**: Refactor server.py (>1100 lines) into routes/clients.py, routes/threads.py, routes/sow.py, services/pdf.py.

## Test status
- `/app/test_reports/iteration_1.json` — 13/13 backend pytest, 100% frontend flows
- `/app/test_reports/iteration_2.json` — real Recall.ai + Groq verified end-to-end
- `/app/test_reports/iteration_3.json` — 19/21 + fixed SOW versioning bug

## How to run
- Backend: supervisor-managed. Listens on `:8001`. Env in `/app/backend/.env` (RECALL_API_KEY, GROQ_API_KEY, EMERGENT_LLM_KEY, MONGO_URL, DATA_DIR, WEBHOOK_BASE_URL).
- Frontend: supervisor-managed. Listens on `:3000`, external via `REACT_APP_BACKEND_URL`.
