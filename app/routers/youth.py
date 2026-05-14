import json

from fastapi import APIRouter, Form, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates

from app.core.database import execute, fetch_all, fetch_one, now_text
from app.modules import MODULES, visible_groups_for, visible_modules_for
from app.routers.auth import current_user, require_login
from app.services.workflow import log_transition

router = APIRouter(prefix="/youth")
templates = Jinja2Templates(directory="app/templates")


def youth_only(request: Request) -> RedirectResponse | None:
    redirect = require_login(request)
    if redirect:
        return redirect
    user = current_user(request)
    if not user or user.get("role") not in {"youth", "admin"}:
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
    blocked = youth_only(request)
    if blocked:
        return blocked
    league_members = decoded_records("league_members")
    clubs = decoded_records("clubs")
    signups = decoded_records("club_signups")
    moral_records = decoded_records("moral_records")
    task_submissions = decoded_records("task_submissions")
    honors = decoded_records("honors")
    pending_moral = [row for row in moral_records if row["status"] in {"待审核", "补录"}]
    pending_tasks = [row for row in task_submissions if row["status"] == "待审核"]
    approved_hours = 0.0
    for row in moral_records:
        if row["status"] == "通过":
            try:
                approved_hours += float(row["data"].get("时长", 0) or 0)
            except ValueError:
                pass
    payload = base_context(request)
    payload.update(
        {
            "league_members": league_members,
            "clubs": clubs,
            "signups": signups,
            "moral_records": moral_records,
            "pending_moral": pending_moral,
            "task_submissions": task_submissions,
            "pending_tasks": pending_tasks,
            "honors": honors,
            "approved_hours": approved_hours,
        }
    )
    return templates.TemplateResponse("youth/workbench.html", payload)


@router.post("/moral/{record_id}/status")
def change_moral_status(request: Request, record_id: int, status: str = Form(...), comment: str = Form("")):
    blocked = youth_only(request)
    if blocked:
        return blocked
    if status not in {"通过", "驳回", "补录"}:
        return RedirectResponse("/youth/workbench", status_code=303)
    row = fetch_one("SELECT status FROM records WHERE module = ? AND id = ?", ("moral_records", record_id))
    if not row:
        return RedirectResponse("/youth/workbench", status_code=303)
    execute(
        "UPDATE records SET status = ?, updated_at = ? WHERE module = ? AND id = ?",
        (status, now_text(), "moral_records", record_id),
    )
    user = current_user(request)
    log_transition("moral_records", record_id, row["status"], status, user["display_name"], user["role"], comment or "团委德育审核")
    return RedirectResponse("/youth/workbench", status_code=303)


@router.post("/task/{record_id}/status")
def change_task_status(request: Request, record_id: int, status: str = Form(...), comment: str = Form("")):
    blocked = youth_only(request)
    if blocked:
        return blocked
    if status not in {"通过", "驳回"}:
        return RedirectResponse("/youth/workbench", status_code=303)
    row = fetch_one("SELECT status FROM records WHERE module = ? AND id = ?", ("task_submissions", record_id))
    if not row:
        return RedirectResponse("/youth/workbench", status_code=303)
    execute(
        "UPDATE records SET status = ?, updated_at = ? WHERE module = ? AND id = ?",
        (status, now_text(), "task_submissions", record_id),
    )
    user = current_user(request)
    log_transition("task_submissions", record_id, row["status"], status, user["display_name"], user["role"], comment or "团委任务审核")
    return RedirectResponse("/youth/workbench", status_code=303)


@router.post("/honor")
def publish_honor(request: Request, student: str = Form(...), honor: str = Form(...), date: str = Form(...)):
    blocked = youth_only(request)
    if blocked:
        return blocked
    data = {"学生": student, "表彰名称": honor, "表彰日期": date, "发布部门": "团委"}
    execute(
        "INSERT INTO records (module, data, status, remark, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
        ("honors", json.dumps(data, ensure_ascii=False), "已发布", "团委发布", now_text(), now_text()),
    )
    return RedirectResponse("/youth/workbench", status_code=303)


@router.post("/club")
def create_club(request: Request, club: str = Form(...), instructor: str = Form(...), capacity: str = Form(...), activity_time: str = Form(...)):
    blocked = youth_only(request)
    if blocked:
        return blocked
    data = {"社团": club, "指导老师": instructor, "招募人数": capacity, "活动时间": activity_time}
    execute(
        "INSERT INTO records (module, data, status, remark, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
        ("clubs", json.dumps(data, ensure_ascii=False), "招募中", "团委发布", now_text(), now_text()),
    )
    return RedirectResponse("/youth/workbench", status_code=303)
