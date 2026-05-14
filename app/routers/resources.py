import json
import re
from pathlib import Path
from time import time

from fastapi import APIRouter, File, Form, Request, UploadFile
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from app.core.config import settings
from app.core.database import execute, fetch_all, fetch_one, now_text
from app.modules import can_access_module, can_write_module, visible_groups_for, visible_modules_for
from app.routers.auth import current_user, require_login
from app.services.workflow import log_transition

router = APIRouter(prefix="/resources")
templates = Jinja2Templates(directory="app/templates")

RESOURCE_MODULE = "teaching_resources"
RESOURCE_TYPES = [
    "教学计划",
    "实训教学计划",
    "实训材料申购表",
    "教改计划",
    "思政典型案例",
    "课程思政教案",
    "PPT课件",
    "期末试卷",
    "答案解析",
    "职教高考真题",
]


def base_context(request: Request) -> dict:
    user = current_user(request)
    role = user.get("role") if user else None
    return {
        "request": request,
        "user": user,
        "modules": visible_modules_for(role),
        "module_groups": visible_groups_for(role),
    }


def block_access(request: Request, write: bool = False) -> RedirectResponse | None:
    redirect = require_login(request)
    if redirect:
        return redirect
    user = current_user(request)
    role = user.get("role") if user else None
    allowed = can_write_module(role, RESOURCE_MODULE) if write else can_access_module(role, RESOURCE_MODULE)
    if not allowed:
        return RedirectResponse("/", status_code=303)
    return None


def parse_row(row) -> dict:
    data = json.loads(row["data"])
    return {"id": row["id"], "status": row["status"], "remark": row["remark"], "data": data}


def safe_upload_name(filename: str) -> str:
    source = Path(filename or "resource.bin").name
    stem = Path(source).stem or "resource"
    suffix = Path(source).suffix
    safe_stem = re.sub(r"[^0-9A-Za-z\u4e00-\u9fff._-]+", "_", stem).strip("._") or "resource"
    return f"{int(time())}_{safe_stem}{suffix}"


async def save_file(file: UploadFile | None) -> str:
    if not file or not file.filename:
        return ""
    upload_dir = settings.data_dir / "uploads" / "resources"
    upload_dir.mkdir(parents=True, exist_ok=True)
    filename = safe_upload_name(file.filename)
    target = upload_dir / filename
    content = await file.read()
    target.write_bytes(content)
    return str(target.relative_to(settings.base_dir)).replace("\\", "/")


@router.get("")
def index(request: Request, resource_type: str = "", q: str = ""):
    blocked = block_access(request)
    if blocked:
        return blocked
    sql = "SELECT * FROM records WHERE module = ?"
    params: list[str] = [RESOURCE_MODULE]
    if resource_type:
        sql += " AND data LIKE ?"
        params.append(f'%"资源类型": "{resource_type}"%')
    if q:
        sql += " AND data LIKE ?"
        params.append(f"%{q}%")
    sql += " ORDER BY id DESC"
    resources = [parse_row(row) for row in fetch_all(sql, tuple(params))]
    payload = base_context(request)
    payload.update(
        {
            "resources": resources,
            "resource_types": RESOURCE_TYPES,
            "selected_type": resource_type,
            "q": q,
        }
    )
    return templates.TemplateResponse("resources/index.html", payload)


@router.post("")
async def create_resource(
    request: Request,
    resource_type: str = Form(...),
    course: str = Form(""),
    title: str = Form(...),
    description: str = Form(""),
    file: UploadFile | None = File(None),
):
    blocked = block_access(request, write=True)
    if blocked:
        return blocked
    user = current_user(request)
    file_path = await save_file(file)
    data = {
        "资源类型": resource_type,
        "课程": course,
        "标题": title,
        "上传人": user.get("display_name", "") if user else "",
        "文件路径": file_path,
        "说明": description,
    }
    execute(
        "INSERT INTO records (module, data, status, remark, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
        (RESOURCE_MODULE, json.dumps(data, ensure_ascii=False), "已上传", "资源库上传", now_text(), now_text()),
    )
    return RedirectResponse("/resources", status_code=303)


@router.get("/download/{record_id}")
def download(request: Request, record_id: int):
    blocked = block_access(request)
    if blocked:
        return blocked
    row = fetch_one("SELECT * FROM records WHERE module = ? AND id = ?", (RESOURCE_MODULE, record_id))
    if not row:
        return RedirectResponse("/resources", status_code=303)
    data = json.loads(row["data"])
    file_path = data.get("文件路径", "")
    if not file_path:
        return RedirectResponse("/resources", status_code=303)
    target = settings.base_dir / file_path
    if not target.exists() or not target.is_file():
        return RedirectResponse("/resources", status_code=303)
    return FileResponse(target, filename=target.name)


@router.post("/{record_id}/archive")
def archive(request: Request, record_id: int):
    blocked = block_access(request, write=True)
    if blocked:
        return blocked
    row = fetch_one("SELECT status FROM records WHERE module = ? AND id = ?", (RESOURCE_MODULE, record_id))
    if row:
        execute(
            "UPDATE records SET status = ?, updated_at = ? WHERE module = ? AND id = ?",
            ("已归档", now_text(), RESOURCE_MODULE, record_id),
        )
        user = current_user(request)
        log_transition(
            RESOURCE_MODULE,
            record_id,
            row["status"],
            "已归档",
            user.get("display_name", "") if user else "",
            user.get("role", "") if user else "",
            "教学资源库归档",
        )
    return RedirectResponse("/resources", status_code=303)
