from decimal import Decimal
from unittest.mock import Mock

import pytest
from sqlalchemy import create_engine, event, select

from portfolio_tracker.services import price_service
from portfolio_tracker.services.asset_service import add_asset
from portfolio_tracker.services.cash_service import deposit
from portfolio_tracker.services.portfolio_service import create_portfolio
from portfolio_tracker.services.price_service import current_prices
from portfolio_tracker.storage.base import Base
from portfolio_tracker.storage.database import create_tables
from portfolio_tracker.storage.transactions import configure_storage
from portfolio_tracker.web.app import create_app


@pytest.fixture(autouse=True)
def block_network(monkeypatch):
    def blocked_send(*args, **kwargs):
        raise AssertionError(
            "Real HTTP requests are not allowed during tests."
        )

    monkeypatch.setattr(
        "requests.sessions.Session.send",
        blocked_send
    )

    monkeypatch.setattr(
        price_service,
        "dotenv_values",
        Mock(return_value={
            "ALPHA_VANTAGE_API_KEY": "test-only"
        })
    )


@pytest.fixture
def mock_market_price(monkeypatch):
    fake_price = Mock(
        return_value=Decimal("100.00")
    )

    monkeypatch.setattr(
        price_service,
        "fetch_market_price",
        fake_price
    )

    return fake_price


@pytest.fixture(autouse=True)
def isolated_database():
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"autocommit": False},
    )

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(connection, connection_record):
        previous = connection.autocommit
        connection.autocommit = True

        try:
            connection.execute("PRAGMA foreign_keys=ON")
        finally:
            connection.autocommit = previous

    try:
        configure_storage(None)
        current_prices.clear()
        create_tables(engine)

        with engine.connect() as connection:
            assert connection.exec_driver_sql(
                "PRAGMA foreign_keys"
            ).scalar() == 1

        configure_storage(engine)
        yield engine

    finally:
        configure_storage(None)
        current_prices.clear()
        engine.dispose()


@pytest.fixture
def existing_asset(isolated_database):
    return add_asset("AAPL", "Apple")


@pytest.fixture
def app_snapshot(isolated_database):
    def capture():
        with isolated_database.connect() as connection:
            tables = {
                table.name: [
                    tuple(row)
                    for row in connection.execute(
                        select(table).order_by(table.c.id)
                    ).all()
                ]
                for table in Base.metadata.sorted_tables
            }

        return {
            "tables": tables,
            "prices": dict(current_prices),
        }

    return capture


@pytest.fixture
def funded_account(existing_asset):
    create_portfolio("Tech", "Growth")
    deposit(Decimal("1000"))

    return {
        "portfolio": "Tech",
        "ticker": existing_asset.ticker,
    }


@pytest.fixture
def app(isolated_database):
    # The database fixture sets up a fresh in-memory database for each test.
    application = create_app()
    application.config["TESTING"] = True
    return application


@pytest.fixture
def client(app):
    return app.test_client()
