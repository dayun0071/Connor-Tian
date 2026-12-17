from decimal import Decimal
from unittest.mock import call

import pytest

from portfolio_tracker.errors import PortfolioNotFoundError
from portfolio_tracker.services.asset_service import (
    add_asset,
    get_asset,
    list_assets,
)
from portfolio_tracker.services.cash_service import get_balance
from portfolio_tracker.services.portfolio_service import (
    clear_selection,
    create_portfolio,
    delete_portfolio,
    get_portfolio,
    get_selected_name,
    list_portfolios,
    select_portfolio,
)
from portfolio_tracker.services.price_service import (
    current_prices,
    get_current_price,
)
from portfolio_tracker.services.trading_service import buy_asset, sell_asset
from portfolio_tracker.storage.database import create_tables
from portfolio_tracker.storage.transactions import configure_storage


@pytest.fixture
def reset_runtime(isolated_database):
    def reset():
        configure_storage(None)
        clear_selection()
        current_prices.clear()
        configure_storage(isolated_database)

    return reset


@pytest.fixture
def recorded_account(funded_account, mock_market_price):
    add_asset("MSFT", "Microsoft")

    # Quotes for the four trades, in execution order.
    mock_market_price.side_effect = [
        Decimal("100"),
        Decimal("150"),
        Decimal("160"),
        Decimal("50"),
    ]
    buy_asset("AAPL", Decimal("2"))
    buy_asset("AAPL", Decimal("3"))
    sell_asset("AAPL", Decimal("2"))

    create_portfolio("Other", "Income")
    select_portfolio("Other")
    buy_asset("MSFT", Decimal("1"))

    assert mock_market_price.call_args_list == [
        call("AAPL"), call("AAPL"), call("AAPL"), call("MSFT"),
    ]
    # Clear both the setup calls and the exhausted price sequence.
    mock_market_price.reset_mock(side_effect=True)
    return funded_account


@pytest.fixture
def closed_account(funded_account, mock_market_price):
    ticker = funded_account["ticker"]
    mock_market_price.side_effect = [Decimal("100"), Decimal("150")]

    buy_asset(ticker, Decimal("2"))
    sell_asset(ticker, Decimal("2"))

    assert mock_market_price.call_args_list == [call(ticker), call(ticker)]
    mock_market_price.reset_mock(side_effect=True)
    return funded_account


def test_runtime_reset_rebuilds_saved_assets_portfolios_cash_and_trades(
    recorded_account, reset_runtime, app_snapshot, mock_market_price,
):
    before = app_snapshot()
    reset_runtime()

    assert get_selected_name() is None
    assert get_balance() == Decimal("620")

    assert {asset.ticker: asset.name for asset in list_assets()} == {
        "AAPL": "Apple",
        "MSFT": "Microsoft",
    }
    assert {p.name: p.strategy for p in list_portfolios()} == {
        "Tech": "Growth",
        "Other": "Income",
    }

    tech = get_portfolio("Tech")

    assert set(tech.positions) == {"AAPL"}
    assert tech.positions["AAPL"].quantity == Decimal("3")
    assert tech.positions["AAPL"].average_cost == Decimal("130")
    assert tech.realized_gain == Decimal("60")
    assert [
        (t.side, t.ticker, t.quantity, t.price, t.realized_gain)
        for t in tech.trades
    ] == [
        ("BUY", "AAPL", Decimal("2"), Decimal("100"), Decimal("0")),
        ("BUY", "AAPL", Decimal("3"), Decimal("150"), Decimal("0")),
        ("SELL", "AAPL", Decimal("2"), Decimal("160"), Decimal("60")),
    ]

    other = get_portfolio("Other")

    assert set(other.positions) == {"MSFT"}
    assert other.positions["MSFT"].quantity == Decimal("1")
    assert other.positions["MSFT"].average_cost == Decimal("50")
    assert other.realized_gain == Decimal("0")
    assert [
        (t.side, t.ticker, t.quantity, t.price, t.realized_gain)
        for t in other.trades
    ] == [
        ("BUY", "MSFT", Decimal("1"), Decimal("50"), Decimal("0")),
    ]

    # Rebuilding stored trades should never require a fresh quote.
    mock_market_price.assert_not_called()

    # Use prices distinct from every previous execution price.
    prices = {"AAPL": Decimal("175"), "MSFT": Decimal("200")}
    mock_market_price.side_effect = prices.__getitem__
    assert get_current_price("AAPL") == Decimal("175")
    assert get_current_price("MSFT") == Decimal("200")
    assert mock_market_price.call_args_list == [call("AAPL"), call("MSFT")]
    assert app_snapshot()["tables"] == before["tables"]


def test_fully_sold_history_and_realized_gain_survive_runtime_reset(
    closed_account, reset_runtime, app_snapshot, mock_market_price,
):
    name = closed_account["portfolio"]
    before = app_snapshot()

    reset_runtime()
    saved = get_portfolio(name)

    assert get_selected_name() is None
    assert saved.positions == {}
    assert saved.realized_gain == Decimal("100")
    assert get_balance() == Decimal("1100")
    assert [
        (t.side, t.quantity, t.price, t.realized_gain)
        for t in saved.trades
    ] == [
        ("BUY", Decimal("2"), Decimal("100"), Decimal("0")),
        ("SELL", Decimal("2"), Decimal("150"), Decimal("100")),
    ]

    mock_market_price.assert_not_called()
    assert app_snapshot()["tables"] == before["tables"]


def test_deleted_portfolio_stays_deleted_after_runtime_reset(
    closed_account, reset_runtime, app_snapshot, mock_market_price,
):
    ticker = closed_account["ticker"]
    name = closed_account["portfolio"]

    delete_portfolio(name)
    before = app_snapshot()

    reset_runtime()

    with pytest.raises(PortfolioNotFoundError):
        get_portfolio(name)

    assert list_portfolios() == []
    assert get_selected_name() is None
    assert get_asset(ticker).name == "Apple"
    assert get_balance() == Decimal("1100")

    mock_market_price.assert_not_called()
    after = app_snapshot()

    assert after["tables"]["trades"] == []
    assert len(after["tables"]["cash_entries"]) == 3
    assert after["tables"] == before["tables"]


def test_creating_tables_again_preserves_existing_data_and_runtime_state(
    recorded_account, isolated_database, app_snapshot, mock_market_price,
):
    before = app_snapshot()

    create_tables(isolated_database)

    assert app_snapshot() == before
    assert get_balance() == Decimal("620")
    mock_market_price.assert_not_called()
