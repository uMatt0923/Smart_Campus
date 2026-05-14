import json

from fastapi import APIRouter, Form, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates

from app.core.database import execute, fetch_all, fetch_one, now_text
from app.modules import MODULES, MODULE_GROUPS, can_access_approvals
from app.routers.auth import current_user, require_login
from app.services.workflow import ensure_instance, log_transition, logs_for, workflow_step_for

router = APIRouter(prefix="/approvals")
templates = Jinja2Templates(directory="app/templates")

APPROVAL_STATUSES = {"待审核", "已提交", "进行中", "招募中"}


@router.get("")
def index(request: Request):
    redirect = require_login(request)
    if redirect:
        return redirect
    user = current_user(request)
    if not can_access_approvals(user.get("role") if user else None):
        return RedirectResponse("/", status_code=303)
    rows = fetch_all("SELECT * FROM records ORDER BY updated_at DESC, id DESC")
    items = []
    for row in rows:
        if row["status"] not in APPROVAL_STATUSES:
            continue
        config = MODULES.get(row["module"])
        if not config:
            continue
        data = json.loads(row["data"])
        main_field = config["fields"][0]
        second_field = config["fields"][1] if len(config["fields"]) > 1 else main_field
        items.append(
            {
                "id": row["id"],
                "module": row["module"],
                "module_title": config["title"],
                "title": data.get(main_field, f"记录 {row['id']}"),
                "subtitle": data.get(second_field, ""),
                "status": row["status"],
                "step": workflow_step_for(row["module"], row["status"]),
                "updated_at": row["updated_at"],
                "transitions": config.get("transitions", []),
            }
        )
    return templates.TemplateResponse(
        "approvals.html",
        {
            "request": request,
            "user": current_user(request),
            "modules": MODULES,
            "module_groups": MODULE_GROUPS,
            "items": items,
        },
    )


@router.get("/{module}/{record_id}")
def detail(request: Request, module: str, record_id: int):
    redirect = require_login(request)
    if redirect:
        return redirect
    user = current_user(request)
    if not can_access_approvals(user.get("role") if user else None):
        return RedirectResponse("/", status_code=303)
    row = fetch_one("SELECT * FROM records WHERE module = ? AND id = ?", (module, record_id))
    if not row:
        return RedirectResponse("/approvals", status_code=303)
    config = MODULES[module]
    data = json.loads(row["data"])
    ensure_instance(module, record_id, row["status"], user.get("display_name", ""))
    return templates.TemplateResponse(
        "approval_detail.html",
        {
            "request": request,
            "user": user,
            "modules": MODULES,
            "module_groups": MODULE_GROUPS,
            "module": module,
            "record": row,
            "data": data,
            "config": config,
            "logs": logs_for(module, record_id),
            "step": workflow_step_for(module, row["status"]),
        },
    )


@router.post("/{module}/{record_id}/status")
def change_status(request: Request, module: str, record_id: int, status: str = Form(...), comment: str = Form("")):
    redirect = require_login(request)
    if redirect:
        return redirect
    user = current_user(request)
    if not can_access_approvals(user.get("role") if user else None):
        return RedirectResponse("/", status_code=303)
    config = MODULES.get(module)
    if config and status in set(config.get("statuses", [])) | set(config.get("transitions", [])):
        row = fetch_one("SELECT status FROM records WHERE module = ? AND id = ?", (module, record_id))
        from_status = row["status"] if row else ""
        execute(
            "UPDATE records SET status = ?, updated_at = ? WHERE module = ? AND id = ?",
            (status, now_text(), module, record_id),
        )
        log_transition(
            module,
            record_id,
            from_status,
            status,
            user.get("display_name", ""),
            user.get("role", ""),
            comment,
        )
    return RedirectResponse("/approvals", status_code=303)
