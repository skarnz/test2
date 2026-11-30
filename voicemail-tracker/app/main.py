import os
from datetime import datetime
from typing import Optional
from fastapi import FastAPI, Depends, HTTPException, Query
from fastapi.responses import HTMLResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session
from dotenv import load_dotenv

load_dotenv()

from app.database import init_db, get_db
from app.models import Voicemail
from app.classifier import classify
from app.schemas import VoicemailWebhook, VoicemailResponse, WeeklySummary
from app.analytics import get_weekly_summary

app = FastAPI(title="Voicemail Tracker", version="1.0.0")

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
app.mount("/static", StaticFiles(directory=os.path.join(BASE_DIR, "dashboard", "static")), name="static")


@app.on_event("startup")
def startup():
    init_db()


@app.post("/webhook/voicemail")
def receive_voicemail(payload: VoicemailWebhook, db: Session = Depends(get_db)):
    result = classify(payload.transcription)

    vm = Voicemail(
        caller_number=payload.caller_number,
        received_at=datetime.fromisoformat(payload.timestamp),
        transcription=payload.transcription,
        duration_seconds=payload.duration_seconds,
        audio_filename=payload.audio_filename,
        category=result.category,
        category_reason=result.reason,
        delegatable=result.delegatable,
        status="pending",
    )
    db.add(vm)
    db.commit()
    db.refresh(vm)

    return {"status": "ok", "id": vm.id, "category": vm.category}


@app.get("/voicemails", response_model=list[VoicemailResponse])
def list_voicemails(
    status: Optional[str] = Query(None),
    days: Optional[int] = Query(None),
    db: Session = Depends(get_db),
):
    query = db.query(Voicemail)

    if status:
        query = query.filter(Voicemail.status == status)
    if days:
        from datetime import timedelta
        cutoff = datetime.utcnow() - timedelta(days=days)
        query = query.filter(Voicemail.received_at >= cutoff)

    return query.order_by(Voicemail.received_at.desc()).all()


@app.post("/voicemails/{vm_id}/resolve")
def resolve_voicemail(vm_id: int, db: Session = Depends(get_db)):
    vm = db.query(Voicemail).filter(Voicemail.id == vm_id).first()
    if not vm:
        raise HTTPException(status_code=404, detail="Voicemail not found")
    if vm.status == "resolved":
        raise HTTPException(status_code=400, detail="Already resolved")

    vm.status = "resolved"
    vm.resolved_at = datetime.utcnow()
    vm.cycle_time_mins = round(
        (vm.resolved_at - vm.received_at).total_seconds() / 60, 1
    )
    db.commit()
    db.refresh(vm)

    return {
        "status": "resolved",
        "id": vm.id,
        "cycle_time_mins": vm.cycle_time_mins,
    }


@app.get("/analytics/weekly", response_model=WeeklySummary)
def weekly_analytics(db: Session = Depends(get_db)):
    return get_weekly_summary(db)


@app.get("/dashboard", response_class=HTMLResponse)
def dashboard():
    html_path = os.path.join(BASE_DIR, "dashboard", "index.html")
    with open(html_path) as f:
        return HTMLResponse(content=f.read())
