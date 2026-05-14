import json

from fastapi import APIRouter, File, Form, Request, UploadFile
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates

from app.core.database import execute, fetch_all, now_text
from app.modules import MODULES, visible_groups_for, visible_modules_for
from app.routers.auth import current_user, is_student, require_login
from app.services.evidence_files import save_evidence_file

router = APIRouter(prefix="/student")
templates = Jinja2Templates(directory="app/templates")
EVALUATION_INDICATORS = ["教学态度", "教学内容", "教学方法", "课堂管理", "育人成效"]


def student_only(request: Request) -> RedirectResponse | None:
    redirect = require_login(request)
    if redirect:
        return redirect
    if not is_student(request):
        return RedirectResponse("/", status_code=303)
    return None


def context(request: Request) -> dict:
    user = current_user(request)
    return {
        "request": request,
        "user": user,
        "modules": visible_modules_for("student"),
        "module_groups": visible_groups_for("student"),
    }


def rows_for(module: str) -> list[dict]:
    rows = fetch_all("SELECT * FROM records WHERE module = ? ORDER BY id DESC", (module,))
    return [dict(row, data=json.loads(row["data"])) for row in rows]


@router.get("/workbench")
def workbench(request: Request):
    blocked = student_only(request)
    if blocked:
        return blocked
    user = current_user(request)
    name = user["display_name"]
    courses = rows_for("courses")
    grades = [row for row in rows_for("grades") if row["data"].get("姓名") == name]
    signups = [row for row in rows_for("club_signups") if row["data"].get("学生") == name]
    moral_records = [row for row in rows_for("moral_records") if row["data"].get("学生") == name]
    evaluations = [row for row in rows_for("evaluation_responses") if row["data"].get("学生") == name]
    tasks = [row for row in rows_for("task_submissions") if row["data"].get("学生") == name]
    honors = [row for row in rows_for("honors") if row["data"].get("学生") == name]
    approved_hours = 0.0
    pending_hours = 0.0
    for row in moral_records:
        try:
            hours = float(row["data"].get("时长", 0) or 0)
        except ValueError:
            hours = 0
        if row["status"] == "通过":
            approved_hours += hours
        elif row["status"] in {"待审核", "补录"}:
            pending_hours += hours
    payload = context(request)
    payload.update(
        {
            "courses": courses,
            "grades": grades,
            "signups": signups,
            "moral_records": moral_records,
            "evaluations": evaluations,
            "tasks": tasks,
            "honors": honors,
            "approved_hours": approved_hours,
            "pending_hours": pending_hours,
            "progress": min(round(approved_hours / 100 * 100, 1), 100),
        }
    )
    return templates.TemplateResponse("student/workbench.html", payload)


@router.get("/actions")
def actions(request: Request):
    blocked = student_only(request)
    if blocked:
        return blocked
    user = current_user(request)
    clubs = fetch_all("SELECT * FROM records WHERE module = ? AND status = ? ORDER BY id DESC", ("clubs", "招募中"))
    evaluations = fetch_all("SELECT * FROM records WHERE module = ? AND status IN (?, ?) ORDER BY id DESC", ("evaluations", "进行中", "未开始"))
    submitted_rows = fetch_all("SELECT data FROM records WHERE module = ? ORDER BY id DESC", ("evaluation_responses",))
    submitted_tasks = {
        json.loads(row["data"]).get("评教任务", "")
        for row in submitted_rows
        if json.loads(row["data"]).get("学生") == user["display_name"]
    }
    evaluation_rows = [dict(row, data=json.loads(row["data"])) for row in evaluations]
    todo_evaluations = [row for row in evaluation_rows if row["data"].get("任务名称", "") not in submitted_tasks]
    payload = context(request)
    payload.update(
        {
            "clubs": [dict(row, data=json.loads(row["data"])) for row in clubs],
            "evaluations": todo_evaluations,
            "submitted_tasks": submitted_tasks,
            "evaluation_indicators": EVALUATION_INDICATORS,
        }
    )
    return templates.TemplateResponse("student/actions.html", payload)


@router.post("/club-signup")
def club_signup(request: Request, club: str = Form(...)):
    blocked = student_only(request)
    if blocked:
        return blocked
    user = current_user(request)
    data = {"学生": user["display_name"], "社团": club, "报名时间": now_text()}
    execute(
        "INSERT INTO records (module, data, status, remark, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
        ("club_signups", json.dumps(data, ensure_ascii=False), "已报名", "学生端提交", now_text(), now_text()),
    )
    return RedirectResponse("/student/actions", status_code=303)


@router.post("/moral")
async def submit_moral(
    request: Request,
    content: str = Form(...),
    date: str = Form(...),
    hours: str = Form(...),
    witness: str = Form(...),
    location: str = Form(""),
    evidence: UploadFile | None = File(None),
):
    blocked = student_only(request)
    if blocked:
        return blocked
    user = current_user(request)
    file_path = await save_evidence_file("moral_records", evidence)
    data = {"学生": user["display_name"], "活动内容": content, "日期": date, "时长": hours, "证明人": witness, "证明材料": file_path, "定位说明": location}
    execute(
        "INSERT INTO records (module, data, status, remark, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
        ("moral_records", json.dumps(data, ensure_ascii=False), "待审核", "学生端提交", now_text(), now_text()),
    )
    return RedirectResponse("/student/actions", status_code=303)


def average_score(values: list[str]) -> str:
    scores = []
    for value in values:
        try:
            scores.append(float(value or 0))
        except ValueError:
            scores.append(0)
    return str(round(sum(scores) / len(scores), 1)) if scores else "0"


@router.post("/evaluation")
def submit_evaluation(
    request: Request,
    task: str = Form(...),
    attitude: str = Form(...),
    content: str = Form(...),
    method: str = Form(...),
    management: str = Form(...),
    education: str = Form(...),
    comment: str = Form(""),
):
    blocked = student_only(request)
    if blocked:
        return blocked
    user = current_user(request)
    exists = fetch_all("SELECT data FROM records WHERE module = ?", ("evaluation_responses",))
    for row in exists:
        data = json.loads(row["data"])
        if data.get("学生") == user["display_name"] and data.get("评教任务") == task:
            return RedirectResponse("/student/actions", status_code=303)
    values = [attitude, content, method, management, education]
    data = {
        "学生": user["display_name"],
        "评教任务": task,
        "评分": average_score(values),
        "教学态度": attitude,
        "教学内容": content,
        "教学方法": method,
        "课堂管理": management,
        "育人成效": education,
        "意见": comment,
    }
    execute(
        "INSERT INTO records (module, data, status, remark, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
        ("evaluation_responses", json.dumps(data, ensure_ascii=False), "已提交", "学生端提交", now_text(), now_text()),
    )
    return RedirectResponse("/student/actions", status_code=303)


@router.post("/task")
async def submit_task(
    request: Request,
    task: str = Form(...),
    description: str = Form(...),
    proof: str = Form(""),
    location: str = Form(""),
    evidence: UploadFile | None = File(None),
):
    blocked = student_only(request)
    if blocked:
        return blocked
    user = current_user(request)
    file_path = await save_evidence_file("task_submissions", evidence)
    data = {"学生": user["display_name"], "任务名称": task, "说明": description, "照片/定位说明": proof, "证明材料": file_path, "定位说明": location}
    execute(
        "INSERT INTO records (module, data, status, remark, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
        ("task_submissions", json.dumps(data, ensure_ascii=False), "待审核", "学生端提交", now_text(), now_text()),
    )
    return RedirectResponse("/student/actions", status_code=303)
