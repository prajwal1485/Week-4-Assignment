import importlib
import os
from pathlib import Path

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent
DB_PATH = ROOT / "test_tasks.db"


def reset_database():
    os.environ["TASKS_DB_PATH"] = str(DB_PATH)
    if DB_PATH.exists():
        DB_PATH.unlink()

    import main

    return importlib.reload(main)


def test_tasks_persist_after_server_restart():
    main_module = reset_database()
    client = TestClient(main_module.app)

    response = client.get("/tasks")
    assert response.status_code == 200
    assert len(response.json()) == 3

    create_response = client.post("/tasks", json={"title": "Study SQLite"})
    assert create_response.status_code == 201
    created_task = create_response.json()
    assert created_task["title"] == "Study SQLite"

    reloaded_module = importlib.reload(main_module)
    restarted_client = TestClient(reloaded_module.app)
    persisted_response = restarted_client.get("/tasks")

    assert persisted_response.status_code == 200
    titles = [task["title"] for task in persisted_response.json()]
    assert "Study SQLite" in titles
