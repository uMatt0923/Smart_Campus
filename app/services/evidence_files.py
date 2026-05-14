import re
from pathlib import Path
from time import time

from fastapi import UploadFile

from app.core.config import settings


def safe_filename(filename: str) -> str:
    source = Path(filename or "evidence.bin").name
    stem = Path(source).stem or "evidence"
    suffix = Path(source).suffix
    safe_stem = re.sub(r"[^0-9A-Za-z\u4e00-\u9fff._-]+", "_", stem).strip("._") or "evidence"
    return f"{int(time())}_{safe_stem}{suffix}"


async def save_evidence_file(module: str, file: UploadFile | None) -> str:
    if not file or not file.filename:
        return ""
    upload_dir = settings.data_dir / "uploads" / "evidence" / module
    upload_dir.mkdir(parents=True, exist_ok=True)
    target = upload_dir / safe_filename(file.filename)
    content = await file.read()
    target.write_bytes(content)
    return str(target.relative_to(settings.base_dir)).replace("\\", "/")
