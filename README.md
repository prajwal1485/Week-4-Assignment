# Task API

A small CRUD API for a to-do list built with Python and FastAPI. For this assignment, the storage layer was swapped from the in-memory implementation to a repository abstraction that can connect to Postgres through Docker.

## Architecture note

The service and routes stay the same. Only the repository implementation changes behind the scenes. The API contract remains unchanged, while the persistence layer moves from the previous in-memory/SQLite approach to Postgres.

## Running with Docker Compose

```bash
docker compose up --build
```

This starts:
- the Postgres database container
- the FastAPI app container

The API is available at `http://localhost:8000` and the Swagger docs at `http://localhost:8000/docs`.

## Environment configuration

Copy `.env.example` to `.env` and update the connection string if needed:

```bash
copy .env.example .env
```

The app uses `DATABASE_URL` from the environment.

## Persistence proof

To verify persistence:

1. Start the stack with `docker compose up --build`
2. Create a task with `POST /tasks`
3. Stop and restart the containers with `docker compose down` and `docker compose up --build`
4. Call `GET /tasks` again and confirm the task is still present

## Database setup

The database is initialized by `init.sql` and the `tasks` table is created automatically on first startup.

## Endpoints

| CRUD operation | Method | Endpoint | Meaning |
|----------------|--------|----------|---------|
| Read | GET | `/tasks` | List tasks (supports `?done=` and `?search=`) |
| Read | GET | `/tasks/{id}` | Get one task |
| Create | POST | `/tasks` | Create a task |
| Update | PUT | `/tasks/{id}` | Update a task |
| Delete | DELETE | `/tasks/{id}` | Delete a task |
| — | GET | `/stats` | Task totals |
| — | POST | `/reset` | Reset to the seed tasks |

## Validation rules

- `POST /tasks` and `PUT /tasks/{id}` reject a missing or empty title with `400 Bad Request`.
- `PUT /tasks/{id}` rejects a body with neither `title` nor `done` with `400 Bad Request`.
- Unknown task IDs on `GET`, `PUT`, or `DELETE` return `404 Not Found`.

## Tech stack

- Python 3.10+
- FastAPI
- Uvicorn
- Postgres
- Docker Compose
