import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient

from app.core.database import fetch_one, init_db
from app.main import app


init_db()
client = TestClient(app)
client.post("/login", data={"username": "youth", "password": "youth123"})
print("workbench", client.get("/youth/workbench").status_code)
print(
    "club",
    client.post(
        "/youth/club",
        data={"club": "团委测试社团", "instructor": "陈老师", "capacity": "20", "activity_time": "周五16:30"},
        allow_redirects=False,
    ).status_code,
)
print(
    "honor",
    client.post(
        "/youth/honor",
        data={"student": "张明", "honor": "团委测试表彰", "date": "2026-05-09"},
        allow_redirects=False,
    ).status_code,
)
moral_client = TestClient(app)
moral_client.post("/login", data={"username": "student", "password": "student123"})
moral_client.post(
    "/student/moral",
    data={"content": "团委验证德育", "date": "2026-05-09", "hours": "1", "witness": "陈老师"},
    allow_redirects=False,
)
moral = fetch_one("SELECT id FROM records WHERE module = ? AND status = ? LIMIT 1", ("moral_records", "待审核"))
if moral:
    print(
        "moral",
        client.post(
            f"/youth/moral/{moral['id']}/status",
            data={"status": "通过", "comment": "情况属实"},
            allow_redirects=False,
        ).status_code,
    )
task = fetch_one("SELECT id FROM records WHERE module = ? AND status = ? LIMIT 1", ("task_submissions", "待审核"))
if task:
    print(
        "task",
        client.post(
            f"/youth/task/{task['id']}/status",
            data={"status": "通过", "comment": "凭证有效"},
            allow_redirects=False,
        ).status_code,
    )
print("honors", fetch_one("SELECT COUNT(*) AS total FROM records WHERE module = ?", ("honors",))["total"])
