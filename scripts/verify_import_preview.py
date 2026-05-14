import re
import sys
from io import BytesIO
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient
from openpyxl import Workbook

from app.core.database import fetch_one, init_db
from app.main import app


init_db()
client = TestClient(app)
client.post("/login", data={"username": "academic", "password": "academic123"})
print("template", client.get("/records/students/template").status_code)

wb = Workbook()
ws = wb.active
ws.append(["模板版本", "2026.05-v2", "模块", "students"])
ws.append(["学号", "姓名", "班级", "政治面貌", "联系电话", "状态", "备注"])
ws.append(["T9001", "导入验证学生", "高一1班", "团员", "13800009999", "正常", "预览导入"])
ws.append(["", "缺学号学生", "高一1班", "群众", "13800008888", "正常", "应报错"])
stream = BytesIO()
wb.save(stream)
stream.seek(0)

preview = client.post(
    "/records/students/preview",
    files={"file": ("students.xlsx", stream.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
)
print("preview", preview.status_code)
match = re.search(r'name="token" value="([^"]+)"', preview.text)
if match:
    token = match.group(1)
    print("error-report", client.get(f"/records/students/import-errors/{token}").status_code)
    print("confirm", client.post("/records/students/confirm-import", data={"token": token}, allow_redirects=False).status_code)
print("inserted", fetch_one("SELECT COUNT(*) AS total FROM records WHERE module = ? AND data LIKE ?", ("students", "%导入验证学生%"))["total"])
