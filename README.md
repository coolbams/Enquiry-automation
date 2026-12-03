# Enquiry Automation

A fast, production-ready enquiry intake and auto-responder service built with **FastAPI**, **SQLAlchemy**, and the **Brevo Transactional Email API**, featuring multi-layered spam defense and automated CI testing.

---

## ✨ Features

- **Responsive Material 3 UI**: React + TypeScript + Vite frontend (`frontend/`) built with Google Material Design 3 tokens and served directly by FastAPI from `frontend/dist`.
- **Instant Response with Background Tasks**: Enquiries are saved immediately, while confirmation emails are dispatched asynchronously in the background via FastAPI's `BackgroundTasks`.
- **Multi-Layered Spam Protection**:
  - **Honeypot Trap**: Invisible field traps automated scrapers and logs `bot_blocked` with zero enquiry writes or email dispatches.
  - **Database Cooldown**: Case-insensitive 5-minute cooldown query prevents repeat confirmation emails if the same email address submits multiple messages in quick succession.
  - **Per-IP Rate Limiting**: Sliding-window limiter (`5 req/min`) protects `/enquiries` and `/api/admin/login`.
- **SQLAlchemy & SQLite**: Lightweight relational storage for incoming enquiries and audit logs with indexed columns, UTC timestamps, and UUID primary keys.
- **Automated Test Suite**: Full `pytest` integration using in-memory SQLite and mocked email calls to ensure reliable test runs without consuming external API credits.
- **CI/CD with GitHub Actions**: Automated pipeline running Python `pytest` and frontend TypeScript build + ESLint checks on every push.

---

## 🛠️ Tech Stack

- **Frontend**: React 19, TypeScript, Vite (Material Design 3)
- **Runtime & Package Manager**: Python `>=3.14`, [`uv`](https://github.com/astral-sh/uv)
- **Backend Framework**: [FastAPI](https://fastapi.tiangolo.com/)
- **Database & ORM**: SQLite, [SQLAlchemy 2.0](https://www.sqlalchemy.org/)
- **Email Service**: [Brevo Transactional Email API v3](https://developers.brevo.com/) via `httpx` (with `console` dry-run mode)
- **Testing**: `pytest`, `httpx` (`TestClient`)
- **CI/CD**: GitHub Actions

---

## 📁 Project Structure

```
enquiry-automation/
├── .github/
│   └── workflows/
│       └── ci.yml               # GitHub Actions CI pipeline (backend + frontend)
├── frontend/
│   ├── src/
│   │   ├── components/Icons.tsx # Inline Material SVG icons
│   │   ├── pages/               # ContactPage, LoginPage, AdminDashboardPage
│   │   ├── api.ts               # Cookie-aware fetch client
│   │   ├── router.ts            # Lightweight History API router
│   │   ├── types.ts             # Shared TypeScript interfaces
│   │   ├── index.css            # Material 3 design tokens & responsive layout
│   │   └── App.tsx
│   ├── index.html
│   ├── package.json
│   └── vite.config.ts           # Dev proxy (/enquiries, /api -> FastAPI :8000)
├── src/
│   └── enquiry_automation/
│       ├── apis/
│       │   └── brevo_email.py   # Brevo API & console email delivery integration
│       ├── database/
│       │   ├── connection.py    # Database engine (DATABASE_URL) and session dependency
│       │   ├── crud.py          # Database operations and query helpers
│       │   └── models.py        # SQLAlchemy Enquiry & EnquiryLog models
│       ├── schemas.py           # Pydantic request & response models
│       └── main.py              # FastAPI app, auth, rate limiter, SPA serving
├── tests/
│   ├── conftest.py              # In-memory SQLite fixtures & test overrides
│   ├── test_admin.py            # Admin auth, tokens, pagination & rate-limit tests
│   ├── test_email_service.py    # Brevo & console email service unit tests
│   └── test_enquiries.py        # Enquiry, honeypot, validation & cooldown tests
├── .env.example                 # Example environment variables
├── pyproject.toml               # Project metadata & dependencies
├── uv.lock                      # Locked dependency tree
└── README.md
```

---

## 🚀 Getting Started

### 1. Prerequisites

Make sure you have [uv](https://docs.astral.sh/uv/) installed:
```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

### 2. Clone the Repository

```bash
git clone https://github.com/coolbams/Enquiry-automation.git
cd Enquiry-automation
```

### 3. Environment Variables

Create a `.env` file in the root directory (see `.env.example`):
```bash
EMAIL_PROVIDER=brevo # or "console" for local dummy-email testing
BREVO_API_KEY=xkeysib-your-brevo-api-key-here
BREVO_SENDER_EMAIL=your-verified-sender@example.com
BREVO_SENDER_NAME=Northstar
```

### 4. Install Dependencies & Build Frontend

Install Python dependencies with `uv`, and build the React frontend:
```bash
uv sync
npm --prefix frontend install
npm --prefix frontend run build
```

### 5. Run the Server

Start the FastAPI server (serves both the API and built `frontend/dist`):
```bash
uv run fastapi dev src/enquiry_automation/main.py
```
For frontend hot-reloading during UI work, also run Vite in a second terminal (`http://localhost:5173`):
```bash
npm --prefix frontend run dev
```

The app will be available at:
- **Webpage**: [http://localhost:8000](http://localhost:8000) (or [http://localhost:5173](http://localhost:5173) during Vite dev)
- **Interactive API Docs (Swagger)**: [http://localhost:8000/docs](http://localhost:8000/docs)

---

## 🔐 Demo Admin Access

To inspect enquiry telemetry, email delivery status, and blocked-bot logs in the admin dashboard (`/login` → `/admin`):

- **Username**: `northadmin`
- **Password**: `northstar2026`

> **Demo Notice**: This is a public portfolio demo with a read-only admin dashboard. Please do not submit sensitive or confidential personal information into the contact form, as enquiries are visible to demo reviewers.

---

## 🧪 Running Tests

The test suite runs against an isolated, in-memory SQLite database and mocks the Brevo email API so no live emails are sent:

```bash
uv run pytest
```

---

## 📡 API Endpoints

### `GET /`
Serves the contact form HTML.

### `POST /enquiries`
Accepts a new enquiry submission.

#### Request Body
```json
{
  "name": "Jane Doe",
  "email": "jane@example.com",
  "message": "We would like to discuss a project with your team.",
  "website": null
}
```

> **Note**: `website` is the hidden honeypot field. Legitimate users submit `null` or empty string. If filled, the request is silently dropped without saving to the database.

#### Response (`200 OK`)
```json
{
  "message": "Enquiry received successfully"
}
```

---

## 🛡️ Anti-Spam Architecture

```mermaid
flowchart TD
    A["User submits enquiry"] --> B{"Honeypot filled?<br/>(website != null)"}
    B -- Yes (Bot) --> C["Log warning & return 200 OK<br/>(No DB save, No email)"]
    B -- No (Human) --> D["Save Enquiry to SQLite"]
    D --> E{"Submitted in last 5 minutes?"}
    E -- Yes --> F["Skip email dispatch<br/>(Cooldown active)"]
    E -- No --> G["Enqueue send_email in BackgroundTasks"]
    G --> H["Deliver confirmation email via Brevo"]
```

---

## 👤 Author

- **Sam** ([@coolbams](https://github.com/coolbams)) - *oyerindesamuel207@gmail.com*
