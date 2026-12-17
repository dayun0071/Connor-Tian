from sqlalchemy import select
from sqlalchemy.orm import joinedload

from portfolio_tracker.errors import DatabaseError
from portfolio_tracker.storage.models import (
    Asset as AssetRecord,
    Portfolio as PortfolioRecord,
    Trade as TradeRecord,
)


def _trade_data(record):
    return {
        "id": record.id,
        "portfolio_id": record.portfolio_id,
        "ticker": record.asset.ticker,
        "side": record.side,
        "quantity": record.quantity,
        "price_units": record.price_units,
        "occurred_at": record.occurred_at,
    }


class TradeStore:
    def __init__(self, session):
        self._session = session

    def list_for_portfolio(self, portfolio_id):
        statement = (
            select(TradeRecord)
            .where(TradeRecord.portfolio_id == portfolio_id)
            .options(joinedload(TradeRecord.asset))
            .order_by(TradeRecord.id)
        )
        records = self._session.scalars(statement).all()

        return [
            _trade_data(record)
            for record in records
        ]

    def add(
        self,
        portfolio_id,
        ticker,
        side,
        quantity,
        price_units,
    ):
        portfolio = self._session.get(
            PortfolioRecord,
            portfolio_id,
        )

        statement = select(AssetRecord).where(
            AssetRecord.ticker == ticker
        )
        asset = self._session.scalar(statement)

        if portfolio is None or asset is None:
            raise DatabaseError(
                "Could not save the trade because "
                "its related records are unavailable."
            )

        record = TradeRecord(
            portfolio=portfolio,
            asset=asset,
            side=side,
            quantity=quantity,
            price_units=price_units,
        )

        self._session.add(record)
        self._session.flush()

        return _trade_data(record)