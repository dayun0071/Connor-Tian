from portfolio_tracker.errors import DatabaseError
from sqlalchemy import select

from portfolio_tracker.storage.models import (
    Portfolio as PortfolioRecord,
)


def _portfolio_data(record):
    if record is None:
        return None

    return {
        "id": record.id,
        "name": record.name,
        "strategy": record.strategy,
    }


class PortfolioStore:
    def __init__(self, session):
        self._session = session

    def list_all(self):
        statement = select(PortfolioRecord).order_by(
            PortfolioRecord.id
        )
        records = self._session.scalars(statement).all()

        return [
            _portfolio_data(record)
            for record in records
        ]

    def find_by_id(self, portfolio_id):
        record = self._session.get(
            PortfolioRecord,
            portfolio_id,
        )

        return _portfolio_data(record)

    def add(self, name, strategy):
        record = PortfolioRecord(
            name=name,
            strategy=strategy,
        )
        self._session.add(record)
        self._session.flush()

        return _portfolio_data(record)

    def delete(self, portfolio_id):
        record = self._session.get(
            PortfolioRecord,
            portfolio_id,
        )

        if record is None:
            raise DatabaseError(
                "The portfolio record is unavailable."
            )

        self._session.delete(record)