from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates

import json

from app.core.database import fetch_all
from app.modules import MODULES, visible_groups_for, visible_modules_for
from app.routers.auth import current_user, require_login

router = APIRouter()
templates = Jinja2Templates(directory="app/templates")


@router.get("/")
def dashboard(request: Request):
    redirect = require_login(request)
    if redirect:
        return redirect
    user = current_user(request)
    role = user.get("role") if user else None
    visible_modules = visible_modules_for(role)
    visible_groups = visible_groups_for(role)
    rows = fetch_all("SELECT module, COUNT(*) AS total FROM records GROUP BY module")
    counts = {row["module"]: row["total"] for row in rows}
    all_rows = fetch_all("SELECT id, module, data, status FROM records ORDER BY id DESC")
    pending_statuses = {"待审核", "已提交", "进行中", "招募中"}
    pending = [row for row in all_rows if row["status"] in pending_statuses]
    pending_items = []
    for row in pending[:8]:
        config = MODULES[row["module"]]
        data = json.loads(row["data"])
        main_field = config["fields"][0]
        pending_items.append(
            {
                "id": row["id"],
                "module": row["module"],
                "module_title": config["title"],
                "title": data.get(main_field, f"记录 {row['id']}"),
                "status": row["status"],
            }
        )
    approved_moral_hours = 0.0
    for row in all_rows:
        if row["module"] != "moral_records" or row["status"] != "通过":
            continue
        data = json.loads(row["data"])
        try:
            approved_moral_hours += float(data.get("时长", 0) or 0)
        except ValueError:
            pass
    cards = [
        {"key": key, "title": config["title"], "icon": config["icon"], "total": counts.get(key, 0)}
        for key, config in visible_modules.items()
    ]
    cards_by_key = {card["key"]: card for card in cards}
    dashboard_groups = []
    for group in visible_groups:
        items = [cards_by_key[key] for key in group["items"] if key in cards_by_key]
        if items:
            dashboard_groups.append(
                {
                    "title": group["title"],
                    "cards": items,
                    "module_count": len(items),
                    "record_count": sum(item["total"] for item in items),
                }
            )
    student_name = user.get("display_name") if user else ""
    student_grades = []
    student_moral_hours = 0.0
    student_activities = []
    if role == "student":
        for row in all_rows:
            data = json.loads(row["data"])
            if row["module"] == "grades" and data.get("姓名") == student_name:
                student_grades.append(
                    {
                        "course": data.get("课程", ""),
                        "total": data.get("总评", ""),
                        "level": data.get("总评等级", ""),
                        "status": row["status"],
                    }
                )
            if row["module"] == "moral_records" and data.get("学生") == student_name and row["status"] == "通过":
                try:
                    student_moral_hours += float(data.get("时长", 0) or 0)
                except ValueError:
                    pass
            if row["module"] in {"clubs", "evaluations", "honors"}:
                student_activities.append(
                    {
                        "module": row["module"],
                        "module_title": MODULES[row["module"]]["title"],
                        "title": data.get(MODULES[row["module"]]["fields"][0], ""),
                        "status": row["status"],
                    }
                )
    overview = {
        "module_count": len(MODULES),
        "record_count": len(all_rows),
        "pending_count": len(pending),
        "moral_hours": approved_moral_hours,
    }
    return templates.TemplateResponse(
        "dashboard.html",
        {
            "request": request,
            "user": user,
            "modules": visible_modules,
            "module_groups": visible_groups,
            "cards": cards,
            "dashboard_groups": dashboard_groups,
            "overview": overview,
            "pending_items": pending_items,
            "is_student": role == "student",
            "student_grades": student_grades,
            "student_moral_hours": student_moral_hours,
            "student_moral_percent": min(round(student_moral_hours / 100 * 100, 1), 100),
            "student_activities": student_activities[:6],
        },
    )
