import sys
from pathlib import Path
from time import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient

from app.core.database import fetch_one, init_db
from app.main import app


init_db()
task_name = f"评教验证任务{int(time())}"

academic = TestClient(app)
academic.post("/login", data={"username": "academic", "password": "academic123"})
print("center", academic.get("/evaluations").status_code)
print(
    "create-task",
    academic.post(
        "/evaluations/task",
        data={
            "task_name": task_name,
            "target_name": "王老师",
            "class_name": "高一1班",
            "start_date": "2026-05-09",
            "end_date": "2026-05-20",
            "status": "进行中",
        },
        allow_redirects=False,
    ).status_code,
)

student = TestClient(app)
student.post("/login", data={"username": "student", "password": "student123"})
print("student-actions", student.get("/student/actions").status_code)
print(
    "submit",
    student.post(
        "/student/evaluation",
        data={
            "task": task_name,
            "attitude": "95",
            "content": "92",
            "method": "90",
            "management": "91",
            "education": "94",
            "comment": "课堂清晰，互动充分",
        },
        allow_redirects=False,
    ).status_code,
)

row = fetch_one("SELECT id FROM records WHERE module = ? AND data LIKE ? ORDER BY id DESC LIMIT 1", ("evaluations", f"%{task_name}%"))
if row:
    print("detail", academic.get(f"/evaluations/task/{row['id']}").status_code)
print("responses", fetch_one("SELECT COUNT(*) AS total FROM sc_evaluation_responses")["total"])
