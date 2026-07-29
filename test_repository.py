import importlib
import os


def test_repository_uses_postgres_when_database_url_is_set(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://postgres:postgres@db:5432/tasksdb")
    if "repository" in globals():
        importlib.reload(repository)
    else:
        import repository

    repo = repository.get_repository()
    assert isinstance(repo, repository.PostgresTaskRepository)
