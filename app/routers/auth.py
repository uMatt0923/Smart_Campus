import sqlite3

from fastapi import APIRouter, Form, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates

from app.core.database import execute, fetch_one
from app.services.audit import log_login
from app.services.security import hash_password, needs_rehash, verify_password

router = APIRouter()
templates = Jinja2Templates(directory="app/templates")


def current_user(request: Request) -> dict | None:
    return request.session.get("user")


def is_student(request: Request) -> bool:
    user = current_user(request)
    return bool(user and user.get("role") == "student")


def require_login(request: Request) -> RedirectResponse | None:
    if not current_user(request):
        return RedirectResponse("/login", status_code=303)
    return None


@router.get("/login")
def login_page(request: Request):
    return templates.TemplateResponse("login.html", {"request": request, "error": ""})


@router.post("/login")
def login(request: Request, username: str = Form(...), password: str = Form(...)):
    ip_address = request.client.host if request.client else ""
    user_agent = request.headers.get("user-agent", "")
    user = fetch_one("SELECT id, username, password, display_name, role FROM users WHERE username = ?", (username,))
    if not user or not verify_password(password, user["password"]):
        log_login(username, False, ip_address, user_agent, "账号或密码错误")
        return templates.TemplateResponse("login.html", {"request": request, "error": "账号或密码错误"})
    if needs_rehash(user["password"]):
        try:
            execute("UPDATE users SET password = ? WHERE id = ?", (hash_password(password), user["id"]))
        except sqlite3.OperationalError as exc:
            if "readonly" not in str(exc).lower():
                raise
    request.session["user"] = {"id": user["id"], "username": user["username"], "display_name": user["display_name"], "role": user["role"]}
    log_login(username, True, ip_address, user_agent, "登录成功")
    return RedirectResponse("/", status_code=303)


@router.get("/logout")
def logout(request: Request):
    request.session.clear()
    return RedirectResponse("/login", status_code=303)
