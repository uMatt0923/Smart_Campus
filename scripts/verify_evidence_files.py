import sys
from pathlib import Path
from time import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient

from app.core.database import fetch_one, init_db
from app.main import app


init_db()
stamp = int(time())

student = TestClient(app)
student.post("/login", data={"username": "student", "password": "student123"})
print("actions", student.get("/student/actions").status_code)
print(
    "moral-upload",
    student.post(
        "/student/moral",
        data={"content": f"附件验证德育{stamp}", "date": "2026-05-09", "hours": "1", "witness": "陈老师", "location": "校内报告厅"},
        files={"evidence": ("moral.txt", b"moral evidence", "text/plain")},
        allow_redirects=False,
    ).status_code,
)
print(
    "task-upload",
    student.post(
        "/student/task",
        data={"task": f"附件验证任务{stamp}", "description": "完成团委任务", "proof": "现场照片说明", "location": "校门口志愿岗"},
        files={"evidence": ("task.txt", b"task evidence", "text/plain")},
        allow_redirects=False,
    ).status_code,
)
moral = fetch_one("SELECT id FROM records WHERE module = ? AND data LIKE ? ORDER BY id DESC LIMIT 1", ("moral_records", f"%附件验证德育{stamp}%"))
task = fetch_one("SELECT id FROM records WHERE module = ? AND data LIKE ? ORDER BY id DESC LIMIT 1", ("task_submissions", f"%附件验证任务{stamp}%"))

youth = TestClient(app)
youth.post("/login", data={"username": "youth", "password": "youth123"})
if moral:
    print("moral-download", youth.get(f"/evidence/moral_records/{moral['id']}/download").status_code)
if task:
    print("task-download", youth.get(f"/evidence/task_submissions/{task['id']}/download").status_code)
print("audit-page", youth.get("/evidence/audit").status_code)
print("audit-count", fetch_one("SELECT COUNT(*) AS total FROM file_download_logs")["total"])
print("moral-structured", fetch_one("SELECT COUNT(*) AS total FROM sc_moral_records WHERE proof_file <> ''")["total"])
print("task-structured", fetch_one("SELECT COUNT(*) AS total FROM sc_task_submissions WHERE proof_file <> ''")["total"])
