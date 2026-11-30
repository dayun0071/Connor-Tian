from decimal import (
    Context,
    Decimal,
    DecimalException,
    DivisionByZero,
    InvalidOperation,
    Overflow,
    ROUND_HALF_EVEN,
    localcontext,
)

from ..domain.portfolio import Portfolio, Position, Trade
from ..errors import PortfolioHistoryError
from .money import from_units


_CALCULATION_CONTEXT = Context(
    prec=28,
    rounding=ROUND_HALF_EVEN,
    Emin=-999999,
    Emax=999999,
    traps=[InvalidOperation, DivisionByZero, Overflow],
)


def rebuild_portfolio(metadata, trade_rows):
    portfolio = Portfolio(
        metadata["name"],
        metadata["strategy"],
    )
    previous_id = None

    try:
        with localcontext(_CALCULATION_CONTEXT):
            for row in trade_rows:
                trade_id = row["id"]

                if type(trade_id) is not int:
                    raise PortfolioHistoryError(
                        "Trade ID must be an integer."
                    )

                if previous_id is not None and trade_id <= previous_id:
                    raise PortfolioHistoryError(
                        "Trade history is not in saved order."
                    )

                previous_id = trade_id

                if (
                    type(row["portfolio_id"]) is not int
                    or row["portfolio_id"] != metadata["id"]
                ):
                    raise PortfolioHistoryError(
                        "Trade belongs to a different portfolio."
                    )

                ticker = row["ticker"]
                side = row["side"]
                count = row["quantity"]
                price_units = row["price_units"]

                if not isinstance(ticker, str) or not ticker:
                    raise PortfolioHistoryError(
                        "Saved trade has an invalid ticker."
                    )

                if type(count) is not int or count <= 0:
                    raise PortfolioHistoryError(
                        "Saved trade has an invalid quantity."
                    )

                if type(price_units) is not int or price_units < 0:
                    raise PortfolioHistoryError(
                        "Saved trade has an invalid price."
                    )

                if side not in ("BUY", "SELL"):
                    raise PortfolioHistoryError(
                        "Saved trade has an invalid side."
                    )

                if side == "BUY" and price_units == 0:
                    raise PortfolioHistoryError(
                        "Saved buy price must be greater than zero."
                    )

                quantity = Decimal(count)
                price = from_units(price_units)
                position = portfolio.positions.get(ticker)
                gain = Decimal("0")

                if side == "BUY":
                    old_count = (
                        0 if position is None
                        else int(position.quantity)
                    )
                    new_count = old_count + count

                    if position is None:
                        average = price
                    else:
                        cost = from_units(count * price_units)
                        average = (
                            Decimal(old_count) * position.average_cost
                            + cost
                        ) / Decimal(new_count)

                    portfolio.positions[ticker] = Position(
                        ticker,
                        Decimal(new_count),
                        average,
                    )

                else:
                    if position is None or count > int(position.quantity):
                        raise PortfolioHistoryError(
                            "Saved sale exceeds the available shares."
                        )

                    remaining = int(position.quantity) - count
                    gain = (price - position.average_cost) * quantity
                    portfolio.realized_gain += gain

                    if remaining == 0:
                        del portfolio.positions[ticker]
                    else:
                        position.quantity = Decimal(remaining)

                portfolio.trades.append(
                    Trade(side, ticker, quantity, price, gain)
                )

    except DecimalException as error:
        raise PortfolioHistoryError(
            "Saved trade calculations exceed the supported range."
        ) from error

    return portfolio