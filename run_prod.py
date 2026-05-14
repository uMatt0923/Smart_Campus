import os

import uvicorn

from app.core.config import settings


if __name__ == "__main__":
    os.environ.setdefault("SMART_CAMPUS_RELOAD", "0")
    uvicorn.run("app.main:app", host=settings.host, port=settings.port, reload=False, access_log=True)
