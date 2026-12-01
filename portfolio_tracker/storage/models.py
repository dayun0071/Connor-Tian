from datetime import UTC, datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from portfolio_tracker.storage.base import Base


def _utc_now():
    return datetime.now(UTC).replace(tzinfo=None)

class Asset(Base):
    __tablename__ = "assets"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
    )

    ticker: Mapped[str] = mapped_column(
        String(32, collation="BINARY").with_variant(
            String(32, collation="utf8mb4_0900_bin"),
            "mysql",
        ),
        unique=True,
        nullable=False,
    )

    name: Mapped[str] = mapped_column(
        String(120),
        nullable=False,
    )

class Portfolio(Base):
    __tablename__ = "portfolios"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
    )

    name: Mapped[str] = mapped_column(
        String(120, collation="BINARY").with_variant(
            String(120, collation="utf8mb4_0900_bin"),
            "mysql",
        ),
        unique=True,
        nullable=False,
    )

    strategy: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

class Trade(Base):
    __tablename__ = "trades"

    __table_args__ = (
        CheckConstraint(
            "side IN ('BUY', 'SELL')",
            name="ck_trades_side",
        ),
        CheckConstraint(
            "quantity > 0",
            name="ck_trades_quantity",
        ),
        CheckConstraint(
            "(side = 'BUY' AND price_units > 0) OR "
            "(side = 'SELL' AND price_units >= 0)",
            name="ck_trades_price",
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
    )

    portfolio_id: Mapped[int] = mapped_column(
        ForeignKey("portfolios.id", ondelete="CASCADE"),
        nullable=False,
    )

    asset_id: Mapped[int] = mapped_column(
        ForeignKey("assets.id", ondelete="RESTRICT"),
        nullable=False,
    )

    side: Mapped[str] = mapped_column(
        String(4),
        nullable=False,
    )

    quantity: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
    )

    price_units: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
    )

    occurred_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=_utc_now,
        nullable=False,
    )

    portfolio: Mapped["Portfolio"] = relationship("Portfolio")
    asset: Mapped["Asset"] = relationship("Asset")

class CashEntry(Base):
    __tablename__ = "cash_entries"

    __table_args__ = (
        CheckConstraint(
            "kind IN ('DEPOSIT', 'BUY', 'SELL')",
            name="ck_cash_entries_kind",
        ),
        CheckConstraint(
            "(kind = 'DEPOSIT' AND amount_units > 0) OR "
            "(kind = 'BUY' AND amount_units < 0) OR "
            "(kind = 'SELL' AND amount_units >= 0)",
            name="ck_cash_entries_amount",
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
    )

    kind: Mapped[str] = mapped_column(
        String(7),
        nullable=False,
    )

    amount_units: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
    )

    trade_id: Mapped[int | None] = mapped_column(
        ForeignKey("trades.id", ondelete="SET NULL"),
        nullable=True,
        unique=True,
    )

    occurred_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=_utc_now,
        nullable=False,
    )

    trade: Mapped[Trade | None] = relationship("Trade")