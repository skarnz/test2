"""Export all voicemails to CSV."""
import sys
import os
import csv

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import SessionLocal
from app.models import Voicemail


def export():
    db = SessionLocal()
    voicemails = db.query(Voicemail).order_by(Voicemail.received_at).all()

    output = os.path.join(os.path.dirname(os.path.dirname(__file__)), "voicemails_export.csv")
    with open(output, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow([
            "ID", "Caller", "Received At", "Category", "Reason",
            "Delegatable", "Status", "Resolved At", "Cycle Time (mins)",
            "Transcription", "Duration (s)"
        ])
        for vm in voicemails:
            writer.writerow([
                vm.id, vm.caller_number, vm.received_at, vm.category,
                vm.category_reason, vm.delegatable, vm.status,
                vm.resolved_at, vm.cycle_time_mins,
                vm.transcription, vm.duration_seconds,
            ])

    print(f"Exported {len(voicemails)} records to {output}")
    db.close()


if __name__ == "__main__":
    export()
