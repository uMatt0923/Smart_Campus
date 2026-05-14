from pathlib import Path

from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates

from app.core.config import settings
from app.core.database import fetch_one
from app.modules import visible_groups_for, visible_modules_for
from app.routers.auth import current_user, require_login

router = APIRouter(prefix="/ops")
templates = Jinja2Templates(directory="app/templates")


def ops_access(request: Request) -> RedirectResponse | None:
    redirect = require_login(request)
    if redirect:
        return redirect
    user = current_user(request)
    if not user or user.get("role") not in {"admin", "leader"}:
        return RedirectResponse("/", status_code=303)
    return None


def file_size(path: Path) -> str:
    if not path.exists():
        return "0 B"
    size = path.stat().st_size
    for unit in ["B", "KB", "MB", "GB"]:
        if size < 1024:
            return f"{size:.1f} {unit}" if unit != "B" else f"{size} {unit}"
        size /= 1024
    return f"{size:.1f} TB"


def dir_size(path: Path) -> str:
    if not path.exists():
        return "0 B"
    total = sum(file.stat().st_size for file in path.rglob("*") if file.is_file())
    return file_size_from_number(total)


def file_size_from_number(size: int) -> str:
    value = float(size)
    for unit in ["B", "KB", "MB", "GB"]:
        if value < 1024:
            return f"{value:.1f} {unit}" if unit != "B" else f"{int(value)} {unit}"
        value /= 1024
    return f"{value:.1f} TB"


def list_files(path: Path, pattern: str = "*") -> list[dict]:
    if not path.exists():
        return []
    files = sorted(path.glob(pattern), key=lambda item: item.stat().st_mtime, reverse=True)
    return [{"name": item.name, "size": file_size(item), "path": str(item), "mtime": item.stat().st_mtime} for item in files if item.is_file()][:20]


@router.get("")
def index(request: Request):
    blocked = ops_access(request)
    if blocked:
        return blocked
    user = current_user(request)
    role = user.get("role")
    db_count = fetch_one("SELECT COUNT(*) AS total FROM sqlite_master WHERE type = 'table'")
    backup_dir = settings.data_dir / "backups"
    upload_dir = settings.data_dir / "uploads"
    log_dir = settings.log_dir
    return templates.TemplateResponse(
        "ops/index.html",
        {
            "request": request,
            "user": user,
            "modules": visible_modules_for(role),
            "module_groups": visible_groups_for(role),
            "settings": settings,
            "db_size": file_size(settings.db_path),
            "db_tables": db_count["total"] if db_count else 0,
            "upload_size": dir_size(upload_dir),
            "backup_files": list_files(backup_dir, "*.db"),
            "log_files": list_files(log_dir, "*.log"),
            "data_dir": str(settings.data_dir),
            "db_path": str(settings.db_path),
            "log_dir": str(settings.log_dir),
        },
    )
