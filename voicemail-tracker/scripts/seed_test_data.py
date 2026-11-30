"""Seed the database with 35 realistic demo voicemails for Pro's Car Care."""
import sys
import os
import random
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import init_db, SessionLocal
from app.models import Voicemail

DEMO_VOICEMAILS = [
    # --- routine_question (12) ---
    ("Hi, I was calling to ask what time you close on Saturdays.", "routine_question", "Caller asking about Saturday hours."),
    ("Yeah, how much is a basic car wash? Just the exterior.", "routine_question", "Caller asking about car wash pricing."),
    ("Hey there, do you guys do gift certificates for the car wash?", "routine_question", "Caller asking about gift certificates."),
    ("Just wondering if you're open on holidays, specifically Presidents' Day.", "routine_question", "Caller asking about holiday hours."),
    ("Hi, what's the address again? My GPS is being weird.", "routine_question", "Caller asking for business address."),
    ("Do you accept credit cards or is it cash only?", "routine_question", "Caller asking about payment methods."),
    ("How much does the Pro Ultra Club membership cost per month?", "routine_question", "Caller asking about membership pricing."),
    ("Hey, do you guys do engine cleaning or is it just exterior and interior?", "routine_question", "Caller asking about service scope."),
    ("Hi, can I bring my truck through? It's a Ford F-250, pretty tall.", "routine_question", "Caller asking about vehicle size limits."),
    ("What's the difference between the Pro Club and Pro Ultra Club?", "routine_question", "Caller asking about membership tier differences."),
    ("Do you guys have a waiting area inside? It's freezing out.", "routine_question", "Caller asking about waiting area amenities."),
    ("Hi, is the car wash open when it's raining? Seems silly but my car is filthy.", "routine_question", "Caller asking about weather policy."),

    # --- appointment_request (9) ---
    ("Hi Debbie, it's Mark. I need to schedule a detail for my wife's car, maybe Thursday?", "appointment_request", "Caller wants to book a detailing appointment."),
    ("I'd like to reschedule my body work appointment from Tuesday to next Friday if possible.", "appointment_request", "Caller wants to reschedule collision repair."),
    ("Hey, I need to bring my Honda in for an oil change and brake check. What's your earliest opening?", "appointment_request", "Caller wants to book mechanical repair."),
    ("I want to cancel my appointment for this Wednesday, something came up.", "appointment_request", "Caller wants to cancel an appointment."),
    ("Can I book a full detail and collision estimate for the same day? My bumper got dinged.", "appointment_request", "Caller wants to book detail and collision estimate."),
    ("Hi, my Subaru needs new tires and an alignment. Can I come in tomorrow morning?", "appointment_request", "Caller wants to book tire and alignment service."),
    ("This is Lisa, I called last week about the paint correction. I'd like to go ahead and book it.", "appointment_request", "Returning caller ready to book paint correction."),
    ("Hey, I just got rear-ended on Route 9. Can I bring my car in today for an estimate?", "appointment_request", "Urgent collision estimate request."),
    ("I'd like to set up a recurring weekly wash. Is that something you do?", "appointment_request", "Caller wants to set up recurring service."),

    # --- complaint (7) ---
    ("I just picked up my car and there are still water spots all over the hood. This is the second time.", "complaint", "Caller complaining about wash quality — water spots."),
    ("Your parking lot attendant was really rude to me today. I've been a member for two years.", "complaint", "Caller complaining about staff behavior."),
    ("I was charged twice for my club membership this month. I need this fixed ASAP.", "complaint", "Caller reporting a billing issue with membership."),
    ("The repair you did on my fender is already peeling. I brought it in three weeks ago.", "complaint", "Caller complaining about body work quality."),
    ("I've been waiting forty-five minutes for my car. This is ridiculous for a basic wash.", "complaint", "Caller complaining about long wait times."),
    ("Somebody scratched my mirror in the car wash lane and nobody is taking responsibility.", "complaint", "Caller reporting vehicle damage during wash."),
    ("I signed up for the Ultra Club and I'm not getting the coating you promised. It looks the same.", "complaint", "Caller dissatisfied with membership value."),

    # --- requires_judgment (7) ---
    ("Debbie, it's Tom from the insurance company. We need to discuss the liability claim on the Peterson vehicle.", "requires_judgment", "Insurance adjuster call requiring owner judgment."),
    ("Hi, I'm a reporter from the local paper. I'd love to do a feature on your business.", "requires_judgment", "Media inquiry requiring owner decision."),
    ("This is regarding an employee matter — I'd rather not leave details on a voicemail. Please call me back.", "requires_judgment", "Sensitive employee-related matter."),
    ("Hey Debbie, there's a water leak in the back building near the repair bay. Thought you should know.", "requires_judgment", "Facility maintenance emergency requiring owner attention."),
    ("Hi, this is the health inspector's office. We need to schedule your annual compliance review.", "requires_judgment", "Regulatory compliance matter needing owner coordination."),
    ("Debbie, it's your landlord. I want to talk about the lease renewal terms before March.", "requires_judgment", "Lease negotiation requiring owner involvement."),
    ("Hey, one of the guys on the wash line got hurt — nothing serious, but we need to file a report.", "requires_judgment", "Workers comp incident requiring documentation."),
]

CALLERS = [
    "+16175551234", "+16175559876", "+17815553210", "+15085554567",
    "+16175558888", "+17815551111", "+16175552222", "+15085553333",
    "+16175554444", "+17815555555", "+16175556666", "+15085557777",
    "+16175558001", "+17815558002", "+16175558003", "+15085558004",
    "+16175558005", "+17815558006", "+16175558007", "+15085558008",
    "+16175559001", "+17815559002", "+16175559003", "+15085559004",
    "+16175559005", "+17815559006", "+16175559007", "+15085559008",
    "+16175550101", "+17815550202", "+16175550303", "+15085550404",
    "+16175550505", "+17815550606", "+16175550707",
]


def seed():
    init_db()
    db = SessionLocal()

    existing = db.query(Voicemail).count()
    if existing > 0:
        print(f"Database already has {existing} records. Clearing and re-seeding...")
        db.query(Voicemail).delete()
        db.commit()

    now = datetime.utcnow()

    for i, (transcript, category, reason) in enumerate(DEMO_VOICEMAILS):
        delegatable = category in ("routine_question", "appointment_request")

        # Spread voicemails across the last 7 days with business-hour weighting
        days_ago = random.uniform(0.05, 6.9)
        base_time = now - timedelta(days=days_ago)
        # Shift to business hours (8am-6pm feel)
        hour = random.choice([8, 9, 9, 10, 10, 10, 11, 11, 12, 13, 14, 14, 15, 15, 16, 17])
        minute = random.randint(0, 59)
        received = base_time.replace(hour=hour, minute=minute, second=random.randint(0, 59))

        duration = round(random.uniform(6.0, 55.0), 1)

        # Resolve ~55% of voicemails with realistic cycle times by category
        is_resolved = random.random() < 0.55
        resolved_at = None
        cycle_time = None
        if is_resolved:
            if category == "routine_question":
                cycle_mins = random.uniform(8, 75)
            elif category == "appointment_request":
                cycle_mins = random.uniform(12, 120)
            elif category == "complaint":
                cycle_mins = random.uniform(45, 360)
            else:
                cycle_mins = random.uniform(90, 480)
            resolved_at = received + timedelta(minutes=cycle_mins)
            if resolved_at > now:
                is_resolved = False
                resolved_at = None
                cycle_time = None
            else:
                cycle_time = round(cycle_mins, 1)

        vm = Voicemail(
            caller_number=CALLERS[i % len(CALLERS)],
            received_at=received,
            transcription=transcript,
            duration_seconds=duration,
            audio_filename=f"vm_{received.strftime('%Y%m%d_%H%M%S')}.wav",
            category=category,
            category_reason=reason,
            delegatable=delegatable,
            status="resolved" if is_resolved else "pending",
            resolved_at=resolved_at,
            cycle_time_mins=cycle_time,
        )
        db.add(vm)

    db.commit()

    total = db.query(Voicemail).count()
    pending = db.query(Voicemail).filter(Voicemail.status == "pending").count()
    resolved = db.query(Voicemail).filter(Voicemail.status == "resolved").count()
    print(f"Seeded {total} demo voicemails.")
    print(f"  Pending: {pending}  |  Resolved: {resolved}")

    from sqlalchemy import func
    cats = db.query(Voicemail.category, func.count()).group_by(Voicemail.category).all()
    print(f"  Categories: {dict(cats)}")

    db.close()


if __name__ == "__main__":
    seed()
