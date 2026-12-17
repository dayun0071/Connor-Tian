from decimal import Decimal, DecimalException

from ..errors import PriceUnavailableError, ValuationError
from .portfolio_service import get_portfolio
from .price_service import get_current_price


def _position_view(position):
    try:
        price = get_current_price(position.ticker)
    except PriceUnavailableError:
        # Keep this holding visible even when its quote is unavailable.
        price = None

    if price is None:
        market_value = None
        unrealized_gain = None
    else:
        try:
            market_value = price * position.quantity
            unrealized_gain = (
                price - position.average_cost
            ) * position.quantity
        except DecimalException as error:
            raise ValuationError(
                "Position valuation exceeds the supported calculation range."
            ) from error

        if not market_value.is_finite() or not unrealized_gain.is_finite():
            raise ValuationError("Position valuation must be finite.")

    return {
        "ticker": position.ticker,
        "quantity": position.quantity,
        "average_cost": position.average_cost,
        "current_price": price,
        "market_value": market_value,
        "unrealized_gain": unrealized_gain,
    }


def get_portfolio_view(portfolio_name):
    portfolio = get_portfolio(portfolio_name)

    rows = []
    missing_prices = []
    market_value = Decimal("0")
    unrealized_gain = Decimal("0")

    for position in portfolio.positions.values():
        row = _position_view(position)
        rows.append(row)

        if row["current_price"] is None:
            missing_prices.append(row["ticker"])
        else:
            try:
                market_value = market_value + row["market_value"]
                unrealized_gain = unrealized_gain + row["unrealized_gain"]
            except DecimalException as error:
                raise ValuationError(
                    "Portfolio totals exceed the supported calculation range."
                ) from error

    if not market_value.is_finite() or not unrealized_gain.is_finite():
        raise ValuationError("Portfolio totals must be finite.")

    return {
        "name": portfolio.name,
        "strategy": portfolio.strategy,
        "positions": rows,
        "market_value": market_value,
        "unrealized_gain": unrealized_gain,
        "realized_gain": portfolio.realized_gain,
        "missing_prices": missing_prices,
    }
