import json

from fastapi import APIRouter, Form, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates

from app.core.database import execute, fetch_all, now_text
from app.modules import MODULES, visible_groups_for, visible_modules_for
from app.routers.auth import current_user, require_login

router = APIRouter(prefix="/teacher")
templates = Jinja2Templates(directory="app/templates")


def teacher_only(request: Request) -> RedirectResponse | None:
    redirect = require_login(request)
    if redirect:
        return redirect
    user = current_user(request)
    if not user or user.get("role") not in {"teacher", "admin"}:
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


def decode_rows(module: str) -> list[dict]:
    rows = fetch_all("SELECT * FROM records WHERE module = ? ORDER BY id DESC", (module,))
    return [dict(row, data=json.loads(row["data"])) for row in rows]


@router.get("/workbench")
def workbench(request: Request):
    blocked = teacher_only(request)
    if blocked:
        return blocked
    user = current_user(request)
    teacher_name = user["display_name"]
    courses = [row for row in decode_rows("courses") if row["data"].get("任课教师") == teacher_name]
    grades = [row for row in decode_rows("grades") if True]
    changes = [row for row in decode_rows("course_changes") if row["data"].get("申请教师") == teacher_name]
    evaluations = [row for row in decode_rows("evaluations") if row["data"].get("评价对象") == teacher_name]
    documents = [row for row in decode_rows("teaching_documents") if row["data"].get("教师") == teacher_name]
    resources = [row for row in decode_rows("teaching_resources") if row["data"].get("上传人") == teacher_name]
    payload = base_context(request)
    payload.update(
        {
            "courses": courses,
            "grades": grades[:8],
            "changes": changes,
            "evaluations": evaluations,
            "documents": documents,
            "resources": resources,
        }
    )
    return templates.TemplateResponse("teacher/workbench.html", payload)


@router.post("/attendance")
def create_attendance(
    request: Request,
    date: str = Form(...),
    course: str = Form(...),
    class_name: str = Form(...),
    expected: str = Form(...),
    actual: str = Form(...),
):
    blocked = teacher_only(request)
    if blocked:
        return blocked
    try:
        absent = str(max(float(expected or 0) - float(actual or 0), 0))
    except ValueError:
        absent = "0"
    data = {"日期": date, "课程": course, "班级": class_name, "应到": expected, "实到": actual, "缺勤": absent}
    execute(
        "INSERT INTO records (module, data, status, remark, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
        ("attendance", json.dumps(data, ensure_ascii=False), "已记录", "教师端提交", now_text(), now_text()),
    )
    return RedirectResponse("/teacher/workbench", status_code=303)


@router.post("/course-change")
def create_course_change(
    request: Request,
    change_type: str = Form(...),
    course: str = Form(...),
    original_time: str = Form(...),
    adjusted_to: str = Form(...),
):
    blocked = teacher_only(request)
    if blocked:
        return blocked
    user = current_user(request)
    data = {"类型": change_type, "课程": course, "申请教师": user["display_name"], "原时间": original_time, "调整后": adjusted_to}
    execute(
        "INSERT INTO records (module, data, status, remark, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
        ("course_changes", json.dumps(data, ensure_ascii=False), "待审核", "教师端提交", now_text(), now_text()),
    )
    return RedirectResponse("/teacher/workbench", status_code=303)


@router.post("/grade")
def create_grade(
    request: Request,
    student_no: str = Form(...),
    student_name: str = Form(...),
    course: str = Form(...),
    regular: str = Form(...),
    midterm: str = Form(...),
    final: str = Form(...),
):
    blocked = teacher_only(request)
    if blocked:
        return blocked
    try:
        total = round(float(regular or 0) * 0.3 + float(midterm or 0) * 0.3 + float(final or 0) * 0.4, 1)
    except ValueError:
        total = 0
    if total >= 85:
        level = "优"
    elif total >= 70:
        level = "良"
    elif total >= 60:
        level = "及格"
    else:
        level = "不及格"
    data = {
        "学号": student_no,
        "姓名": student_name,
        "课程": course,
        "平时": regular,
        "期中": midterm,
        "期末": final,
        "总评": str(total),
        "总评等级": level,
    }
    execute(
        "INSERT INTO records (module, data, status, remark, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
        ("grades", json.dumps(data, ensure_ascii=False), "暂存", "教师端录入", now_text(), now_text()),
    )
    return RedirectResponse("/teacher/workbench", status_code=303)


@router.post("/document")
def submit_document(
    request: Request,
    doc_type: str = Form(...),
    course: str = Form(...),
    title: str = Form(...),
    attachment_note: str = Form(""),
):
    blocked = teacher_only(request)
    if blocked:
        return blocked
    user = current_user(request)
    data = {"教师": user["display_name"], "文档类型": doc_type, "课程": course, "标题": title, "附件说明": attachment_note}
    execute(
        "INSERT INTO records (module, data, status, remark, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
        ("teaching_documents", json.dumps(data, ensure_ascii=False), "已提交", "教师端提交", now_text(), now_text()),
    )
    return RedirectResponse("/teacher/workbench", status_code=303)
