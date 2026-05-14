import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.database import fetch_one, init_db


init_db()
tables = [
    "sc_students",
    "sc_teachers",
    "sc_courses",
    "sc_grade_records",
    "sc_moral_records",
    "sc_task_submissions",
]
print({table: fetch_one(f"SELECT COUNT(*) AS total FROM {table}")["total"] for table in tables})
