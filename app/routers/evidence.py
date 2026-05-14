import json

from fastapi import APIRouter, Request
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from app.core.config import settings
from app.core.database import execute, fetch_all, fetch_one, now_text
from app.modules import can_access_module, visible_groups_for, visible_modules_for
from app.routers.auth import current_user, require_login

router = APIRouter(prefix="/evidence")
templates = Jinja2Templates(directory="app/templates")
EVIDENCE_MODULES = {"moral_records", "task_submissions"}


def can_download(user: dict | None, module: str, data: dict) -> bool:
    if not user:
        return False
    role = user.get("role")
    if role in {"admin", "academic", "youth", "leader"}:
        return True
    if role == "teacher" and module == "moral_records":
        return can_access_module(role, module)
    if role == "student":
        return data.get("学生") == user.get("display_name")
    return False


@router.get("/audit")
def audit(request: Request):
    redirect = require_login(request)
    if redirect:
        return redirect
    user = current_user(request)
    if user.get("role") not in {"admin", "academic", "youth", "leader"}:
        return RedirectResponse("/", status_code=303)
    rows = fetch_all("SELECT * FROM file_download_logs ORDER BY id DESC LIMIT 100")
    role = user.get("role")
    return templates.TemplateResponse(
        "evidence/audit.html",
        {
            "request": request,
            "user": user,
            "modules": visible_modules_for(role),
            "module_groups": visible_groups_for(role),
            "logs": rows,
        },
    )


@router.get("/{module}/{record_id}/download")
def download(request: Request, module: str, record_id: int):
    redirect = require_login(request)
    if redirect:
        return redirect
    if module not in EVIDENCE_MODULES:
        return RedirectResponse("/", status_code=303)
    row = fetch_one("SELECT * FROM records WHERE module = ? AND id = ?", (module, record_id))
    if not row:
        return RedirectResponse("/", status_code=303)
    data = json.loads(row["data"])
    user = current_user(request)
    if not can_download(user, module, data):
        return RedirectResponse("/", status_code=303)
    file_path = data.get("证明材料", "")
    if not file_path:
        return RedirectResponse("/", status_code=303)
    target = settings.base_dir / file_path
    if not target.exists() or not target.is_file():
        return RedirectResponse("/", status_code=303)
    execute(
        "INSERT INTO file_download_logs (module, record_id, file_path, operator, operator_role, created_at) VALUES (?, ?, ?, ?, ?, ?)",
        (module, record_id, file_path, user.get("display_name", ""), user.get("role", ""), now_text()),
    )
    return FileResponse(target, filename=target.name)
