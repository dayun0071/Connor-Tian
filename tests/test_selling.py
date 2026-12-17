from decimal import Decimal
from unittest.mock import call

import pytest

from portfolio_tracker.errors import (
    AssetNotFoundError,
    InsufficientSharesError,
    InvalidPriceError,
    InvalidQuantityError,
    InvalidTradeError,
    PortfolioNotFoundError,
    PriceUnavailableError,
)
from portfolio_tracker.services.cash_service import get_balance
from portfolio_tracker.services.portfolio_service import (
    create_portfolio,
    get_portfolio,
)
from portfolio_tracker.services.trading_service import buy_asset, sell_asset


@pytest.fixture
def holding_account(funded_account, mock_market_price):
    ticker = funded_account["ticker"]

    mock_market_price.return_value = Decimal("100")
    buy_asset(funded_account["portfolio"], ticker, Decimal("2"))

    mock_market_price.return_value = Decimal("150")
    buy_asset(funded_account["portfolio"], ticker, Decimal("3"))

    # Start each sale test with 5 shares at an average cost of 130 and 350 cash.
    # Exclude the two setup purchases from the test's quote count.
    mock_market_price.reset_mock()
    return funded_account


@pytest.mark.parametrize(
    "quantity,price,remaining,cash,gain",
    [
        ("2", "160", "3", "670", "60"),
        ("2", "100", "3", "550", "-60"),
        ("2", "130", "3", "610", "0"),
        ("5", "150", "0", "1100", "100"),
        # The trading service accepts a zero sale price at its lower boundary.
        ("5", "0", "0", "350", "-650"),
        ("5", "0.0001", "0", "350.0005", "-649.9995"),
    ],
)
def test_sale_saves_cash_holdings_and_realized_gain(
    holding_account, mock_market_price, quantity, price, remaining, cash, gain,
):
    mock_market_price.return_value = Decimal(price)

    trade, position, total_gain = sell_asset(
        holding_account["portfolio"], " aapl ", Decimal(quantity),
    )

    mock_market_price.assert_called_once_with("AAPL")
    saved = get_portfolio(holding_account["portfolio"])

    assert get_balance() == Decimal(cash)
    assert total_gain == Decimal(gain)
    assert saved.realized_gain == Decimal(gain)
    assert trade.realized_gain == Decimal(gain)
    assert len(saved.trades) == 3

    sale = saved.trades[-1]
    assert sale.side == "SELL"
    assert sale.ticker == "AAPL"
    assert sale.quantity == Decimal(quantity)
    assert sale.price == Decimal(price)
    assert sale.realized_gain == Decimal(gain)

    if remaining == "0":
        assert position is None
        assert saved.positions == {}
    else:
        assert position.quantity == Decimal(remaining)
        assert position.average_cost == Decimal("130")
        assert set(saved.positions) == {"AAPL"}
        assert saved.positions["AAPL"].quantity == Decimal(remaining)
        assert saved.positions["AAPL"].average_cost == Decimal("130")


def test_sales_accumulate_profit_and_loss_after_full_exit(
    holding_account, mock_market_price,
):
    ticker = holding_account["ticker"]
    mock_market_price.side_effect = [Decimal("160"), Decimal("100")]

    sell_asset(holding_account["portfolio"], ticker, Decimal("2"))
    _, position, total_gain = sell_asset(
        holding_account["portfolio"], ticker, Decimal("3"),
    )

    assert mock_market_price.call_args_list == [call(ticker), call(ticker)]
    saved = get_portfolio(holding_account["portfolio"])
    assert position is None
    assert saved.positions == {}
    assert total_gain == Decimal("-30")
    assert saved.realized_gain == Decimal("-30")
    assert get_balance() == Decimal("970")
    assert [trade.realized_gain for trade in saved.trades] == [
        Decimal("0"),
        Decimal("0"),
        Decimal("60"),
        Decimal("-90"),
    ]


def test_rebuy_after_full_exit_keeps_old_gain_and_starts_new_cost(
    holding_account, mock_market_price,
):
    ticker = holding_account["ticker"]
    mock_market_price.side_effect = [Decimal("150"), Decimal("80")]

    sell_asset(holding_account["portfolio"], ticker, Decimal("5"))
    buy_asset(holding_account["portfolio"], ticker, Decimal("2"))

    assert mock_market_price.call_args_list == [call(ticker), call(ticker)]
    saved = get_portfolio(holding_account["portfolio"])
    assert saved.positions[ticker].quantity == Decimal("2")
    assert saved.positions[ticker].average_cost == Decimal("80")
    assert saved.realized_gain == Decimal("100")
    assert get_balance() == Decimal("940")
    assert [trade.side for trade in saved.trades] == [
        "BUY", "BUY", "SELL", "BUY",
    ]


def test_buy_after_partial_sale_uses_only_remaining_shares(
    holding_account, mock_market_price,
):
    ticker = holding_account["ticker"]
    mock_market_price.side_effect = [Decimal("160"), Decimal("170")]

    sell_asset(holding_account["portfolio"], ticker, Decimal("2"))
    buy_asset(holding_account["portfolio"], ticker, Decimal("1"))

    assert mock_market_price.call_args_list == [call(ticker), call(ticker)]
    saved = get_portfolio(holding_account["portfolio"])
    assert saved.positions[ticker].quantity == Decimal("4")
    assert saved.positions[ticker].average_cost == Decimal("140")
    assert saved.realized_gain == Decimal("60")
    assert get_balance() == Decimal("500")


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
def test_invalid_sell_quantity_leaves_state_unchanged(
    holding_account, app_snapshot, quantity, mock_market_price,
):
    before = app_snapshot()

    with pytest.raises(InvalidQuantityError):
        sell_asset(holding_account["portfolio"], holding_account["ticker"], quantity)

    mock_market_price.assert_not_called()
    assert app_snapshot() == before


@pytest.mark.parametrize(
    "price",
    [
        Decimal("-1"),
        Decimal("0.00001"),
        Decimal("NaN"),
        Decimal("Infinity"),
        Decimal("922337203685477.5808"),
        100.0,
        True,
    ],
)
def test_invalid_sell_price_leaves_state_unchanged(
    holding_account, app_snapshot, price, mock_market_price,
):
    mock_market_price.return_value = price
    before = app_snapshot()

    with pytest.raises(InvalidPriceError):
        sell_asset(
            holding_account["portfolio"], holding_account["ticker"], Decimal("1"),
        )

    mock_market_price.assert_called_once_with("AAPL")
    assert app_snapshot() == before


def test_overselling_leaves_state_unchanged(
    holding_account, app_snapshot, mock_market_price,
):
    before = app_snapshot()

    with pytest.raises(InsufficientSharesError):
        sell_asset(
            holding_account["portfolio"], holding_account["ticker"], Decimal("6"),
        )

    mock_market_price.assert_not_called()
    assert app_snapshot() == before


def test_selling_without_holdings_leaves_state_unchanged(
    funded_account, app_snapshot, mock_market_price,
):
    before = app_snapshot()

    with pytest.raises(InsufficientSharesError):
        sell_asset(
            funded_account["portfolio"], funded_account["ticker"], Decimal("1"),
        )

    mock_market_price.assert_not_called()
    assert app_snapshot() == before


def test_cannot_sell_shares_held_in_another_portfolio(
    holding_account, app_snapshot, mock_market_price,
):
    create_portfolio("Other", "Different strategy")
    before = app_snapshot()

    with pytest.raises(InsufficientSharesError):
        sell_asset("Other", holding_account["ticker"], Decimal("1"))

    mock_market_price.assert_not_called()
    assert app_snapshot() == before


def test_selling_unknown_asset_leaves_state_unchanged(
    holding_account, app_snapshot, mock_market_price,
):
    before = app_snapshot()

    with pytest.raises(AssetNotFoundError):
        sell_asset(holding_account["portfolio"], "MISSING", Decimal("1"))

    mock_market_price.assert_not_called()
    assert app_snapshot() == before


def test_selling_with_unknown_portfolio_leaves_state_unchanged(
    holding_account, app_snapshot, mock_market_price,
):
    before = app_snapshot()

    with pytest.raises(PortfolioNotFoundError):
        sell_asset("Missing", holding_account["ticker"], Decimal("1"))

    mock_market_price.assert_not_called()
    assert app_snapshot() == before


def test_sale_value_overflow_leaves_state_unchanged(
    holding_account, app_snapshot, mock_market_price,
):
    mock_market_price.return_value = Decimal("922337203685477.5807")
    before = app_snapshot()

    with pytest.raises(InvalidTradeError):
        sell_asset(
            holding_account["portfolio"], holding_account["ticker"], Decimal("2"),
        )

    mock_market_price.assert_called_once_with("AAPL")
    assert app_snapshot() == before


def test_sell_price_unavailable_leaves_state_unchanged(
    holding_account, app_snapshot, mock_market_price,
):
    mock_market_price.side_effect = PriceUnavailableError("No quote")
    before = app_snapshot()

    with pytest.raises(PriceUnavailableError):
        sell_asset(
            holding_account["portfolio"], holding_account["ticker"], Decimal("1"),
        )

    mock_market_price.assert_called_once_with("AAPL")
    assert app_snapshot() == before
