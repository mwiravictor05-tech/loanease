import os

from datetime import datetime, timezone
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, FastAPI, Form, HTTPException, Depends
from fastapi import Path as PathParam
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.requests import Request

from pydantic import BaseModel, Field
from sqlalchemy import insert, select, text, update

from auth import (
    COOKIE_SECURE,
    SESSION_COOKIE,
    SESSION_SECONDS,
    admin_is_configured,
    allow_request,
    clear_login_attempts,
    client_ip,
    create_session,
    delete_session,
    get_session_admin,
    limit_requests,
    require_admin_api,
    require_admin_page,
    require_same_origin,
    verify_admin,
)
from database import applications, engine, initialize_database


# ==========================================
# 1. APPLICATION SETUP
# ==========================================

BASE_DIR = Path(__file__).resolve().parent

# Render sets RENDER; the API docs pages are for local development only.
IS_ONLINE = bool(os.getenv("RENDER"))

app = FastAPI(
    title="Loan Management System",
    description="A complete loan application platform",
    version="1.0",
    docs_url=None if IS_ONLINE else "/docs",
    redoc_url=None if IS_ONLINE else "/redoc",
    openapi_url=None if IS_ONLINE else "/openapi.json"
)

app.mount(
    "/static",
    StaticFiles(directory=BASE_DIR / "static"),
    name="static"
)

templates = Jinja2Templates(directory=BASE_DIR / "templates")


# ==========================================
# 2. ADMIN SECURITY
# ==========================================

# Every route added to this router requires a logged-in admin.
admin_api = APIRouter(
    prefix="/api/admin",
    dependencies=[Depends(require_admin_api), Depends(require_same_origin)]
)


@app.middleware("http")
async def security_headers(request: Request, call_next):

    response = await call_next(request)

    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "same-origin"

    # Tell browsers to use HTTPS only from now on.
    if COOKIE_SECURE:
        response.headers["Strict-Transport-Security"] = "max-age=31536000"

    # Keep applicant data out of browser and proxy caches.
    if request.url.path.startswith(("/admin", "/api/")):
        response.headers["Cache-Control"] = "no-store"

    return response


# ==========================================
# 3. ADMIN LOGIN AND LOGOUT
# ==========================================

def login_page(request: Request, error: str = "", status_code: int = 200):

    return templates.TemplateResponse(
        request,
        "login.html",
        {"error": error},
        status_code=status_code
    )


@app.get("/admin/login", response_class=HTMLResponse)
def show_login(request: Request):

    if get_session_admin(request):
        return RedirectResponse("/admin", status_code=303)

    return login_page(request)


@app.post("/admin/login", dependencies=[Depends(require_same_origin)])
def log_in(
    request: Request,
    username: str = Form(""),
    password: str = Form("")
):

    if not admin_is_configured():
        return login_page(
            request,
            "Admin login is not set up. Run set_admin_password.py, then restart.",
            503
        )

    ip = client_ip(request)

    if not allow_request("login", ip):
        return login_page(
            request,
            "Too many login attempts. Try again in 15 minutes.",
            429
        )

    if (
        len(username) > 100
        or len(password) > 128
        or not verify_admin(username, password)
    ):
        return login_page(request, "Incorrect username or password.", 401)

    clear_login_attempts(ip)

    # Replace any earlier session from this browser.
    delete_session(request)

    response = RedirectResponse("/admin", status_code=303)

    response.set_cookie(
        SESSION_COOKIE,
        create_session(username),
        max_age=SESSION_SECONDS,
        httponly=True,
        secure=COOKIE_SECURE,
        samesite="strict"
    )

    return response


@app.post("/admin/logout", dependencies=[Depends(require_same_origin)])
def log_out(request: Request):

    delete_session(request)

    response = RedirectResponse("/admin/login", status_code=303)

    response.delete_cookie(
        SESSION_COOKIE,
        httponly=True,
        secure=COOKIE_SECURE,
        samesite="strict"
    )

    return response


# ==========================================
# 4. DATABASE INITIALIZATION
# ==========================================

initialize_database()


# ==========================================
# 5. LOAN APPLICATION MODEL
# ==========================================

class LoanApplication(BaseModel):

    applicant_name: str = Field(
        min_length=2,
        max_length=100
    )

    email:str

    phone: str = Field(
        min_length=9,
        max_length=20
    )

    loan_amount: float = Field(
        gt=0,
        le=10000000
    )

    interest_rate: float = Field(
        ge=0,
        le=100
    )

    loan_term: int = Field(
        gt=0,
        le=30
    )


# Largest ID a PostgreSQL integer column can hold.
ApplicationId = Annotated[int, PathParam(le=2147483647)]


class StatusUpdate(BaseModel):

    status: str


# ==========================================
# 6. LOAN REPAYMENT CALCULATOR
# ==========================================

def calculate_monthly_payment(
    loan_amount: float,
    interest_rate: float,
    years: int
):

    monthly_interest_rate = interest_rate / 100 / 12

    number_of_payments = years * 12

    if monthly_interest_rate == 0:

        return loan_amount / number_of_payments

    monthly_payment = (

        loan_amount
        * monthly_interest_rate
        * (1 + monthly_interest_rate) ** number_of_payments

    ) / (

        (1 + monthly_interest_rate) ** number_of_payments - 1

    )

    return round(monthly_payment, 2)


# ==========================================
# 7. HOMEPAGE
# ==========================================

@app.get("/", response_class=HTMLResponse)
def home(request: Request):

    return templates.TemplateResponse(request, "index.html")


# ==========================================
# 8. SUBMIT LOAN APPLICATION
# ==========================================

@app.post("/api/applications", dependencies=[Depends(limit_requests("apply"))])
@app.post("/api/loan_applications", dependencies=[Depends(limit_requests("apply"))])
def submit_loan_application(
    application: LoanApplication
):

    monthly_payment = calculate_monthly_payment(
        application.loan_amount,
        application.interest_rate,
        application.loan_term
    )

    with engine.begin() as db:

        result = db.execute(insert(applications).values(
            applicant_name=application.applicant_name,
            email=application.email,
            phone=application.phone,
            loan_amount=application.loan_amount,
            interest_rate=application.interest_rate,
            loan_term=application.loan_term,
            monthly_payment=monthly_payment,
            status="Pending",
            created_at=datetime.now(timezone.utc).isoformat()
        ))

        application_id = result.inserted_primary_key[0]

    return {

        "message": "Loan application submitted successfully.",

        "application_id": application_id,

        "monthly_payment": monthly_payment,

        "status": "Pending"

    }


# ==========================================
# 9. TRACK APPLICATION STATUS
# ==========================================

@app.get(
    "/api/applications/{application_id}",
    dependencies=[Depends(limit_requests("track"))]
)
def track_application(application_id: ApplicationId):

    with engine.connect() as db:

        result = db.execute(
            select(
                applications.c.id,
                applications.c.status,
                applications.c.created_at
            ).where(applications.c.id == application_id)
        ).mappings().first()

    if not result:

        raise HTTPException(
            status_code=404,
            detail="Application not found"
        )

    return dict(result)


# ==========================================
# 10. ADMIN DASHBOARD
# ==========================================

@app.get("/admin", response_class=HTMLResponse)
def admin_dashboard(
    request: Request,
    admin: str = Depends(require_admin_page)
):

    return templates.TemplateResponse(request, "admin.html")


# ==========================================
# 11. VIEW ALL APPLICATIONS
# ==========================================

@admin_api.get("/applications")
def get_applications():

    with engine.connect() as db:

        rows = db.execute(
            select(applications).order_by(applications.c.id.desc())
        ).mappings().all()

    return [dict(row) for row in rows]


# ==========================================
# 12. APPROVE OR REJECT APPLICATION
# ==========================================

@admin_api.patch("/applications/{application_id}")
def update_application(

    application_id: ApplicationId,

    change: StatusUpdate

):

    if change.status not in ["Approved", "Rejected"]:

        raise HTTPException(
            status_code=400,
            detail="Invalid application status"
        )

    with engine.begin() as db:

        result = db.execute(
            update(applications)
            .where(applications.c.id == application_id)
            .values(status=change.status)
        )

    if result.rowcount == 0:

        raise HTTPException(
            status_code=404,
            detail="Application not found"
        )

    return {

        "message": "Application status updated successfully.",

        "status": change.status

    }


app.include_router(admin_api)


# ==========================================
# 13. HEALTH CHECK
# ==========================================

@app.get("/api/health")
def health_check():

    # Fails if the database cannot be reached.
    with engine.connect() as db:
        db.execute(text("SELECT 1"))

    return {

        "status": "online",

        "application": "Loan Management System"

    }
