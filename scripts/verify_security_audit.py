import sys
from pathlib import Path
from time import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient

from app.core.database import fetch_one, init_db
from app.main import app


init_db()
client = TestClient(app)
print("bad-login", client.post("/login", data={"username": "admin", "password": "wrong"}).status_code)
print("login", client.post("/login", data={"username": "admin", "password": "admin123"}, allow_redirects=False).status_code)
password_row = fetch_one("SELECT password FROM users WHERE username = ?", ("admin",))
print("hashed", password_row["password"].startswith("pbkdf2_sha256$"))
stamp = int(time())
print(
    "create-record",
    client.post(
        "/records/classes/new",
        data={"班级": f"审计验证班{stamp}", "年级": "2026级", "专业部": "信息技术部", "班主任": "王老师", "status": "正常", "remark": "安全审计验证"},
        allow_redirects=False,
    ).status_code,
)
print("audit-page", client.get("/security/audit").status_code)
backup = client.post("/security/backup")
print("backup", backup.status_code, len(backup.content))
print("login-logs", fetch_one("SELECT COUNT(*) AS total FROM login_logs")["total"])
print("operation-logs", fetch_one("SELECT COUNT(*) AS total FROM operation_logs")["total"])
