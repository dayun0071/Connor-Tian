from decimal import Decimal

import pytest

from portfolio_tracker.errors import (
    AssetNotFoundError,
    InsufficientFundsError,
    InvalidPriceError,
    InvalidQuantityError,
    InvalidTradeError,
    PortfolioNotFoundError,
    PriceUnavailableError,
)
from portfolio_tracker.services.cash_service import deposit, get_balance
from portfolio_tracker.services.portfolio_service import (
    create_portfolio,
    get_portfolio,
)
from portfolio_tracker.services.trading_service import buy_asset


def test_buy_saves_position_trade_and_cash(funded_account, mock_market_price):
    position = buy_asset(funded_account["portfolio"], " aapl ", Decimal("2"))

    assert position.ticker == "AAPL"
    assert position.quantity == Decimal("2")
    assert position.average_cost == Decimal("100")
    assert get_balance() == Decimal("800")

    saved = get_portfolio(funded_account["portfolio"])

    assert set(saved.positions) == {"AAPL"}
    assert saved.positions["AAPL"].quantity == Decimal("2")
    assert saved.positions["AAPL"].average_cost == Decimal("100")
    assert saved.realized_gain == Decimal("0")
    assert [
        (trade.side, trade.ticker, trade.quantity, trade.price)
        for trade in saved.trades
    ] == [("BUY", "AAPL", Decimal("2"), Decimal("100"))]


def test_repeat_buy_uses_quantity_weighted_average(funded_account, mock_market_price):
    ticker = funded_account["ticker"]
    mock_market_price.side_effect = [Decimal("100"), Decimal("150")]
    buy_asset(funded_account["portfolio"], ticker, Decimal("2"))
    buy_asset(funded_account["portfolio"], ticker, Decimal("3"))

    saved = get_portfolio(funded_account["portfolio"])

    assert saved.positions[ticker].quantity == Decimal("5")
    assert saved.positions[ticker].average_cost == Decimal("130")
    assert saved.realized_gain == Decimal("0")
    assert get_balance() == Decimal("350")
    assert [
        (trade.side, trade.quantity, trade.price)
        for trade in saved.trades
    ] == [
        ("BUY", Decimal("2"), Decimal("100")),
        ("BUY", Decimal("3"), Decimal("150")),
    ]


def test_buy_preserves_four_decimal_places(funded_account, mock_market_price):
    mock_market_price.return_value = Decimal("0.1234")
    buy_asset(
        funded_account["portfolio"],
        funded_account["ticker"],
        Decimal("3"),
    )

    saved = get_portfolio(funded_account["portfolio"])

    assert saved.positions["AAPL"].quantity == Decimal("3")
    assert saved.positions["AAPL"].average_cost == Decimal("0.1234")
    assert saved.trades[0].price == Decimal("0.1234")
    assert get_balance() == Decimal("999.6298")


def test_buy_can_use_exactly_all_available_cash(funded_account, mock_market_price):
    buy_asset(
        funded_account["portfolio"],
        funded_account["ticker"],
        Decimal("10"),
    )

    saved = get_portfolio(funded_account["portfolio"])

    assert saved.positions["AAPL"].quantity == Decimal("10")
    assert saved.positions["AAPL"].average_cost == Decimal("100")
    assert get_balance() == Decimal("0")


def test_portfolios_have_separate_positions_and_shared_cash(
    funded_account, mock_market_price
):
    ticker = funded_account["ticker"]
    mock_market_price.side_effect = [Decimal("100"), Decimal("150")]
    buy_asset(funded_account["portfolio"], ticker, Decimal("2"))

    create_portfolio("Other", "Different strategy")
    buy_asset("Other", ticker, Decimal("1"))

    first = get_portfolio(funded_account["portfolio"])
    second = get_portfolio("Other")

    assert first.positions[ticker].quantity == Decimal("2")
    assert first.positions[ticker].average_cost == Decimal("100")
    assert second.positions[ticker].quantity == Decimal("1")
    assert second.positions[ticker].average_cost == Decimal("150")
    assert len(first.trades) == 1
    assert len(second.trades) == 1
    assert get_balance() == Decimal("650")


@pytest.mark.parametrize(
    "quantity",
    [
        Decimal("0"),
        Decimal("-1"),
        Decimal("1.5"),
        Decimal("NaN"),
        Decimal("Infinity"),
        Decimal("9223372036854775808"),
        1.0,
        True,
    ],
)
def test_invalid_buy_quantity_leaves_state_unchanged(
    funded_account, app_snapshot, quantity, mock_market_price
):
    before = app_snapshot()

    with pytest.raises(InvalidQuantityError):
        buy_asset(
            funded_account["portfolio"],
            funded_account["ticker"],
            quantity,
        )
    mock_market_price.assert_not_called()
    assert app_snapshot() == before


@pytest.mark.parametrize(
    "price",
    [
        Decimal("0"),
        Decimal("-1"),
        Decimal("0.00001"),
        Decimal("NaN"),
        Decimal("Infinity"),
        Decimal("922337203685477.5808"),
        100.0,
        True,
    ],
)
def test_invalid_buy_price_leaves_state_unchanged(
    funded_account, app_snapshot, price, mock_market_price
):
    before = app_snapshot()
    mock_market_price.return_value = price
    with pytest.raises(InvalidPriceError):
        buy_asset(
            funded_account["portfolio"],
            funded_account["ticker"],
            Decimal("1"),
        )

    assert app_snapshot() == before


@pytest.mark.parametrize(
    "quantity,price",
    [
        (Decimal("11"), Decimal("100")),
        (Decimal("1"), Decimal("1000.0001")),
    ],
)
def test_insufficient_cash_leaves_state_unchanged(
    funded_account, app_snapshot, quantity, price, mock_market_price
):
    before = app_snapshot()
    mock_market_price.return_value = price
    with pytest.raises(InsufficientFundsError):
        buy_asset(funded_account["portfolio"], funded_account["ticker"], quantity)

    assert app_snapshot() == before


def test_buy_unknown_asset_leaves_state_unchanged(
    funded_account, app_snapshot, mock_market_price
):
    before = app_snapshot()

    with pytest.raises(AssetNotFoundError):
        buy_asset(funded_account["portfolio"], "MISSING", Decimal("1"))

    mock_market_price.assert_not_called()
    assert app_snapshot() == before


def test_buy_with_unknown_portfolio_leaves_state_unchanged(
    funded_account, app_snapshot, mock_market_price
):
    before = app_snapshot()

    with pytest.raises(PortfolioNotFoundError):
        buy_asset(
            "Missing",
            funded_account["ticker"],
            Decimal("1"),
        )

    mock_market_price.assert_not_called()
    assert app_snapshot() == before


def test_buy_value_overflow_leaves_state_unchanged(
    funded_account, app_snapshot, mock_market_price
):
    deposit(Decimal("922337203685477.5807"))
    deposit(Decimal("922337203685477.5807"))
    before = app_snapshot()
    mock_market_price.return_value = Decimal("922337203685477.5807")
    with pytest.raises(InvalidTradeError):
        buy_asset(
            funded_account["portfolio"],
            funded_account["ticker"],
            Decimal("2"),
        )

    assert app_snapshot() == before


def test_price_unavailable_leaves_state_unchanged(
    funded_account, mock_market_price, app_snapshot
):
    mock_market_price.side_effect = PriceUnavailableError(
        "No quote"
    )

    before = app_snapshot()

    with pytest.raises(PriceUnavailableError):
        buy_asset(
            funded_account["portfolio"],
            funded_account["ticker"],
            Decimal("1"),
        )

    mock_market_price.assert_called_once_with("AAPL")
    assert app_snapshot() == before
