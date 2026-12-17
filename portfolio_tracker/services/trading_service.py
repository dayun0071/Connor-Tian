import logging
from decimal import Decimal

from ..errors import (
    AssetNotFoundError,
    InsufficientFundsError,
    InsufficientSharesError,
    InvalidAmountError,
    InvalidPriceError,
    InvalidQuantityError,
    InvalidTradeError,
)
from ..storage.transactions import transaction
from . import price_service
from .cash_service import balance_units
from .money import from_units, to_units
from .portfolio_rebuild import rebuild_portfolio
from .portfolio_service import require_metadata

logger = logging.getLogger(__name__)

_MIN_UNITS = -(2 ** 63)
_MAX_UNITS = 2 ** 63 - 1


def _validate_quantity(quantity):
    if not isinstance(quantity, Decimal) or not quantity.is_finite():
        raise InvalidQuantityError(
            "Quantity must be a finite number."
        )

    if (
        quantity <= 0
        or quantity > _MAX_UNITS
        or quantity != quantity.to_integral_value()
    ):
        raise InvalidQuantityError(
            "Quantity must be a positive whole number "
            "within the supported range."
        )

    return int(quantity)


def _trade_values(side, count, price):
    try:
        price_units = to_units(price)
    except InvalidAmountError as error:
        raise InvalidPriceError(str(error)) from error

    if price_units < 0 or (side == "BUY" and price_units == 0):
        raise InvalidPriceError(
            "Buy price must be greater than zero; "
            "sell price may be zero."
        )

    value_units = count * price_units
    change = -value_units if side == "BUY" else value_units

    if not _MIN_UNITS <= change <= _MAX_UNITS:
        raise InvalidTradeError(
            "Trade value exceeds the supported storage range."
        )

    return count, price_units, change


def _execute_trade(side, portfolio_name, ticker, quantity):
    with transaction() as work:
        metadata = require_metadata(work, portfolio_name)

        if not isinstance(ticker, str):
            raise AssetNotFoundError(
                "Ticker must be text."
            )

        ticker = ticker.strip().upper()
        asset = work.assets.find_by_ticker(ticker)

        if asset is None:
            raise AssetNotFoundError(
                f"No asset with ticker {ticker}"
            )

        ticker = asset.ticker
        count = _validate_quantity(quantity)

        rows = work.trades.list_for_portfolio(
            metadata["id"]
        )
        portfolio = rebuild_portfolio(metadata, rows)
        cash = balance_units(work)

        if side == "SELL":
            position = portfolio.positions.get(ticker)

            if position is None or count > int(position.quantity):
                raise InsufficientSharesError(
                    "Not enough shares in this portfolio."
                )

        # Reject invalid quantities and overselling before requesting a quote.
        price = price_service.fetch_market_price(ticker)
        count, price_units, cash_change = _trade_values(
            side,
            count,
            price,
        )

        if side == "BUY" and -cash_change > cash:
            raise InsufficientFundsError(
                "Not enough cash for this purchase."
            )

        record = work.trades.add(
            portfolio_id=metadata["id"],
            ticker=ticker,
            side=side,
            quantity=count,
            price_units=price_units,
        )

        work.cash.add_for_trade(
            record["id"],
            cash_change,
        )

        updated = rebuild_portfolio(
            metadata,
            rows + [record],
        )

    logger.info(
        "%s %s shares of %s at %s in portfolio %s",
        side,
        count,
        ticker,
        from_units(price_units),
        metadata["name"],
    )

    return updated, ticker


def buy_asset(portfolio_name, ticker, quantity):
    portfolio, ticker = _execute_trade(
        "BUY", portfolio_name, ticker, quantity
    )

    return portfolio.positions[ticker]


def sell_asset(portfolio_name, ticker, quantity):
    portfolio, ticker = _execute_trade(
        "SELL", portfolio_name, ticker, quantity
    )

    return (
        portfolio.trades[-1],
        portfolio.positions.get(ticker),
        portfolio.realized_gain,
    )
