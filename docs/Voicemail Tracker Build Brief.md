# Voicemail Intelligence System — Coding Agent Build Brief
**Prepared by Aiscend | v1.0**

> **What this builds:** A self-hosted, AI-powered voicemail data collection pipeline that automatically transcribes inbound voicemails, classifies each message by type, timestamps the full callback lifecycle, and surfaces delegation-potential analytics — giving small business owners the data foundation they need before making any automation decisions.

---

## 1. Objective & Requirements

This system must satisfy three concrete data collection requirements:

| Requirement | Description |
|---|---|
| **1 — Track Voicemails** | Capture every inbound voicemail, transcribe it, and categorize it as: Routine Question, Appointment Request, Complaint, or Requires Judgment. |
| **2 — Measure Callback Loop** | Record the timestamp when each voicemail arrives and when it is resolved. Compute the full cycle time for every message. |
| **3 — Score Delegation Potential** | Aggregate category data weekly to calculate the % of calls that could realistically be handled by automation or a trained employee. |

The system must run without expensive SaaS dependencies. All core logic should be self-hostable with optional Claude API calls for classification.

---

## 2. Architecture Overview

The system is composed of three layers that chain together via webhooks:

```
┌─────────────────────────────────────────────────────────────────┐
│  LAYER 1 — CAPTURE                                              │
│  PikaCube/smart-voicemail  (self-hosted)                        │
│  • Receives inbound call via USB LTE modem                      │
│  • Plays greeting, records caller message                       │
│  • Transcribes offline via Vosk STT                             │
│  • Fires JSON webhook: { timestamp, caller, transcript, dur }   │
└──────────────────────────┬──────────────────────────────────────┘
                           │ HTTP POST
┌──────────────────────────▼──────────────────────────────────────┐
│  LAYER 2 — CLASSIFY & LOG                                       │
│  voicemail-tracker (new repo — this brief)                      │
│  • FastAPI webhook receiver                                     │
│  • Calls Claude API to classify transcript                      │
│  • Writes record to SQLite (or Airtable)                        │
│  • Exposes /resolve endpoint to close the callback loop         │
└──────────────────────────┬──────────────────────────────────────┘
                           │
┌──────────────────────────▼──────────────────────────────────────┐
│  LAYER 3 — DASHBOARD                                            │
│  Lightweight HTML/JS dashboard                                  │
│  • Live voicemail queue with category badges                    │
│  • Cycle time per message                                       │
│  • Weekly delegation-potential % chart                          │
└─────────────────────────────────────────────────────────────────┘
```

Alternatively, if the client has an existing phone system (not USB modem), Layer 1 can be replaced with a Twilio webhook. See Section 7 for the Twilio swap-in instructions.

---

## 3. Repository Structure

Create a fresh GitHub repo named `voicemail-tracker`. The full file tree should match the following:

```
voicemail-tracker/
├── README.md
├── requirements.txt
├── .env.example
├── .gitignore
│
├── app/
│   ├── __init__.py
│   ├── main.py               ← FastAPI entrypoint
│   ├── models.py             ← SQLite schema (SQLAlchemy)
│   ├── classifier.py         ← Claude API classification logic
│   ├── database.py           ← DB session / init
│   ├── schemas.py            ← Pydantic request/response models
│   └── analytics.py          ← Delegation % calculation
│
├── dashboard/
│   ├── index.html            ← Single-file dashboard UI
│   └── static/
│       └── app.js            ← Fetch calls to FastAPI
│
├── scripts/
│   ├── seed_test_data.py     ← Inserts mock voicemails for dev
│   └── export_csv.py         ← Dumps DB to CSV for client delivery
│
└── tests/
    ├── test_classifier.py
    └── test_api.py
```

---

## 4. File-by-File Specifications

### 4.1 `app/main.py` — FastAPI Entrypoint

This is the core server. It must expose the following endpoints:

| Endpoint | Method | Purpose |
|---|---|---|
| `/webhook/voicemail` | POST | Receives payload from smart-voicemail or Twilio. Runs classifier, writes to DB. |
| `/voicemails` | GET | Returns all voicemail records, optionally filtered by `?status=pending\|resolved` and `?days=N` |
| `/voicemails/{id}/resolve` | POST | Marks a voicemail resolved. Records `resolved_at` timestamp. Computes `cycle_time_minutes`. |
| `/analytics/weekly` | GET | Returns weekly summary: total count, category breakdown, `delegation_pct`, avg cycle time. |
| `/dashboard` | GET | Serves `dashboard/index.html` |

The `/webhook/voicemail` endpoint must accept this exact JSON shape (emitted by smart-voicemail):

```json
{
  "type": "voicemail",
  "timestamp": "2025-06-01T14:30:00.000000",
  "caller_number": "+16175551234",
  "transcription": "Hi, I was calling to ask what time you close on Saturdays.",
  "duration_seconds": 12.5,
  "audio_filename": "20250601_14-30-00.wav"
}
```

It must also accept the Twilio webhook shape (for the swap-in path — see Section 7). The endpoint should auto-detect format by checking for the presence of `CallSid` in the payload.

---

### 4.2 `app/models.py` — Database Schema

Use SQLAlchemy with a SQLite backend (file: `voicemails.db`). Define one table: `Voicemail`.

```python
class Voicemail(Base):
    __tablename__ = 'voicemails'

    id               = Column(Integer, primary_key=True, autoincrement=True)
    caller_number    = Column(String, nullable=False)
    received_at      = Column(DateTime, nullable=False)   # from webhook timestamp
    transcription    = Column(Text, nullable=False)
    duration_seconds = Column(Float)
    audio_filename   = Column(String)

    # Classification output
    category         = Column(String)   # see categories below
    category_reason  = Column(Text)     # one-sentence explanation from Claude
    delegatable      = Column(Boolean)  # True if category is auto-handleable

    # Callback loop tracking
    status           = Column(String, default='pending')  # pending | resolved
    resolved_at      = Column(DateTime, nullable=True)
    cycle_time_mins  = Column(Float, nullable=True)       # computed on resolve

    created_at       = Column(DateTime, default=datetime.utcnow)
```

Valid `category` values (enforce with a Python Enum):

- `routine_question` — basic info call (hours, pricing, location)
- `appointment_request` — caller wants to schedule something
- `complaint` — caller expressing dissatisfaction
- `requires_judgment` — complex, sensitive, or ambiguous; owner must handle
- `unclassified` — classifier failed or returned unexpected output

---

### 4.3 `app/classifier.py` — Claude API Classification

This module takes a transcription string and returns a `CategoryResult` object. Use the Anthropic Python SDK with `claude-sonnet-4-6`.

System prompt to send to Claude:

```python
SYSTEM_PROMPT = """
You are a voicemail classification assistant for a small business.
Given a voicemail transcription, return a JSON object with exactly two fields:

  "category": one of ["routine_question", "appointment_request",
              "complaint", "requires_judgment"]
  "reason": a single sentence explaining your classification

Definitions:
  routine_question    — caller asks a factual question (hours, price, location, etc.)
  appointment_request — caller wants to book, reschedule, or cancel an appointment
  complaint           — caller is expressing dissatisfaction about a product/service
  requires_judgment   — anything personal, legal, unusual, or that needs owner discretion

Return ONLY valid JSON. No markdown, no preamble.
"""
```

The function signature must be:

```python
def classify(transcription: str) -> CategoryResult:
    # calls Claude, parses JSON response
    # on failure: returns CategoryResult(category='unclassified', reason='...')
    ...

class CategoryResult(BaseModel):
    category: str
    reason: str
    delegatable: bool  # computed: True if routine_question or appointment_request
```

**Important:** wrap all Claude API calls in `try/except`. If the API call fails or returns unparseable JSON, log the error and return `category='unclassified'` rather than raising. The webhook receiver must never return a 500 due to a classifier failure.

---

### 4.4 `app/analytics.py` — Delegation Scoring

Expose a single function `get_weekly_summary(db_session)` that returns:

```python
class WeeklySummary(BaseModel):
    week_start: date
    week_end: date
    total_voicemails: int
    category_breakdown: dict[str, int]   # {'routine_question': 12, ...}
    delegation_pct: float                # % of delegatable==True records
    avg_cycle_time_mins: float | None    # None if no resolved records
    resolved_count: int
    pending_count: int
```

The `delegation_pct` is the key output metric. It is calculated as:

```python
delegation_pct = (count where delegatable=True) / total_voicemails * 100

# If this is > 60%, the dashboard should surface a recommendation:
# "High automation opportunity: consider an FAQ system or trained callback staff"
```

---

### 4.5 `dashboard/index.html` — Single-File Dashboard

Build a clean, single-file HTML dashboard using vanilla JS (no build step). It should have three panels:

**1. Live Queue**
Table showing all pending voicemails. Columns: Time Received, Caller, Category Badge, Transcription Preview (first 80 chars), Duration. Each row has a green "Mark Resolved" button that calls `POST /voicemails/{id}/resolve`.

**2. Cycle Times**
Table of resolved voicemails showing: Caller, Category, Received At, Resolved At, Cycle Time (formatted as `Xh Ym`).

**3. Weekly Analytics**
Summary cards for: Total This Week, Delegation %, Avg Cycle Time, Pending Count. A horizontal bar chart (use Chart.js from CDN) showing category breakdown. If `delegation_pct > 60`, render a green callout box with the automation recommendation.

Category badge color coding:
- `routine_question` = blue
- `appointment_request` = green
- `complaint` = red
- `requires_judgment` = orange
- `unclassified` = gray

---

### 4.6 `.env.example` — Environment Variables

```bash
# Anthropic
ANTHROPIC_API_KEY=sk-ant-...

# Server
PORT=8000
HOST=0.0.0.0

# Database
DATABASE_URL=sqlite:///./voicemails.db

# Optional: Webhook security
WEBHOOK_SECRET=your-secret-token    # If set, validates X-Webhook-Secret header

# Optional: Twilio (only needed if using Twilio as Layer 1)
TWILIO_ACCOUNT_SID=
TWILIO_AUTH_TOKEN=
```

---

### 4.7 `requirements.txt`

```
fastapi>=0.111.0
uvicorn[standard]>=0.29.0
sqlalchemy>=2.0.0
anthropic>=0.25.0
pydantic>=2.0.0
python-dotenv>=1.0.0
httpx>=0.27.0
pytest>=8.0.0
```

---

## 5. Layer 1 Integration — PikaCube/smart-voicemail

Clone and configure the upstream capture layer from: https://github.com/PikaCube/smart-voicemail

### Installation

```bash
git clone https://github.com/PikaCube/smart-voicemail.git
cd smart-voicemail
pip install -r requirements.txt

# Install Vosk model (English)
wget https://alphacephei.com/vosk/models/vosk-model-small-en-us-0.15.zip
unzip vosk-model-small-en-us-0.15.zip -d models/vosk/
```

### Webhook Configuration

Edit `webhook_config.json` to point at your voicemail-tracker server:

```json
{
  "webhook_url": "http://localhost:8000/webhook/voicemail",
  "enabled": true,
  "timeout_seconds": 30,
  "retry_attempts": 3
}
```

The smart-voicemail repo emits a JSON payload on every completed recording. The voicemail-tracker `/webhook/voicemail` endpoint is designed to receive this exact payload format.

### Hardware Requirements

- USB LTE modem with voice capability (tested: Quectel EC25)
- Modem must expose ALSA audio device via USB Audio Class (UAC)
- Raspberry Pi 4 or equivalent Linux machine recommended for self-hosting
- If no modem available: use the Twilio swap-in (Section 7) instead

---

## 6. Testing & Development Workflow

### 6.1 Seed Script

`scripts/seed_test_data.py` should insert 20 mock voicemails into the DB, covering all four categories, with randomized `received_at` timestamps spread across the past 14 days. Half should be in `status=resolved` with a `resolved_at` and `cycle_time_mins` set. This allows full dashboard testing without a real phone system.

### 6.2 Test Coverage

`tests/test_classifier.py` must include:
- `classify()` returns a valid `CategoryResult` for each category
- `classify()` returns `category='unclassified'` when Claude API is unreachable (mock)
- `delegatable` is `True` for `routine_question` and `appointment_request`
- `delegatable` is `False` for `complaint` and `requires_judgment`

`tests/test_api.py` must include:
- `POST /webhook/voicemail` with valid payload returns 200 and creates a DB record
- `POST /webhook/voicemail` with missing fields returns 422
- `POST /voicemails/{id}/resolve` updates status, sets `resolved_at`, computes `cycle_time_mins`
- `GET /analytics/weekly` returns correct `delegation_pct` math

### 6.3 Running Locally

```bash
# 1. Clone and set up
git clone https://github.com/your-org/voicemail-tracker.git
cd voicemail-tracker
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt

# 2. Configure environment
cp .env.example .env
# edit .env and add your ANTHROPIC_API_KEY

# 3. Initialize DB and seed data
python scripts/seed_test_data.py

# 4. Start server
uvicorn app.main:app --reload --port 8000

# 5. Open dashboard
open http://localhost:8000/dashboard

# 6. Run tests
pytest tests/ -v
```

---

## 7. Twilio Swap-In (Alternative Layer 1)

If the client already has a phone system or does not want to use a USB modem, Twilio can replace PikaCube/smart-voicemail entirely. The voicemail-tracker server already handles both payload formats.

### 7.1 Twilio Configuration

1. Purchase a Twilio phone number at twilio.com
2. Set the Voice webhook URL to: `https://your-server.com/webhook/twilio-incoming`
3. Add a second endpoint `/webhook/twilio-incoming` to `app/main.py` (see below)
4. Set `TWILIO_ACCOUNT_SID` and `TWILIO_AUTH_TOKEN` in `.env`

### 7.2 Additional Endpoint for Twilio

Add this endpoint alongside the existing webhook handler in `app/main.py`:

```python
@app.post('/webhook/twilio-incoming')
async def twilio_incoming(request: Request):
    # Returns TwiML to record the voicemail
    return Response(
        content='''<?xml version="1.0" encoding="UTF-8"?>
        <Response>
            <Say>Please leave a message after the beep.</Say>
            <Record maxLength="60" transcribe="false"
                    recordingStatusCallback="/webhook/twilio-recording"
                    recordingStatusCallbackMethod="POST"/>
        </Response>''',
        media_type='text/xml'
    )

@app.post('/webhook/twilio-recording')
async def twilio_recording(request: Request, db=Depends(get_db)):
    # Called by Twilio when recording is complete
    # Download audio, transcribe via Whisper, then classify and log
    ...
```

When using Twilio, the transcription step must use OpenAI Whisper (or Groq Whisper) since Twilio's native transcription is low quality. Use `httpx` to download the recording URL, then pass the audio bytes to the Whisper API.

---

## 8. Client Delivery Outputs

After two weeks of data collection, the system should produce the following deliverables:

1. **CSV Export** — Run `scripts/export_csv.py`. Produces `voicemails_export.csv` with all fields: ID, Caller, Received At, Category, Reason, Delegatable, Status, Resolved At, Cycle Time (mins).

2. **Dashboard Walkthrough** — Walk the client through the three dashboard panels. The `delegation_pct` chart is the primary insight delivery moment.

3. **Recommendation Memo** — Use the category breakdown to frame the "what this means" narrative. If >60% delegatable: FAQ system or trained employee. If >40% `requires_judgment`: owner time is genuinely irreplaceable — different automation strategy needed.

---

## 9. Known Gaps & Future Extensions

| Item | Notes |
|---|---|
| **Auth / multi-user** | Dashboard has no login. Add HTTP Basic Auth or a simple API key check if deploying to a shared server. |
| **Audio storage** | Recordings are stored locally by smart-voicemail. Add an S3 upload step in the webhook handler if long-term audio retention is needed. |
| **SMS notifications** | On new voicemail receipt, trigger a Twilio SMS to the owner. Add a `notify()` function in `main.py`. |
| **Airtable backend** | Replace SQLite with Airtable by swapping `database.py`. Airtable gives clients a no-code view of their data. |
| **Calendar integration** | For `appointment_request` categories, add a Google Calendar API call to create a tentative event automatically. |

---

## Upstream Repositories Referenced

```
Layer 1 (Capture):      https://github.com/PikaCube/smart-voicemail
Layer 1 Alt (Twilio):   https://github.com/twilio-labs/plugin-queued-callbacks-and-voicemail
Layer 2 (New Repo):     github.com/your-org/voicemail-tracker
```
