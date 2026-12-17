from decimal import Decimal, Overflow, localcontext

import pytest

from portfolio_tracker.errors import (
    PortfolioNotFoundError,
    PriceUnavailableError,
    ValuationError,
)
from portfolio_tracker.services import valuation_service
from portfolio_tracker.services.asset_service import add_asset
from portfolio_tracker.services.portfolio_service import create_portfolio
from portfolio_tracker.services.trading_service import buy_asset, sell_asset


@pytest.fixture
def quotes(mock_market_price):
    prices = {}

    def lookup(ticker):
        if ticker not in prices:
            raise PriceUnavailableError("No quote available.")
        return prices[ticker]

    mock_market_price.side_effect = lookup
    return prices


@pytest.fixture
def quoted_holdings(funded_account, quotes):
    add_asset("MSFT", "Microsoft")

    # The first quotes set the cost of the two purchases.
    quotes.update({
        "AAPL": Decimal("100"),
        "MSFT": Decimal("50"),
    })
    buy_asset(funded_account["portfolio"], "AAPL", Decimal("2"))
    buy_asset(funded_account["portfolio"], "MSFT", Decimal("3"))

    # Later quotes change the valuation without changing the cost.
    quotes.update({
        "AAPL": Decimal("120"),
        "MSFT": Decimal("40"),
    })
    return funded_account


def test_valuation_calculates_each_position_and_totals_without_changes(
    quoted_holdings, app_snapshot,
):
    before = app_snapshot()
    view = valuation_service.get_portfolio_view(quoted_holdings["portfolio"])
    rows = {row["ticker"]: row for row in view["positions"]}

    assert view["name"] == "Tech"
    assert view["strategy"] == "Growth"
    assert rows == {
        "AAPL": {
            "ticker": "AAPL",
            "quantity": Decimal("2"),
            "average_cost": Decimal("100"),
            "current_price": Decimal("120"),
            "market_value": Decimal("240"),
            "unrealized_gain": Decimal("40"),
        },
        "MSFT": {
            "ticker": "MSFT",
            "quantity": Decimal("3"),
            "average_cost": Decimal("50"),
            "current_price": Decimal("40"),
            "market_value": Decimal("120"),
            "unrealized_gain": Decimal("-30"),
        },
    }
    assert view["market_value"] == Decimal("360")
    assert view["unrealized_gain"] == Decimal("10")
    assert view["realized_gain"] == Decimal("0")
    assert view["missing_prices"] == []
    assert app_snapshot() == before


def test_missing_price_is_unknown_and_totals_include_only_known_values(
    quoted_holdings, quotes, app_snapshot,
):
    del quotes["MSFT"]
    before = app_snapshot()
    view = valuation_service.get_portfolio_view(quoted_holdings["portfolio"])
    rows = {row["ticker"]: row for row in view["positions"]}

    assert rows["AAPL"]["market_value"] == Decimal("240")
    assert rows["MSFT"]["quantity"] == Decimal("3")
    assert rows["MSFT"]["average_cost"] == Decimal("50")
    assert rows["MSFT"]["current_price"] is None
    assert rows["MSFT"]["market_value"] is None
    assert rows["MSFT"]["unrealized_gain"] is None
    assert view["missing_prices"] == ["MSFT"]
    assert view["market_value"] == Decimal("240")
    assert view["unrealized_gain"] == Decimal("40")
    assert app_snapshot() == before


def test_all_missing_prices_produce_zero_known_subtotals(
    quoted_holdings, quotes, app_snapshot,
):
    quotes.clear()
    before = app_snapshot()
    view = valuation_service.get_portfolio_view(quoted_holdings["portfolio"])

    assert len(view["positions"]) == 2
    assert set(view["missing_prices"]) == {"AAPL", "MSFT"}
    assert view["market_value"] == Decimal("0")
    assert view["unrealized_gain"] == Decimal("0")

    for row in view["positions"]:
        assert row["current_price"] is None
        assert row["market_value"] is None
        assert row["unrealized_gain"] is None

    assert app_snapshot() == before


def test_zero_price_is_a_known_price_with_a_full_unrealized_loss(
    quoted_holdings, quotes,
):
    quotes.update({
        "AAPL": Decimal("0"),
        "MSFT": Decimal("50"),
    })
    view = valuation_service.get_portfolio_view(quoted_holdings["portfolio"])
    rows = {row["ticker"]: row for row in view["positions"]}

    assert rows["AAPL"]["current_price"] == Decimal("0")
    assert rows["AAPL"]["market_value"] == Decimal("0")
    assert rows["AAPL"]["unrealized_gain"] == Decimal("-200")
    assert view["market_value"] == Decimal("150")
    assert view["unrealized_gain"] == Decimal("-200")
    assert view["missing_prices"] == []


def test_empty_portfolio_has_zero_totals_and_no_missing_prices(
    funded_account, mock_market_price,
):
    assert valuation_service.get_portfolio_view(funded_account["portfolio"]) == {
        "name": "Tech",
        "strategy": "Growth",
        "positions": [],
        "market_value": Decimal("0"),
        "unrealized_gain": Decimal("0"),
        "realized_gain": Decimal("0"),
        "missing_prices": [],
    }
    mock_market_price.assert_not_called()


def test_partial_sale_keeps_realized_and_unrealized_gains_separate(
    quoted_holdings, quotes,
):
    quotes["AAPL"] = Decimal("130")
    sell_asset(quoted_holdings["portfolio"], "AAPL", Decimal("1"))

    quotes["AAPL"] = Decimal("120")
    view = valuation_service.get_portfolio_view(quoted_holdings["portfolio"])

    assert view["market_value"] == Decimal("240")
    assert view["unrealized_gain"] == Decimal("-10")
    assert view["realized_gain"] == Decimal("30")
    assert view["missing_prices"] == []


def test_closed_position_keeps_realized_gain_without_needing_a_quote(
    funded_account, quotes, mock_market_price,
):
    quotes["AAPL"] = Decimal("100")
    buy_asset(funded_account["portfolio"], "AAPL", Decimal("2"))
    quotes["AAPL"] = Decimal("150")
    sell_asset(funded_account["portfolio"], "AAPL", Decimal("2"))

    quotes.clear()
    mock_market_price.reset_mock()
    view = valuation_service.get_portfolio_view(funded_account["portfolio"])

    mock_market_price.assert_not_called()
    assert view["positions"] == []
    assert view["market_value"] == Decimal("0")
    assert view["unrealized_gain"] == Decimal("0")
    assert view["realized_gain"] == Decimal("100")
    assert view["missing_prices"] == []


def test_valuation_uses_only_the_named_portfolio(quoted_holdings, quotes):
    quotes["AAPL"] = Decimal("130")
    sell_asset(quoted_holdings["portfolio"], "AAPL", Decimal("1"))

    create_portfolio("Other", "Income")
    quotes["AAPL"] = Decimal("80")
    buy_asset("Other", "AAPL", Decimal("1"))

    quotes["AAPL"] = Decimal("120")
    other = valuation_service.get_portfolio_view("Other")

    assert [row["ticker"] for row in other["positions"]] == ["AAPL"]
    assert other["market_value"] == Decimal("120")
    assert other["unrealized_gain"] == Decimal("40")
    assert other["realized_gain"] == Decimal("0")

    tech = valuation_service.get_portfolio_view(quoted_holdings["portfolio"])

    assert tech["market_value"] == Decimal("240")
    assert tech["unrealized_gain"] == Decimal("-10")
    assert tech["realized_gain"] == Decimal("30")


def test_changing_quotes_updates_valuation_without_changing_saved_state(
    quoted_holdings, quotes, app_snapshot,
):
    before = app_snapshot()
    first = valuation_service.get_portfolio_view(quoted_holdings["portfolio"])

    assert first["market_value"] == Decimal("360")
    assert first["unrealized_gain"] == Decimal("10")

    quotes["AAPL"] = Decimal("90")
    second = valuation_service.get_portfolio_view(quoted_holdings["portfolio"])

    assert second["market_value"] == Decimal("300")
    assert second["unrealized_gain"] == Decimal("-50")
    assert app_snapshot() == before


def test_valuation_with_unknown_portfolio_leaves_state_unchanged(
    funded_account, mock_market_price, app_snapshot,
):
    before = app_snapshot()

    with pytest.raises(PortfolioNotFoundError):
        valuation_service.get_portfolio_view("Missing")

    mock_market_price.assert_not_called()
    assert app_snapshot() == before


@pytest.mark.parametrize(
    "price",
    [
        Decimal("NaN"),
        Decimal("sNaN"),
        Decimal("Infinity"),
        Decimal("-Infinity"),
    ],
)
def test_nonfinite_quote_is_rejected_without_changing_state(
    quoted_holdings, quotes, app_snapshot, price,
):
    quotes["AAPL"] = price
    before = app_snapshot()

    with pytest.raises(ValuationError):
        valuation_service.get_portfolio_view(quoted_holdings["portfolio"])

    assert app_snapshot() == before


@pytest.mark.parametrize(
    "aapl,msft",
    [("9e6", "40"), ("3e6", "2e6")],
    ids=["position-overflow", "total-overflow"],
)
def test_unrepresentable_valuation_leaves_state_unchanged(
    quoted_holdings, quotes, app_snapshot, aapl, msft,
):
    quotes.update({
        "AAPL": Decimal(aapl),
        "MSFT": Decimal(msft),
    })
    before = app_snapshot()

    with localcontext() as context:
        context.Emax = 6
        context.traps[Overflow] = True

        with pytest.raises(ValuationError):
            valuation_service.get_portfolio_view(quoted_holdings["portfolio"])

    assert app_snapshot() == before
