import json
import sqlite3
from typing import Any


def to_float(value: Any) -> float:
    try:
        return float(value or 0)
    except (TypeError, ValueError):
        return 0.0


def upsert(conn: sqlite3.Connection, table: str, source_record_id: int, values: dict[str, Any]) -> None:
    columns = ["source_record_id", *values.keys()]
    placeholders = ", ".join(["?"] * len(columns))
    update_cols = ", ".join([f"{column} = excluded.{column}" for column in values.keys()])
    sql = f"""
        INSERT INTO {table} ({", ".join(columns)})
        VALUES ({placeholders})
        ON CONFLICT(source_record_id) DO UPDATE SET {update_cols}
    """
    conn.execute(sql, (source_record_id, *values.values()))


def sync_structured_tables(conn: sqlite3.Connection) -> dict[str, int]:
    rows = conn.execute("SELECT * FROM records ORDER BY id").fetchall()
    counts: dict[str, int] = {}
    for row in rows:
        data = json.loads(row["data"])
        module = row["module"]
        status = row["status"]
        updated_at = row["updated_at"]
        source_id = row["id"]
        if module == "students":
            upsert(
                conn,
                "sc_students",
                source_id,
                {
                    "student_no": data.get("学号", ""),
                    "name": data.get("姓名", ""),
                    "class_name": data.get("班级", ""),
                    "political_status": data.get("政治面貌", ""),
                    "phone": data.get("联系电话", ""),
                    "status": status,
                    "updated_at": updated_at,
                },
            )
        elif module == "teachers":
            upsert(conn, "sc_teachers", source_id, {"teacher_no": data.get("工号", ""), "name": data.get("姓名", ""), "department": data.get("部门", ""), "position": data.get("职务", ""), "phone": data.get("联系电话", ""), "status": status, "updated_at": updated_at})
        elif module == "classes":
            upsert(conn, "sc_classes", source_id, {"class_name": data.get("班级", ""), "grade": data.get("年级", ""), "major_department": data.get("专业部", ""), "head_teacher": data.get("班主任", ""), "status": status, "updated_at": updated_at})
        elif module == "courses":
            upsert(conn, "sc_courses", source_id, {"course_name": data.get("课程", ""), "class_name": data.get("班级", ""), "teacher_name": data.get("任课教师", ""), "semester": data.get("学期", ""), "status": status, "updated_at": updated_at})
        elif module == "attendance":
            upsert(conn, "sc_attendance_records", source_id, {"attend_date": data.get("日期", ""), "course_name": data.get("课程", ""), "class_name": data.get("班级", ""), "expected_count": to_float(data.get("应到")), "actual_count": to_float(data.get("实到")), "absent_count": to_float(data.get("缺勤")), "status": status, "updated_at": updated_at})
        elif module == "course_changes":
            upsert(conn, "sc_course_change_requests", source_id, {"change_type": data.get("类型", ""), "course_name": data.get("课程", ""), "applicant": data.get("申请教师", ""), "original_time": data.get("原时间", ""), "adjusted_to": data.get("调整后", ""), "status": status, "updated_at": updated_at})
        elif module == "grades":
            upsert(conn, "sc_grade_records", source_id, {"student_no": data.get("学号", ""), "student_name": data.get("姓名", ""), "course_name": data.get("课程", ""), "regular_score": to_float(data.get("平时")), "midterm_score": to_float(data.get("期中")), "final_score": to_float(data.get("期末")), "total_score": to_float(data.get("总评")), "grade_level": data.get("总评等级", ""), "status": status, "updated_at": updated_at})
        elif module == "evaluations":
            upsert(conn, "sc_evaluation_tasks", source_id, {"task_name": data.get("任务名称", ""), "target_name": data.get("评价对象", ""), "class_name": data.get("班级", ""), "start_date": data.get("开始日期", ""), "end_date": data.get("结束日期", ""), "status": status, "updated_at": updated_at})
        elif module == "evaluation_responses":
            upsert(conn, "sc_evaluation_responses", source_id, {"student_name": data.get("学生", ""), "task_name": data.get("评教任务", ""), "score": to_float(data.get("评分")), "comment": data.get("意见", ""), "status": status, "updated_at": updated_at})
        elif module == "league_members":
            upsert(conn, "sc_league_members", source_id, {"student_no": data.get("学号", ""), "name": data.get("姓名", ""), "class_name": data.get("班级", ""), "political_status": data.get("政治面貌", ""), "join_date": data.get("入团时间", ""), "status": status, "updated_at": updated_at})
        elif module == "clubs":
            upsert(conn, "sc_clubs", source_id, {"club_name": data.get("社团", ""), "instructor": data.get("指导老师", ""), "capacity": to_float(data.get("招募人数")), "activity_time": data.get("活动时间", ""), "status": status, "updated_at": updated_at})
        elif module == "club_signups":
            upsert(conn, "sc_club_signups", source_id, {"student_name": data.get("学生", ""), "club_name": data.get("社团", ""), "signup_time": data.get("报名时间", ""), "status": status, "updated_at": updated_at})
        elif module == "moral_records":
            upsert(conn, "sc_moral_records", source_id, {"student_name": data.get("学生", ""), "activity_content": data.get("活动内容", ""), "activity_date": data.get("日期", ""), "hours": to_float(data.get("时长")), "witness": data.get("证明人", ""), "proof_file": data.get("证明材料", ""), "location_note": data.get("定位说明", ""), "status": status, "updated_at": updated_at})
        elif module == "honors":
            upsert(conn, "sc_honors", source_id, {"student_name": data.get("学生", ""), "honor_name": data.get("表彰名称", ""), "honor_date": data.get("表彰日期", ""), "department": data.get("发布部门", ""), "status": status, "updated_at": updated_at})
        elif module == "task_submissions":
            upsert(conn, "sc_task_submissions", source_id, {"student_name": data.get("学生", ""), "task_name": data.get("任务名称", ""), "description": data.get("说明", ""), "proof_note": data.get("照片/定位说明", ""), "proof_file": data.get("证明材料", ""), "location_note": data.get("定位说明", ""), "status": status, "updated_at": updated_at})
        elif module == "teaching_documents":
            upsert(conn, "sc_teaching_documents", source_id, {"teacher_name": data.get("教师", ""), "doc_type": data.get("文档类型", ""), "course_name": data.get("课程", ""), "title": data.get("标题", ""), "attachment_note": data.get("附件说明", ""), "status": status, "updated_at": updated_at})
        elif module == "teaching_resources":
            upsert(conn, "sc_teaching_resources", source_id, {"resource_type": data.get("资源类型", ""), "course_name": data.get("课程", ""), "title": data.get("标题", ""), "uploader": data.get("上传人", ""), "file_path": data.get("文件路径", ""), "description": data.get("说明", ""), "status": status, "updated_at": updated_at})
        else:
            continue
        counts[module] = counts.get(module, 0) + 1
    return counts
