import logging
from decimal import Decimal, DecimalException, Inexact, localcontext

from ..domain.portfolio import Position, Trade
from ..errors import (
    InvalidQuantityError,
    InvalidPriceError,
    InvalidTradeError,
)
from .asset_service import get_asset
from .portfolio_service import get_selected_portfolio
from .cash_service import spend_on_purchase

logger = logging.getLogger(__name__)


def buy_asset(ticker, quantity, price):
    portfolio = get_selected_portfolio()
    asset = get_asset(ticker)

    if not isinstance(quantity, Decimal) or not quantity.is_finite():
        raise InvalidQuantityError("Quantity must be a finite number.")

    if quantity <= 0 or quantity != quantity.to_integral_value():
        raise InvalidQuantityError(
            "Quantity must be a positive whole number."
        )

    if not isinstance(price, Decimal) or not price.is_finite():
        raise InvalidPriceError("Buy price must be a finite number.")

    if price <= 0:
        raise InvalidPriceError("Buy price must be greater than zero.")

    old_position = portfolio.positions.get(asset.ticker)

    old_quantity = (
        Decimal("0") if old_position is None else old_position.quantity
    )
    old_average = (
        Decimal("0") if old_position is None else old_position.average_cost
    )

    try:
        with localcontext() as context:
            context.traps[Inexact] = True
            cost = quantity * price
            new_quantity = old_quantity + quantity

        new_average = (
            old_quantity * old_average + cost
        ) / new_quantity
    except DecimalException as error:
        raise InvalidTradeError(
            "Trade exceeds the supported calculation range or precision."
        ) from error

    if not new_average.is_finite() or new_average <= 0:
        raise InvalidTradeError("Average cost is outside the supported range.")

    new_position = Position(asset.ticker, new_quantity, new_average)
    trade = Trade("BUY", asset.ticker, quantity, price)

    spend_on_purchase(cost)
    portfolio.positions[asset.ticker] = new_position
    portfolio.trades.append(trade)

    logger.info(
        "Bought %s shares of %s at %s in portfolio %s",
        quantity, asset.ticker, price, portfolio.name
    )

    return new_position