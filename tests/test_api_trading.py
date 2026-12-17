"""HTTP tests for purchases and sales. All quotes come from mock_market_price."""

from decimal import Decimal
from unittest.mock import call

import pytest

from portfolio_tracker.errors import PriceUnavailableError


BUY = "/portfolios/Tech/purchases"
SELL = "/portfolios/Tech/sales"
ONE_SHARE = {"ticker": "AAPL", "quantity": "1"}
NO_PRICE = "Market price is currently unavailable."


def assert_balance(client, expected):
    response = client.get("/account/balance")
    assert response.status_code == 200
    assert response.get_json() == {"balance": expected}


def get_summary(client, name="Tech"):
    response = client.get(f"/portfolios/{name}/summary")
    assert response.status_code == 200
    return response.get_json()


@pytest.fixture
def two_shares(client, funded_account, mock_market_price):
    # Start each sale with 2 AAPL shares at 100 and 800 in cash.
    mock_market_price.return_value = Decimal("100")
    response = client.post(BUY, json={"ticker": "AAPL", "quantity": "2"})
    assert response.status_code == 201
    assert_balance(client, "800.0000")
    mock_market_price.reset_mock()


def test_purchase_creates_a_position_and_deducts_the_cost(
    client, funded_account, mock_market_price,
):
    mock_market_price.return_value = Decimal("100")
    response = client.post(BUY, json={"ticker": "AAPL", "quantity": "2"})

    assert response.status_code == 201
    assert response.get_json() == {
        "ticker": "AAPL",
        "quantity": "2",
        "average_cost": "100.0000",
    }
    mock_market_price.assert_called_once_with("AAPL")
    assert_balance(client, "800.0000")
    positions = get_summary(client)["positions"]
    assert len(positions) == 1
    assert positions[0]["ticker"] == "AAPL"
    assert positions[0]["quantity"] == "2"
    assert positions[0]["average_cost"] == "100.0000"


def test_another_purchase_returns_the_whole_position_at_weighted_cost(
    client, two_shares, mock_market_price,
):
    # Two shares at 100 plus one at 130 cost 330 in total.
    mock_market_price.return_value = Decimal("130")
    response = client.post(BUY, json={"ticker": " aapl ", "quantity": "1"})

    assert response.status_code == 201
    assert response.get_json() == {
        "ticker": "AAPL",
        "quantity": "3",
        "average_cost": "110.0000",
    }
    mock_market_price.assert_called_once_with("AAPL")
    assert_balance(client, "670.0000")
    assert get_summary(client)["positions"][0]["average_cost"] == "110.0000"


def test_purchase_can_spend_the_exact_cash_balance(
    client, funded_account, mock_market_price,
):
    mock_market_price.return_value = Decimal("250")
    response = client.post(BUY, json={"ticker": "AAPL", "quantity": "4"})
    assert response.status_code == 201
    assert response.get_json() == {
        "ticker": "AAPL", "quantity": "4", "average_cost": "250.0000",
    }
    assert_balance(client, "0.0000")


def test_partial_sale_credits_proceeds_and_keeps_the_original_cost(
    client, two_shares, mock_market_price,
):
    mock_market_price.return_value = Decimal("130")
    response = client.post(SELL, json=ONE_SHARE)

    assert response.status_code == 201
    assert response.get_json() == {
        "ticker": "AAPL",
        "quantity_sold": "1",
        "sale_price": "130.0000",
        "remaining_quantity": "1",
        "realized_gain": "30.0000",
        "total_realized_gain": "30.0000",
    }
    mock_market_price.assert_called_once_with("AAPL")
    assert_balance(client, "930.0000")
    summary = get_summary(client)
    assert summary["realized_gain"] == "30.0000"
    assert len(summary["positions"]) == 1
    assert summary["positions"][0]["quantity"] == "1"
    assert summary["positions"][0]["average_cost"] == "100.0000"


def test_last_sale_removes_the_position_and_keeps_cumulative_gain(
    client, two_shares, mock_market_price,
):
    mock_market_price.side_effect = [Decimal("130"), Decimal("80")]
    first = client.post(SELL, json=ONE_SHARE)
    assert first.status_code == 201
    assert first.get_json()["realized_gain"] == "30.0000"

    last = client.post(SELL, json=ONE_SHARE)
    assert last.status_code == 201
    assert last.get_json() == {
        "ticker": "AAPL",
        "quantity_sold": "1",
        "sale_price": "80.0000",
        "remaining_quantity": "0",
        "realized_gain": "-20.0000",
        "total_realized_gain": "10.0000",
    }
    assert mock_market_price.call_args_list == [call("AAPL"), call("AAPL")]
    assert_balance(client, "1010.0000")
    summary = get_summary(client)
    assert summary["positions"] == []
    assert summary["realized_gain"] == "10.0000"


def test_both_trades_use_the_ticker_and_portfolio_in_the_request(
    client, two_shares, mock_market_price,
):
    created = client.post("/portfolios", json={"name": "Other", "strategy": "Value"})
    assert created.status_code == 201
    asset = client.post("/assets", json={"ticker": "MSFT", "name": "Microsoft"})
    assert asset.status_code == 201

    mock_market_price.return_value = Decimal("25.1234")
    bought = client.post(
        "/portfolios/Other/purchases", json={"ticker": "MSFT", "quantity": "3"},
    )
    assert bought.status_code == 201
    assert bought.get_json() == {
        "ticker": "MSFT", "quantity": "3", "average_cost": "25.1234",
    }
    assert_balance(client, "724.6298")

    mock_market_price.return_value = Decimal("24.1234")
    sold = client.post(
        "/portfolios/Other/sales", json={"ticker": "MSFT", "quantity": "2"},
    )
    assert sold.status_code == 201
    assert sold.get_json() == {
        "ticker": "MSFT",
        "quantity_sold": "2",
        "sale_price": "24.1234",
        "remaining_quantity": "1",
        "realized_gain": "-2.0000",
        "total_realized_gain": "-2.0000",
    }
    assert mock_market_price.call_args_list == [call("MSFT"), call("MSFT")]
    assert_balance(client, "772.8766")
    tech = get_summary(client)
    other = get_summary(client, "Other")
    assert tech["realized_gain"] == "0"
    assert other["realized_gain"] == "-2.0000"
    assert [(p["ticker"], p["quantity"]) for p in tech["positions"]] == [("AAPL", "2")]
    assert [(p["ticker"], p["quantity"]) for p in other["positions"]] == [("MSFT", "1")]


# Every refused request starts with a real holding in the test database.
@pytest.fixture
def check_refusal(client, two_shares, mock_market_price, app_snapshot):
    before = app_snapshot()

    def check(response, status, message, *, fields=(), queried=False):
        assert response.status_code == status
        assert response.is_json
        body = response.get_json()
        assert set(body) == {"error"}
        error = body["error"]
        assert set(error) == {"message", "details"}
        assert error["message"] == message
        assert isinstance(error["details"], list)
        assert sorted(item["field"] for item in error["details"]) == sorted(fields)
        for item in error["details"]:
            assert isinstance(item["message"], str)
            assert item["message"].strip()

        # A summary can fetch a quote too. Check the trade's calls first.
        if queried:
            mock_market_price.assert_called_once_with("AAPL")
        else:
            mock_market_price.assert_not_called()

        assert app_snapshot() == before
        mock_market_price.side_effect = None
        mock_market_price.return_value = Decimal("100")
        assert_balance(client, "800.0000")
        summary = get_summary(client)
        assert summary["realized_gain"] == "0"
        assert len(summary["positions"]) == 1
        position = summary["positions"][0]
        assert position["ticker"] == "AAPL"
        assert position["quantity"] == "2"
        assert position["average_cost"] == "100.0000"

    return check


@pytest.fixture(params=[BUY, SELL], ids=["purchase", "sale"])
def trade_url(request):
    return request.param


@pytest.mark.parametrize(
    "payload,fields",
    [
        pytest.param({}, ["ticker", "quantity"], id="missing-both"),
        pytest.param({"quantity": "1"}, ["ticker"], id="missing-ticker"),
        pytest.param({"ticker": "AAPL"}, ["quantity"], id="missing-quantity"),
        pytest.param({"ticker": " ", "quantity": "-1"}, ["ticker", "quantity"],
                     id="two-invalid-fields"),
        pytest.param({**ONE_SHARE, "ticker": "X" * 33}, ["ticker"], id="long-ticker"),
        pytest.param({**ONE_SHARE, "ticker": 123}, ["ticker"], id="numeric-ticker"),
        pytest.param({**ONE_SHARE, "price": "1"}, ["price"], id="client-price"),
        pytest.param({**ONE_SHARE, "portfolio": "Other"}, ["portfolio"],
                     id="portfolio-in-body"),
        pytest.param([], ["body"], id="array"),
    ],
)
def test_invalid_trade_body_reports_each_field_before_requesting_a_quote(
    client, trade_url, check_refusal, payload, fields,
):
    response = client.post(trade_url, json=payload)
    check_refusal(response, 422, "Invalid request data.", fields=fields)


@pytest.mark.parametrize(
    "quantity",
    ["0", "-1", "1.5", "", "abc", "NaN", "Infinity", str(2**63), 1, 1.0, True, None],
    ids=["zero", "negative", "fraction", "blank", "letters", "nan", "infinity",
         "too-large", "integer", "float", "boolean", "null"],
)
def test_invalid_quantity_is_refused_without_requesting_a_quote(
    client, trade_url, check_refusal, quantity,
):
    response = client.post(trade_url, json={"ticker": "AAPL", "quantity": quantity})
    check_refusal(response, 422, "Invalid request data.", fields=["quantity"])


@pytest.mark.parametrize("data", [b"{", b"", b"\xff", b'{"quantity": NaN}'],
                         ids=["unfinished", "empty", "bad-encoding", "bare-nan"])
def test_malformed_json_is_refused_before_requesting_a_quote(
    client, trade_url, check_refusal, data,
):
    response = client.post(trade_url, data=data, content_type="application/json")
    check_refusal(response, 400, "Invalid JSON body.")


def test_a_trade_requires_json(client, trade_url, check_refusal):
    response = client.post(trade_url, data=ONE_SHARE)
    check_refusal(response, 415, "JSON body required.")


def test_unknown_portfolio_is_refused_without_requesting_a_quote(
    client, trade_url, check_refusal,
):
    url = trade_url.replace("/Tech/", "/Unknown/")
    response = client.post(url, json=ONE_SHARE)
    check_refusal(response, 404, "No portfolio named 'Unknown'.")


def test_unknown_asset_is_refused_without_requesting_a_quote(
    client, trade_url, check_refusal,
):
    response = client.post(trade_url, json={"ticker": "XYZ", "quantity": "1"})
    check_refusal(response, 404, "No asset with ticker XYZ")


def test_purchase_over_budget_is_refused_after_one_quote(
    client, check_refusal, mock_market_price,
):
    # The account holds 800. The price is needed to detect the shortfall.
    mock_market_price.return_value = Decimal("100.0001")
    response = client.post(BUY, json={"ticker": "AAPL", "quantity": "8"})
    check_refusal(response, 409, "Not enough cash for this purchase.", queried=True)


def test_sale_above_the_held_quantity_never_requests_a_quote(client, check_refusal):
    response = client.post(SELL, json={"ticker": "AAPL", "quantity": "3"})
    check_refusal(response, 409, "Not enough shares in this portfolio.")


def test_sale_cannot_use_shares_from_another_portfolio(
    client, two_shares, mock_market_price, app_snapshot,
):
    response = client.post("/portfolios", json={"name": "Other", "strategy": "Value"})
    assert response.status_code == 201
    before = app_snapshot()

    response = client.post("/portfolios/Other/sales", json=ONE_SHARE)
    assert response.status_code == 409
    assert response.get_json() == {
        "error": {"message": "Not enough shares in this portfolio.", "details": []},
    }
    mock_market_price.assert_not_called()
    assert app_snapshot() == before
    assert_balance(client, "800.0000")
    assert get_summary(client, "Other")["positions"] == []
    assert get_summary(client)["positions"][0]["quantity"] == "2"


def test_unavailable_quote_leaves_the_trade_unrecorded(
    client, trade_url, check_refusal, mock_market_price,
):
    mock_market_price.side_effect = PriceUnavailableError(NO_PRICE)
    response = client.post(trade_url, json=ONE_SHARE)
    check_refusal(response, 503, NO_PRICE, queried=True)


def test_quote_with_unsupported_precision_leaves_the_trade_unrecorded(
    client, trade_url, check_refusal, mock_market_price,
):
    mock_market_price.return_value = Decimal("12.34567")
    response = client.post(trade_url, json=ONE_SHARE)
    check_refusal(response, 503, NO_PRICE, queried=True)


def test_trade_total_outside_storage_range_leaves_the_trade_unrecorded(
    client, trade_url, check_refusal, mock_market_price,
):
    # One share fits in storage, but the total for two shares does not.
    mock_market_price.return_value = Decimal("500000000000000")
    response = client.post(trade_url, json={"ticker": "AAPL", "quantity": "2"})
    check_refusal(
        response, 422, "Trade value is outside the supported range.", queried=True,
    )
