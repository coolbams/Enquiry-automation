import hashlib
import hmac
import logging
import math
import os
import secrets
import time
import uuid
from collections import deque
from datetime import UTC, datetime
from pathlib import Path

from fastapi import (
    BackgroundTasks,
    Depends,
    FastAPI,
    HTTPException,
    Query,
    Request,
    status,
)
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session

from .apis.brevo_email import send_email
from .database import crud
from .database.connection import Base, SessionLocal, engine, get_db
from .schemas import (
    AdminLoginRequest,
    AdminStatsResponse,
    EnquiryDetailsResponse,
    EnquiryLogResponse,
    EnquiryRequest,
    EnquiryResponse,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

APP_ENV = os.getenv("APP_ENV", "development").strip().lower()
DEBUG = os.getenv("DEBUG", "false").strip().lower() == "true"
SESSION_TTL_SECONDS = 3600 * 24
_INSECURE_DEFAULTS = {
    "",
    "admin123",
    "change-me",
    "change-me-to-a-long-random-secret",
}

FRONTEND_DIST = Path(
    os.getenv(
        "FRONTEND_DIST",
        str(Path(__file__).resolve().parents[2] / "frontend" / "dist"),
    )
)

Base.metadata.create_all(bind=engine)

app = FastAPI(
    debug=DEBUG,
    title="Enquiry Automation API",
    version="1.0.0",
    description="API for automating enquiry processes.",
)
if (FRONTEND_DIST / "assets").is_dir():
    app.mount(
        "/assets",
        StaticFiles(directory=FRONTEND_DIST / "assets"),
        name="assets",
    )


@app.middleware("http")
async def add_admin_no_store_headers(request: Request, call_next):
    """Prevent browsers and proxies from caching admin auth or telemetry responses."""
    response = await call_next(request)
    if request.url.path.startswith("/api/admin") and "cache-control" not in response.headers:
        response.headers["Cache-Control"] = "no-store"
    return response


def _serve_spa() -> FileResponse:
    """Serve the built React SPA entrypoint, or 503 if not built yet."""
    index_file = FRONTEND_DIST / "index.html"
    if not index_file.is_file():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Frontend build not found. Run 'npm --prefix frontend run build'.",
        )
    return FileResponse(index_file)

security = HTTPBasic(auto_error=False)

def _validate_production_config(
    app_env: str, admin_password: str, secret_key: str
) -> None:
    """Refuse to start in production with missing or placeholder secrets."""
    if app_env != "production":
        return
    if admin_password.strip() in _INSECURE_DEFAULTS:
        raise RuntimeError(
            "ADMIN_PASSWORD must be set to a strong value when APP_ENV=production"
        )
    if secret_key.strip() in _INSECURE_DEFAULTS:
        raise RuntimeError(
            "SECRET_KEY must be set to a strong random value when APP_ENV=production"
        )


ADMIN_USERNAME = os.getenv("ADMIN_USERNAME", "admin")
_raw_admin_password = os.getenv("ADMIN_PASSWORD", "")
_raw_secret_key = os.getenv("SECRET_KEY", "")
_validate_production_config(APP_ENV, _raw_admin_password, _raw_secret_key)
ADMIN_PASSWORD = _raw_admin_password or "admin123"
SECRET_KEY = _raw_secret_key or secrets.token_hex(32)


def create_session_token(
    username: str, ttl_seconds: int = SESSION_TTL_SECONDS
) -> str:
    """Create a signed tamper-proof session token with server-side expiry."""
    expires_at = int(time.time()) + ttl_seconds
    payload = f"{username}:{expires_at}"
    signature = hmac.new(
        SECRET_KEY.encode(), payload.encode(), hashlib.sha256
    ).hexdigest()
    return f"{payload}:{signature}"


def verify_session_token(token: str) -> str | None:
    """Validate signed session token and return the username if valid and unexpired."""
    try:
        username, expires_str, signature = token.rsplit(":", 2)
        expires_at = int(expires_str)
        payload = f"{username}:{expires_at}"
        expected = hmac.new(
            SECRET_KEY.encode(), payload.encode(), hashlib.sha256
        ).hexdigest()
        if secrets.compare_digest(signature, expected) and time.time() <= expires_at:
            return username
    except Exception:
        return None
    return None


def _is_secure_request(request: Request) -> bool:
    """Detect HTTPS directly, behind a reverse proxy, or via COOKIE_SECURE."""
    return (
        os.getenv("COOKIE_SECURE", "").strip().lower() == "true"
        or request.url.scheme == "https"
        or request.headers.get("x-forwarded-proto", "").lower() == "https"
    )


def _get_client_ip(request: Request) -> str:
    """Extract client IP from X-Forwarded-For or connection host."""
    forwarded = request.headers.get("x-forwarded-for", "")
    if forwarded:
        first_ip = forwarded.split(",", 1)[0].strip()
        if first_ip:
            return first_ip
    return request.client.host if request.client else "unknown"


# shortcut: in-memory per-IP rate limiter for single-process SQLite deploys; swap to Redis for multi-worker setups
class RateLimiter:
    """Sliding-window per-IP rate limiter usable as a FastAPI dependency."""

    def __init__(
        self, max_requests: int, window_seconds: int, max_keys: int = 10_000
    ):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.max_keys = max_keys
        self._hits: dict[str, deque[float]] = {}

    def clear(self) -> None:
        self._hits.clear()

    def __call__(self, request: Request) -> None:
        now = time.monotonic()
        cutoff = now - self.window_seconds
        ip = _get_client_ip(request)

        if len(self._hits) >= self.max_keys and ip not in self._hits:
            stale = [k for k, q in self._hits.items() if not q or q[-1] <= cutoff]
            for k in stale:
                del self._hits[k]

        bucket = self._hits.setdefault(ip, deque())
        while bucket and bucket[0] <= cutoff:
            bucket.popleft()

        if len(bucket) >= self.max_requests:
            retry_after = max(1, math.ceil(self.window_seconds - (now - bucket[0])))
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many requests. Please try again later.",
                headers={"Retry-After": str(retry_after)},
            )

        bucket.append(now)


enquiry_rate_limiter = RateLimiter(max_requests=5, window_seconds=60)
login_rate_limiter = RateLimiter(max_requests=5, window_seconds=60)


def authenticate_admin(
    request: Request,
    credentials: HTTPBasicCredentials | None = Depends(security),
) -> str:
    """Authenticate via HTTP-only cookie first, falling back to HTTP Basic auth."""
    # 1. Cookie-based authentication (Web UI)
    cookie_token = request.cookies.get("admin_session")
    if cookie_token:
        username = verify_session_token(cookie_token)
        if username == ADMIN_USERNAME:
            return username

    # 2. HTTP Basic authentication (Automated tests & API clients)
    if credentials:
        is_correct_user = secrets.compare_digest(credentials.username, ADMIN_USERNAME)
        is_correct_pass = secrets.compare_digest(credentials.password, ADMIN_PASSWORD)
        if is_correct_user and is_correct_pass:
            return credentials.username

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Authentication required",
        headers={"WWW-Authenticate": "Basic"},
    )


def send_email_background(enquiry_id: uuid.UUID, email: str):
    """Worker task that runs after response is returned and records delivery log."""
    db = SessionLocal()
    try:
        send_email(email)
        crud.create_log(
            db,
            enquiry_id=enquiry_id,
            status="email_sent",
            sent_confirmation_email=True,
        )
    except Exception as exc:
        logger.exception("Failed to send confirmation email to %s", email)
        crud.create_log(
            db,
            enquiry_id=enquiry_id,
            status="email_failed",
            sent_confirmation_email=False,
            error_message=str(exc)[:500],
        )
    finally:
        db.close()


@app.get("/")
def read_root():
    """Serve the React frontend entrypoint."""
    return _serve_spa()


@app.get("/favicon.svg")
def serve_favicon():
    """Serve the frontend favicon if built."""
    favicon = FRONTEND_DIST / "favicon.svg"
    if not favicon.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND)
    return FileResponse(favicon)


@app.post("/enquiries", response_model=EnquiryResponse)
def make_enquiry(
    enquiry: EnquiryRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    _rate_limit: None = Depends(enquiry_rate_limiter),
):
    """Endpoint to handle new enquiries."""
    if enquiry.website:
        logger.warning("Bot detected via honeypot from %s", enquiry.email)
        crud.create_log(db, status="bot_blocked", is_human=False)
        return {"message": "Enquiry received successfully"}

    in_cooldown = crud.is_in_cooldown(db, email=enquiry.email)
    new_enquiry = crud.create_enquiry(db, enquiry)

    if not in_cooldown:
        background_tasks.add_task(send_email_background, new_enquiry.id, enquiry.email)
    else:
        logger.info(
            "Skipping confirmation email for %s (cooldown active)", enquiry.email
        )
        crud.create_log(
            db,
            enquiry_id=new_enquiry.id,
            status="cooldown_skipped",
        )

    return {"message": "Enquiry received successfully"}


@app.get("/login")
def serve_login_page(request: Request):
    """Serve login page, or redirect to /admin if already logged in."""
    cookie_token = request.cookies.get("admin_session")
    if cookie_token and verify_session_token(cookie_token) == ADMIN_USERNAME:
        return RedirectResponse(url="/admin", status_code=status.HTTP_303_SEE_OTHER)
    return _serve_spa()


@app.post("/api/admin/login")
def admin_login(
    payload: AdminLoginRequest,
    request: Request,
    _rate_limit: None = Depends(login_rate_limiter),
):
    """Authenticate credentials and set secure HTTP-only session cookie."""
    is_correct_user = secrets.compare_digest(payload.username, ADMIN_USERNAME)
    is_correct_pass = secrets.compare_digest(payload.password, ADMIN_PASSWORD)

    if not (is_correct_user and is_correct_pass):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
        )

    token = create_session_token(ADMIN_USERNAME)
    response = JSONResponse(
        content={"message": "Authenticated successfully"},
        headers={"Cache-Control": "no-store"},
    )
    response.set_cookie(
        key="admin_session",
        value=token,
        httponly=True,
        samesite="lax",
        secure=_is_secure_request(request),
        max_age=SESSION_TTL_SECONDS,
    )
    return response


@app.get("/api/admin/session")
def get_admin_session(request: Request):
    """Check cookie-based admin session without triggering Basic auth."""
    cookie_token = request.cookies.get("admin_session")
    is_authenticated = bool(
        cookie_token and verify_session_token(cookie_token) == ADMIN_USERNAME
    )
    return JSONResponse(
        content={"authenticated": is_authenticated},
        headers={"Cache-Control": "no-store"},
    )


@app.post("/api/admin/logout")
def admin_logout(request: Request):
    """Clear session cookie and log out."""
    response = JSONResponse(
        content={"message": "Logged out successfully"},
        headers={"Cache-Control": "no-store"},
    )
    response.set_cookie(
        key="admin_session",
        value="",
        max_age=0,
        expires=datetime(1970, 1, 1, tzinfo=UTC),
        path="/",
        httponly=True,
        samesite="lax",
        secure=_is_secure_request(request),
    )
    return response


@app.get("/admin")
def serve_admin_dashboard(request: Request):
    """Serve admin dashboard if authenticated; otherwise redirect to /login."""
    cookie_token = request.cookies.get("admin_session")
    if not (cookie_token and verify_session_token(cookie_token) == ADMIN_USERNAME):
        return RedirectResponse(url="/login", status_code=status.HTTP_303_SEE_OTHER)
    return _serve_spa()


@app.get("/api/admin/stats", response_model=AdminStatsResponse)
def get_stats(
    admin: str = Depends(authenticate_admin),
    db: Session = Depends(get_db),
):
    """Return summary metric cards."""
    return crud.get_admin_stats(db)


@app.get("/api/admin/enquiries", response_model=list[EnquiryDetailsResponse])
def get_enquiries(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
    admin: str = Depends(authenticate_admin),
    db: Session = Depends(get_db),
):
    """Return list of enquiries with their audit logs."""
    return crud.get_enquiries(db, skip=skip, limit=limit)


@app.get("/api/admin/bots", response_model=list[EnquiryLogResponse])
def get_bots(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
    admin: str = Depends(authenticate_admin),
    db: Session = Depends(get_db),
):
    """Return list of blocked bot logs."""
    return crud.get_bot_logs(db, skip=skip, limit=limit)
