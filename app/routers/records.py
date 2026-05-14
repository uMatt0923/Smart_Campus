import json
import re
from io import BytesIO
from pathlib import Path
from urllib.parse import quote
from uuid import uuid4

from fastapi import APIRouter, File, Form, Request, UploadFile
from fastapi.responses import RedirectResponse, StreamingResponse
from fastapi.templating import Jinja2Templates
from openpyxl import Workbook, load_workbook

from app.core.config import settings
from app.core.database import execute, fetch_all, fetch_one, now_text
from app.modules import MODULES, can_access_module, can_write_module, visible_groups_for, visible_modules_for
from app.routers.auth import current_user, require_login
from app.services.audit import log_operation
from app.services.workflow import log_transition

router = APIRouter(prefix="/records")
templates = Jinja2Templates(directory="app/templates")
IMPORT_TEMPLATE_VERSION = "2026.05-v2"

KEY_FIELDS = {
    "students": ["学号", "姓名"],
    "teachers": ["工号", "姓名"],
    "classes": ["班级"],
    "courses": ["课程", "班级"],
    "attendance": ["日期", "课程", "班级"],
    "course_changes": ["类型", "课程", "申请教师"],
    "grades": ["学号", "姓名", "课程"],
    "evaluations": ["任务名称", "评价对象"],
    "league_members": ["学号", "姓名", "班级"],
    "clubs": ["社团", "指导老师"],
    "moral_records": ["学生", "活动内容", "日期"],
    "honors": ["学生", "表彰名称", "表彰日期"],
    "club_signups": ["学生", "社团"],
    "evaluation_responses": ["学生", "评教任务"],
    "task_submissions": ["学生", "任务名称"],
    "teaching_documents": ["教师", "文档类型", "课程", "标题"],
    "teaching_resources": ["资源类型", "标题", "上传人"],
}
NUMERIC_FIELDS = {"应到", "实到", "缺勤", "平时", "期中", "期末", "总评", "时长", "招募人数", "评分", "教学态度", "教学内容", "教学方法", "课堂管理", "育人成效"}
DATE_FIELDS = {"日期", "开始日期", "结束日期", "入团时间", "表彰日期", "报名时间"}
SCORE_FIELDS = {"平时", "期中", "期末", "总评", "评分", "教学态度", "教学内容", "教学方法", "课堂管理", "育人成效"}


def module_or_404(module: str) -> dict:
    if module not in MODULES:
        raise ValueError("未知模块")
    return MODULES[module]


def visible_context(request: Request) -> tuple[dict, list[dict]]:
    user = current_user(request)
    role = user.get("role") if user else None
    return visible_modules_for(role), visible_groups_for(role)


def user_role(request: Request) -> str | None:
    user = current_user(request)
    return user.get("role") if user else None


def block_invisible_module(request: Request, module: str) -> RedirectResponse | None:
    if not can_access_module(user_role(request), module):
        return RedirectResponse("/", status_code=303)
    return None


def block_write(request: Request, module: str) -> RedirectResponse | None:
    if not can_write_module(user_role(request), module):
        return RedirectResponse("/", status_code=303)
    return None


def calculate_grade_level(score: float) -> str:
    if score >= 85:
        return "优"
    if score >= 70:
        return "良"
    if score >= 60:
        return "及格"
    return "不及格"


def preview_dir() -> Path:
    path = settings.data_dir / "import_previews"
    path.mkdir(parents=True, exist_ok=True)
    return path


def preview_path(token: str) -> Path:
    safe_token = re.sub(r"[^0-9a-f-]", "", token)
    return preview_dir() / f"{safe_token}.json"


def cell_text(value) -> str:
    if value is None:
        return ""
    if hasattr(value, "strftime"):
        return value.strftime("%Y-%m-%d")
    return str(value).strip()


def prepare_data(module: str, form, config: dict) -> dict:
    data = {field: str(form.get(field, "")).strip() for field in config["fields"]}
    if module == "grades":
        try:
            regular = float(data.get("平时", 0) or 0)
            midterm = float(data.get("期中", 0) or 0)
            final = float(data.get("期末", 0) or 0)
            total = round(regular * 0.3 + midterm * 0.3 + final * 0.4, 1)
            data["总评"] = str(total)
            data["总评等级"] = calculate_grade_level(total)
        except ValueError:
            data["总评"] = data.get("总评", "")
            data["总评等级"] = data.get("总评等级", "")
    return data


def validate_import_row(module: str, data: dict, status: str, config: dict) -> list[str]:
    errors: list[str] = []
    for field in KEY_FIELDS.get(module, config["fields"][:1]):
        if not data.get(field, ""):
            errors.append(f"缺少必填字段：{field}")
    for field in NUMERIC_FIELDS & set(config["fields"]):
        value = data.get(field, "")
        if value == "":
            continue
        try:
            numeric = float(value)
        except ValueError:
            errors.append(f"{field} 必须是数字")
            continue
        if field in SCORE_FIELDS and not 0 <= numeric <= 100:
            errors.append(f"{field} 必须在 0-100 之间")
    for field in DATE_FIELDS & set(config["fields"]):
        value = data.get(field, "")
        if value and not re.match(r"^\d{4}-\d{1,2}-\d{1,2}", value):
            errors.append(f"{field} 建议使用 YYYY-MM-DD 格式")
    if module == "attendance":
        expected = data.get("应到", "")
        actual = data.get("实到", "")
        if expected and actual:
            try:
                if float(actual) > float(expected):
                    errors.append("实到人数不能大于应到人数")
            except ValueError:
                pass
    allowed_statuses = set(config.get("statuses", [])) | set(config.get("transitions", [])) | {config.get("default_status", "正常")}
    if status and allowed_statuses and status not in allowed_statuses:
        errors.append(f"状态不在允许范围：{status}")
    return errors


def import_rows_from_workbook(content: bytes, module: str, config: dict) -> dict:
    wb = load_workbook(BytesIO(content), data_only=True)
    ws = wb.active
    rows = list(ws.iter_rows(values_only=True))
    if not rows:
        return {"headers": [], "valid_rows": [], "error_rows": [], "template_version": ""}
    template_version = ""
    header_index = 0
    first_row = [cell_text(cell) for cell in rows[0]]
    if first_row and first_row[0] == "模板版本":
        template_version = first_row[1] if len(first_row) > 1 else ""
        header_index = 1
    headers = [cell_text(cell) for cell in rows[header_index]]
    valid_rows = []
    error_rows = []
    for index, row in enumerate(rows[header_index + 1 :], start=header_index + 2):
        values = {headers[cell_index]: cell_text(value) for cell_index, value in enumerate(row) if cell_index < len(headers)}
        if not any(values.get(field, "") for field in config["fields"]):
            continue
        data = prepare_data(module, values, config)
        status = values.get("状态") or config.get("default_status", "正常")
        remark = values.get("备注", "")
        errors = validate_import_row(module, data, status, config)
        payload = {"row_no": index, "data": data, "status": status, "remark": remark, "errors": errors}
        if errors:
            error_rows.append(payload)
        else:
            valid_rows.append(payload)
    return {
        "headers": headers,
        "valid_rows": valid_rows,
        "error_rows": error_rows,
        "template_version": template_version,
    }


def save_preview(module: str, preview: dict) -> str:
    token = str(uuid4())
    payload = {"module": module, **preview}
    preview_path(token).write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    return token


def load_preview(token: str) -> dict | None:
    path = preview_path(token)
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def workbook_response(wb: Workbook, filename: str, fallback: str) -> StreamingResponse:
    stream = BytesIO()
    wb.save(stream)
    stream.seek(0)
    disposition = f"attachment; filename={fallback}; filename*=UTF-8''{quote(filename)}"
    return StreamingResponse(
        stream,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": disposition},
    )


def parse_record(row) -> dict:
    data = json.loads(row["data"])
    if row["module"] == "grades" and "总评等级" not in data:
        try:
            total = float(data.get("总评", 0) or 0)
            data["总评等级"] = calculate_grade_level(total)
        except ValueError:
            data["总评等级"] = ""
    data.update({"id": row["id"], "status": row["status"], "remark": row["remark"]})
    return data


def audit_user(request: Request) -> tuple[str, str]:
    user = current_user(request) or {}
    return user.get("display_name", ""), user.get("role", "")


@router.get("/{module}")
def list_records(request: Request, module: str, q: str = ""):
    redirect = require_login(request)
    if redirect:
        return redirect
    blocked = block_invisible_module(request, module)
    if blocked:
        return blocked
    config = module_or_404(module)
    visible_modules, visible_groups = visible_context(request)
    if q:
        rows = fetch_all(
            "SELECT * FROM records WHERE module = ? AND data LIKE ? ORDER BY id DESC",
            (module, f"%{q}%"),
        )
    else:
        rows = fetch_all("SELECT * FROM records WHERE module = ? ORDER BY id DESC", (module,))
    records = [parse_record(row) for row in rows]
    return templates.TemplateResponse(
        "records/list.html",
        {
            "request": request,
            "user": current_user(request),
            "modules": visible_modules,
            "module_groups": visible_groups,
            "module": module,
            "config": config,
            "records": records,
            "q": q,
            "writable": can_write_module(user_role(request), module),
        },
    )


@router.get("/{module}/new")
def new_record(request: Request, module: str):
    redirect = require_login(request)
    if redirect:
        return redirect
    blocked = block_write(request, module) or block_invisible_module(request, module)
    if blocked:
        return blocked
    config = module_or_404(module)
    visible_modules, visible_groups = visible_context(request)
    return templates.TemplateResponse(
        "records/form.html",
        {
            "request": request,
            "user": current_user(request),
            "modules": visible_modules,
            "module_groups": visible_groups,
            "module": module,
            "config": config,
            "record": {},
            "action": f"/records/{module}/new",
            "is_grade": module == "grades",
        },
    )


@router.post("/{module}/new")
async def create_record(request: Request, module: str, status: str = Form(""), remark: str = Form("")):
    redirect = require_login(request)
    if redirect:
        return redirect
    blocked = block_write(request, module) or block_invisible_module(request, module)
    if blocked:
        return blocked
    config = module_or_404(module)
    form = await request.form()
    data = prepare_data(module, form, config)
    status = status or config.get("default_status", "正常")
    execute(
        "INSERT INTO records (module, data, status, remark, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
        (module, json.dumps(data, ensure_ascii=False), status, remark, now_text(), now_text()),
    )
    operator, role = audit_user(request)
    log_operation(module, "新增记录", operator, role, detail={"status": status, "data": data})
    return RedirectResponse(f"/records/{module}", status_code=303)


@router.get("/{module}/template")
def download_template(request: Request, module: str):
    redirect = require_login(request)
    if redirect:
        return redirect
    blocked = block_invisible_module(request, module)
    if blocked:
        return blocked
    config = module_or_404(module)
    wb = Workbook()
    ws = wb.active
    ws.title = "导入模板"
    ws.append(["模板版本", IMPORT_TEMPLATE_VERSION, "模块", module, "生成时间", now_text()])
    ws.append([*config["fields"], "状态", "备注"])
    example = []
    for field in config["fields"]:
        if field in {"日期", "开始日期", "结束日期", "入团时间", "表彰日期"}:
            example.append("2026-05-08")
        elif field in {"应到", "实到", "缺勤", "平时", "期中", "期末", "时长", "招募人数"}:
            example.append("0")
        else:
            example.append(f"示例{field}")
    ws.append([*example, config.get("default_status", "正常"), ""])
    for column in ws.columns:
        ws.column_dimensions[column[0].column_letter].width = 18
    return workbook_response(wb, f"{config['title']}导入模板.xlsx", f"{module}_template.xlsx")


@router.post("/{module}/preview")
async def preview_import(request: Request, module: str, file: UploadFile = File(...)):
    redirect = require_login(request)
    if redirect:
        return redirect
    blocked = block_write(request, module) or block_invisible_module(request, module)
    if blocked:
        return blocked
    config = module_or_404(module)
    content = await file.read()
    preview = import_rows_from_workbook(content, module, config)
    token = save_preview(module, preview)
    visible_modules, visible_groups = visible_context(request)
    return templates.TemplateResponse(
        "records/import_preview.html",
        {
            "request": request,
            "user": current_user(request),
            "modules": visible_modules,
            "module_groups": visible_groups,
            "module": module,
            "config": config,
            "token": token,
            **preview,
        },
    )


@router.post("/{module}/import")
async def import_records(request: Request, module: str, file: UploadFile = File(...)):
    redirect = require_login(request)
    if redirect:
        return redirect
    blocked = block_write(request, module) or block_invisible_module(request, module)
    if blocked:
        return blocked
    config = module_or_404(module)
    content = await file.read()
    preview = import_rows_from_workbook(content, module, config)
    for item in preview["valid_rows"]:
        execute(
            "INSERT INTO records (module, data, status, remark, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
            (module, json.dumps(item["data"], ensure_ascii=False), item["status"], item["remark"], now_text(), now_text()),
        )
    operator, role = audit_user(request)
    log_operation(module, "直接导入", operator, role, detail={"count": len(preview["valid_rows"]), "errors": len(preview["error_rows"])})
    return RedirectResponse(f"/records/{module}", status_code=303)


@router.post("/{module}/confirm-import")
def confirm_import(request: Request, module: str, token: str = Form(...)):
    redirect = require_login(request)
    if redirect:
        return redirect
    blocked = block_write(request, module) or block_invisible_module(request, module)
    if blocked:
        return blocked
    preview = load_preview(token)
    if not preview or preview.get("module") != module:
        return RedirectResponse(f"/records/{module}", status_code=303)
    for item in preview.get("valid_rows", []):
        execute(
            "INSERT INTO records (module, data, status, remark, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
            (module, json.dumps(item["data"], ensure_ascii=False), item["status"], item["remark"], now_text(), now_text()),
        )
    operator, role = audit_user(request)
    log_operation(module, "确认导入", operator, role, detail={"count": len(preview.get("valid_rows", [])), "errors": len(preview.get("error_rows", []))})
    preview_path(token).unlink(missing_ok=True)
    return RedirectResponse(f"/records/{module}", status_code=303)


@router.get("/{module}/import-errors/{token}")
def import_errors(request: Request, module: str, token: str):
    redirect = require_login(request)
    if redirect:
        return redirect
    blocked = block_write(request, module) or block_invisible_module(request, module)
    if blocked:
        return blocked
    config = module_or_404(module)
    preview = load_preview(token)
    if not preview or preview.get("module") != module:
        return RedirectResponse(f"/records/{module}", status_code=303)
    wb = Workbook()
    ws = wb.active
    ws.title = "导入错误报告"
    ws.append(["行号", "错误原因", *config["fields"], "状态", "备注"])
    for item in preview.get("error_rows", []):
        ws.append(
            [
                item["row_no"],
                "；".join(item["errors"]),
                *[item["data"].get(field, "") for field in config["fields"]],
                item["status"],
                item["remark"],
            ]
        )
    for column in ws.columns:
        ws.column_dimensions[column[0].column_letter].width = 20
    return workbook_response(wb, f"{config['title']}导入错误报告.xlsx", f"{module}_import_errors.xlsx")


@router.get("/{module}/{record_id}/edit")
def edit_record(request: Request, module: str, record_id: int):
    redirect = require_login(request)
    if redirect:
        return redirect
    blocked = block_write(request, module) or block_invisible_module(request, module)
    if blocked:
        return blocked
    config = module_or_404(module)
    visible_modules, visible_groups = visible_context(request)
    row = fetch_one("SELECT * FROM records WHERE module = ? AND id = ?", (module, record_id))
    if not row:
        return RedirectResponse(f"/records/{module}", status_code=303)
    return templates.TemplateResponse(
        "records/form.html",
        {
            "request": request,
            "user": current_user(request),
            "modules": visible_modules,
            "module_groups": visible_groups,
            "module": module,
            "config": config,
            "record": parse_record(row),
            "action": f"/records/{module}/{record_id}/edit",
            "is_grade": module == "grades",
        },
    )


@router.post("/{module}/{record_id}/edit")
async def update_record(
    request: Request,
    module: str,
    record_id: int,
    status: str = Form(""),
    remark: str = Form(""),
):
    redirect = require_login(request)
    if redirect:
        return redirect
    blocked = block_write(request, module) or block_invisible_module(request, module)
    if blocked:
        return blocked
    config = module_or_404(module)
    form = await request.form()
    data = prepare_data(module, form, config)
    status = status or config.get("default_status", "正常")
    execute(
        "UPDATE records SET data = ?, status = ?, remark = ?, updated_at = ? WHERE module = ? AND id = ?",
        (json.dumps(data, ensure_ascii=False), status, remark, now_text(), module, record_id),
    )
    operator, role = audit_user(request)
    log_operation(module, "编辑记录", operator, role, record_id, {"status": status, "data": data})
    return RedirectResponse(f"/records/{module}", status_code=303)


@router.post("/{module}/{record_id}/status")
def change_status(request: Request, module: str, record_id: int, status: str = Form(...)):
    redirect = require_login(request)
    if redirect:
        return redirect
    blocked = block_write(request, module) or block_invisible_module(request, module)
    if blocked:
        return blocked
    config = module_or_404(module)
    allowed = set(config.get("statuses", [])) | set(config.get("transitions", []))
    if status in allowed:
        row = fetch_one("SELECT status FROM records WHERE module = ? AND id = ?", (module, record_id))
        from_status = row["status"] if row else ""
        execute(
            "UPDATE records SET status = ?, updated_at = ? WHERE module = ? AND id = ?",
            (status, now_text(), module, record_id),
        )
        user = current_user(request)
        log_transition(
            module,
            record_id,
            from_status,
            status,
            user.get("display_name", "") if user else "",
            user.get("role", "") if user else "",
            "列表快捷操作",
        )
        operator, role = audit_user(request)
        log_operation(module, "状态流转", operator, role, record_id, {"from": from_status, "to": status})
    return RedirectResponse(f"/records/{module}", status_code=303)


@router.post("/{module}/{record_id}/delete")
def delete_record(request: Request, module: str, record_id: int):
    redirect = require_login(request)
    if redirect:
        return redirect
    blocked = block_write(request, module) or block_invisible_module(request, module)
    if blocked:
        return blocked
    module_or_404(module)
    execute("DELETE FROM records WHERE module = ? AND id = ?", (module, record_id))
    operator, role = audit_user(request)
    log_operation(module, "删除记录", operator, role, record_id)
    return RedirectResponse(f"/records/{module}", status_code=303)


@router.get("/{module}/export")
def export_records(request: Request, module: str):
    redirect = require_login(request)
    if redirect:
        return redirect
    blocked = block_invisible_module(request, module)
    if blocked:
        return blocked
    config = module_or_404(module)
    rows = fetch_all("SELECT * FROM records WHERE module = ? ORDER BY id DESC", (module,))
    wb = Workbook()
    ws = wb.active
    ws.title = config["title"]
    headers = ["ID", *config["fields"], "状态", "备注"]
    ws.append(headers)
    for row in rows:
        record = parse_record(row)
        ws.append([record.get("id"), *[record.get(field, "") for field in config["fields"]], record.get("status", ""), record.get("remark", "")])
    filename = f"{config['title']}.xlsx"
    return workbook_response(wb, filename, f"{module}.xlsx")
