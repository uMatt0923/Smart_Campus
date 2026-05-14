from app.core.database import execute, fetch_all, fetch_one, now_text


def workflow_step_for(module: str, status: str) -> str:
    if module == "course_changes":
        return {
            "待审核": "对应教师/专业科/教务科审核",
            "通过": "流程结束",
            "驳回": "退回申请人",
        }.get(status, "申请填写")
    if module == "grades":
        return {
            "已提交": "教务科审核",
            "已退回": "教师修改",
            "已锁定": "流程结束",
        }.get(status, "教师录入")
    if module == "moral_records":
        return {
            "待审核": "证明人/团委审核",
            "通过": "计入德育小时",
            "驳回": "退回学生",
            "补录": "补录标记",
        }.get(status, "学生申报")
    if module == "task_submissions":
        return {
            "待审核": "团委审核",
            "通过": "完成归档",
            "驳回": "退回学生",
        }.get(status, "学生提交")
    return status


def ensure_instance(module: str, record_id: int, status: str, operator: str = "") -> int:
    instance = fetch_one(
        "SELECT id FROM approval_instances WHERE module = ? AND record_id = ?",
        (module, record_id),
    )
    step = workflow_step_for(module, status)
    if instance:
        execute(
            "UPDATE approval_instances SET current_step = ?, status = ?, updated_at = ? WHERE id = ?",
            (step, status, now_text(), instance["id"]),
        )
        return int(instance["id"])
    execute(
        """
        INSERT INTO approval_instances
            (module, record_id, current_step, status, started_by, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (module, record_id, step, status, operator, now_text(), now_text()),
    )
    created = fetch_one(
        "SELECT id FROM approval_instances WHERE module = ? AND record_id = ?",
        (module, record_id),
    )
    return int(created["id"])


def log_transition(
    module: str,
    record_id: int,
    from_status: str,
    to_status: str,
    operator: str,
    operator_role: str,
    comment: str = "",
) -> None:
    instance_id = ensure_instance(module, record_id, to_status, operator)
    execute(
        """
        INSERT INTO approval_logs
            (instance_id, action, from_status, to_status, comment, operator, operator_role, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (instance_id, "状态流转", from_status, to_status, comment, operator, operator_role, now_text()),
    )


def logs_for(module: str, record_id: int) -> list:
    instance = fetch_one(
        "SELECT id FROM approval_instances WHERE module = ? AND record_id = ?",
        (module, record_id),
    )
    if not instance:
        return []
    return fetch_all(
        "SELECT * FROM approval_logs WHERE instance_id = ? ORDER BY id DESC",
        (instance["id"],),
    )
