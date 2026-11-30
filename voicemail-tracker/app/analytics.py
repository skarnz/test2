from datetime import date, datetime, timedelta
from sqlalchemy.orm import Session
from app.models import Voicemail
from app.schemas import WeeklySummary


def get_weekly_summary(db: Session) -> WeeklySummary:
    today = date.today()
    week_end = today
    week_start = today - timedelta(days=6)

    start_dt = datetime.combine(week_start, datetime.min.time())
    end_dt = datetime.combine(week_end, datetime.max.time())

    voicemails = db.query(Voicemail).filter(
        Voicemail.received_at >= start_dt,
        Voicemail.received_at <= end_dt,
    ).all()

    total = len(voicemails)

    category_breakdown: dict[str, int] = {}
    delegatable_count = 0
    resolved_count = 0
    pending_count = 0
    cycle_times: list[float] = []

    for vm in voicemails:
        cat = vm.category or "unclassified"
        category_breakdown[cat] = category_breakdown.get(cat, 0) + 1

        if vm.delegatable:
            delegatable_count += 1
        if vm.status == "resolved":
            resolved_count += 1
            if vm.cycle_time_mins is not None:
                cycle_times.append(vm.cycle_time_mins)
        else:
            pending_count += 1

    delegation_pct = (delegatable_count / total * 100) if total > 0 else 0.0
    avg_cycle = sum(cycle_times) / len(cycle_times) if cycle_times else None

    return WeeklySummary(
        week_start=week_start,
        week_end=week_end,
        total_voicemails=total,
        category_breakdown=category_breakdown,
        delegation_pct=round(delegation_pct, 1),
        avg_cycle_time_mins=round(avg_cycle, 1) if avg_cycle is not None else None,
        resolved_count=resolved_count,
        pending_count=pending_count,
    )
