STRUCTURED_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS sc_students (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_record_id INTEGER UNIQUE,
    student_no TEXT,
    name TEXT NOT NULL,
    class_name TEXT,
    political_status TEXT,
    phone TEXT,
    status TEXT,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sc_teachers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_record_id INTEGER UNIQUE,
    teacher_no TEXT,
    name TEXT NOT NULL,
    department TEXT,
    position TEXT,
    phone TEXT,
    status TEXT,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sc_classes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_record_id INTEGER UNIQUE,
    class_name TEXT NOT NULL,
    grade TEXT,
    major_department TEXT,
    head_teacher TEXT,
    status TEXT,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sc_courses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_record_id INTEGER UNIQUE,
    course_name TEXT NOT NULL,
    class_name TEXT,
    teacher_name TEXT,
    semester TEXT,
    status TEXT,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sc_attendance_records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_record_id INTEGER UNIQUE,
    attend_date TEXT,
    course_name TEXT,
    class_name TEXT,
    expected_count REAL,
    actual_count REAL,
    absent_count REAL,
    status TEXT,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sc_course_change_requests (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_record_id INTEGER UNIQUE,
    change_type TEXT,
    course_name TEXT,
    applicant TEXT,
    original_time TEXT,
    adjusted_to TEXT,
    status TEXT,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sc_grade_records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_record_id INTEGER UNIQUE,
    student_no TEXT,
    student_name TEXT,
    course_name TEXT,
    regular_score REAL,
    midterm_score REAL,
    final_score REAL,
    total_score REAL,
    grade_level TEXT,
    status TEXT,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sc_evaluation_tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_record_id INTEGER UNIQUE,
    task_name TEXT,
    target_name TEXT,
    class_name TEXT,
    start_date TEXT,
    end_date TEXT,
    status TEXT,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sc_evaluation_responses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_record_id INTEGER UNIQUE,
    student_name TEXT,
    task_name TEXT,
    score REAL,
    comment TEXT,
    status TEXT,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sc_league_members (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_record_id INTEGER UNIQUE,
    student_no TEXT,
    name TEXT,
    class_name TEXT,
    political_status TEXT,
    join_date TEXT,
    status TEXT,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sc_clubs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_record_id INTEGER UNIQUE,
    club_name TEXT,
    instructor TEXT,
    capacity REAL,
    activity_time TEXT,
    status TEXT,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sc_club_signups (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_record_id INTEGER UNIQUE,
    student_name TEXT,
    club_name TEXT,
    signup_time TEXT,
    status TEXT,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sc_moral_records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_record_id INTEGER UNIQUE,
    student_name TEXT,
    activity_content TEXT,
    activity_date TEXT,
    hours REAL,
    witness TEXT,
    proof_file TEXT,
    location_note TEXT,
    status TEXT,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sc_honors (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_record_id INTEGER UNIQUE,
    student_name TEXT,
    honor_name TEXT,
    honor_date TEXT,
    department TEXT,
    status TEXT,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sc_task_submissions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_record_id INTEGER UNIQUE,
    student_name TEXT,
    task_name TEXT,
    description TEXT,
    proof_note TEXT,
    proof_file TEXT,
    location_note TEXT,
    status TEXT,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sc_teaching_documents (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_record_id INTEGER UNIQUE,
    teacher_name TEXT,
    doc_type TEXT,
    course_name TEXT,
    title TEXT,
    attachment_note TEXT,
    status TEXT,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sc_teaching_resources (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_record_id INTEGER UNIQUE,
    resource_type TEXT,
    course_name TEXT,
    title TEXT,
    uploader TEXT,
    file_path TEXT,
    description TEXT,
    status TEXT,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS file_download_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    module TEXT NOT NULL,
    record_id INTEGER NOT NULL,
    file_path TEXT NOT NULL,
    operator TEXT NOT NULL,
    operator_role TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS login_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL,
    success INTEGER NOT NULL,
    ip_address TEXT DEFAULT '',
    user_agent TEXT DEFAULT '',
    reason TEXT DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS operation_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    module TEXT NOT NULL,
    record_id INTEGER,
    action TEXT NOT NULL,
    operator TEXT NOT NULL,
    operator_role TEXT NOT NULL,
    detail TEXT DEFAULT '',
    created_at TEXT NOT NULL
);
"""
