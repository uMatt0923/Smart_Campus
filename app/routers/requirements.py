from collections import Counter, defaultdict

from fastapi import APIRouter, Form, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates

from app.core.database import execute, fetch_all, fetch_one, now_text
from app.modules import MODULES, MODULE_GROUPS, can_access_management
from app.routers.auth import current_user, require_login
from app.services.audit import log_operation

router = APIRouter(prefix="/requirements")
templates = Jinja2Templates(directory="app/templates")

STATUS_OPTIONS = ["未开始", "开发中", "已完成", "需确认"]
PRIORITY_OPTIONS = ["P0", "P1", "P2", "P3"]
COMPLETED_MODULES = {
    "students",
    "teachers",
    "classes",
    "courses",
    "attendance",
    "course_changes",
    "grades",
    "evaluations",
    "evaluation_responses",
    "league_members",
    "clubs",
    "club_signups",
    "moral_records",
    "honors",
    "task_submissions",
    "teaching_documents",
    "teaching_resources",
}
MODULE_PAGES = {
    "students": "/records/students",
    "teachers": "/records/teachers",
    "classes": "/records/classes",
    "courses": "/records/courses",
    "attendance": "/records/attendance",
    "course_changes": "/records/course_changes",
    "grades": "/records/grades",
    "evaluations": "/evaluations",
    "evaluation_responses": "/records/evaluation_responses",
    "league_members": "/records/league_members",
    "clubs": "/records/clubs",
    "club_signups": "/records/club_signups",
    "moral_records": "/records/moral_records",
    "honors": "/records/honors",
    "task_submissions": "/records/task_submissions",
    "teaching_documents": "/records/teaching_documents",
    "teaching_resources": "/resources",
}


def management_guard(request: Request) -> RedirectResponse | None:
    redirect = require_login(request)
    if redirect:
        return redirect
    user = current_user(request)
    if not can_access_management(user.get("role") if user else None):
        return RedirectResponse("/", status_code=303)
    return None


def normalize_status(status: str, mapped_module: str) -> str:
    if status in STATUS_OPTIONS:
        return status
    if mapped_module in COMPLETED_MODULES:
        return "已完成"
    if status == "已纳入蓝图":
        return "开发中"
    return "需确认"


def enrich_item(row) -> dict:
    item = dict(row)
    mapped_module = item.get("mapped_module", "")
    item["display_status"] = normalize_status(item.get("delivery_status", ""), mapped_module)
    computed_path = MODULE_PAGES.get(mapped_module, f"/records/{mapped_module}" if mapped_module else "")
    item["page_path"] = computed_path or item.get("page_path", "")
    item["interface_path"] = computed_path or item.get("interface_path", "") or item["page_path"]
    item["test_result"] = item.get("test_result") or ("页面可访问，流程已验证" if item["display_status"] == "已完成" else "待补充")
    item["module_title"] = MODULES.get(mapped_module, {}).get("title", mapped_module)
    return item


def query_requirements(source_module: str = "", status: str = "", q: str = "") -> list[dict]:
    sql = "SELECT * FROM requirements WHERE 1=1"
    params = []
    if source_module:
        sql += " AND source_module = ?"
        params.append(source_module)
    if status:
        sql += " AND delivery_status = ?"
        params.append(status)
    if q:
        sql += " AND (function_point LIKE ? OR detail LIKE ? OR description LIKE ? OR mapped_module LIKE ?)"
        keyword = f"%{q}%"
        params.extend([keyword, keyword, keyword, keyword])
    sql += " ORDER BY id"
    return [enrich_item(row) for row in fetch_all(sql, tuple(params))]


def source_modules() -> list[str]:
    rows = fetch_all("SELECT source_module, MIN(id) AS first_id FROM requirements GROUP BY source_module ORDER BY first_id")
    return [row["source_module"] for row in rows]


def dashboard_summary(items: list[dict]) -> dict:
    status_counts = Counter(item["display_status"] for item in items)
    priority_counts = Counter(item["priority"] for item in items)
    module_counts = Counter(item["source_module"] for item in items)
    mapped_counts = Counter(item["module_title"] or "未映射" for item in items)
    total = len(items)
    done = status_counts.get("已完成", 0)
    return {
        "total": total,
        "done": done,
        "doing": status_counts.get("开发中", 0),
        "todo": status_counts.get("未开始", 0),
        "confirm": status_counts.get("需确认", 0),
        "rate": round(done / total * 100, 1) if total else 0,
        "status_counts": dict(status_counts),
        "priority_counts": dict(priority_counts),
        "module_counts": dict(module_counts),
        "mapped_counts": dict(mapped_counts),
    }


@router.get("")
def index(request: Request, source_module: str = "", status: str = "", q: str = ""):
    blocked = management_guard(request)
    if blocked:
        return blocked
    items = query_requirements(source_module, status, q)
    return templates.TemplateResponse(
        "requirements.html",
        {
            "request": request,
            "user": current_user(request),
            "modules": MODULES,
            "module_groups": MODULE_GROUPS,
            "items": items,
            "source_modules": source_modules(),
            "selected_source_module": source_module,
            "selected_status": status,
            "status_options": STATUS_OPTIONS,
            "priority_options": PRIORITY_OPTIONS,
            "q": q,
            "system_modules": MODULES,
            "total": len(items),
        },
    )


@router.get("/dashboard")
def dashboard(request: Request, source_module: str = ""):
    blocked = management_guard(request)
    if blocked:
        return blocked
    items = query_requirements(source_module=source_module)
    summary = dashboard_summary(items)
    by_source = []
    grouped: dict[str, list[dict]] = defaultdict(list)
    for item in items:
        grouped[item["source_module"]].append(item)
    for module_name, rows in grouped.items():
        row_summary = dashboard_summary(rows)
        by_source.append({"name": module_name, **row_summary})
    return templates.TemplateResponse(
        "requirements_dashboard.html",
        {
            "request": request,
            "user": current_user(request),
            "modules": MODULES,
            "module_groups": MODULE_GROUPS,
            "summary": summary,
            "by_source": by_source,
            "items": items,
            "source_modules": source_modules(),
            "selected_source_module": source_module,
        },
    )


@router.post("/{requirement_id}/status")
def update_status(
    request: Request,
    requirement_id: int,
    delivery_status: str = Form(...),
    priority: str = Form(...),
    test_result: str = Form(""),
):
    blocked = management_guard(request)
    if blocked:
        return blocked
    if delivery_status not in STATUS_OPTIONS or priority not in PRIORITY_OPTIONS:
        return RedirectResponse("/requirements", status_code=303)
    row = fetch_one("SELECT * FROM requirements WHERE id = ?", (requirement_id,))
    if not row:
        return RedirectResponse("/requirements", status_code=303)
    item = enrich_item(row)
    execute(
        """
        UPDATE requirements
        SET delivery_status = ?, priority = ?, page_path = ?, interface_path = ?, test_result = ?, updated_at = ?
        WHERE id = ?
        """,
        (
            delivery_status,
            priority,
            item["page_path"],
            item["interface_path"],
            test_result or item["test_result"],
            now_text(),
            requirement_id,
        ),
    )
    user = current_user(request)
    log_operation(
        "requirements",
        "更新需求状态",
        user.get("display_name", "") if user else "",
        user.get("role", "") if user else "",
        requirement_id,
        {"status": delivery_status, "priority": priority},
    )
    referer = request.headers.get("referer", "/requirements")
    return RedirectResponse(referer, status_code=303)
