# Task API

A secure FastAPI task API that combines CRUD operations with Supabase-style authentication. The service supports public and protected routes, bearer-token verification, and Swagger UI documentation for protected endpoints.

## Features

- CRUD task endpoints backed by SQLite or Postgres
- Public endpoint: `GET /public/info`
- Protected endpoint: `GET /protected/profile`
- Protected logout route: `POST /auth/logout`
- Swagger UI bearer authorization at `/docs`

## Local setup

1. Create a virtual environment and install dependencies:

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

2. Copy the sample environment file and update the values:

```bash
copy .env.example .env
```

3. Start the API:

```bash
uvicorn main:app --reload --port 8000
```

The API will be available at `http://localhost:8000/docs`.

## Auth endpoints

| Endpoint | Method | Auth required | Purpose |
|---|---|---|---|
| `/auth/signup` | POST | No | Create a user account |
| `/auth/login` | POST | No | Sign in and receive tokens |
| `/auth/logout` | POST | Yes | End the active session |
| `/public/info` | GET | No | Public information |
| `/protected/profile` | GET | Yes | Read authenticated profile |
| `/protected/dashboard` | GET | Yes | Protected dashboard example |

## Status codes

- `201` for successful signup
- `200` for successful login and protected reads
- `204` for successful logout
- `400` for missing auth input
- `401` for missing, invalid, or expired tokens

## Testing

Run the automated test suite with:

```bash
pytest
```

## GitHub and secrets

The repository ignores `.env` so Supabase credentials and local secrets are not committed to GitHub.
