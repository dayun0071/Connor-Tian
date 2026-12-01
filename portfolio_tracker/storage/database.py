from pathlib import Path

from dotenv import dotenv_values
from sqlalchemy import URL, create_engine
from sqlalchemy.exc import SQLAlchemyError

from portfolio_tracker.errors import DatabaseError
from portfolio_tracker.storage.base import Base
from portfolio_tracker.storage import models  # Register model tables.


def build_engine():
    env_path = Path(__file__).resolve().parents[2] / ".env"

    try:
        settings = dotenv_values(env_path, interpolate=False)
    except (OSError, UnicodeError) as exc:
        raise DatabaseError(
            "Could not read the database settings file."
        ) from exc

    required = (
        "DB_HOST",
        "DB_PORT",
        "DB_USER",
        "DB_PASSWORD",
        "DB_NAME",
    )

    missing = [key for key in required if not settings.get(key)]

    if missing:
        raise DatabaseError(
            "Missing database settings: " + ", ".join(missing)
        )

    try:
        port = int(settings["DB_PORT"])
    except (TypeError, ValueError) as exc:
        raise DatabaseError(
            "DB_PORT must be an integer."
        ) from exc

    if not 1 <= port <= 65535:
        raise DatabaseError(
            "DB_PORT must be between 1 and 65535."
        )

    connection_url = URL.create(
        "mysql+pymysql",
        username=settings["DB_USER"],
        password=settings["DB_PASSWORD"],
        host=settings["DB_HOST"],
        port=port,
        database=settings["DB_NAME"],
        query={"charset": "utf8mb4"},
    )

    try:
        return create_engine(
            connection_url,
            pool_pre_ping=True,
            connect_args={"connect_timeout": 5},
            hide_parameters=True,
        )
    except SQLAlchemyError as exc:
        raise DatabaseError(
            "Could not configure the database connection."
        ) from exc


def create_tables(engine):
    try:
        Base.metadata.create_all(engine)
    except SQLAlchemyError as exc:
        raise DatabaseError(
            "Could not initialize the database. "
            "Check the MySQL service and .env settings."
        ) from exc

def close_engine(engine):
    engine.dispose()