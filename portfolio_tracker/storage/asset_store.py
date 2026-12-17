from sqlalchemy import select

from portfolio_tracker.domain.asset import Asset
from portfolio_tracker.storage.models import Asset as AssetRecord


class AssetStore:
    def __init__(self, session):
        self._session = session

    def find_by_ticker(self, ticker):
        statement = select(AssetRecord).where(
            AssetRecord.ticker == ticker
        )
        record = self._session.scalar(statement)

        if record is None:
            return None

        return Asset(record.ticker, record.name)

    def list_all(self):
        statement = select(AssetRecord).order_by(AssetRecord.id)
        records = self._session.scalars(statement).all()

        return [
            Asset(record.ticker, record.name)
            for record in records
        ]

    def add(self, ticker, name):
        record = AssetRecord(ticker=ticker, name=name)
        self._session.add(record)