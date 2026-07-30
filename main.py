"""
Task API — a secure FastAPI service with CRUD routes and Supabase-style auth.
FlyRank Internship · Backend Track · W4 · Assignment

Run with:  uvicorn main:app --reload --port 8000
Docs at:   http://localhost:8000/docs
"""

import os
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.openapi.utils import get_openapi
from fastapi.responses import JSONResponse, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel

try:
    from supabase import create_client
except ImportError:  # pragma: no cover - fallback path for environments without the package
    create_client = None

from repository import get_repository

load_dotenv()

app = FastAPI(
    title="Task API",
    version="1.0",
    description="A secure FastAPI task API with signup, login, protected routes, and Swagger bearer auth.",
)

security = HTTPBearer(auto_error=False)

repository = get_repository()
repository.initialize()

SUPABASE_URL = os.getenv("SUPABASE_URL", "")
SUPABASE_KEY = os.getenv("SUPABASE_KEY", "")

if create_client and SUPABASE_URL and SUPABASE_KEY:
    supabase_client = create_client(SUPABASE_URL, SUPABASE_KEY)
else:
    supabase_client = None


class AuthStore:
    def __init__(self) -> None:
        self.users: Dict[str, Dict[str, Any]] = {}
        self.sessions: Dict[str, Dict[str, Any]] = {}
        self._next_user_id = 1

    def signup(self, email: str, password: str) -> Dict[str, Any]:
        if email in self.users:
            raise ValueError("user already exists")
        user = {
            "id": self._next_user_id,
            "email": email,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "password": password,
        }
        self._next_user_id += 1
        self.users[email] = user
        access_token = f"local-access-{uuid.uuid4().hex}"
        refresh_token = f"local-refresh-{uuid.uuid4().hex}"
        self.sessions[access_token] = user
        return {
            "user": {"id": user["id"], "email": user["email"], "created_at": user["created_at"]},
            "access_token": access_token,
            "refresh_token": refresh_token,
        }

    def login(self, email: str, password: str) -> Dict[str, Any]:
        user = self.users.get(email)
        if user is None or user["password"] != password:
            raise ValueError("invalid credentials")
        access_token = f"local-access-{uuid.uuid4().hex}"
        refresh_token = f"local-refresh-{uuid.uuid4().hex}"
        self.sessions[access_token] = user
        return {
            "user": {"id": user["id"], "email": user["email"], "created_at": user["created_at"]},
            "access_token": access_token,
            "refresh_token": refresh_token,
        }

    def verify_token(self, token: str) -> Optional[Dict[str, Any]]:
        return self.sessions.get(token)

    def logout(self, token: str) -> None:
        self.sessions.pop(token, None)


auth_store = AuthStore()


class TaskCreate(BaseModel):
    title: Optional[str] = None


class TaskUpdate(BaseModel):
    title: Optional[str] = None
    done: Optional[bool] = None


class AuthPayload(BaseModel):
    email: Optional[str] = None
    password: Optional[str] = None


def unauthorized(message: str) -> JSONResponse:
    return JSONResponse(status_code=401, content={"error": message})


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
    if exc.status_code == 401:
        detail = exc.detail if isinstance(exc.detail, str) else "Unauthorized"
        return JSONResponse(status_code=401, content={"error": detail})
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})


@app.get("/", summary="API info")
def read_root():
    """Describes this API and lists its main endpoints."""
    return {
        "name": "Task API",
        "version": "1.0",
        "endpoints": ["/tasks", "/auth/signup", "/auth/login", "/protected/profile"],
    }


@app.get("/health", summary="Health check")
def health_check():
    """Used to confirm the server is alive and responding."""
    return {"status": "ok"}


@app.post("/auth/signup", status_code=201, summary="Create an account")
def signup(payload: AuthPayload):
    if not payload.email or not payload.password:
        return JSONResponse(status_code=400, content={"error": "email and password are required"})

    try:
        if supabase_client is not None:
            response = supabase_client.auth.sign_up({"email": payload.email, "password": payload.password})
            if getattr(response, "user", None) is None:
                raise ValueError("supabase signup failed")
            user = response.user
            return JSONResponse(
                status_code=201,
                content={"user": {"id": user.id, "email": user.email, "created_at": getattr(user, "created_at", None)}}
            )
        result = auth_store.signup(payload.email, payload.password)
        return JSONResponse(status_code=201, content=result)
    except Exception:
        return JSONResponse(status_code=400, content={"error": "Unable to create account"})


@app.post("/auth/login", summary="Authenticate and return tokens")
def login(payload: AuthPayload):
    if not payload.email or not payload.password:
        return JSONResponse(status_code=400, content={"error": "email and password are required"})

    try:
        if supabase_client is not None:
            response = supabase_client.auth.sign_in_with_password({"email": payload.email, "password": payload.password})
            if getattr(response, "session", None) is None:
                raise ValueError("supabase login failed")
            access_token = response.session.access_token
            refresh_token = response.session.refresh_token
            user = response.user
            return JSONResponse(
                status_code=200,
                content={
                    "access_token": access_token,
                    "refresh_token": refresh_token,
                    "user": {"id": user.id, "email": user.email, "created_at": getattr(user, "created_at", None)},
                },
            )
        result = auth_store.login(payload.email, payload.password)
        return JSONResponse(status_code=200, content=result)
    except Exception:
        return JSONResponse(status_code=401, content={"error": "Invalid login credentials"})


@app.post("/auth/logout", summary="Terminate the active session")
def logout(credentials: Optional[HTTPAuthorizationCredentials] = Depends(security)):
    if credentials is None or not credentials.credentials:
        return unauthorized("Access token required")

    token = credentials.credentials
    if auth_store.verify_token(token) is None:
        return unauthorized("Invalid or expired token")

    auth_store.logout(token)
    return Response(status_code=204)


@app.get("/public/info", summary="Public info")
def public_info():
    return {"message": "Welcome stranger! This info is public."}


async def get_current_user(credentials: Optional[HTTPAuthorizationCredentials] = Depends(security)) -> Dict[str, Any]:
    if credentials is None or not credentials.credentials:
        raise HTTPException(status_code=401, detail="Access token required")

    user = auth_store.verify_token(credentials.credentials)
    if user is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token")
    return user


@app.get("/protected/profile", summary="Read the authenticated profile")
def protected_profile(user: Dict[str, Any] = Depends(get_current_user)):
    return {
        "id": user["id"],
        "email": user["email"],
        "created_at": user["created_at"],
    }


@app.get("/protected/dashboard", summary="Protected dashboard")
def protected_dashboard(user: Dict[str, Any] = Depends(get_current_user)):
    return {"message": f"Welcome {user['email']}", "user_id": user["id"]}


@app.get("/tasks", summary="List tasks (optionally filter/search)")
def list_tasks(done: Optional[bool] = None, search: Optional[str] = None):
    """
    Returns all tasks. Optional query params (extras):
    - done=true/false -> only tasks matching that status
    - search=word -> only tasks whose title contains the word (case-insensitive)
    """
    return repository.list_tasks(done=done, search=search)


@app.get("/tasks/{task_id}", summary="Get a single task")
def get_task(task_id: int):
    task = repository.get_task(task_id)
    if task is None:
        return JSONResponse(status_code=404, content={"error": "Task not found"})

    return task


@app.post("/tasks", status_code=201, summary="Create a task")
def create_task(payload: TaskCreate):
    title = payload.title.strip() if payload.title else ""
    if not title:
        return JSONResponse(status_code=400, content={"error": "title is required and cannot be empty"})

    return repository.create_task(title)


@app.put("/tasks/{task_id}", summary="Update a task")
def update_task(task_id: int, payload: TaskUpdate):
    if payload.title is not None:
        title = payload.title.strip()
        if not title:
            return JSONResponse(status_code=400, content={"error": "title cannot be empty"})
    else:
        title = None

    if payload.title is None and payload.done is None:
        return JSONResponse(status_code=400, content={"error": "provide at least title or done"})

    task = repository.update_task(task_id, title, payload.done)
    if task is None:
        return JSONResponse(status_code=404, content={"error": "Task not found"})

    return task


@app.delete("/tasks/{task_id}", status_code=204, summary="Delete a task")
def delete_task(task_id: int):
    deleted = repository.delete_task(task_id)
    if not deleted:
        return JSONResponse(status_code=404, content={"error": "Task not found"})

    return Response(status_code=204)


@app.get("/stats", summary="Task stats (extra)")
def get_stats():
    return repository.get_stats()


@app.post("/reset", summary="Reset to seed tasks (extra)")
def reset_tasks():
    tasks = repository.reset_tasks()
    return {"message": "Tasks reset to seed data", "tasks": tasks}


def custom_openapi():
    if app.openapi_schema:
        return app.openapi_schema

    openapi_schema = get_openapi(
        title=app.title,
        version=app.version,
        openapi_version=app.openapi_version,
        description=app.description,
        routes=app.routes,
    )
    openapi_schema["components"]["securitySchemes"] = {
        "bearerAuth": {
            "type": "http",
            "scheme": "bearer",
            "bearerFormat": "JWT",
        }
    }

    for path_name, path_item in openapi_schema["paths"].items():
        if path_name.startswith("/protected") or path_name == "/auth/logout":
            for method in path_item.values():
                if isinstance(method, dict):
                    method.setdefault("security", []).append({"bearerAuth": []})

    app.openapi_schema = openapi_schema
    return app.openapi_schema


app.openapi = custom_openapi
