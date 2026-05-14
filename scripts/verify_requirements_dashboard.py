import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient

from app.core.database import fetch_one, init_db
from app.main import app


init_db()
client = TestClient(app)
client.post("/login", data={"username": "admin", "password": "admin123"})
print("dashboard", client.get("/requirements/dashboard").status_code)
print("filtered-dashboard", client.get("/requirements/dashboard?source_module=团委功能开发").status_code)
detail = client.get("/requirements")
print("list", detail.status_code)
match = re.search(r"/requirements/(\d+)/status", detail.text)
if match:
    rid = int(match.group(1))
    print(
        "update",
        client.post(
            f"/requirements/{rid}/status",
            data={"delivery_status": "已完成", "priority": "P1", "test_result": "验证脚本更新通过"},
            allow_redirects=False,
        ).status_code,
    )
    row = fetch_one("SELECT delivery_status, test_result FROM requirements WHERE id = ?", (rid,))
    print("saved", row["delivery_status"], row["test_result"])
