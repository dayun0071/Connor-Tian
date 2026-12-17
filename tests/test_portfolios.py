from decimal import Decimal

import pytest

from portfolio_tracker.errors import (
    DuplicatePortfolioError,
    InvalidPortfolioError,
    NoPortfolioSelectedError,
    PortfolioNotEmptyError,
    PortfolioNotFoundError,
)
from portfolio_tracker.services.cash_service import get_balance
from portfolio_tracker.services.portfolio_service import (
    clear_selection,
    create_portfolio,
    delete_portfolio,
    get_portfolio,
    get_selected_name,
    get_selected_portfolio,
    list_portfolios,
    select_portfolio,
)
from portfolio_tracker.services.trading_service import buy_asset, sell_asset


def test_empty_account_has_no_portfolios_or_selection():
    assert list_portfolios() == []
    assert get_selected_name() is None


def test_create_trims_text_and_saves_an_empty_portfolio():
    create_portfolio("  Tech  ", "  Growth  ")
    saved = get_portfolio("tech")

    assert saved.name == "Tech"
    assert saved.strategy == "Growth"
    assert saved.positions == {}
    assert saved.trades == []
    assert saved.realized_gain == Decimal("0")
    assert [(p.name, p.strategy) for p in list_portfolios()] == [
        ("Tech", "Growth"),
    ]
    assert get_selected_name() is None


@pytest.mark.parametrize(
    "name,strategy",
    [("A", "B"), ("N" * 120, "S" * 255)],
)
def test_portfolio_accepts_valid_text_length_boundaries(name, strategy):
    create_portfolio(name, strategy)
    saved = get_portfolio(name)

    assert saved.name == name
    assert saved.strategy == strategy


def test_selection_can_switch_using_normalized_names(funded_account):
    create_portfolio("Other", "Income")
    selected = select_portfolio("  oThEr  ")

    assert selected.name == "Other"
    assert get_selected_name() == "Other"
    assert get_selected_portfolio().strategy == "Income"

    select_portfolio("  tEcH  ")

    assert get_selected_name() == "Tech"
    assert get_selected_portfolio().strategy == "Growth"
    assert {p.name for p in list_portfolios()} == {"Tech", "Other"}
    assert get_balance() == Decimal("1000")


def test_accented_and_unaccented_names_are_distinct():
    create_portfolio("Cafe", "First")
    create_portfolio("Café", "Second")

    assert get_portfolio("CAFE").strategy == "First"
    assert get_portfolio("CAFÉ").strategy == "Second"
    assert len(list_portfolios()) == 2


@pytest.mark.parametrize(
    "existing,duplicate",
    [
        ("Tech", "Tech"),
        ("Tech", "tech"),
        ("Tech", "  TECH  "),
        ("Straße", "STRASSE"),
    ],
)
def test_duplicate_name_is_rejected_without_changing_state(
    app_snapshot, existing, duplicate,
):
    create_portfolio(existing, "Growth")
    select_portfolio(existing)
    before = app_snapshot()

    with pytest.raises(DuplicatePortfolioError):
        create_portfolio(duplicate, "Different strategy")

    assert app_snapshot() == before


@pytest.mark.parametrize(
    "name,strategy",
    [
        ("", "Growth"),
        ("   ", "Growth"),
        ("New", ""),
        ("New", "   "),
        ("N" * 121, "Growth"),
        ("New", "S" * 256),
        (None, "Growth"),
        ("New", None),
    ],
)
def test_invalid_portfolio_details_leave_state_unchanged(
    funded_account, app_snapshot, name, strategy,
):
    before = app_snapshot()

    with pytest.raises(InvalidPortfolioError):
        create_portfolio(name, strategy)

    assert app_snapshot() == before


@pytest.mark.parametrize(
    "operation",
    [get_portfolio, select_portfolio, delete_portfolio],
    ids=["get", "select", "delete"],
)
def test_unknown_portfolio_leaves_state_unchanged(
    funded_account, app_snapshot, operation,
):
    before = app_snapshot()

    with pytest.raises(PortfolioNotFoundError):
        operation("Missing")

    assert app_snapshot() == before


@pytest.mark.parametrize(
    "operation",
    [get_portfolio, select_portfolio, delete_portfolio],
    ids=["get", "select", "delete"],
)
def test_nontext_portfolio_name_leaves_state_unchanged(
    funded_account, app_snapshot, operation,
):
    before = app_snapshot()

    with pytest.raises(InvalidPortfolioError):
        operation(None)

    assert app_snapshot() == before


def test_reading_without_selection_leaves_state_unchanged(
    funded_account, app_snapshot,
):
    clear_selection()
    before = app_snapshot()

    with pytest.raises(NoPortfolioSelectedError):
        get_selected_portfolio()

    assert app_snapshot() == before


def test_cannot_delete_a_portfolio_that_still_holds_shares(
    funded_account, app_snapshot, mock_market_price,
):
    buy_asset(
        funded_account["ticker"],
        Decimal("1"),
    )
    create_portfolio("Other", "Income")
    select_portfolio("Other")
    before = app_snapshot()

    with pytest.raises(PortfolioNotEmptyError):
        delete_portfolio("  tEcH  ")

    mock_market_price.assert_called_once_with(funded_account["ticker"])
    assert app_snapshot() == before


def test_deleting_selected_empty_portfolio_clears_selection(
    funded_account, app_snapshot,
):
    before = app_snapshot()
    delete_portfolio(funded_account["portfolio"])
    after = app_snapshot()

    assert list_portfolios() == []
    assert get_selected_name() is None
    assert get_balance() == Decimal("1000")
    assert after["tables"]["portfolios"] == []
    assert after["tables"]["assets"] == before["tables"]["assets"]
    assert (
        after["tables"]["cash_entries"]
        == before["tables"]["cash_entries"]
    )


def test_deleting_another_closed_portfolio_keeps_selected_holdings(
    funded_account, app_snapshot, mock_market_price,
):
    ticker = funded_account["ticker"]
    mock_market_price.side_effect = [Decimal("100"), Decimal("50"), Decimal("70")]

    buy_asset(ticker, Decimal("1"))

    create_portfolio("Other", "Income")
    select_portfolio("Other")
    buy_asset(ticker, Decimal("1"))
    sell_asset(ticker, Decimal("1"))
    select_portfolio(funded_account["portfolio"])

    delete_portfolio("Other")
    saved = get_selected_portfolio()

    assert mock_market_price.call_count == 3
    assert get_selected_name() == "Tech"
    assert saved.positions[ticker].quantity == Decimal("1")
    assert saved.positions[ticker].average_cost == Decimal("100")
    assert saved.realized_gain == Decimal("0")
    assert [(t.side, t.quantity, t.price) for t in saved.trades] == [
        ("BUY", Decimal("1"), Decimal("100")),
    ]
    assert [p.name for p in list_portfolios()] == ["Tech"]
    assert get_balance() == Decimal("920")
    assert len(app_snapshot()["tables"]["trades"]) == 1


def test_deleting_closed_portfolio_removes_history_but_keeps_cash(
    funded_account, app_snapshot, mock_market_price,
):
    ticker = funded_account["ticker"]
    name = funded_account["portfolio"]
    mock_market_price.side_effect = [Decimal("100"), Decimal("150")]

    buy_asset(ticker, Decimal("2"))
    sell_asset(ticker, Decimal("2"))

    assert get_portfolio(name).realized_gain == Decimal("100")
    before = app_snapshot()

    delete_portfolio(name)
    after = app_snapshot()

    assert mock_market_price.call_count == 2
    assert list_portfolios() == []
    assert get_selected_name() is None
    assert get_balance() == Decimal("1100")
    assert after["tables"]["portfolios"] == []
    assert after["tables"]["trades"] == []
    assert after["tables"]["assets"] == before["tables"]["assets"]
    assert after["tables"]["cash_entries"] == [
        (entry_id, kind, units, None, occurred_at)
        for entry_id, kind, units, trade_id, occurred_at
        in before["tables"]["cash_entries"]
    ]

    create_portfolio(name, "New strategy")
    recreated = get_portfolio(name)

    assert recreated.positions == {}
    assert recreated.trades == []
    assert recreated.realized_gain == Decimal("0")
    assert get_balance() == Decimal("1100")
