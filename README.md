# SocialCampus
SocialCampus is a university-focused social networking platform designed to help students discover campus events, connect with other students, communicate and participate in university clubs.

## Technology Stack

### Backend

- Python 3.12
- FastAPI
- Uvicorn
- SQLAlchemy (Async ORM)
- PostgreSQL
- Alembic
- Redis
- Pydantic
- Mailpit
- Pytest

### Frontend (Planned)

- Flutter
- Dart

### Development Tools

- Docker and Docker Compose
- Git and GitHub
- Visual Studio Code

## Prerequisites

Install the following tools before setting up the project:

- [Python 3.12](https://www.python.org/downloads/)
- [Git](https://git-scm.com/downloads)
- [Docker Desktop](https://www.docker.com/products/docker-desktop/)
- [Visual Studio Code](https://code.visualstudio.com/) (recommended)

For frontend development:

- [Flutter SDK](https://docs.flutter.dev/get-started/install)
- [Google Chrome](https://www.google.com/chrome/)

Windows users may need to enable WSL 2 for Docker Desktop.

PostgreSQL, Redis and Mailpit do not need to be installed separately. Docker Compose manages these services automatically.

## Recommended VS Code Extensions

- Python — Microsoft
- Pylance — Microsoft
- Container Tools — Microsoft
- Flutter — Dart Code
- Dart — Dart Code

## Getting Started

### 1. Clone the Repository

Copy the repository URL from GitHub and run:

```bash
git clone <repository-url>
cd SocialCampus
```

If you have already cloned the repository:

```bash
git switch main
git pull origin main
```

### 2. Configure Environment Variables

From the project root, create a local `.env` file.

**Windows (PowerShell):**

```powershell
Copy-Item .env.example .env
```

**macOS:**

```bash
cp .env.example .env
```

Set your local PostgreSQL password in the `.env` file before starting Docker for the first time.

Do not commit or share your `.env` file. If you already have a local `.env`, do not overwrite it unnecessarily.

### 3. Start Infrastructure Services

Open Docker Desktop and wait until the Docker engine is running.

From the project root:

```bash
docker compose up -d
docker compose ps
```

The following services should be running:

| Service | Port |
|---|---|
| PostgreSQL | 5432 |
| Redis | 6379 |
| Mailpit SMTP | 1025 |
| Mailpit Web UI | 8025 |

### 4. Create a Python Virtual Environment

Navigate to the backend directory:

```bash
cd backend
```

**Windows (PowerShell):**

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**macOS:**

```bash
python3.12 -m venv .venv
source .venv/bin/activate
```

The terminal should display `(.venv)` when the virtual environment is active.

### 5. Install Dependencies

```bash
python -m pip install --upgrade pip
python -m pip install -r requirements-dev.txt
```

Verify dependency compatibility:

```bash
python -m pip check
```

Expected result:

```text
No broken requirements found.
```

### 6. Apply Database Migrations

From the backend directory:

```bash
alembic upgrade head
```

Verify the migration:

```bash
alembic current
alembic check
```

### 7. Run Automated Tests

Ensure that the Docker services are running.

```bash
python -m pytest -v
```

The initial infrastructure includes six automated tests covering configuration, PostgreSQL connectivity and Redis connectivity.

Expected result at this stage:

```text
6 passed
```

### 8. Start the Backend

```bash
python -m uvicorn app.main:app --reload
```

Available endpoints:

| URL | Description |
|---|---|
| http://localhost:8000 | Backend API |
| http://localhost:8000/docs | Swagger API documentation |
| http://localhost:8000/redoc | ReDoc API documentation |
| http://localhost:8000/health | Health endpoint |
| http://localhost:8025 | Mailpit email inbox |

Press Ctrl+C to stop the backend server.

## Current Project Structure

```text
SocialCampus/
├── backend/
│   ├── alembic/
│   │   ├── versions/
│   │   └── env.py
│   ├── app/
│   │   ├── models/
│   │   │   ├── __init__.py
│   │   │   ├── base.py
│   │   │   └── user.py
│   │   ├── __init__.py
│   │   ├── config.py
│   │   ├── database.py
│   │   └── main.py
│   ├── tests/
│   │   ├── test_config.py
│   │   ├── test_database.py
│   │   └── test_redis.py
│   ├── alembic.ini
│   ├── pytest.ini
│   ├── requirements.txt
│   └── requirements-dev.txt
├── .env.example
├── .gitignore
├── docker-compose.yml
└── README.md
```

## Development Workflow

All team members must work on their own feature branches.

Before creating a new branch:

```bash
git switch main
git pull origin main
```

Create a feature branch:

```bash
git switch -c feature/your-feature
git push -u origin feature/your-feature
```

During development:

```bash
git status
git add <changed-files>
git commit -m "Describe your changes"
git push
```

## Authentication Setup

Authentication uses JWT access tokens and Argon2 password hashing.

After pulling the latest changes, install the updated dependencies from the backend directory:

```bash
python -m pip install -r requirements-dev.txt
```

Generate a local JWT secret key:

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

Add the following variables to the root `.env` file:

```dotenv
JWT_SECRET_KEY=your_generated_secret
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=60
```

Never commit your `.env` file or share your secret key.

### Authentication Endpoints

| Method | Endpoint | Description |
|---|---|---|
| POST | `/auth/register` | Register a new user |
| POST | `/auth/login` | Authenticate and receive an access token |
| GET | `/auth/me` | Retrieve the authenticated user's information |

Protected endpoints require the following HTTP header:

```http
Authorization: Bearer YOUR_ACCESS_TOKEN
```

### Using Authentication in Other Modules

To access the authenticated user in a protected endpoint:

```python
from fastapi import Depends
from app.dependencies import get_current_user
from app.models.user import User
```

Use the following dependency in your endpoint:

```python
current_user: User = Depends(get_current_user)
```

### Running Tests

Ensure the local Docker containers are running and database migrations are up to date.

From the backend directory:

```bash
alembic upgrade head
python -m pytest -v
```

Authentication integration tests use database transactions and roll back test records after execution. Run these tests only against the local development database.

### University Email Restriction

Registration is restricted to email addresses with the `@yeditepe.edu.tr` domain.

Email ownership verification is not implemented yet.
Domain validation does not verify that the user owns the provided email address.

## User Profile

Users can manage their personal profiles and control their profile visibility.

### Profile Features

- Personal information management
- Department and year of study
- Birth date
- Biography
- Interests
- Profile photo URL
- Public and private profile visibility
- Partial profile updates

### Profile Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/users/me/profile` | Retrieve the authenticated user's profile |
| PATCH | `/users/me/profile` | Update the authenticated user's profile |
| GET | `/users/{user_id}/profile` | Retrieve another user's visible profile |

All profile endpoints require JWT authentication.

### Privacy Rules

- Profiles are private by default.
- Public profiles are accessible to authenticated users.
- Private profiles cannot be viewed by other users.
- Email addresses and birth dates are excluded from public profile responses.
- Password hashes are never exposed.

### Database Migration

After pulling the latest changes, run the following command from the backend directory:

```bash
alembic upgrade head
```

### Current Limitations

Profile photos are stored as URLs. Direct image uploads are not implemented yet.


## Messaging & Safety

Direct messaging, event group chat, WebSocket delivery and the ghost-block system.

### Database Migration

After pulling the latest changes, run from the backend directory:

```bash
alembic upgrade head
```

This adds `direct_messages`, `event_messages`, `user_blocks` and `event_participants`.

> **Note:** `event_participants` (status: `pending`, `approved`, `rejected`) is the minimal table the chat
> permission rules read. Only `approved` rows grant chat access. The endpoints that create/approve
> participation requests are not part of this module; if the participation feature already has its own
> table, point `app/services/messaging.py` (`is_event_member`, `_member_event_ids`) at it.

### Who can chat

| Chat | Allowed users |
|---|---|
| Event group chat | The event organizer and participants whose participation is `approved` |
| Direct message | Two users who are both members (organizer or `approved`) of at least one common event |

Pending/rejected participants and strangers receive `403`.

### Messaging Endpoints

All endpoints require `Authorization: Bearer <token>`.

| Method | Endpoint | Description |
|---|---|---|
| POST | `/messages/direct/{user_id}` | Send a direct message. Body: `{"content": "..."}` |
| GET | `/messages/direct/{user_id}` | Direct message history with a user |
| POST | `/messages/events/{event_id}` | Send a message to the event group chat |
| GET | `/messages/events/{event_id}` | Event chat history |

- `content` is trimmed, must not be blank and has a maximum of 2000 characters.
- History is returned oldest first. Query parameters: `limit` (1-100, default 50) and `before_id` (return messages older than this id, used for paging back).
- Messages sent over REST are also pushed to connected WebSocket clients.

### WebSocket Endpoints

Browsers cannot send an `Authorization` header on WebSockets, so the access token is passed as a query parameter.

| Endpoint | Description |
|---|---|
| `ws://localhost:8000/ws/events/{event_id}?token=<access_token>` | Live event group chat |
| `ws://localhost:8000/ws/direct/{user_id}?token=<access_token>` | Live one-to-one chat |

The connection is closed with code `1008` when the token is missing/invalid, the user may not chat in that room, or the target does not exist.

Client to server:

```json
{"content": "hello"}
```

Server to client:

```json
{"type": "event_message", "message": {"id": 1, "event_id": 3, "sender_id": 7, "content": "hello", "created_at": "..."}}
{"type": "direct_message", "message": {"id": 1, "sender_id": 7, "recipient_id": 9, "content": "hello", "created_at": "..."}}
{"type": "error", "detail": "Invalid message payload."}
```

An `error` frame does not close the connection. Tokens in URLs can appear in server logs, so use `wss://` and short-lived tokens in production.

### Ghost-Block

Blocking is silent: the blocked user is never notified and nothing in the API reveals the block.

| Method | Endpoint | Description |
|---|---|---|
| GET | `/blocks` | List users you blocked |
| POST | `/blocks/{user_id}` | Block a user (idempotent) |
| DELETE | `/blocks/{user_id}` | Unblock a user (idempotent) |

Effects, in both directions between blocker and blocked user:

- **Events:** each hides the other's events from `GET /events` (when authenticated), `GET /events/{id}` (returns `404`), `/feed` and `/search`. Anonymous `GET /events` is unchanged.
- **Profiles:** `GET /users/{id}/profile` returns `404`.
- **Direct messages:** a blocked user can still send; they get a normal `201` and see the message in their own history, but the blocker never receives it (also not after unblocking). The blocker cannot send to, or read the conversation with, a user they blocked (`403`).
- **Event chat:** messages from the other party are hidden from history and are not pushed over WebSocket.

### Feed and Search

| Method | Endpoint | Description |
|---|---|---|
| GET | `/feed` | Upcoming events, soonest first. Parameters: `limit`, `offset` |
| GET | `/search` | Search by title, description or tag. Parameters: `q` (required), `category`, `limit`, `offset` |

Both require authentication and apply `visible_events_for`.

### `visible_events_for(user)`

```python
from app.services.visibility import visible_events_for

stmt = visible_events_for(current_user)          # SQLAlchemy Select of Event
stmt = stmt.where(Event.category == "Sports")    # refine, order, paginate
result = await db.execute(stmt)
```

Returns a `Select` (not a list), so any feed or search code can keep composing filters on top of it.

### Running the Messaging Tests

```bash
python -m pytest tests/test_messaging_unit.py tests/test_messaging_integration.py tests/test_blocking_integration.py tests/test_messaging_ws.py -v
```

The REST tests roll back their data. `tests/test_messaging_ws.py` must commit real rows (the WebSocket test client runs in its own event loop), so it deletes the users and events it creates when it finishes. Run the tests only against the local development database.
