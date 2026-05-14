import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any

from app.core.config import settings
from app.core.schema import STRUCTURED_SCHEMA_SQL
from app.services.security import hash_password


SOURCE_REQUIREMENT_XLSX = (
    r"C:\Users\admin\xwechat_files\wxid_0a1o0xi3rte712_f7ac\msg\file\2026-05\智慧校园功能列表（教务科、团委新增）.xlsx"
)


def get_connection() -> sqlite3.Connection:
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(settings.db_path)
    conn.row_factory = sqlite3.Row
    return conn


def execute(sql: str, params: tuple[Any, ...] = ()) -> None:
    with get_connection() as conn:
        conn.execute(sql, params)
        if sql.lstrip().upper().startswith(("INSERT INTO RECORDS", "UPDATE RECORDS", "DELETE FROM RECORDS")):
            from app.services.structured_sync import sync_structured_tables

            sync_structured_tables(conn)
        conn.commit()


def fetch_all(sql: str, params: tuple[Any, ...] = ()) -> list[sqlite3.Row]:
    with get_connection() as conn:
        return conn.execute(sql, params).fetchall()


def fetch_one(sql: str, params: tuple[Any, ...] = ()) -> sqlite3.Row | None:
    with get_connection() as conn:
        return conn.execute(sql, params).fetchone()


def now_text() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def init_db() -> None:
    Path(settings.data_dir).mkdir(parents=True, exist_ok=True)
    with get_connection() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL UNIQUE,
                password TEXT NOT NULL,
                display_name TEXT NOT NULL,
                role TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                module TEXT NOT NULL,
                data TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT '正常',
                remark TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS requirements (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source_module TEXT NOT NULL,
                function_point TEXT NOT NULL,
                detail TEXT DEFAULT '',
                description TEXT DEFAULT '',
                mapped_module TEXT DEFAULT '',
                priority TEXT DEFAULT 'P2',
                delivery_status TEXT DEFAULT '已纳入蓝图',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS approval_instances (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                module TEXT NOT NULL,
                record_id INTEGER NOT NULL,
                current_step TEXT NOT NULL,
                status TEXT NOT NULL,
                started_by TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE(module, record_id)
            );

            CREATE TABLE IF NOT EXISTS approval_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                instance_id INTEGER NOT NULL,
                action TEXT NOT NULL,
                from_status TEXT DEFAULT '',
                to_status TEXT NOT NULL,
                comment TEXT DEFAULT '',
                operator TEXT NOT NULL,
                operator_role TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            """
        )
        conn.executescript(STRUCTURED_SCHEMA_SQL)
        ensure_schema_upgrades(conn)
        exists = conn.execute("SELECT id FROM users WHERE username = ?", ("admin",)).fetchone()
        if not exists:
            conn.execute(
                "INSERT INTO users (username, password, display_name, role, created_at) VALUES (?, ?, ?, ?, ?)",
                ("admin", hash_password("admin123"), "系统管理员", "admin", now_text()),
            )
        student_exists = conn.execute("SELECT id FROM users WHERE username = ?", ("student",)).fetchone()
        if not student_exists:
            conn.execute(
                "INSERT INTO users (username, password, display_name, role, created_at) VALUES (?, ?, ?, ?, ?)",
                ("student", hash_password("student123"), "张明", "student", now_text()),
            )
        demo_users = [
            ("teacher", "teacher123", "王老师", "teacher"),
            ("academic", "academic123", "教务科老师", "academic"),
            ("youth", "youth123", "团委老师", "youth"),
            ("leader", "leader123", "校领导", "leader"),
        ]
        for username, password, display_name, role in demo_users:
            user_exists = conn.execute("SELECT id FROM users WHERE username = ?", (username,)).fetchone()
            if not user_exists:
                conn.execute(
                    "INSERT INTO users (username, password, display_name, role, created_at) VALUES (?, ?, ?, ?, ?)",
                    (username, hash_password(password), display_name, role, now_text()),
                )
        seed_count = conn.execute("SELECT COUNT(*) AS total FROM records").fetchone()["total"]
        if seed_count == 0:
            seed_records(conn)
        requirement_count = conn.execute("SELECT COUNT(*) AS total FROM requirements").fetchone()["total"]
        if requirement_count == 0:
            seed_requirements_from_excel(conn)
        refresh_requirement_mappings(conn)
        from app.demo_data import ensure_demo_data
        from app.services.structured_sync import sync_structured_tables

        ensure_demo_data(conn)
        sync_structured_tables(conn)
        conn.commit()


def ensure_schema_upgrades(conn: sqlite3.Connection) -> None:
    ensure_column(conn, "sc_moral_records", "proof_file", "TEXT")
    ensure_column(conn, "sc_moral_records", "location_note", "TEXT")
    ensure_column(conn, "sc_task_submissions", "proof_file", "TEXT")
    ensure_column(conn, "sc_task_submissions", "location_note", "TEXT")
    ensure_column(conn, "requirements", "page_path", "TEXT DEFAULT ''")
    ensure_column(conn, "requirements", "interface_path", "TEXT DEFAULT ''")
    ensure_column(conn, "requirements", "test_result", "TEXT DEFAULT ''")
    ensure_column(conn, "requirements", "updated_at", "TEXT DEFAULT ''")


def ensure_column(conn: sqlite3.Connection, table: str, column: str, definition: str) -> None:
    columns = {row["name"] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()}
    if column not in columns:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")


def refresh_requirement_mappings(conn: sqlite3.Connection) -> None:
    rows = conn.execute("SELECT id, source_module, function_point, detail, description, mapped_module FROM requirements").fetchall()
    for row in rows:
        mapped_module = map_requirement_module(
            row["source_module"],
            row["function_point"],
            row["detail"],
            row["description"],
        )
        if row["mapped_module"] != mapped_module:
            try:
                conn.execute(
                    """
                    UPDATE requirements
                    SET mapped_module = ?
                    WHERE id = ?
                    """,
                    (mapped_module, row["id"]),
                )
            except sqlite3.OperationalError as exc:
                if "readonly" not in str(exc).lower():
                    raise
                return


def seed_records(conn: sqlite3.Connection) -> None:
    import json

    samples = {
        "students": [
            {"学号": "2026001", "姓名": "张明", "班级": "高一1班", "政治面貌": "团员", "联系电话": "13800000001"},
            {"学号": "2026002", "姓名": "李悦", "班级": "高一1班", "政治面貌": "群众", "联系电话": "13800000002"},
        ],
        "teachers": [
            {"工号": "T001", "姓名": "王老师", "部门": "教务科", "职务": "教师", "联系电话": "13900000001"},
            {"工号": "T002", "姓名": "陈老师", "部门": "团委", "职务": "团委老师", "联系电话": "13900000002"},
        ],
        "classes": [
            {"班级": "高一1班", "年级": "2026级", "专业部": "信息技术部", "班主任": "王老师"},
            {"班级": "高一2班", "年级": "2026级", "专业部": "现代服务部", "班主任": "陈老师"},
        ],
        "courses": [
            {"课程": "语文", "班级": "高一1班", "任课教师": "王老师", "学期": "2026春"},
            {"课程": "数学", "班级": "高一1班", "任课教师": "陈老师", "学期": "2026春"},
        ],
        "attendance": [
            {"日期": "2026-05-08", "课程": "语文", "班级": "高一1班", "应到": "42", "实到": "40", "缺勤": "2"},
        ],
        "course_changes": [
            {"类型": "调课", "课程": "语文", "申请教师": "王老师", "原时间": "周一第1节", "调整后": "周三第3节"},
        ],
        "grades": [
            {"学号": "2026001", "姓名": "张明", "课程": "语文", "平时": "88", "期中": "85", "期末": "90", "总评": "88"},
        ],
        "evaluations": [
            {"任务名称": "2026春学生评教", "评价对象": "王老师", "班级": "高一1班", "开始日期": "2026-05-01", "结束日期": "2026-05-20"},
        ],
        "league_members": [
            {"学号": "2026001", "姓名": "张明", "班级": "高一1班", "政治面貌": "团员", "入团时间": "2024-05-04"},
        ],
        "clubs": [
            {"社团": "信息技术社", "指导老师": "王老师", "招募人数": "30", "活动时间": "周四16:30"},
        ],
        "moral_records": [
            {"学生": "李悦", "活动内容": "志愿服务", "日期": "2026-05-06", "时长": "2", "证明人": "陈老师"},
        ],
        "honors": [
            {"学生": "张明", "表彰名称": "优秀团员", "表彰日期": "2026-05-04", "发布部门": "团委"},
        ],
    }
    for module, rows in samples.items():
        for row in rows:
            conn.execute(
                "INSERT INTO records (module, data, status, remark, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
                (module, json.dumps(row, ensure_ascii=False), "正常", "", now_text(), now_text()),
            )


def map_requirement_module(source_module: str, function_point: str, detail: str = "", description: str = "") -> str:
    specific_text = f"{function_point} {detail} {description}"
    full_text = f"{source_module} {specific_text}"
    if "课程调整" in specific_text or "调课" in specific_text or "代课" in specific_text or "停课" in specific_text:
        return "course_changes"
    if "成绩" in specific_text or "考务" in specific_text or "补考" in specific_text:
        return "grades"
    if "评教" in specific_text or "评估" in specific_text:
        return "evaluations"
    if "教学计划" in specific_text or "实训计划" in specific_text or "申购表" in specific_text or "教改" in specific_text or "思政" in specific_text or "课件" in specific_text or "试卷" in specific_text or "真题" in specific_text or "资源" in specific_text:
        return "teaching_resources"
    if "团员" in specific_text:
        return "league_members"
    if "社团" in specific_text or "报名" in specific_text:
        return "clubs"
    if "德育" in specific_text:
        return "moral_records"
    if "表彰" in specific_text or "任务" in specific_text:
        return "honors"
    if "考勤" in full_text:
        return "attendance"
    if "课程调整" in full_text or "调课" in full_text or "代课" in full_text or "停课" in full_text:
        return "course_changes"
    if "成绩" in full_text or "考务" in full_text or "补考" in full_text:
        return "grades"
    if "评教" in full_text or "评估" in full_text:
        return "evaluations"
    if "教学计划" in full_text or "实训计划" in full_text or "申购表" in full_text or "教改" in full_text or "思政" in full_text or "课件" in full_text or "试卷" in full_text or "真题" in full_text or "资源" in full_text:
        return "teaching_resources"
    if "团员" in full_text:
        return "league_members"
    if "社团" in full_text or "活动" in full_text:
        return "clubs"
    if "德育" in full_text:
        return "moral_records"
    if "表彰" in full_text or "任务" in full_text:
        return "honors"
    return "courses"


def seed_requirements_from_excel(conn: sqlite3.Connection) -> None:
    from pathlib import Path

    from openpyxl import load_workbook

    source = Path(SOURCE_REQUIREMENT_XLSX)
    if not source.exists():
        return
    workbook = load_workbook(source, data_only=True)
    sheet = workbook.active
    current_module = ""
    current_function = ""
    for row in sheet.iter_rows(min_row=2, values_only=True):
        module, function_point, detail, description = row[:4]
        if module == "合计":
            continue
        if module:
            current_module = str(module).strip()
        if function_point:
            current_function = str(function_point).strip()
        detail_text = "" if detail is None else str(detail).strip()
        description_text = "" if description is None else str(description).strip()
        if not current_module or not current_function:
            continue
        if not detail_text and not description_text:
            continue
        mapped_module = map_requirement_module(current_module, current_function, detail_text, description_text)
        conn.execute(
            """
            INSERT INTO requirements
                (source_module, function_point, detail, description, mapped_module, priority, delivery_status, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                current_module,
                current_function,
                detail_text,
                description_text,
                mapped_module,
                "P1" if current_module in {"课程、考勤", "考务需求", "团委功能开发"} else "P2",
                "已纳入蓝图",
                now_text(),
            ),
        )
