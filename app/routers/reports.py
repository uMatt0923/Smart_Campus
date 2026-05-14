import json
from collections import Counter, defaultdict
from io import BytesIO
from urllib.parse import urlencode, quote

from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse, StreamingResponse
from fastapi.templating import Jinja2Templates
from openpyxl import Workbook

from app.core.database import fetch_all
from app.modules import MODULES, MODULE_GROUPS, can_access_reports
from app.routers.auth import current_user, require_login

router = APIRouter(prefix="/reports")
templates = Jinja2Templates(directory="app/templates")

FILTER_KEYS = ["semester", "grade", "major", "class_name", "course", "teacher"]


def to_float(value) -> float:
    try:
        return float(value or 0)
    except (TypeError, ValueError):
        return 0.0


def average(values: list[float]) -> float:
    return round(sum(values) / len(values), 1) if values else 0


def decoded_records() -> list[dict]:
    rows = fetch_all("SELECT module, data, status FROM records ORDER BY id")
    return [{"module": row["module"], "data": json.loads(row["data"]), "status": row["status"]} for row in rows]


def value_options(records: list[dict], field: str) -> list[str]:
    return sorted({row["data"].get(field, "") for row in records if row["data"].get(field, "")})


def build_maps(records: list[dict]) -> dict:
    students = [row for row in records if row["module"] == "students"]
    classes = [row for row in records if row["module"] == "classes"]
    courses = [row for row in records if row["module"] == "courses"]
    tasks = [row for row in records if row["module"] == "evaluations"]
    student_by_name = {row["data"].get("姓名", ""): row["data"] for row in students}
    student_by_no = {row["data"].get("学号", ""): row["data"] for row in students}
    class_meta = {row["data"].get("班级", ""): row["data"] for row in classes}
    course_meta = {
        (row["data"].get("课程", ""), row["data"].get("班级", "")): row["data"]
        for row in courses
    }
    task_meta = {row["data"].get("任务名称", ""): row["data"] for row in tasks}
    return {
        "student_by_name": student_by_name,
        "student_by_no": student_by_no,
        "class_meta": class_meta,
        "course_meta": course_meta,
        "task_meta": task_meta,
    }


def record_context(row: dict, maps: dict) -> dict:
    data = row["data"]
    module = row["module"]
    student = data.get("学生") or data.get("姓名")
    student_info = maps["student_by_name"].get(student, {})
    if data.get("学号"):
        student_info = maps["student_by_no"].get(data.get("学号"), student_info)
    task_info = maps["task_meta"].get(data.get("评教任务", ""), {})
    class_name = data.get("班级") or student_info.get("班级", "") or task_info.get("班级", "")
    course = data.get("课程", "")
    course_info = maps["course_meta"].get((course, class_name), {})
    class_info = maps["class_meta"].get(class_name, {})
    teacher = (
        data.get("任课教师")
        or data.get("评价对象")
        or data.get("申请教师")
        or data.get("教师")
        or data.get("指导老师")
        or task_info.get("评价对象", "")
        or course_info.get("任课教师", "")
    )
    return {
        "module": module,
        "class_name": class_name,
        "course": course,
        "teacher": teacher,
        "semester": data.get("学期") or course_info.get("学期", ""),
        "grade": class_info.get("年级", ""),
        "major": class_info.get("专业部", ""),
    }


def passes_filters(row: dict, filters: dict, maps: dict) -> bool:
    ctx = record_context(row, maps)
    return all(not filters.get(key) or ctx.get(key) == filters[key] for key in FILTER_KEYS)


def aggregate_average(rows: list[dict], key_fn, score_fn) -> list[dict]:
    buckets: dict[str, list[float]] = defaultdict(list)
    for row in rows:
        key = key_fn(row)
        if key:
            buckets[key].append(score_fn(row))
    return [
        {"name": key, "average": average(scores), "count": len(scores)}
        for key, scores in sorted(buckets.items())
    ]


def build_report_data(filters: dict) -> dict:
    records = decoded_records()
    maps = build_maps(records)
    filtered = [row for row in records if passes_filters(row, filters, maps)]

    grades = [row for row in filtered if row["module"] == "grades"]
    grade_scores = [to_float(row["data"].get("总评")) for row in grades if row["data"].get("总评") not in ("", None)]
    grade_level_counts = Counter(row["data"].get("总评等级", "未计算") or "未计算" for row in grades)
    grade_by_course = aggregate_average(grades, lambda row: row["data"].get("课程", ""), lambda row: to_float(row["data"].get("总评")))

    attendance = [row for row in filtered if row["module"] == "attendance"]
    total_should = sum(to_float(row["data"].get("应到")) for row in attendance)
    total_actual = sum(to_float(row["data"].get("实到")) for row in attendance)
    attendance_rate = round(total_actual / total_should * 100, 1) if total_should else 0
    attendance_by_class = []
    attendance_buckets: dict[str, dict[str, float]] = defaultdict(lambda: {"should": 0, "actual": 0})
    for row in attendance:
        key = row["data"].get("班级", "未分班") or "未分班"
        attendance_buckets[key]["should"] += to_float(row["data"].get("应到"))
        attendance_buckets[key]["actual"] += to_float(row["data"].get("实到"))
    for class_name, value in sorted(attendance_buckets.items()):
        rate = round(value["actual"] / value["should"] * 100, 1) if value["should"] else 0
        attendance_by_class.append({"class_name": class_name, "rate": rate, "should": value["should"], "actual": value["actual"]})

    evaluations = [row for row in filtered if row["module"] == "evaluations"]
    responses = [row for row in filtered if row["module"] == "evaluation_responses"]
    task_targets = {row["data"].get("任务名称", ""): row["data"].get("评价对象", "") for row in records if row["module"] == "evaluations"}
    evaluation_scores = [to_float(row["data"].get("评分")) for row in responses if row["data"].get("评分") not in ("", None)]
    evaluation_by_teacher: dict[str, list[float]] = defaultdict(list)
    for row in responses:
        teacher = task_targets.get(row["data"].get("评教任务", ""), "未匹配")
        evaluation_by_teacher[teacher].append(to_float(row["data"].get("评分")))
    evaluation_teacher_summary = [
        {"teacher": teacher, "average": average(scores), "count": len(scores)}
        for teacher, scores in sorted(evaluation_by_teacher.items())
    ]

    moral_by_student = defaultdict(float)
    for row in filtered:
        if row["module"] == "moral_records" and row["status"] == "通过":
            moral_by_student[row["data"].get("学生", "未命名")] += to_float(row["data"].get("时长"))
    moral_progress = [
        {"student": name, "hours": hours, "percent": min(round(hours / 100 * 100, 1), 100)}
        for name, hours in sorted(moral_by_student.items(), key=lambda item: item[1], reverse=True)
    ]

    student_rows = [row for row in filtered if row["module"] == "students"]
    league_rows = [row for row in filtered if row["module"] == "league_members"]
    club_rows = [row for row in filtered if row["module"] == "clubs"]
    open_clubs = sum(1 for row in club_rows if row["status"] == "招募中")
    league_rate = round(len(league_rows) / len(student_rows) * 100, 1) if student_rows else 0

    options = {
        "semester": value_options(records, "学期"),
        "grade": value_options(records, "年级"),
        "major": value_options(records, "专业部"),
        "class_name": value_options(records, "班级"),
        "course": value_options(records, "课程"),
        "teacher": sorted(
            {
                value
                for row in records
                for value in [
                    row["data"].get("任课教师", ""),
                    row["data"].get("评价对象", ""),
                    row["data"].get("教师", ""),
                    row["data"].get("指导老师", ""),
                    row["data"].get("申请教师", ""),
                ]
                if value
            }
        ),
    }

    return {
        "filters": filters,
        "filter_query": urlencode({key: value for key, value in filters.items() if value}),
        "options": options,
        "summary": {
            "average_score": average(grade_scores),
            "failed_count": sum(1 for score in grade_scores if score < 60),
            "attendance_rate": attendance_rate,
            "evaluation_average": average(evaluation_scores),
            "evaluation_count": len(responses),
            "league_rate": league_rate,
            "club_count": len(club_rows),
            "open_clubs": open_clubs,
            "record_count": len(filtered),
        },
        "grade_level_counts": dict(grade_level_counts),
        "grade_by_course": grade_by_course,
        "attendance_by_class": attendance_by_class,
        "evaluation_teacher_summary": evaluation_teacher_summary,
        "moral_progress": moral_progress,
        "league_summary": {
            "student_total": len(student_rows),
            "league_total": len(league_rows),
            "league_rate": league_rate,
            "club_count": len(club_rows),
            "open_clubs": open_clubs,
        },
        "raw": {
            "grades": grades,
            "attendance": attendance,
            "evaluations": evaluations,
            "responses": responses,
            "moral": [row for row in filtered if row["module"] == "moral_records"],
            "clubs": club_rows,
        },
    }


def require_report_access(request: Request) -> RedirectResponse | None:
    redirect = require_login(request)
    if redirect:
        return redirect
    user = current_user(request)
    if not can_access_reports(user.get("role") if user else None):
        return RedirectResponse("/", status_code=303)
    return None


def request_filters(request: Request) -> dict:
    return {key: request.query_params.get(key, "").strip() for key in FILTER_KEYS}


@router.get("")
def index(request: Request):
    blocked = require_report_access(request)
    if blocked:
        return blocked
    report = build_report_data(request_filters(request))
    return templates.TemplateResponse(
        "reports.html",
        {
            "request": request,
            "user": current_user(request),
            "modules": MODULES,
            "module_groups": MODULE_GROUPS,
            **report,
        },
    )


def append_sheet(wb: Workbook, title: str, headers: list[str], rows: list[list]) -> None:
    ws = wb.create_sheet(title)
    ws.append(headers)
    for row in rows:
        ws.append(row)
    for column in ws.columns:
        ws.column_dimensions[column[0].column_letter].width = 18


@router.get("/export")
def export(request: Request):
    blocked = require_report_access(request)
    if blocked:
        return blocked
    report = build_report_data(request_filters(request))
    wb = Workbook()
    wb.remove(wb.active)
    append_sheet(
        wb,
        "总览",
        ["指标", "数值"],
        [
            ["成绩平均分", report["summary"]["average_score"]],
            ["不及格人数", report["summary"]["failed_count"]],
            ["考勤出勤率", f"{report['summary']['attendance_rate']}%"],
            ["评教均分", report["summary"]["evaluation_average"]],
            ["团员占比", f"{report['summary']['league_rate']}%"],
            ["筛选后记录数", report["summary"]["record_count"]],
        ],
    )
    append_sheet(wb, "成绩分析", ["课程", "平均分", "记录数"], [[row["name"], row["average"], row["count"]] for row in report["grade_by_course"]])
    append_sheet(wb, "考勤分析", ["班级", "出勤率", "应到", "实到"], [[row["class_name"], row["rate"], row["should"], row["actual"]] for row in report["attendance_by_class"]])
    append_sheet(wb, "评教分析", ["教师", "平均分", "提交数"], [[row["teacher"], row["average"], row["count"]] for row in report["evaluation_teacher_summary"]])
    append_sheet(wb, "德育分析", ["学生", "已通过小时", "完成度"], [[row["student"], row["hours"], f"{row['percent']}%"] for row in report["moral_progress"]])
    append_sheet(
        wb,
        "团委分析",
        ["学生总数", "团员数", "团员占比", "社团数", "招募中社团"],
        [[report["league_summary"]["student_total"], report["league_summary"]["league_total"], f"{report['league_summary']['league_rate']}%", report["league_summary"]["club_count"], report["league_summary"]["open_clubs"]]],
    )
    stream = BytesIO()
    wb.save(stream)
    stream.seek(0)
    filename = "智慧校园统计报表.xlsx"
    disposition = f"attachment; filename=reports.xlsx; filename*=UTF-8''{quote(filename)}"
    return StreamingResponse(
        stream,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": disposition},
    )
