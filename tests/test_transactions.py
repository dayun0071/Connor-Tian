from decimal import Decimal
from unittest.mock import call

import pytest
from sqlalchemy.exc import SQLAlchemyError

from portfolio_tracker.errors import DatabaseError
from portfolio_tracker.services.asset_service import (
    add_asset,
    get_asset,
    list_assets,
)
from portfolio_tracker.services.cash_service import deposit, get_balance
from portfolio_tracker.services.portfolio_service import (
    create_portfolio,
    delete_portfolio,
    get_portfolio,
    get_selected_name,
    list_portfolios,
)
from portfolio_tracker.services.trading_service import buy_asset, sell_asset
from portfolio_tracker.storage.asset_store import AssetStore
from portfolio_tracker.storage.cash_store import CashStore
from portfolio_tracker.storage.portfolio_store import PortfolioStore
from portfolio_tracker.storage.trade_store import TradeStore


def fail_after_write(patch, store_class, method_name):
    original = getattr(store_class, method_name)
    reached = []
    failure = SQLAlchemyError("Simulated failure after flush")

    def failing_method(store, *args, **kwargs):
        original(store, *args, **kwargs)
        store._session.flush()
        reached.append(True)
        raise failure

    patch.setattr(store_class, method_name, failing_method)
    return reached, failure


@pytest.fixture
def trading_account(funded_account, mock_market_price):
    ticker = funded_account["ticker"]
    mock_market_price.return_value = Decimal("100")
    buy_asset(ticker, Decimal("2"))

    # Count quotes for the failed trade and retry separately from setup.
    mock_market_price.assert_called_once_with(ticker)
    mock_market_price.reset_mock()
    return funded_account


@pytest.mark.parametrize(
    "store_class,method_name",
    [
        (TradeStore, "add"),
        (CashStore, "add_for_trade"),
    ],
    ids=["after-trade-write", "after-cash-write"],
)
@pytest.mark.parametrize(
    "operation,quantity,average,cash,gain",
    [
        (buy_asset, "3", "110", "670", "0"),
        (sell_asset, "1", "100", "930", "30"),
    ],
    ids=["buy", "sell"],
)
def test_trade_failure_rolls_back_all_changes_and_allows_retry(
    trading_account, app_snapshot, monkeypatch, mock_market_price,
    store_class, method_name, operation, quantity, average, cash, gain,
):
    ticker = trading_account["ticker"]
    mock_market_price.return_value = Decimal("130")
    before = app_snapshot()

    with monkeypatch.context() as patch:
        reached, failure = fail_after_write(
            patch, store_class, method_name,
        )

        with pytest.raises(DatabaseError) as error:
            operation(ticker, Decimal("1"))

    assert reached == [True]
    assert error.value.__cause__ is failure
    mock_market_price.assert_called_once_with(ticker)
    assert app_snapshot() == before

    # The failing database patch is gone. Retry at the same quoted price.
    operation(ticker, Decimal("1"))
    assert mock_market_price.call_args_list == [call(ticker), call(ticker)]
    saved = get_portfolio(trading_account["portfolio"])

    assert saved.positions[ticker].quantity == Decimal(quantity)
    assert saved.positions[ticker].average_cost == Decimal(average)
    assert saved.realized_gain == Decimal(gain)
    assert get_balance() == Decimal(cash)
    assert len(saved.trades) == 2
    assert saved.trades[-1].price == Decimal("130")
    assert len(app_snapshot()["tables"]["cash_entries"]) == 3


def test_failed_deposit_is_rolled_back_and_can_be_retried(
    funded_account, app_snapshot, monkeypatch,
):
    before = app_snapshot()

    with monkeypatch.context() as patch:
        reached, failure = fail_after_write(
            patch, CashStore, "add_deposit",
        )

        with pytest.raises(DatabaseError) as error:
            deposit(Decimal("25"))

    assert reached == [True]
    assert error.value.__cause__ is failure
    assert app_snapshot() == before

    assert deposit(Decimal("25")) == Decimal("1025")
    assert get_balance() == Decimal("1025")
    assert len(app_snapshot()["tables"]["cash_entries"]) == 2


def test_failed_asset_creation_is_rolled_back_and_can_be_retried(
    funded_account, app_snapshot, monkeypatch,
):
    before = app_snapshot()

    with monkeypatch.context() as patch:
        reached, failure = fail_after_write(
            patch, AssetStore, "add",
        )

        with pytest.raises(DatabaseError) as error:
            add_asset("MSFT", "Microsoft")

    assert reached == [True]
    assert error.value.__cause__ is failure
    assert app_snapshot() == before

    add_asset("MSFT", "Microsoft")

    assert get_asset("MSFT").name == "Microsoft"
    assert {asset.ticker for asset in list_assets()} == {"AAPL", "MSFT"}


def test_failed_portfolio_creation_is_rolled_back_and_can_be_retried(
    funded_account, app_snapshot, monkeypatch,
):
    before = app_snapshot()

    with monkeypatch.context() as patch:
        reached, failure = fail_after_write(
            patch, PortfolioStore, "add",
        )

        with pytest.raises(DatabaseError) as error:
            create_portfolio("Other", "Income")

    assert reached == [True]
    assert error.value.__cause__ is failure
    assert app_snapshot() == before

    create_portfolio("Other", "Income")

    assert get_portfolio("Other").strategy == "Income"
    assert {p.name for p in list_portfolios()} == {"Tech", "Other"}
    assert get_selected_name() == "Tech"
    assert get_balance() == Decimal("1000")


def test_failed_deletion_restores_portfolio_history_cash_and_selection(
    funded_account, app_snapshot, monkeypatch, mock_market_price,
):
    ticker = funded_account["ticker"]
    name = funded_account["portfolio"]

    mock_market_price.side_effect = [Decimal("100"), Decimal("150")]
    buy_asset(ticker, Decimal("2"))
    sell_asset(ticker, Decimal("2"))
    assert mock_market_price.call_args_list == [call(ticker), call(ticker)]

    # Neither deleting the closed portfolio nor retrying needs a new quote.
    mock_market_price.reset_mock(side_effect=True)
    before = app_snapshot()

    with monkeypatch.context() as patch:
        reached, failure = fail_after_write(
            patch, PortfolioStore, "delete",
        )

        with pytest.raises(DatabaseError) as error:
            delete_portfolio(name)

    assert reached == [True]
    assert error.value.__cause__ is failure
    mock_market_price.assert_not_called()
    assert app_snapshot() == before
    assert get_portfolio(name).realized_gain == Decimal("100")

    delete_portfolio(name)

    mock_market_price.assert_not_called()
    assert list_portfolios() == []
    assert get_selected_name() is None
    assert get_balance() == Decimal("1100")
    assert app_snapshot()["tables"]["trades"] == []
