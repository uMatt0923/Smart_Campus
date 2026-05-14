from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from app.core.config import settings
from app.core.database import init_db
from app.routers import academic, approvals, auth, dashboard, evaluations, evidence, health, ops, records, reports, requirements, resources, security, student, teacher, youth
from app.services.app_logging import RequestLogMiddleware, configure_logging


app = FastAPI(title=settings.app_name)
app.add_middleware(SessionMiddleware, secret_key=settings.secret_key, max_age=8 * 60 * 60)
app.add_middleware(RequestLogMiddleware)
app.mount("/static", StaticFiles(directory="app/static"), name="static")


@app.on_event("startup")
def startup() -> None:
    configure_logging()
    init_db()


app.include_router(auth.router)
app.include_router(dashboard.router)
app.include_router(requirements.router)
app.include_router(approvals.router)
app.include_router(reports.router)
app.include_router(health.router)
app.include_router(student.router)
app.include_router(teacher.router)
app.include_router(academic.router)
app.include_router(youth.router)
app.include_router(evaluations.router)
app.include_router(resources.router)
app.include_router(evidence.router)
app.include_router(security.router)
app.include_router(ops.router)
app.include_router(records.router)
