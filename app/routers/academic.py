import json

from fastapi import APIRouter, Form, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates

from app.core.database import execute, fetch_all, fetch_one, now_text
from app.modules import MODULES, visible_groups_for, visible_modules_for
from app.routers.auth import current_user, require_login
from app.services.workflow import log_transition

router = APIRouter(prefix="/academic")
templates = Jinja2Templates(directory="app/templates")


def academic_only(request: Request) -> RedirectResponse | None:
    redirect = require_login(request)
    if redirect:
        return redirect
    user = current_user(request)
    if not user or user.get("role") not in {"academic", "admin"}:
        return RedirectResponse("/", status_code=303)
    return None


def base_context(request: Request) -> dict:
    user = current_user(request)
    role = user.get("role") if user else None
    return {
        "request": request,
        "user": user,
        "modules": visible_modules_for(role),
        "module_groups": visible_groups_for(role),
    }


def decoded_records(module: str) -> list[dict]:
    rows = fetch_all("SELECT * FROM records WHERE module = ? ORDER BY id DESC", (module,))
    return [dict(row, data=json.loads(row["data"])) for row in rows]


@router.get("/workbench")
def workbench(request: Request):
    blocked = academic_only(request)
    if blocked:
        return blocked
    grades = decoded_records("grades")
    submitted = [row for row in grades if row["status"] == "已提交"]
    draft = [row for row in grades if row["status"] == "暂存"]
    locked = [row for row in grades if row["status"] == "已锁定"]
    failed = [row for row in grades if float(row["data"].get("总评", 0) or 0) < 60]
    course_changes = decoded_records("course_changes")
    attendance = decoded_records("attendance")
    payload = base_context(request)
    payload.update(
        {
            "grades": grades,
            "submitted": submitted,
            "draft": draft,
            "locked": locked,
            "failed": failed,
            "course_changes": course_changes,
            "attendance": attendance,
        }
    )
    return templates.TemplateResponse("academic/workbench.html", payload)


@router.post("/grade/{record_id}/status")
def change_grade_status(request: Request, record_id: int, status: str = Form(...), comment: str = Form("")):
    blocked = academic_only(request)
    if blocked:
        return blocked
    if status not in {"已退回", "已锁定", "已提交"}:
        return RedirectResponse("/academic/workbench", status_code=303)
    row = fetch_one("SELECT status FROM records WHERE module = ? AND id = ?", ("grades", record_id))
    if not row:
        return RedirectResponse("/academic/workbench", status_code=303)
    execute(
        "UPDATE records SET status = ?, updated_at = ? WHERE module = ? AND id = ?",
        (status, now_text(), "grades", record_id),
    )
    user = current_user(request)
    log_transition(
        "grades",
        record_id,
        row["status"],
        status,
        user.get("display_name", ""),
        user.get("role", ""),
        comment or "教务科成绩处理",
    )
    return RedirectResponse("/academic/workbench", status_code=303)


@router.post("/make-retake")
def make_retake_list(request: Request):
    blocked = academic_only(request)
    if blocked:
        return blocked
    failed = []
    for row in decoded_records("grades"):
        try:
            total = float(row["data"].get("总评", 0) or 0)
        except ValueError:
            total = 0
        if total < 60:
            failed.append(row)
    for row in failed:
        data = {
            "学生": row["data"].get("姓名", ""),
            "任务名称": f"{row['data'].get('课程', '')}补考通知",
            "说明": f"总评 {row['data'].get('总评', '')}，需参加补考",
            "照片/定位说明": "由教务科生成补考名单",
        }
        execute(
            "INSERT INTO records (module, data, status, remark, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
            ("task_submissions", json.dumps(data, ensure_ascii=False), "待审核", "补考名单生成", now_text(), now_text()),
        )
    return RedirectResponse("/academic/workbench", status_code=303)
