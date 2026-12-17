from decimal import Decimal

import pytest

from portfolio_tracker.errors import PriceUnavailableError


PORTFOLIOS_URL = "/portfolios"
TECH_URL = "/portfolios/Tech"
TECH = {"name": "Tech", "strategy": "Growth"}
OTHER = {"name": "Other", "strategy": "Income"}


def assert_portfolios(client, expected):
    response = client.get(PORTFOLIOS_URL)
    assert response.status_code == 200
    assert response.is_json
    body = response.get_json()
    assert set(body) == {"portfolios"}
    assert isinstance(body["portfolios"], list)
    actual = sorted(body["portfolios"], key=lambda item: item["name"])
    assert actual == sorted(expected, key=lambda item: item["name"])


def assert_error(response, status, message):
    assert response.status_code == status
    assert response.is_json
    assert response.get_json() == {"error": {"message": message, "details": []}}


def assert_balance(client, expected):
    response = client.get("/account/balance")
    assert response.status_code == 200
    assert response.get_json() == {"balance": expected}


def get_summary(client, name="Tech"):
    response = client.get(f"/portfolios/{name}/summary")
    assert response.status_code == 200
    assert response.is_json
    return response.get_json()


def assert_totals(summary, market_value, unrealized_gain, realized_gain):
    # Check that money travels as text, then compare exact decimal values.
    expected = {
        "market_value": market_value,
        "unrealized_gain": unrealized_gain,
        "realized_gain": realized_gain,
    }
    for field, value in expected.items():
        assert isinstance(summary[field], str)
        assert Decimal(summary[field]) == Decimal(value)


@pytest.fixture
def client_with_portfolio(client):
    response = client.post(PORTFOLIOS_URL, json=TECH)
    assert response.status_code == 201
    assert response.get_json() == TECH
    assert_portfolios(client, [TECH])
    return client


@pytest.fixture
def quoted_holdings(client, funded_account, mock_market_price):
    # funded_account provides Tech, AAPL and 1000 in shared cash.
    response = client.post("/assets", json={"ticker": "MSFT", "name": "Microsoft"})
    assert response.status_code == 201

    prices = {"AAPL": Decimal("100"), "MSFT": Decimal("50")}

    def lookup(ticker):
        if ticker not in prices:
            raise PriceUnavailableError("No quote available.")
        return prices[ticker]

    mock_market_price.side_effect = lookup
    for ticker, quantity in [("AAPL", "2"), ("MSFT", "3")]:
        purchase = client.post(
            f"{TECH_URL}/purchases",
            json={"ticker": ticker, "quantity": quantity},
        )
        assert purchase.status_code == 201
        assert purchase.get_json()["quantity"] == quantity

    assert_balance(client, "650.0000")

    # Change the market quotes but keep the original purchase costs.
    prices.update({"AAPL": Decimal("120"), "MSFT": Decimal("40")})
    mock_market_price.reset_mock()
    return prices


# List and create portfolios.


def test_new_account_has_an_empty_portfolio_list(client, app_snapshot):
    before = app_snapshot()
    assert_portfolios(client, [])
    assert app_snapshot() == before


def test_list_returns_all_names_and_strategies_without_changing_data(
    client_with_portfolio, app_snapshot,
):
    client = client_with_portfolio
    response = client.post(PORTFOLIOS_URL, json=OTHER)
    assert response.status_code == 201
    assert response.get_json() == OTHER

    before = app_snapshot()
    assert_portfolios(client, [TECH, OTHER])
    assert app_snapshot() == before


@pytest.mark.parametrize(
    "name,strategy",
    [
        ("Tech", "Growth"),
        ("  Tech  ", "  Long term growth  "),
        ("A", "B"),
        ("N" * 120, "S" * 255),
    ],
    ids=["ordinary", "trim-spaces", "minimum-length", "maximum-length"],
)
def test_create_returns_and_saves_the_portfolio(client, name, strategy):
    response = client.post(PORTFOLIOS_URL, json={"name": name, "strategy": strategy})
    expected = {"name": name.strip(), "strategy": strategy.strip()}

    assert response.status_code == 201
    assert response.is_json
    assert response.get_json() == expected
    assert_portfolios(client, [expected])


def test_slash_inside_name_keeps_the_portfolio_distinct(client_with_portfolio):
    client = client_with_portfolio
    other = {"name": "Tech/Income", "strategy": "Income"}
    response = client.post(PORTFOLIOS_URL, json=other)

    assert response.status_code == 201
    assert response.get_json() == other
    assert_portfolios(client, [TECH, other])

    summary = get_summary(client, "Tech/Income")
    assert summary["name"] == "Tech/Income"
    assert summary["strategy"] == "Income"
    assert get_summary(client, "Tech")["name"] == "Tech"


@pytest.mark.parametrize("name", ["Tech", "tech", "  TeCh  "])
def test_duplicate_name_does_not_overwrite_the_original_strategy(
    client_with_portfolio, app_snapshot, name,
):
    client = client_with_portfolio
    before = app_snapshot()
    response = client.post(PORTFOLIOS_URL, json={"name": name, "strategy": "Income"})

    assert_error(response, 409, f"Portfolio '{name.strip()}' already exists.")
    assert_portfolios(client, [TECH])
    assert app_snapshot() == before


@pytest.mark.parametrize(
    "body,field,reason",
    [
        ({"strategy": "Income"}, "name", "Field required"),
        ({"name": "Other"}, "strategy", "Field required"),
        ({"name": "", "strategy": "Income"}, "name", "at least 1"),
        ({"name": "   ", "strategy": "Income"}, "name", "at least 1"),
        ({"name": "Other", "strategy": ""}, "strategy", "at least 1"),
        ({"name": "Other", "strategy": "   "}, "strategy", "at least 1"),
        ({"name": "N" * 121, "strategy": "Income"}, "name", "at most 120"),
        ({"name": "Other", "strategy": "S" * 256}, "strategy", "at most 255"),
        ({"name": 7, "strategy": "Income"}, "name", "valid string"),
        ({"name": "Other", "strategy": True}, "strategy", "valid string"),
        ({"name": None, "strategy": "Income"}, "name", "valid string"),
        ({"name": "Other", "strategy": None}, "strategy", "valid string"),
        ([], "body", "valid dictionary"),
        ({"name": "/Tech", "strategy": "Income"}, "name", "cannot start with '/'"),
        ({"name": "  /Tech", "strategy": "Income"}, "name", "cannot start with '/'"),
        ({"name": "/", "strategy": "Income"}, "name", "cannot start with '/'"),
    ],
    ids=[
        "missing-name", "missing-strategy", "empty-name", "blank-name",
        "empty-strategy", "blank-strategy", "long-name", "long-strategy",
        "numeric-name", "boolean-strategy", "null-name", "null-strategy",
        "array-body", "leading-slash", "spaces-before-slash", "slash-only",
    ],
)
def test_invalid_portfolio_identifies_the_field_and_preserves_data(
    client_with_portfolio, app_snapshot, body, field, reason,
):
    client = client_with_portfolio
    before = app_snapshot()
    response = client.post(PORTFOLIOS_URL, json=body)

    assert response.status_code == 422
    assert response.is_json
    error = response.get_json()["error"]
    assert error["message"] == "Invalid request data."
    assert len(error["details"]) == 1
    detail = error["details"][0]
    assert detail["field"] == field
    assert reason in detail["message"]
    assert_portfolios(client, [TECH])
    assert app_snapshot() == before


def test_create_reports_both_missing_fields_in_one_response(
    client_with_portfolio, app_snapshot,
):
    client = client_with_portfolio
    before = app_snapshot()
    response = client.post(PORTFOLIOS_URL, json={})

    assert response.status_code == 422
    assert response.is_json
    error = response.get_json()["error"]
    assert error["message"] == "Invalid request data."
    assert len(error["details"]) == 2
    problems = {item["field"]: item["message"] for item in error["details"]}
    assert problems == {"name": "Field required", "strategy": "Field required"}
    assert_portfolios(client, [TECH])
    assert app_snapshot() == before


@pytest.mark.parametrize(
    "data,content_type,status,message",
    [
        (b'{"name":', "application/json", 400, "Invalid JSON body."),
        (b"", "application/json", 400, "Invalid JSON body."),
        (b"\xff", "application/json", 400, "Invalid JSON body."),
        (b'{"name":"A","strategy":"B"}', "text/plain", 415, "JSON body required."),
        (b'{"name":"A","strategy":"B"}', None, 415, "JSON body required."),
    ],
    ids=["malformed", "empty", "invalid-encoding", "wrong-type", "missing-type"],
)
def test_unreadable_portfolio_request_preserves_existing_portfolios(
    client_with_portfolio, app_snapshot, data, content_type, status, message,
):
    client = client_with_portfolio
    before = app_snapshot()
    response = client.post(PORTFOLIOS_URL, data=data, content_type=content_type)

    assert_error(response, status, message)
    assert_portfolios(client, [TECH])
    assert app_snapshot() == before


# Deletion and missing portfolios.


@pytest.mark.parametrize(
    "method,url",
    [
        ("DELETE", "/portfolios/Missing"),
        ("GET", "/portfolios/Missing/summary"),
    ],
    ids=["delete", "summary"],
)
def test_unknown_portfolio_returns_404_without_fetching_prices_or_changing_data(
    client_with_portfolio, method, url, mock_market_price, app_snapshot,
):
    client = client_with_portfolio
    before = app_snapshot()
    response = client.open(url, method=method)

    assert_error(response, 404, "No portfolio named 'Missing'.")
    assert_portfolios(client, [TECH])
    assert app_snapshot() == before
    mock_market_price.assert_not_called()


def test_delete_removes_only_the_named_empty_portfolio(client, funded_account):
    assert client.post(PORTFOLIOS_URL, json=OTHER).status_code == 201
    response = client.delete("/portfolios/tEcH")

    assert response.status_code == 200
    assert response.is_json
    assert response.get_json() == {"message": "Portfolio deleted successfully."}
    assert_portfolios(client, [OTHER])
    assert_balance(client, "1000.0000")


def test_delete_with_open_positions_preserves_holdings_and_cash(
    client, quoted_holdings, app_snapshot, mock_market_price,
):
    original = get_summary(client)
    before = app_snapshot()
    mock_market_price.reset_mock()
    response = client.delete(TECH_URL)

    assert_error(response, 409, "Sell all shares before deleting this portfolio.")
    mock_market_price.assert_not_called()
    assert_portfolios(client, [TECH])
    assert get_summary(client) == original
    assert_balance(client, "650.0000")
    assert app_snapshot() == before


def test_delete_after_selling_all_shares_removes_history_but_keeps_cash(
    client, quoted_holdings, app_snapshot,
):
    quoted_holdings.update({"AAPL": Decimal("130"), "MSFT": Decimal("50")})
    for ticker, quantity in [("AAPL", "2"), ("MSFT", "3")]:
        sale = client.post(
            f"{TECH_URL}/sales", json={"ticker": ticker, "quantity": quantity},
        )
        assert sale.status_code == 201

    closed = get_summary(client)
    assert closed["positions"] == []
    assert_totals(closed, "0", "0", "60")
    assert_balance(client, "1060.0000")
    assert len(app_snapshot()["tables"]["trades"]) == 4

    response = client.delete(TECH_URL)
    assert response.status_code == 200
    assert response.get_json() == {"message": "Portfolio deleted successfully."}
    assert_portfolios(client, [])
    assert_balance(client, "1060.0000")
    assert app_snapshot()["tables"]["trades"] == []

    # Reusing the name must not restore old positions or gains.
    fresh = {"name": "Tech", "strategy": "New"}
    assert client.post(PORTFOLIOS_URL, json=fresh).status_code == 201
    summary = get_summary(client)
    assert summary["strategy"] == "New"
    assert summary["positions"] == []
    assert_totals(summary, "0", "0", "0")
    assert_balance(client, "1060.0000")


# Portfolio summaries.


def test_empty_portfolio_has_zero_totals_and_needs_no_quote(
    client_with_portfolio, mock_market_price, app_snapshot,
):
    before = app_snapshot()
    summary = get_summary(client_with_portfolio)

    assert summary == {
        "name": "Tech",
        "strategy": "Growth",
        "positions": [],
        "market_value": "0",
        "unrealized_gain": "0",
        "realized_gain": "0",
        "missing_prices": [],
    }
    mock_market_price.assert_not_called()
    assert app_snapshot() == before


def test_summary_returns_each_holding_and_totals_without_writing_data(
    client, quoted_holdings, app_snapshot,
):
    before = app_snapshot()
    summary = get_summary(client, "tech")

    assert summary["name"] == "Tech"
    assert summary["strategy"] == "Growth"
    assert len(summary["positions"]) == 2
    rows = {row["ticker"]: row for row in summary["positions"]}
    assert rows["AAPL"] == {
        "ticker": "AAPL",
        "quantity": "2",
        "average_cost": "100.0000",
        "current_price": "120",
        "market_value": "240",
        "unrealized_gain": "40.0000",
    }
    assert rows["MSFT"] == {
        "ticker": "MSFT",
        "quantity": "3",
        "average_cost": "50.0000",
        "current_price": "40",
        "market_value": "120",
        "unrealized_gain": "-30.0000",
    }
    assert_totals(summary, "360", "10", "0")
    assert summary["missing_prices"] == []
    assert app_snapshot() == before


@pytest.mark.parametrize(
    "missing,known_value,known_gain",
    [
        (["MSFT"], "240", "40"),
        (["AAPL"], "120", "-30"),
        (["AAPL", "MSFT"], "0", "0"),
    ],
    ids=["missing-msft", "missing-aapl", "all-missing"],
)
def test_missing_quotes_keep_positions_and_exclude_only_unknown_values(
    client, quoted_holdings, app_snapshot, missing, known_value, known_gain,
):
    for ticker in missing:
        del quoted_holdings[ticker]

    before = app_snapshot()
    summary = get_summary(client)

    assert sorted(summary["missing_prices"]) == sorted(missing)
    assert_totals(summary, known_value, known_gain, "0")
    assert len(summary["positions"]) == 2
    rows = {row["ticker"]: row for row in summary["positions"]}
    assert rows["AAPL"]["quantity"] == "2"
    assert rows["AAPL"]["average_cost"] == "100.0000"
    assert rows["MSFT"]["quantity"] == "3"
    assert rows["MSFT"]["average_cost"] == "50.0000"

    for ticker in missing:
        row = rows[ticker]
        assert row["current_price"] is None
        assert row["market_value"] is None
        assert row["unrealized_gain"] is None

    for ticker, price in quoted_holdings.items():
        row = rows[ticker]
        assert row["current_price"] == str(price)
        assert row["market_value"] == known_value
        assert isinstance(row["unrealized_gain"], str)
        assert Decimal(row["unrealized_gain"]) == Decimal(known_gain)

    assert app_snapshot() == before


def test_partial_sale_keeps_realized_gain_even_if_the_quote_is_lost(
    client, quoted_holdings, app_snapshot,
):
    quoted_holdings["AAPL"] = Decimal("130")
    sale = client.post(f"{TECH_URL}/sales", json={"ticker": "AAPL", "quantity": "1"})
    assert sale.status_code == 201
    before = app_snapshot()

    quoted_holdings["AAPL"] = Decimal("120")
    assert_totals(get_summary(client), "240", "-10", "30")

    del quoted_holdings["AAPL"]
    summary = get_summary(client)
    assert summary["missing_prices"] == ["AAPL"]
    assert_totals(summary, "120", "-30", "30")
    assert_balance(client, "780.0000")
    assert app_snapshot() == before


def test_each_summary_uses_only_the_portfolio_named_in_the_url(
    client, quoted_holdings, app_snapshot,
):
    assert client.post(PORTFOLIOS_URL, json=OTHER).status_code == 201
    quoted_holdings["AAPL"] = Decimal("80")
    response = client.post(
        "/portfolios/Other/purchases", json={"ticker": "AAPL", "quantity": "1"},
    )
    assert response.status_code == 201
    quoted_holdings["AAPL"] = Decimal("120")
    before = app_snapshot()

    tech = get_summary(client, "Tech")
    other = get_summary(client, "Other")

    assert tech["name"] == "Tech"
    assert len(tech["positions"]) == 2
    assert_totals(tech, "360", "10", "0")
    assert other["name"] == "Other"
    assert other["strategy"] == "Income"
    assert len(other["positions"]) == 1
    assert other["positions"][0]["ticker"] == "AAPL"
    assert other["positions"][0]["quantity"] == "1"
    assert other["positions"][0]["average_cost"] == "80.0000"
    assert_totals(other, "120", "40", "0")
    assert get_summary(client, "Tech") == tech
    assert_balance(client, "570.0000")
    assert app_snapshot() == before
