# Voicemail Tracker — Phased Build Plan

**Project:** Voicemail Intelligence System for Pro's Car Care
**Client:** Debbie Leary, Operations Manager — dleary@proscarcare.com
**Repo Path:** `voicemail-tracker/` (subdirectory within this repo)
**API Provider:** OpenRouter (OpenAI-compatible SDK pointed at `https://openrouter.ai/api/v1`)

> Reference: `docs/Voicemail Tracker Build Brief.md` for full specifications.
> Reference: `docs/Babson_G1000_AI_Innovators_Feedback.pdf` for business context.

---

## Phase 1 — Project Scaffolding

**Goal:** Create the directory structure, dependency file, environment config, and gitignore. No logic — just the skeleton.

**Deliverables:**
- [ ] `voicemail-tracker/` directory with full file tree matching the brief
- [ ] `requirements.txt` with all dependencies (using `openai` SDK instead of `anthropic`)
- [ ] `.env.example` with all environment variables (OpenRouter key instead of Anthropic)
- [ ] `.gitignore` (DB files, .env, __pycache__, etc.)
- [ ] Empty `__init__.py` files where needed

**Acceptance Criteria:**
- Directory structure matches the brief exactly
- `pip install -r requirements.txt` succeeds without errors

---

## Phase 2 — Database Layer

**Goal:** Build the SQLite database schema and session management so all later phases can read/write data.

**Deliverables:**
- [ ] `app/database.py` — SQLAlchemy engine, session factory, `get_db` dependency, `init_db()` function
- [ ] `app/models.py` — `Voicemail` table with all columns from the brief (including category enum, callback tracking fields)

**Acceptance Criteria:**
- Running `init_db()` creates `voicemails.db` with the correct schema
- Can insert and query a test record via Python shell

**Depends on:** Phase 1

---

## Phase 3 — Classifier (OpenRouter Integration)

**Goal:** Build the AI classification module that takes a voicemail transcript and returns a category + reason using an LLM via OpenRouter.

**Deliverables:**
- [ ] `app/classifier.py` — `classify(transcription: str) -> CategoryResult` function
- [ ] `CategoryResult` Pydantic model with `category`, `reason`, `delegatable` fields
- [ ] System prompt from the brief embedded in the module
- [ ] Full error handling: API failures return `category='unclassified'`, never raise

**Acceptance Criteria:**
- Calling `classify("What time do you close on Saturdays?")` returns `routine_question`
- Calling `classify()` with a mocked API failure returns `unclassified`
- `delegatable` is `True` for `routine_question` and `appointment_request`, `False` otherwise

**Depends on:** Phase 1

---

## Phase 4 — FastAPI Endpoints

**Goal:** Build the core API server with all five endpoints, Pydantic schemas, and the analytics module.

**Deliverables:**
- [ ] `app/schemas.py` — Pydantic request/response models for all endpoints
- [ ] `app/analytics.py` — `get_weekly_summary()` function returning `WeeklySummary`
- [ ] `app/main.py` — FastAPI app with these endpoints:
  - `POST /webhook/voicemail` — receives payload, classifies, writes to DB
  - `GET /voicemails` — lists voicemails with optional `?status=` and `?days=` filters
  - `POST /voicemails/{id}/resolve` — marks resolved, records timestamp, computes cycle time
  - `GET /analytics/weekly` — returns weekly summary with delegation %
  - `GET /dashboard` — serves the HTML dashboard

**Acceptance Criteria:**
- `POST /webhook/voicemail` with the brief's sample JSON returns 200 and creates a DB record
- `POST /webhook/voicemail` with missing fields returns 422
- Resolving a voicemail correctly computes `cycle_time_mins`
- `/analytics/weekly` returns correct `delegation_pct` math

**Depends on:** Phase 2, Phase 3

---

## Phase 5 — Dashboard

**Goal:** Build the browser-based dashboard that Debbie will use to see the voicemail queue, cycle times, and weekly analytics.

**Deliverables:**
- [ ] `dashboard/index.html` — single-file HTML dashboard
- [ ] `dashboard/static/app.js` — fetch calls to FastAPI endpoints
- [ ] Three panels:
  1. **Live Queue** — pending voicemails table with "Mark Resolved" buttons
  2. **Cycle Times** — resolved voicemails with formatted durations
  3. **Weekly Analytics** — summary cards + Chart.js bar chart for category breakdown
- [ ] Category badge color coding (blue/green/red/orange/gray)
- [ ] Green callout box when `delegation_pct > 60%`

**Acceptance Criteria:**
- Dashboard loads at `http://localhost:8000/dashboard`
- "Mark Resolved" button calls the API and updates the UI
- Chart renders category breakdown correctly
- Delegation recommendation appears when threshold is met

**Depends on:** Phase 4

---

## Phase 6 — Scripts

**Goal:** Build developer/client utility scripts for seeding test data and exporting results.

**Deliverables:**
- [ ] `scripts/seed_test_data.py` — inserts 20 mock voicemails (all 4 categories, spread across 14 days, half resolved with cycle times)
- [ ] `scripts/export_csv.py` — dumps full DB to `voicemails_export.csv`

**Acceptance Criteria:**
- Running seed script populates the DB; dashboard shows data across all panels
- CSV export contains all fields specified in the brief

**Depends on:** Phase 2

---

## Phase 7 — Tests

**Goal:** Write automated tests covering the classifier and API endpoints.

**Deliverables:**
- [ ] `tests/test_classifier.py`
  - `classify()` returns valid `CategoryResult` for each category
  - `classify()` returns `unclassified` when API is unreachable (mocked)
  - `delegatable` field is correctly computed
- [ ] `tests/test_api.py`
  - `POST /webhook/voicemail` with valid payload → 200 + DB record
  - `POST /webhook/voicemail` with missing fields → 422
  - `POST /voicemails/{id}/resolve` → correct status, timestamp, cycle time
  - `GET /analytics/weekly` → correct `delegation_pct` math

**Acceptance Criteria:**
- `pytest tests/ -v` passes all tests

**Depends on:** Phase 4

---

## Phase 8 — Integration Verification

**Goal:** End-to-end sanity check — start the server, seed data, interact with the dashboard, simulate a live webhook, and confirm everything works together.

**Deliverables:**
- [ ] Start server with `uvicorn app.main:app --port 8000`
- [ ] Run seed script, confirm dashboard populates
- [ ] `curl` a webhook POST, confirm it appears in the queue
- [ ] Click "Mark Resolved" in the dashboard, confirm cycle time computes
- [ ] Check `/analytics/weekly` returns correct numbers
- [ ] Run full test suite one final time

**Acceptance Criteria:**
- All endpoints respond correctly
- Dashboard reflects live data
- All tests pass
- No 500 errors under normal operation

**Depends on:** All previous phases

---

## Dependency Graph

```
Phase 1 (Scaffolding)
  ├── Phase 2 (Database)
  │     ├── Phase 4 (API) ← also needs Phase 3
  │     │     ├── Phase 5 (Dashboard)
  │     │     └── Phase 7 (Tests)
  │     └── Phase 6 (Scripts)
  └── Phase 3 (Classifier)
        └── Phase 4 (API)

Phase 8 (Integration) ← depends on all above
```

---

## Notes

- **OpenRouter** is used instead of the Anthropic SDK. The `openai` Python package is configured with `base_url="https://openrouter.ai/api/v1"` and the OpenRouter API key.
- **Model**: `anthropic/claude-sonnet-4-6` via OpenRouter (can be swapped to any model OpenRouter supports).
- The Twilio swap-in path (Section 7 of the brief) is deferred — we build the core system first, add Twilio endpoints later if needed.
