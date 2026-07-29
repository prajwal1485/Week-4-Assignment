"""
Task API — a small SQLite-backed CRUD API for a to-do list.
FlyRank Internship · Backend Track · W2 · A1

Run with:  uvicorn main:app --reload --port 8000
Docs at:   http://localhost:8000/docs
"""

from typing import Optional

from fastapi import FastAPI
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel

from repository import SEED_TASKS, get_repository

app = FastAPI(
    title="Task API",
    version="1.0",
    description="A tiny SQLite-backed to-do list API built for the FlyRank Backend Internship, Week 2.",
)

repository = get_repository()
repository.initialize()


class TaskCreate(BaseModel):
    title: Optional[str] = None


class TaskUpdate(BaseModel):
    title: Optional[str] = None
    done: Optional[bool] = None


@app.get("/", summary="API info")
def read_root():
    """Describes this API and lists its main endpoints."""
    return {
        "name": "Task API",
        "version": "1.0",
        "endpoints": ["/tasks"],
    }


@app.get("/health", summary="Health check")
def health_check():
    """Used to confirm the server is alive and responding."""
    return {"status": "ok"}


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
