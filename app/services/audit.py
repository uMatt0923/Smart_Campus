import json
import sqlite3

from app.core.database import execute, now_text


def log_login(username: str, success: bool, ip_address: str = "", user_agent: str = "", reason: str = "") -> None:
    try:
        execute(
            """
            INSERT INTO login_logs (username, success, ip_address, user_agent, reason, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (username, 1 if success else 0, ip_address, user_agent, reason, now_text()),
        )
    except sqlite3.OperationalError as exc:
        if "readonly" not in str(exc).lower():
            raise


def log_operation(
    module: str,
    action: str,
    operator: str,
    operator_role: str,
    record_id: int | None = None,
    detail: dict | str | None = None,
) -> None:
    if isinstance(detail, dict):
        detail_text = json.dumps(detail, ensure_ascii=False)
    else:
        detail_text = detail or ""
    try:
        execute(
            """
            INSERT INTO operation_logs (module, record_id, action, operator, operator_role, detail, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (module, record_id, action, operator, operator_role, detail_text, now_text()),
        )
    except sqlite3.OperationalError as exc:
        if "readonly" not in str(exc).lower():
            raise
