import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient

from app.core.database import fetch_one, init_db
from app.main import app


init_db()
client = TestClient(app)
client.post("/login", data={"username": "teacher", "password": "teacher123"})
print("resources", client.get("/resources").status_code)
created = client.post(
    "/resources",
    data={
        "resource_type": "PPT课件",
        "course": "语文",
        "title": "资源库验证课件",
        "description": "第 8 项教学资源库流程验证",
    },
    files={"file": ("verify.txt", b"smart campus resource", "text/plain")},
    allow_redirects=False,
)
print("create", created.status_code)
row = fetch_one("SELECT id FROM records WHERE module = ? ORDER BY id DESC LIMIT 1", ("teaching_resources",))
if row:
    print("download", client.get(f"/resources/download/{row['id']}").status_code)
    print("archive", client.post(f"/resources/{row['id']}/archive", allow_redirects=False).status_code)
print("structured", fetch_one("SELECT COUNT(*) AS total FROM sc_teaching_resources")["total"])
