# CampusStay

A Python web application for finding PGs and hostels near a college campus. Students can filter, save and compare accommodation; owners manage properties and vacancy confirmations; administrators review listings and student reports.

**Core stack:** Streamlit + FastAPI + SQLite. Supporting libraries: SQLModel, HTTPX, pwdlib/Argon2, PyJWT and Pillow.

## Run on Windows

Python **3.11 or newer** is required. From this folder:

```powershell
# First-time setup on a new computer
.\setup.bat

# Launch both services with fictional sample data
.\start.bat
```

The environment has already been installed on the computer where this project was created. You can launch directly with `start.bat`.

`requirements-lock.txt` records the complete tested environment, including development tools, for reproducible installation with `pip install -r requirements-lock.txt`.

- App: <http://localhost:8501>
- Interactive API documentation: <http://localhost:8000/docs>
- Stop: press **Ctrl+C** in the launcher window. It stops only the two child processes it started.
- Logs: `logs/api.log` and `logs/streamlit.log`.

You can also start it from PowerShell:

```powershell
.\.venv\Scripts\python.exe run.py --demo
```

If the default ports are occupied:

```powershell
.\.venv\Scripts\python.exe run.py --demo --api-port 8001 --ui-port 8502
```

The launcher checks ports, seeds demo data only when explicitly requested, starts the backend, waits for health checks, then starts Streamlit. Demo seeding is idempotent and does not overwrite edits on subsequent starts.

## Demo accounts

| Account | Email | Password |
|---|---|---|
| Student | `student@example.com` | `CampusDemo!2026` |
| Property owner | `owner@example.com` | `CampusDemo!2026` |
| Administrator | `admin@example.com` | `CampusDemo!2026` |

The Sign in page also has one-click demo account buttons when launched with `--demo`. All ten sample properties and three campuses are fictional. Sample property contact actions are disabled, and fallback room images are original illustrations rather than property photos.

Use this demo locally. Before accepting real users, use a separate empty database, create your own administrator and leave demo mode off. Starting without `--demo` disables the shortcuts but does **not** delete already seeded accounts or listings.

## A useful five-minute demonstration

1. **Explore as a visitor.** Choose Riverton College, adjust budget, sharing and facilities, then press Find my place. Monthly budget includes mandatory monthly extras.
2. **Compare places.** Add two or three listings and open Compare. Choose different room types to inspect monthly cost, refundable deposit and initial move-in estimate.
3. **Save a place.** Sign in as a student, save a listing, and open Saved places. Favourites persist in SQLite across browser sessions.
4. **Confirm vacancies.** Sign out, sign in as the owner, open Owner studio and confirm Maple Residency's vacancy. Its old confirmation becomes fresh without changing publication status.
5. **Submit a listing.** Add a property with one or more room options, then upload a photo from its editor. It stays private while pending review.
6. **Review it.** Sign in as admin and publish the new listing. It becomes searchable. Editing the listing or its photos returns it to review; merely editing its title never refreshes existing vacancy timestamps.
7. **Handle a report.** A student reports inaccurate information from a published listing's details page. The admin can hide it with a reason and resolve the report.

New real listings publish only the contact details the owner explicitly consents to share. Direct contact uses a WhatsApp link, and the location link opens Google Maps. Contact links do not make bookings or send messages automatically.

## Application behaviour

- **Discovery:** campus, literal name/neighbourhood search, inclusive budget, radius, accommodation audience, sharing, facilities, move-in date and vacancy filters; stable sorting and six results per page.
- **Room-level matching:** the same room must satisfy budget, sharing, move-in and vacancy requirements. An inexpensive full room cannot make an expensive vacant room match a cheap vacancy search.
- **Prices:** whole INR per person, stored as integers. Monthly total = rent + mandatory monthly charges. Move-in estimate = monthly total + refundable deposit + one-time fee. Usage-based or unspecified extras are described separately and excluded.
- **Freshness:** owner-reported vacancy confirmations become stale after seven days. The timestamp belongs to each room option and is independent of listing edits. This is not a real-time reservation system.
- **Distance:** Haversine straight-line distance between property and its associated campus. It does not indicate walking distance or journey time. A property is associated with one campus in this version.
- **Publication:** `pending → approved / hidden`; owner edits and photo changes return to `pending`. Vacancy confirmation leaves the status unchanged. Archiving removes a listing from discovery and previews.
- **Access control:** anonymous visitors see only approved listings and their photos. Owner/admin previews can see unpublished content. Each write checks account role and property ownership in FastAPI.
- **Uploads:** up to six JPEG/PNG/WebP files per listing, 5 MB and 20 megapixels per file. The backend checks decoded content, re-encodes JPEGs, strips source metadata and uses generated filenames.
- **Authentication:** Argon2 password hashes, signed one-hour JWTs, no public admin registration. Sign out clears the browser tab session; existing JWTs are not revoked server-side before expiry.
- **Reports and activity:** one report per account per property; admin resolution and owner/moderation actions are recorded in SQLite. Audit timestamps are UTC.

## Project layout

```text
backend/
  api.py           Routes, permissions and validation boundaries
  config.py        Environment and persistent local signing secret
  database.py      SQLite engine, foreign keys and WAL configuration
  models.py        Relational tables
  schemas.py       Validated request schemas
  security.py      Password hashing and token handling
  service.py       Cost, freshness, distance and presentation helpers
  seed.py          Idempotent fictional sample data
  manage.py        Administrator creation and explicit demo seeding
frontend/
  client.py        HTTP client and user-facing API errors
  editor.py        Shared owner listing form
  pages/           Explore, detail, saved, compare, owner, admin and account
  style.py         Streamlit visual styling
  ui.py            Shared cards, price formatting and room tables
assets/            Original room illustrations
tests/             API integration tests and Streamlit AppTest flows
docs/              Architecture and interview discussion notes
run.py             Local two-service launcher
streamlit_app.py   Streamlit navigation and application shell
```

The frontend reads and writes application data through HTTP; it never connects to SQLite. Per-user tokens, filters and temporary comparisons use Streamlit Session State. User data and tokens are not placed in global Streamlit caches.

## Work without demo data

Point `DATA_DIR` to a new empty folder. Do not remove an existing database to switch modes.

```powershell
$env:DATA_DIR = 'D:/webdev_proj/data-real'
.\.venv\Scripts\python.exe -m backend.manage create-admin
.\.venv\Scripts\python.exe run.py
```

The command prompts for admin name, email and password without displaying the password. Sign in as admin to add your real campus. Owners can then register and submit properties.

Optional settings are documented in `.env.example`. Copy it to `.env` if required. A signing secret is automatically generated in the selected data folder when `JWT_SECRET` is absent. Keep `.env`, databases, uploads and secret files out of source control.

To run the services manually, use two terminals in this folder:

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

```powershell
.\.venv\Scripts\python.exe -m streamlit run streamlit_app.py
```

## Validation

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check .
```

Tests use isolated temporary SQLite databases and do not modify your application data. UI tests exercise Streamlit against an in-process API, including student discovery, property detail/comparison and owner/admin sign-in. API tests cover authentication, unauthorised writes, publication visibility, cost calculations, room-level filter correctness, stale confirmations, persistence, favourites, moderation, reports and image handling.

## Extending the project

This version is designed for a small campus pilot and interview demonstrations. Before public deployment, add authentication rate limits, password reset/email verification, operational monitoring and a durable storage/backup plan. Put both services behind HTTPS, configure the backend URL and allow appropriate public hosting addresses. SQLite and uploaded photos must live on persistent storage.

The current discovery query filters rooms in SQL, then computes distance, groups matching rooms, sorts and paginates in Python. At larger scale, move that work to indexed database queries and spatial search. Introduce Alembic migrations before evolving a database containing real user data: `create_all` creates missing tables but does not migrate existing columns. A PostgreSQL migration needs a driver, schema migration and data validation; it is not just a URL edit.

See [architecture](docs/ARCHITECTURE.md) and [interview notes](docs/INTERVIEW_NOTES.md) for decisions you can explain and improvements you can implement yourself.
