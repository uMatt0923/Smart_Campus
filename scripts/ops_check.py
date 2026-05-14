import importlib.util
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.core.config import settings
from app.core.database import init_db


REQUIRED_PACKAGES = ["fastapi", "uvicorn", "jinja2", "multipart", "openpyxl", "httpx"]


def ok(name: str, passed: bool, detail: str = "") -> None:
    status = "OK" if passed else "FAIL"
    print(f"{status} {name} {detail}".strip())


def main() -> int:
    ok("python", sys.version_info >= (3, 10), sys.version.split()[0])
    failed = False
    for package in REQUIRED_PACKAGES:
        passed = importlib.util.find_spec(package) is not None
        ok(f"package:{package}", passed)
        failed = failed or not passed
    init_db()
    ok("data_dir", settings.data_dir.exists(), str(settings.data_dir))
    ok("db_path", settings.db_path.exists(), str(settings.db_path))
    with sqlite3.connect(settings.db_path) as conn:
        table_count = conn.execute("SELECT COUNT(*) FROM sqlite_master WHERE type = 'table'").fetchone()[0]
    ok("sqlite_tables", table_count > 0, str(table_count))
    settings.log_dir.mkdir(parents=True, exist_ok=True)
    ok("log_dir", settings.log_dir.exists(), str(settings.log_dir))
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
