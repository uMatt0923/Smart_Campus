import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient

from app.core.database import init_db
from app.main import app


init_db()
client = TestClient(app)
client.post("/login", data={"username": "admin", "password": "admin123"})
print("ops", client.get("/ops").status_code)
print("health", client.get("/health").status_code)
print("log-exists", Path("data/logs/app.log").exists())
