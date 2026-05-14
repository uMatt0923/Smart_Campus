from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates

from app.core.database import fetch_all, fetch_one, get_connection
from app.modules import MODULES, MODULE_GROUPS, can_access_management
from app.routers.auth import current_user, require_login
from app.services.structured_sync import sync_structured_tables

router = APIRouter(prefix="/health")
templates = Jinja2Templates(directory="app/templates")


STRUCTURED_TABLES = [
    "sc_students",
    "sc_teachers",
    "sc_classes",
    "sc_courses",
    "sc_attendance_records",
    "sc_course_change_requests",
    "sc_grade_records",
    "sc_evaluation_tasks",
    "sc_evaluation_responses",
    "sc_league_members",
    "sc_clubs",
    "sc_club_signups",
    "sc_moral_records",
    "sc_honors",
    "sc_task_submissions",
    "sc_teaching_documents",
    "sc_teaching_resources",
    "file_download_logs",
    "login_logs",
    "operation_logs",
]


@router.get("")
def index(request: Request):
    redirect = require_login(request)
    if redirect:
        return redirect
    user = current_user(request)
    if not can_access_management(user.get("role") if user else None):
        return RedirectResponse("/", status_code=303)
    with get_connection() as conn:
        sync_structured_tables(conn)
        conn.commit()
    module_counts = fetch_all("SELECT module, COUNT(*) AS total FROM records GROUP BY module ORDER BY module")
    table_counts = []
    for table in STRUCTURED_TABLES:
        row = fetch_one(f"SELECT COUNT(*) AS total FROM {table}")
        table_counts.append({"table": table, "total": row["total"] if row else 0})
    return templates.TemplateResponse(
        "health.html",
        {
            "request": request,
            "user": user,
            "modules": MODULES,
            "module_groups": MODULE_GROUPS,
            "module_counts": module_counts,
            "table_counts": table_counts,
        },
    )
