# SocialCampus

SocialCampus is a university-focused social networking platform designed to help Yeditepe University students discover campus events, connect with other students, communicate, and participate in university clubs.

The application provides a privacy-focused environment where students can discover events based on their interests, manage event participation, and communicate with other students through real-time messaging.

## Features

- University student email domain validation
- JWT-based authentication
- Customizable user profiles and privacy settings
- Event creation, editing, and deletion
- Interest-based event matching
- Event discovery, search, and filtering
- Open and request-based event participation
- Age restrictions and event capacity management
- Privacy-focused event details
- Real-time group and direct messaging
- Ghost-block system
- User and club follow system
- University club accounts
- Admin approval and Official Club badges
- In-app notifications
- Guest browsing mode
- Responsive web interface

## Technology Stack

### Backend

- Python 3.12
- FastAPI
- Uvicorn
- SQLAlchemy (Async ORM)
- PostgreSQL
- Alembic
- Redis
- Celery
- Pydantic
- JWT Authentication
- Argon2 Password Hashing
- WebSocket
- Pytest

### Frontend

- Flutter Web
- Dart
- REST API Integration
- WebSocket Communication

### Development Tools

- Docker and Docker Compose
- Git and GitHub
- Visual Studio Code

## System Architecture

The application follows a client-server architecture.

- Flutter Web provides the user interface and communicates with the backend through REST APIs and WebSocket connections.
- FastAPI handles authentication, application logic, validation, and API requests.
- SQLAlchemy manages asynchronous database operations.
- PostgreSQL stores users, events, participation records, messages, clubs, and notifications.
- Alembic manages database schema migrations.
- Redis acts as the message broker and result backend for Celery.
- Celery processes notification-related background tasks.
- Docker Compose manages PostgreSQL and Redis services.

## Prerequisites

Install the following tools before setting up the project:

- [Python 3.12](https://www.python.org/downloads/)
- [Git](https://git-scm.com/downloads)
- [Docker Desktop](https://www.docker.com/products/docker-desktop/)
- [Flutter SDK](https://docs.flutter.dev/get-started/install)
- [Google Chrome](https://www.google.com/chrome/)
- [Visual Studio Code](https://code.visualstudio.com/) (recommended)

### Frontend SDK Version

The frontend was developed using the following versions:

- Flutter: 3.3.10
- Dart SDK: 2.18.6
- DevTools: 2.15.0

Using the same Flutter SDK version is recommended
to ensure compatibility and reproducible builds.

Newer Flutter versions may require additional
source code changes due to API differences.

Windows users may need to enable WSL 2 for Docker Desktop.

PostgreSQL and Redis do not need to be installed separately. Docker Compose manages these services automatically.

### Recommended VS Code Extensions

- Python
- Pylance
- Container Tools
- Flutter
- Dart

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

**macOS / Linux:**

```bash
cp .env.example .env
```

Generate a JWT secret key:

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

Configure the PostgreSQL password and JWT settings in the root `.env` file.

```dotenv
JWT_SECRET_KEY=your_generated_secret
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=60
```

Do not commit or share your `.env` file.

If you already have a configured `.env` file, do not overwrite it unnecessarily.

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

**macOS / Linux:**

```bash
python3.12 -m venv .venv
source .venv/bin/activate
```

The terminal should display `(.venv)` when the virtual environment is active.

### 5. Install Backend Dependencies

```bash
python -m pip install --upgrade pip
python -m pip install -r requirements-dev.txt
```

Verify dependency compatibility:

```bash
python -m pip check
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

### 7. Start the Backend

From the backend directory with the virtual environment activated:

```bash
python -m uvicorn app.main:app --reload
```

Available endpoints:

| URL | Description |
|---|---|
| http://localhost:8000 | Backend API |
| http://localhost:8000/docs | Swagger API documentation |
| http://localhost:8000/redoc | ReDoc API documentation |
| http://localhost:8000/health | API health endpoint |

### 8. Start the Celery Worker

Open a separate terminal, navigate to the `backend` directory, and activate the virtual environment.

**Windows (PowerShell):**

```powershell
python -m celery -A app.celery_app.celery_app worker --pool=solo -l info
```

**macOS / Linux:**

```bash
python -m celery -A app.celery_app.celery_app worker -l info
```

The worker processes background notification tasks using Redis.

Keep the worker running when testing notification-related features.

### 9. Start the Frontend

Open a separate terminal from the project root:

```bash
cd frontend
flutter pub get
```

Start the Flutter Web development server:

```bash
flutter run -d web-server --web-hostname 127.0.0.1 --web-port 5173 --web-renderer html
```

Open the following URL in your browser:

```text
http://127.0.0.1:5173
```

The frontend communicates with the backend running on port `8000`.

### Frontend Production Build

To create a release build:

```bash
flutter build web --web-renderer html --release
```

To serve the generated build locally from the frontend directory:

```bash
python -m http.server 5173 --bind 127.0.0.1 --directory build/web
```

## Project Structure

```text
SocialCampus/
├── backend/
│   ├── alembic/
│   │   ├── versions/
│   │   └── env.py
│   ├── app/
│   │   ├── models/
│   │   ├── routers/
│   │   ├── schemas/
│   │   ├── services/
│   │   ├── tasks/
│   │   ├── config.py
│   │   ├── database.py
│   │   ├── dependencies.py
│   │   ├── security.py
│   │   ├── celery_app.py
│   │   └── main.py
│   ├── tests/
│   ├── alembic.ini
│   ├── pytest.ini
│   ├── requirements.txt
│   └── requirements-dev.txt
├── frontend/
│   ├── lib/
│   │   ├── models/
│   │   ├── screens/
│   │   ├── services/
│   │   ├── state/
│   │   ├── theme/
│   │   ├── widgets/
│   │   └── main.dart
│   ├── test/
│   ├── web/
│   ├── pubspec.yaml
│   ├── pubspec.lock
│   └── README.md
├── .env.example
├── .gitignore
├── docker-compose.yml
└── README.md
```

## Authentication

Authentication uses JWT access tokens and Argon2 password hashing.

Registration is restricted to email addresses with the `@std.yeditepe.edu.tr` domain.

Email domain validation is case-insensitive. Email ownership verification is not implemented.

### Authentication Endpoints

| Method | Endpoint | Description |
|---|---|---|
| POST | `/auth/register` | Register a new student |
| POST | `/auth/login` | Authenticate and receive an access token |
| GET | `/auth/me` | Retrieve the authenticated user's information |

Protected REST API endpoints require the following HTTP header:

```http
Authorization: Bearer YOUR_ACCESS_TOKEN
```

## User Profiles

Users can manage their personal information and control their profile visibility.

### Profile Features

- Personal information management
- Department and year of study
- Birth date
- Biography
- Interests
- Profile photo URL
- Public and private profile settings
- Partial profile updates

### Privacy Rules

- Profiles are private by default.
- Public profiles are accessible to authenticated users, subject to blocking rules.
- Private profiles cannot be viewed by other users.
- Email addresses and birth dates are excluded from public profile responses.
- Password hashes are never included in profile responses.

### Profile Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/users/me/profile` | Retrieve the authenticated user's profile |
| PATCH | `/users/me/profile` | Update the authenticated user's profile |
| GET | `/users/{user_id}/profile` | Retrieve another user's visible profile |

## Event Management

Students can create, discover, update, and delete their own campus events.

Events support:

- Title and description
- Category and tags
- General campus area
- Exact location and optional coordinates
- Start and end date/time
- Maximum participant capacity
- Minimum and maximum age restrictions
- Open or request-based participation
- Optional club association

### Event Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/events` | List visible events |
| GET | `/events/{event_id}` | Retrieve an event |
| POST | `/events` | Create an event |
| PUT | `/events/{event_id}` | Update an event |
| DELETE | `/events/{event_id}` | Delete an event |

Only the event organizer can update or delete their event.

## Event Privacy

Event information is divided into public and private views.

### Public Event View

Guest users and users who are not approved participants can view:

- Event title
- Description
- Category and tags
- General campus area
- Event date
- Age restrictions
- Participant capacity
- Participation mode

### Private Event View

Only the event organizer and approved participants can access:

- Exact event location
- Exact start and end times
- Geographic coordinates

Private event details are excluded from public API responses.

The backend uses separate public and private response schemas to enforce these restrictions.

Leaving an event or losing approved participant status removes access to private event details.

## Event Discovery and Matching

The event feed recommends relevant events based on the user's profile interests and event tags.

The matching system compares normalized interests and event tags and calculates a matching score.

Matching results include:

- `match_score`
- `matched_tags`

Events can be filtered by:

- Search query
- Category
- Tags
- Date range
- Participation mode
- Past or upcoming events

Events can be sorted by relevance or date.

Age restrictions and ghost-block relationships are applied when discovering events for authenticated users.

### Discovery Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/events/feed` | Filtered event feed with interest-based matching |
| GET | `/feed` | Upcoming events |
| GET | `/search` | Search visible events |

The `/events/feed` endpoint supports the following query parameters:

| Parameter | Description |
|---|---|
| `q` | Search query |
| `category` | Event category |
| `tags` | Event tags |
| `date_from` | Start date filter |
| `date_to` | End date filter |
| `join_mode` | Open or request |
| `include_past` | Include past events |
| `sort` | Relevance or date |
| `limit` | Maximum number of results |
| `offset` | Pagination offset |

Event discovery does not search exact private locations.

## Event Participation

SocialCampus supports two participation modes.

### Open Events

Users can join directly if they meet the age requirements and the event has available capacity.

Their participation status becomes `approved`.

### Request-Based Events

Users must submit a participation request.

The request initially has a `pending` status. The event organizer can approve or reject it.

Possible participation statuses:

- `pending`
- `approved`
- `rejected`

Pending and rejected participants cannot access private event details or event group chats.

### Capacity and Eligibility Management

The backend validates participant capacity, age requirements, event status, and blocking relationships.

Database row locking is used during participation operations to prevent concurrent requests from exceeding event capacity.

### Participation Endpoints

| Method | Endpoint | Description |
|---|---|---|
| POST | `/events/{event_id}/join` | Join an event or submit a participation request |
| DELETE | `/events/{event_id}/leave` | Leave an event or cancel a pending request |
| GET | `/events/{event_id}/participants` | List visible participants |
| POST | `/events/{event_id}/participants/{user_id}/approve` | Approve a participation request |
| POST | `/events/{event_id}/participants/{user_id}/reject` | Reject a participation request |

Only the event organizer can approve or reject participation requests.

Organizers can filter participants by status. Other users receive a list of visible approved participants.

## Messaging

SocialCampus supports group messaging and direct messaging using REST APIs and WebSocket connections.

### Messaging Permissions

| Chat Type | Allowed Users |
|---|---|
| Event group chat | Event organizer and approved participants |
| Direct messaging | Users who share at least one common event as organizers or approved participants |

Unauthorized users cannot access messaging endpoints.

Messages are stored in the database, allowing users to retrieve their chat history.

### Messaging Endpoints

| Method | Endpoint | Description |
|---|---|---|
| POST | `/messages/direct/{user_id}` | Send a direct message |
| GET | `/messages/direct/{user_id}` | Retrieve direct message history |
| POST | `/messages/events/{event_id}` | Send an event group message |
| GET | `/messages/events/{event_id}` | Retrieve event group message history |

Message content must not be blank and has a maximum length of 2000 characters.

Message history supports pagination using `limit` and `before_id`.

### WebSocket Endpoints

| Endpoint | Description |
|---|---|
| `/ws/events/{event_id}` | Real-time event group chat |
| `/ws/direct/{user_id}` | Real-time direct messaging |

WebSocket connections require a valid JWT access token passed as a query parameter.

Example:

```text
ws://localhost:8000/ws/events/1?token=YOUR_ACCESS_TOKEN
```

Client message:

```json
{
  "content": "Hello!"
}
```

Messages sent through REST APIs can also be delivered to connected WebSocket clients.

Messaging permissions are enforced by the backend, including when participation or blocking relationships change.

## Ghost-Block System

The ghost-block system allows users to block other users silently.

Blocked users do not receive a blocking notification.

Blocking affects:

- Event visibility
- Profile visibility
- Direct messaging
- Event group messaging
- Follow relationships

Events and profiles belonging to blocked users are hidden according to the backend visibility rules.

Messages from a blocked user are not delivered to the blocker. Follow relationships between the users are removed.

### Blocking Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/blocks` | List blocked users |
| POST | `/blocks/{user_id}` | Block a user |
| DELETE | `/blocks/{user_id}` | Unblock a user |

## University Clubs

SocialCampus allows student representatives to register university clubs.

Club applications initially have a `pending` status and require admin approval.

Possible club statuses:

- `pending`
- `approved`
- `rejected`

Approved clubs can appear in the club directory, receive followers, and publish club events.

### Club Endpoints

| Method | Endpoint | Description |
|---|---|---|
| POST | `/clubs/register` | Register a club owner account and submit an application |
| POST | `/clubs` | Submit a club application using an existing account |
| GET | `/clubs` | List approved clubs |
| GET | `/clubs/me` | List clubs owned by the current user |
| GET | `/clubs/following` | List followed clubs |
| GET | `/clubs/{club_id}` | Retrieve club details |
| PATCH | `/clubs/{club_id}` | Update club information |
| POST | `/clubs/{club_id}/events` | Create an event on behalf of an approved club |
| GET | `/clubs/{club_id}/events` | List club events |

## Admin Panel

Administrators can review club applications and manage Official Club badges.

Admin endpoints require an authenticated user with `is_admin = true`.

### Admin Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/admin/clubs` | List club applications |
| POST | `/admin/clubs/{club_id}/approve` | Approve a club application |
| POST | `/admin/clubs/{club_id}/reject` | Reject a club application |
| PATCH | `/admin/clubs/{club_id}/official` | Grant or revoke the Official Club badge |

### Local Admin Setup

For development purposes, first register a local admin account.

Using the default PostgreSQL configuration, promote the account:

```bash
docker exec socialcampus-postgres psql -U socialcampus -d socialcampus_db -c "UPDATE users SET is_admin = true WHERE email = 'admin@std.yeditepe.edu.tr';"
```

Adjust the PostgreSQL username, database name, and email address if your local configuration is different.

## Follow System

Users can follow other students and approved university clubs.

Followers can receive notifications about newly published events.

### Follow Endpoints

| Method | Endpoint | Description |
|---|---|---|
| POST | `/users/{user_id}/follow` | Follow a user |
| DELETE | `/users/{user_id}/follow` | Unfollow a user |
| GET | `/users/{user_id}/followers` | List a user's followers |
| GET | `/users/me/following` | List followed users |
| POST | `/clubs/{club_id}/follow` | Follow a club |
| DELETE | `/clubs/{club_id}/follow` | Unfollow a club |
| GET | `/clubs/{club_id}/followers` | List club followers |

## Notifications

SocialCampus provides in-app notifications for:

- New events published by followed users or clubs
- New participation requests
- Participation approval or rejection
- Club application approval or rejection
- New followers

Celery handles background notification processing through Redis.

Notification rules account for ghost-block relationships.

### Notification Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/notifications` | List notifications |
| GET | `/notifications/unread-count` | Retrieve the unread notification count |
| PATCH | `/notifications/{notification_id}/read` | Mark a notification as read |
| POST | `/notifications/read-all` | Mark all notifications as read |
| DELETE | `/notifications/{notification_id}` | Delete a notification |

### Celery Background Tasks

| Task | Description |
|---|---|
| `notifications.notify_followers_new_event` | Notify followers about new events |
| `notifications.notify_club_status` | Notify club owners about application status |
| `notifications.notify_participation` | Notify users about participation updates |
| `notifications.notify_new_follower` | Notify users or clubs about new followers |

## Frontend Integration

The Flutter Web frontend communicates with the FastAPI backend using REST APIs and WebSocket connections.

### Application Screens

- Authentication
- Event discovery
- Event details
- Event creation and editing
- University clubs
- Messaging
- Notifications
- User profile
- Admin panel

### CORS Configuration

The backend allows requests from the following development origins:

- `http://localhost:5173`
- `http://127.0.0.1:5173`

Allowed origins can be configured through the `CORS_ORIGINS` environment variable.

The local frontend configuration expects port `5173` and a backend running on port `8000`.

## Automated Testing

The backend includes unit, integration, concurrency, privacy, and WebSocket tests.

Tests cover:

- Application infrastructure
- Database and Redis connectivity
- Authentication and password security
- User profiles
- Event management
- Event discovery and matching
- Event privacy
- Participation and capacity management
- Concurrent participation requests
- Direct and group messaging
- WebSocket communication and membership permissions
- Ghost-block rules
- Club management
- Admin approval
- Notifications and Celery tasks
- CORS configuration

### Running Backend Tests

Make sure PostgreSQL and Redis are running and database migrations are up to date.

From the backend directory with the virtual environment activated:

```bash
alembic upgrade head
python -m pytest -v
```

For a shorter test summary:

```bash
python -m pytest -q
```

Run tests only against a local development or dedicated test database.

### Running Frontend Checks

From the frontend directory:

```bash
flutter analyze
flutter test
```

### API Documentation

Interactive API documentation is automatically generated by FastAPI.

Swagger UI:

```text
http://localhost:8000/docs
```

ReDoc:

```text
http://localhost:8000/redoc
```

## Current Limitations

- Student email domain validation does not verify email ownership.
- Profile photos and club logos are stored as URLs rather than uploaded files.
- Pending or rejected event participation status may not be restored correctly when the event details screen is reopened.
- The application is configured for local development and demonstration. A public deployment requires additional configuration.
- Local demo account shortcuts require the corresponding accounts to exist in the database.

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
```

During development:

```bash
git status
git add <changed-files>
git commit -m "Describe your changes"
git push -u origin feature/your-feature
```

After completing a feature:

1. Push the feature branch to GitHub.
2. Create a pull request targeting the main branch.
3. Review the changes and run the required tests.
4. Merge the pull request after approval.
5. Preserve feature branches to maintain individual contribution history.

## Project Information

SocialCampus was developed as a group project for the COMP303 course at Yeditepe University.

The project demonstrates backend and frontend development, database management, REST API design, authentication, real-time communication, privacy controls, asynchronous background processing, and collaborative software development.