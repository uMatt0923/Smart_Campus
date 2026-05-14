import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient

from app.core.database import fetch_one, init_db
from app.main import app


init_db()
client = TestClient(app)
client.post("/login", data={"username": "academic", "password": "academic123"})
print("workbench", client.get("/academic/workbench").status_code)

row = fetch_one("SELECT id FROM records WHERE module = ? AND status = ? LIMIT 1", ("grades", "已提交"))
if row:
    response = client.post(
        f"/academic/grade/{row['id']}/status",
        data={"status": "已锁定", "comment": "成绩确认无误"},
        allow_redirects=False,
    )
    print("lock", response.status_code, response.headers.get("location"))
else:
    print("lock", "no submitted grade")

response = client.post("/academic/make-retake", allow_redirects=False)
print("retake", response.status_code, response.headers.get("location"))
print("tasks", fetch_one("SELECT COUNT(*) AS total FROM records WHERE module = ?", ("task_submissions",))["total"])
