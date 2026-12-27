"""Database connection and tables.

Uses PostgreSQL when DATABASE_URL is set, otherwise the local SQLite file.
"""

import os

from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import (
    BigInteger,
    Column,
    Integer,
    MetaData,
    Numeric,
    String,
    Table,
    create_engine,
)


BASE_DIR = Path(__file__).resolve().parent

load_dotenv(BASE_DIR / ".env")


def get_database_url() -> str:

    url = os.getenv("DATABASE_URL", "").strip()

    if not url:

        # Render's disk is wiped on every deploy, so SQLite would lose data.
        if os.getenv("RENDER"):
            raise RuntimeError("DATABASE_URL must be set when running online.")

        return f"sqlite:///{(BASE_DIR / 'loan_management.db').as_posix()}"

    # Hosts give postgres:// or postgresql://; name the driver explicitly.
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix):]

    return url


engine = create_engine(
    get_database_url(),
    pool_pre_ping=True,
    # Keep applicants' details out of error logs.
    hide_parameters=True
)

metadata = MetaData()

applications = Table(
    "applications",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("applicant_name", String, nullable=False),
    Column("email", String, nullable=False),
    Column("phone", String, nullable=False),
    Column("loan_amount", Numeric(14, 2, asdecimal=False), nullable=False),
    Column("interest_rate", Numeric(6, 3, asdecimal=False), nullable=False),
    Column("loan_term", Integer, nullable=False),
    Column("monthly_payment", Numeric(14, 2, asdecimal=False), nullable=False),
    Column("status", String, server_default="Pending"),
    Column("created_at", String, nullable=False),
    # Never reuse an Application ID.
    sqlite_autoincrement=True,
)

admin_sessions = Table(
    "admin_sessions",
    metadata,
    Column("token_hash", String, primary_key=True),
    Column("username", String, nullable=False),
    Column("expires_at", BigInteger, nullable=False),
)


def initialize_database():
    """Create missing tables. Existing tables and data are left alone."""

    metadata.create_all(engine)
