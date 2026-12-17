from portfolio_tracker.storage.cash_store import CashStore
from portfolio_tracker.storage.trade_store import TradeStore
from portfolio_tracker.storage.portfolio_store import PortfolioStore
from contextlib import contextmanager
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import sessionmaker

from portfolio_tracker.errors import DatabaseError
from portfolio_tracker.storage.asset_store import AssetStore


_session_factory = None


def configure_storage(engine):
    global _session_factory

    if engine is None:
        _session_factory = None
    else:
        _session_factory = sessionmaker(bind=engine)


class Stores:
    def __init__(self, session):
        self.assets = AssetStore(session)
        self.portfolios = PortfolioStore(session)
        self.trades = TradeStore(session)
        self.cash = CashStore(session)
@contextmanager
def transaction():
    factory = _session_factory

    if factory is None:
        raise DatabaseError("Database storage is not configured.")

    try:
        with factory.begin() as session:
            yield Stores(session)
    except SQLAlchemyError as exc:
        raise DatabaseError(
            "The database operation failed. "
            "Check the connection and application log."
        ) from exc