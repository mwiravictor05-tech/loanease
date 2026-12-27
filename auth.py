"""Admin login: password hashing, sessions, login limits, CSRF checks."""

import hashlib
import os
import secrets
import threading
import time

from urllib.parse import urlsplit

from fastapi import HTTPException, Request
from sqlalchemy import delete, insert, select

# Importing database also loads .env.
from database import admin_sessions, engine


SESSION_COOKIE = "loanease_admin"
SESSION_SECONDS = 8 * 60 * 60

# Cookies are HTTPS-only unless .env explicitly says otherwise (local testing).
COOKIE_SECURE = os.getenv("COOKIE_SECURE", "true").strip().lower() != "false"


# ==========================================
# PASSWORD HASHING (scrypt, built into Python)
# ==========================================

# Two checks at a time, so a flood of logins cannot use up the memory.
scrypt_slots = threading.Semaphore(2)


def scrypt_hash(password: str, salt: bytes) -> bytes:

    # Uses about 64 MB of memory per check, which slows down password guessing.
    with scrypt_slots:
        return hashlib.scrypt(
            password.encode(),
            salt=salt,
            n=2**16,
            r=8,
            p=2,
            maxmem=128 * 1024 * 1024
        )


def hash_password(password: str) -> str:

    salt = secrets.token_bytes(16)

    return f"scrypt:{salt.hex()}:{scrypt_hash(password, salt).hex()}"


def check_password(password: str, stored_hash: str) -> bool:

    try:
        scheme, salt, expected = stored_hash.split(":")
        salt = bytes.fromhex(salt)
        expected = bytes.fromhex(expected)
    except ValueError:
        return False

    return scheme == "scrypt" and secrets.compare_digest(
        scrypt_hash(password, salt),
        expected
    )


# Checked when the username is wrong, so both failures take similar time.
DUMMY_HASH = hash_password(secrets.token_urlsafe(32))


# ==========================================
# SESSIONS
# ==========================================

def hash_token(token: str) -> str:

    # The database never holds a usable session token. Including the password
    # hash means that changing the admin password ends every session.
    return hashlib.sha256(
        f"{token}:{os.getenv('ADMIN_PASSWORD_HASH', '')}".encode()
    ).hexdigest()


def create_session(username: str) -> str:

    token = secrets.token_urlsafe(32)
    now = int(time.time())

    with engine.begin() as db:

        db.execute(
            delete(admin_sessions).where(admin_sessions.c.expires_at <= now)
        )

        db.execute(insert(admin_sessions).values(
            token_hash=hash_token(token),
            username=username,
            expires_at=now + SESSION_SECONDS
        ))

    return token


def get_session_admin(request: Request) -> str | None:

    token = request.cookies.get(SESSION_COOKIE)

    if not token:
        return None

    with engine.connect() as db:

        username = db.execute(
            select(admin_sessions.c.username).where(
                admin_sessions.c.token_hash == hash_token(token),
                admin_sessions.c.expires_at > int(time.time())
            )
        ).scalar()

    # Changing ADMIN_USERNAME also ends sessions made under the old name.
    if not username or username != os.getenv("ADMIN_USERNAME"):
        return None

    return username


def delete_session(request: Request):

    token = request.cookies.get(SESSION_COOKIE)

    if token:

        with engine.begin() as db:

            db.execute(delete(admin_sessions).where(
                admin_sessions.c.token_hash == hash_token(token)
            ))


# ==========================================
# PASSWORD CHECK
# ==========================================

def admin_is_configured() -> bool:

    return bool(os.getenv("ADMIN_USERNAME") and os.getenv("ADMIN_PASSWORD_HASH"))


def verify_admin(username: str, password: str) -> bool:

    valid_username = secrets.compare_digest(
        username.encode(),
        os.environ["ADMIN_USERNAME"].encode()
    )

    stored_hash = os.environ["ADMIN_PASSWORD_HASH"] if valid_username else DUMMY_HASH

    return check_password(password, stored_hash) and valid_username


# ==========================================
# RATE LIMITS (in memory, per IP address)
# ==========================================

# Many Kenyan mobile users share one IP address, so the public limits are
# generous. name: (allowed requests, seconds)
RATE_LIMITS = {
    "login": (5, 15 * 60),
    "apply": (20, 60 * 60),
    "track": (60, 60),
}

recent_requests: dict[tuple[str, str], list[float]] = {}
rate_lock = threading.Lock()


def client_ip(request: Request) -> str:

    return request.client.host if request.client else "unknown"


def allow_request(name: str, ip: str) -> bool:
    """Count this request, or refuse it if the limit is reached."""

    now = time.monotonic()

    with rate_lock:

        for key in list(recent_requests):
            cutoff = now - RATE_LIMITS[key[0]][1]
            recent = [t for t in recent_requests[key] if t > cutoff]
            if recent:
                recent_requests[key] = recent
            else:
                del recent_requests[key]

        requests = recent_requests.setdefault((name, ip), [])

        if len(requests) >= RATE_LIMITS[name][0]:
            return False

        requests.append(now)

        return True


def clear_login_attempts(ip: str):

    with rate_lock:
        recent_requests.pop(("login", ip), None)


def limit_requests(name: str):
    """Dependency that applies one of the public rate limits to a route."""

    def check(request: Request):

        if not allow_request(name, client_ip(request)):
            raise HTTPException(
                status_code=429,
                detail="Too many requests. Please try again later."
            )

    return check


# ==========================================
# ROUTE PROTECTION
# ==========================================

def require_same_origin(request: Request):
    """Refuse changes that another website tries to make (CSRF)."""

    if request.method in ("GET", "HEAD", "OPTIONS"):
        return

    origin = request.headers.get("origin", "")

    if urlsplit(origin).netloc != request.headers.get("host"):
        raise HTTPException(status_code=403, detail="Request blocked.")


def require_admin_page(request: Request) -> str:

    admin = get_session_admin(request)

    if not admin:
        raise HTTPException(
            status_code=303,
            headers={"Location": "/admin/login"}
        )

    return admin


def require_admin_api(request: Request) -> str:

    admin = get_session_admin(request)

    if not admin:
        raise HTTPException(status_code=401, detail="Please log in.")

    return admin
