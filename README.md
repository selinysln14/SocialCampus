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

PostgreSQL and Redis do not need to be installed separately. Docker Compose manages these services automatically.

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


## Clubs & Notifications

Club accounts, admin approval workflow, the Official Club badge, follow/unfollow, Open vs. Request event participation modes, in-app notifications, and Celery background tasks.

### Database Migration

From the backend directory:

```bash
alembic upgrade head
```

This adds `clubs`, `club_follows`, `user_follows`, `notifications`, plus `users.is_admin`, `events.club_id`, and `events.join_mode`.

### Starting the Celery Worker

Celery uses Redis (`REDIS_URL` / `CELERY_BROKER_URL`) as its broker and result backend. Start the worker from the `backend` directory in a separate terminal:

**Windows:**

```powershell
python -m celery -A app.celery_app.celery_app worker --pool=solo -l info
```

**macOS / Linux:**

```bash
python -m celery -A app.celery_app.celery_app worker -l info
```

Registered background tasks:

| Task Name | Purpose |
|---|---|
| `notifications.notify_followers_new_event` | Fans out `new_event` notifications to club and organizer followers |
| `notifications.notify_club_status` | Notifies club owner when an admin approves or rejects their club |
| `notifications.notify_participation` | Sends `participation_request`, `participation_approved`, and `participation_rejected` notifications |
| `notifications.notify_new_follower` | Notifies a club owner or user of a new follower |

All tasks exclude ghost-blocked relationships and `notify_followers_new_event` is idempotent across retries.

### Club Accounts & Admin Approval

Clubs start in `pending` status with `is_official = false` (`badge = null`). Only `approved` clubs appear in public listings, can be followed, and can publish club events.

| Method | Endpoint | Auth | Description |
|---|---|---|---|
| POST | `/clubs/register` | Public | Register a dedicated club owner account (`@yeditepe.edu.tr`) and submit a `pending` club application |
| POST | `/clubs` | Bearer | Submit a `pending` club application using an existing user account |
| GET | `/clubs` | Optional | List approved clubs (`category`, `official_only` filters) |
| GET | `/clubs/me` | Bearer | List clubs owned by the current user (including `pending` and `rejected`) |
| GET | `/clubs/following` | Bearer | List approved clubs followed by the current user |
| GET | `/clubs/{club_id}` | Optional | Club details, `badge` (`"Official Club"` or `null`), `followers_count`, and `is_following` |
| PATCH | `/clubs/{club_id}` | Bearer | Update club details (owner or admin) |
| POST | `/clubs/{club_id}/events` | Bearer | Create an event as an approved club and notify club followers |
| GET | `/clubs/{club_id}/events` | Optional | List events published by a club |

#### Admin Club Review & Official Club Badge

Requires an admin user (`users.is_admin = true`).

| Method | Endpoint | Description |
|---|---|---|
| GET | `/admin/clubs` | List club applications (`?status=pending\|approved\|rejected`) |
| POST | `/admin/clubs/{club_id}/approve` | Approve a club and grant the `"Official Club"` badge by default (`{"grant_official_badge": true}`) |
| POST | `/admin/clubs/{club_id}/reject` | Reject a club application and clear its official badge |
| PATCH | `/admin/clubs/{club_id}/official` | Grant or revoke the `"Official Club"` badge (`{"is_official": true\|false}`) |

To promote a local user to admin during development:

```bash
docker exec socialcampus-postgres psql -U socialcampus -d socialcampus_db -c "UPDATE users SET is_admin = true WHERE email = 'admin@yeditepe.edu.tr';"
```

### Follow / Unfollow

| Method | Endpoint | Description |
|---|---|---|
| POST | `/clubs/{club_id}/follow` | Follow an approved club (idempotent) |
| DELETE | `/clubs/{club_id}/follow` | Unfollow a club (idempotent) |
| GET | `/clubs/{club_id}/followers` | List a club's followers |
| POST | `/users/{user_id}/follow` | Follow another user (idempotent) |
| DELETE | `/users/{user_id}/follow` | Unfollow a user (idempotent) |
| GET | `/users/{user_id}/followers` | List a user's followers |
| GET | `/users/me/following` | List users followed by the current user |

Blocking a user automatically removes follow relationships in both directions.

### Open vs. Request Event Mode

Events include `join_mode` (`"open"` by default, or `"request"`) and an optional `club_id`:

- **`"open"` mode:** `POST /events/{event_id}/join` immediately sets participation status to `approved` (up to `capacity`), unlocking event group chat right away.
- **`"request"` mode:** `POST /events/{event_id}/join` creates a `pending` request and notifies the organizer. Event chat remains locked (`403`) until the organizer approves the request.

| Method | Endpoint | Description |
|---|---|---|
| POST | `/events/{event_id}/join` | Join an `open` event or submit a request for a `request` event |
| DELETE | `/events/{event_id}/leave` | Leave an event or cancel a pending request |
| GET | `/events/{event_id}/participants` | List participants (organizer may filter `?status=pending\|approved\|rejected`) |
| POST | `/events/{event_id}/participants/{user_id}/approve` | Approve a pending request (organizer only, enforces `capacity`) |
| POST | `/events/{event_id}/participants/{user_id}/reject` | Reject a participation request (organizer only) |

### In-App Notifications

All endpoints require `Authorization: Bearer <token>`.

| Method | Endpoint | Description |
|---|---|---|
| GET | `/notifications` | List notifications newest first (`unread_only`, `limit`, `offset`) |
| GET | `/notifications/unread-count` | Return `{"unread_count": <int>}` |
| PATCH | `/notifications/{notification_id}/read` | Mark one notification as read |
| POST | `/notifications/read-all` | Mark all unread notifications as read |
| DELETE | `/notifications/{notification_id}` | Delete a notification |

### Running the Clubs & Notifications Tests

```bash
python -m pytest tests/test_clubs_notifications_unit.py tests/test_clubs_integration.py tests/test_notifications_and_celery.py -v
```

## Frontend Integration

The React frontend communicates with the FastAPI backend through the REST API.

- Backend URL: `http://localhost:8000`
- Frontend URL: `http://localhost:5173`
- API documentation: `http://localhost:8000/docs`

### CORS Configuration

The backend allows requests from the following development origins by default:

- `http://localhost:5173`
- `http://127.0.0.1:5173`

Allowed origins can be configured through the `CORS_ORIGINS` environment variable.

### Authentication

Protected API endpoints require a JWT access token in the request header:

```http
Authorization: Bearer <access_token>
```

### Event Feed

Use `GET /events/feed` for event discovery, searching, filtering and interest-based matching.

### Running Backend Tests

From the backend directory:

```bash
python -m pytest -q
```
