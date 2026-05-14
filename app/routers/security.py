import json
import shutil
from pathlib import Path

from fastapi import APIRouter, Request
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from app.core.config import settings
from app.core.database import fetch_all, now_text
from app.modules import visible_groups_for, visible_modules_for
from app.routers.auth import current_user, require_login
from app.services.audit import log_operation

router = APIRouter(prefix="/security")
templates = Jinja2Templates(directory="app/templates")


def summarize_detail(detail: str) -> str:
    if not detail:
        return ""
    try:
        payload = json.loads(detail)
    except json.JSONDecodeError:
        return detail
    if "file" in payload:
        return f"备份文件：{Path(payload['file']).name}"
    if "count" in payload:
        return f"处理 {payload.get('count', 0)} 行，错误 {payload.get('errors', 0)} 行"
    if "from" in payload and "to" in payload:
        return f"{payload.get('from', '')} → {payload.get('to', '')}"
    data = payload.get("data")
    if isinstance(data, dict):
        important = ["班级", "姓名", "课程", "任务名称", "活动内容", "标题", "社团", "表彰名称"]
        parts = [f"{key}：{data[key]}" for key in important if data.get(key)]
        if parts:
            return "；".join(parts)
    status = payload.get("status")
    return f"状态：{status}" if status else ""


def security_access(request: Request, backup: bool = False) -> RedirectResponse | None:
    redirect = require_login(request)
    if redirect:
        return redirect
    user = current_user(request)
    allowed = {"admin"} if backup else {"admin", "leader"}
    if not user or user.get("role") not in allowed:
        return RedirectResponse("/", status_code=303)
    return None


@router.get("/audit")
def audit(request: Request):
    blocked = security_access(request)
    if blocked:
        return blocked
    user = current_user(request)
    role = user.get("role")
    login_logs = fetch_all("SELECT * FROM login_logs ORDER BY id DESC LIMIT 80")
    operation_logs = [dict(row, summary=summarize_detail(row["detail"])) for row in fetch_all("SELECT * FROM operation_logs ORDER BY id DESC LIMIT 120")]
    return templates.TemplateResponse(
        "security/audit.html",
        {
            "request": request,
            "user": user,
            "modules": visible_modules_for(role),
            "module_groups": visible_groups_for(role),
            "login_logs": login_logs,
            "operation_logs": operation_logs,
            "can_backup": role == "admin",
        },
    )


@router.post("/backup")
def backup(request: Request):
    blocked = security_access(request, backup=True)
    if blocked:
        return blocked
    backup_dir = settings.data_dir / "backups"
    backup_dir.mkdir(parents=True, exist_ok=True)
    stamp = now_text().replace(":", "").replace(" ", "_")
    target = backup_dir / f"smart_campus_{stamp}.db"
    shutil.copy2(settings.db_path, target)
    user = current_user(request)
    log_operation("system", "数据库备份", user.get("display_name", ""), user.get("role", ""), detail={"file": str(target)})
    return FileResponse(Path(target), filename=target.name)
