from decimal import Decimal

import pytest

from portfolio_tracker.errors import (
    DuplicatePortfolioError,
    InvalidPortfolioError,
    PortfolioNotEmptyError,
    PortfolioNotFoundError,
)
from portfolio_tracker.services.cash_service import get_balance
from portfolio_tracker.services.portfolio_service import (
    create_portfolio,
    delete_portfolio,
    get_portfolio,
    list_portfolios,
)
from portfolio_tracker.services.trading_service import buy_asset, sell_asset
from portfolio_tracker.services.valuation_service import get_portfolio_view


def test_empty_account_has_no_portfolios():
    assert list_portfolios() == []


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


@pytest.mark.parametrize(
    "name,strategy",
    [("A", "B"), ("N" * 120, "S" * 255)],
)
def test_portfolio_accepts_valid_text_length_boundaries(name, strategy):
    create_portfolio(name, strategy)
    saved = get_portfolio(name)

    assert saved.name == name
    assert saved.strategy == strategy


def test_lookups_normalize_each_portfolio_name(funded_account):
    create_portfolio("Other", "Income")
    other = get_portfolio("  oThEr  ")
    tech = get_portfolio("  tEcH  ")

    assert (other.name, other.strategy) == ("Other", "Income")
    assert (tech.name, tech.strategy) == ("Tech", "Growth")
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
        ("/Tech", "Growth"),
        ("  /Tech", "Growth"),
        ("/", "Growth"),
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
    [get_portfolio, get_portfolio_view, delete_portfolio],
    ids=["get", "summary", "delete"],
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
    [get_portfolio, get_portfolio_view, delete_portfolio],
    ids=["get", "summary", "delete"],
)
def test_nontext_portfolio_name_leaves_state_unchanged(
    funded_account, app_snapshot, operation,
):
    before = app_snapshot()

    with pytest.raises(InvalidPortfolioError):
        operation(None)

    assert app_snapshot() == before


def test_deleting_one_portfolio_does_not_redirect_lookups(
    funded_account, app_snapshot,
):
    create_portfolio("Other", "Income")
    delete_portfolio("Tech")
    before = app_snapshot()

    with pytest.raises(PortfolioNotFoundError):
        get_portfolio("Tech")

    assert get_portfolio("Other").strategy == "Income"
    assert app_snapshot() == before


def test_cannot_delete_a_portfolio_that_still_holds_shares(
    funded_account, app_snapshot, mock_market_price,
):
    buy_asset(
        funded_account["portfolio"],
        funded_account["ticker"],
        Decimal("1"),
    )
    create_portfolio("Other", "Income")
    before = app_snapshot()

    with pytest.raises(PortfolioNotEmptyError):
        delete_portfolio("  tEcH  ")

    mock_market_price.assert_called_once_with(funded_account["ticker"])
    assert app_snapshot() == before


def test_deleting_an_empty_portfolio_preserves_cash_and_assets(
    funded_account, app_snapshot,
):
    before = app_snapshot()
    delete_portfolio(funded_account["portfolio"])
    after = app_snapshot()

    assert list_portfolios() == []
    assert get_balance() == Decimal("1000")
    assert after["tables"]["portfolios"] == []
    assert after["tables"]["assets"] == before["tables"]["assets"]
    assert (
        after["tables"]["cash_entries"]
        == before["tables"]["cash_entries"]
    )


def test_deleting_another_closed_portfolio_keeps_tech_holdings(
    funded_account, app_snapshot, mock_market_price,
):
    ticker = funded_account["ticker"]
    mock_market_price.side_effect = [Decimal("100"), Decimal("50"), Decimal("70")]

    buy_asset(funded_account["portfolio"], ticker, Decimal("1"))

    create_portfolio("Other", "Income")
    buy_asset("Other", ticker, Decimal("1"))
    sell_asset("Other", ticker, Decimal("1"))

    delete_portfolio("Other")
    saved = get_portfolio(funded_account["portfolio"])

    assert mock_market_price.call_count == 3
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

    buy_asset(name, ticker, Decimal("2"))
    sell_asset(name, ticker, Decimal("2"))

    assert get_portfolio(name).realized_gain == Decimal("100")
    before = app_snapshot()

    delete_portfolio(name)
    after = app_snapshot()

    assert mock_market_price.call_count == 2
    assert list_portfolios() == []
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
