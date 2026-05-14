import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient

from app.core.database import init_db
from app.main import app


init_db()
client = TestClient(app)
client.post("/login", data={"username": "leader", "password": "leader123"})
print("reports", client.get("/reports").status_code)
print("filtered", client.get("/reports?class_name=高一1班&course=语文").status_code)
export = client.get("/reports/export?class_name=高一1班&course=语文")
print("export", export.status_code, export.headers.get("content-type", ""))
print("bytes", len(export.content))
