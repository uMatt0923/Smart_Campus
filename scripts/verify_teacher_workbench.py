import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient

from app.core.database import fetch_one, init_db
from app.main import app


init_db()
client = TestClient(app)
client.post("/login", data={"username": "teacher", "password": "teacher123"})
print("workbench", client.get("/teacher/workbench").status_code)
print(
    "attendance",
    client.post(
        "/teacher/attendance",
        data={"date": "2026-05-08", "course": "语文", "class_name": "高一1班", "expected": "42", "actual": "41"},
        allow_redirects=False,
    ).status_code,
)
print(
    "course_change",
    client.post(
        "/teacher/course-change",
        data={"change_type": "调课", "course": "语文", "original_time": "周一第1节", "adjusted_to": "周三第2节"},
        allow_redirects=False,
    ).status_code,
)
print(
    "grade",
    client.post(
        "/teacher/grade",
        data={"student_no": "2026008", "student_name": "教师端学生", "course": "语文", "regular": "80", "midterm": "82", "final": "90"},
        allow_redirects=False,
    ).status_code,
)
print(
    "document",
    client.post(
        "/teacher/document",
        data={"doc_type": "教学计划", "course": "语文", "title": "2026春语文教学计划", "attachment_note": "已准备附件"},
        allow_redirects=False,
    ).status_code,
)
print("structured_docs", fetch_one("SELECT COUNT(*) AS total FROM sc_teaching_documents")["total"])
