import json
from collections import defaultdict

from fastapi import APIRouter, Form, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates

from app.core.database import execute, fetch_all, fetch_one, now_text
from app.modules import can_access_module, can_write_module, visible_groups_for, visible_modules_for
from app.routers.auth import current_user, require_login

router = APIRouter(prefix="/evaluations")
templates = Jinja2Templates(directory="app/templates")

INDICATORS = ["教学态度", "教学内容", "教学方法", "课堂管理", "育人成效"]


def to_float(value) -> float:
    try:
        return float(value or 0)
    except (TypeError, ValueError):
        return 0.0


def base_context(request: Request) -> dict:
    user = current_user(request)
    role = user.get("role") if user else None
    return {
        "request": request,
        "user": user,
        "modules": visible_modules_for(role),
        "module_groups": visible_groups_for(role),
    }


def block_access(request: Request, write: bool = False) -> RedirectResponse | None:
    redirect = require_login(request)
    if redirect:
        return redirect
    user = current_user(request)
    role = user.get("role") if user else None
    allowed = can_write_module(role, "evaluations") if write else can_access_module(role, "evaluations")
    if not allowed:
        return RedirectResponse("/", status_code=303)
    return None


def rows_for(module: str) -> list[dict]:
    rows = fetch_all("SELECT * FROM records WHERE module = ? ORDER BY id DESC", (module,))
    return [dict(row, data=json.loads(row["data"])) for row in rows]


def student_count_for(class_name: str, students: list[dict]) -> int:
    if not class_name:
        return len(students)
    scoped = [row for row in students if row["data"].get("班级") == class_name]
    return len(scoped) or len(students)


def task_summary(task: dict, responses: list[dict], students: list[dict]) -> dict:
    task_name = task["data"].get("任务名称", "")
    matched = [row for row in responses if row["data"].get("评教任务") == task_name]
    total_students = student_count_for(task["data"].get("班级", ""), students)
    submitted_students = len({row["data"].get("学生", "") for row in matched if row["data"].get("学生")})
    scores = [to_float(row["data"].get("评分")) for row in matched if row["data"].get("评分") not in ("", None)]
    indicator_scores = {
        indicator: round(sum(values) / len(values), 1) if values else 0
        for indicator in INDICATORS
        for values in [[to_float(row["data"].get(indicator)) for row in matched if row["data"].get(indicator) not in ("", None)]]
    }
    return {
        "id": task["id"],
        "name": task_name,
        "target": task["data"].get("评价对象", ""),
        "class_name": task["data"].get("班级", ""),
        "start_date": task["data"].get("开始日期", ""),
        "end_date": task["data"].get("结束日期", ""),
        "status": task["status"],
        "submitted": submitted_students,
        "total": total_students,
        "rate": round(submitted_students / total_students * 100, 1) if total_students else 0,
        "average": round(sum(scores) / len(scores), 1) if scores else 0,
        "indicator_scores": indicator_scores,
        "responses": matched,
    }


@router.get("")
def index(request: Request):
    blocked = block_access(request)
    if blocked:
        return blocked
    user = current_user(request)
    role = user.get("role") if user else None
    tasks = rows_for("evaluations")
    responses = rows_for("evaluation_responses")
    students = rows_for("students")
    summaries = [task_summary(task, responses, students) for task in tasks]
    if role == "teacher":
        display_name = user.get("display_name", "")
        summaries = [item for item in summaries if item["target"] == display_name]

    teacher_scores: dict[str, list[float]] = defaultdict(list)
    for item in summaries:
        if item["target"] and item["average"]:
            teacher_scores[item["target"]].append(item["average"])
    teacher_summary = [
        {"teacher": teacher, "average": round(sum(scores) / len(scores), 1), "tasks": len(scores)}
        for teacher, scores in sorted(teacher_scores.items())
    ]
    overall_rate = round(sum(item["rate"] for item in summaries) / len(summaries), 1) if summaries else 0
    scored = [item["average"] for item in summaries if item["average"]]
    overall_average = round(sum(scored) / len(scored), 1) if scored else 0

    payload = base_context(request)
    payload.update(
        {
            "summaries": summaries,
            "teacher_summary": teacher_summary,
            "indicators": INDICATORS,
            "can_create": role in {"admin", "academic"},
            "overall_rate": overall_rate,
            "overall_average": overall_average,
        }
    )
    return templates.TemplateResponse("evaluations/index.html", payload)


@router.post("/task")
def create_task(
    request: Request,
    task_name: str = Form(...),
    target_name: str = Form(...),
    class_name: str = Form(""),
    start_date: str = Form(""),
    end_date: str = Form(""),
    status: str = Form("进行中"),
):
    blocked = block_access(request, write=True)
    if blocked:
        return blocked
    user = current_user(request)
    if user.get("role") not in {"admin", "academic"}:
        return RedirectResponse("/evaluations", status_code=303)
    data = {"任务名称": task_name, "评价对象": target_name, "班级": class_name, "开始日期": start_date, "结束日期": end_date}
    execute(
        "INSERT INTO records (module, data, status, remark, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
        ("evaluations", json.dumps(data, ensure_ascii=False), status, "评教中心发布", now_text(), now_text()),
    )
    return RedirectResponse("/evaluations", status_code=303)


@router.get("/task/{record_id}")
def detail(request: Request, record_id: int):
    blocked = block_access(request)
    if blocked:
        return blocked
    task = fetch_one("SELECT * FROM records WHERE module = ? AND id = ?", ("evaluations", record_id))
    if not task:
        return RedirectResponse("/evaluations", status_code=303)
    task_row = dict(task, data=json.loads(task["data"]))
    summary = task_summary(task_row, rows_for("evaluation_responses"), rows_for("students"))
    payload = base_context(request)
    payload.update({"summary": summary, "indicators": INDICATORS})
    return templates.TemplateResponse("evaluations/detail.html", payload)
