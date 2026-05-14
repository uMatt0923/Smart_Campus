import sys
from pathlib import Path

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.database import fetch_one
from app.main import app


row = fetch_one("SELECT id, module, status FROM records WHERE status = ? LIMIT 1", ("待审核",))
print("target", dict(row) if row else None)

client = TestClient(app)
client.post("/login", data={"username": "academic", "password": "academic123"})
print("approvals", client.get("/approvals").status_code)

if row:
    response = client.post(
        f"/approvals/{row['module']}/{row['id']}/status",
        data={"status": "通过", "comment": "审核通过"},
        allow_redirects=False,
    )
    print("post", response.status_code, response.headers.get("location"))
    print("detail", client.get(f"/approvals/{row['module']}/{row['id']}").status_code)
    log = fetch_one("SELECT to_status, comment, operator FROM approval_logs ORDER BY id DESC LIMIT 1")
    print("log", dict(log) if log else None)
