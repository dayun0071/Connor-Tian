from sqlalchemy import select

from portfolio_tracker.errors import DatabaseError
from portfolio_tracker.storage.models import (
    CashEntry as CashEntryRecord,
    Trade as TradeRecord,
)


def _cash_entry_data(record):
    return {
        "id": record.id,
        "kind": record.kind,
        "amount_units": record.amount_units,
        "trade_id": record.trade_id,
        "occurred_at": record.occurred_at,
    }


class CashStore:
    def __init__(self, session):
        self._session = session

    def list_all(self):
        statement = select(CashEntryRecord).order_by(
            CashEntryRecord.id
        )
        records = self._session.scalars(statement).all()

        return [
            _cash_entry_data(record)
            for record in records
        ]

    def add_deposit(self, amount_units):
        record = CashEntryRecord(
            kind="DEPOSIT",
            amount_units=amount_units,
        )
        self._session.add(record)
        self._session.flush()

        return _cash_entry_data(record)

    def add_for_trade(self, trade_id, amount_units):
        trade = self._session.get(
            TradeRecord,
            trade_id,
        )

        if trade is None:
            raise DatabaseError(
                "Could not save the cash entry because "
                "its trade record is unavailable."
            )

        record = CashEntryRecord(
            kind=trade.side,
            amount_units=amount_units,
            trade=trade,
        )
        self._session.add(record)
        self._session.flush()

        return _cash_entry_data(record)