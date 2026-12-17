from decimal import Decimal
from unittest.mock import Mock

import pytest
import requests

from portfolio_tracker.errors import (
    AssetNotFoundError,
    PriceUnavailableError
)
from portfolio_tracker.services import price_service
from portfolio_tracker.services.asset_service import add_asset


# Test get_current_price with mocked market prices.

def test_new_asset_uses_market_price(
    existing_asset, mock_market_price
):
    price = price_service.get_current_price(existing_asset.ticker)

    assert price == Decimal("100.00")
    mock_market_price.assert_called_once_with("AAPL")


def test_ticker_is_normalized(existing_asset, mock_market_price):
    mock_market_price.return_value = Decimal("150.25")

    price = price_service.get_current_price("  aApL  ")

    assert price == Decimal("150.25")
    mock_market_price.assert_called_once_with("AAPL")


def test_quotes_are_independent(
    existing_asset, mock_market_price, app_snapshot
):
    add_asset("MSFT", "Microsoft")

    prices = {
        "AAPL": Decimal("100"),
        "MSFT": Decimal("200")
    }

    mock_market_price.side_effect = prices.__getitem__

    before = app_snapshot()

    assert price_service.get_current_price("AAPL") == Decimal("100")

    prices["AAPL"] = Decimal("125")

    assert price_service.get_current_price("AAPL") == Decimal("125")
    assert price_service.get_current_price("MSFT") == Decimal("200")
    assert app_snapshot() == before


def test_unknown_asset_skips_quote(
    mock_market_price, app_snapshot
):
    before = app_snapshot()

    with pytest.raises(AssetNotFoundError):
        price_service.get_current_price("MISSING")

    mock_market_price.assert_not_called()
    assert app_snapshot() == before


def test_price_failure_preserves_state(
    existing_asset, mock_market_price, app_snapshot
):
    mock_market_price.side_effect = PriceUnavailableError(
        "No quote"
    )

    before = app_snapshot()

    with pytest.raises(PriceUnavailableError):
        price_service.get_current_price(existing_asset.ticker)

    mock_market_price.assert_called_once_with("AAPL")
    assert app_snapshot() == before


# Mock HTTP requests to test the real price parsing logic.

@pytest.fixture
def http_get(monkeypatch):
    get = Mock()
    get.return_value.status_code = 200

    monkeypatch.setattr(price_service.requests, "get", get)

    return get


def quote_body(price, symbol="IBM"):
    return {
        "Global Quote": {
            "01. symbol": symbol,
            "05. price": price
        }
    }


def test_valid_quote_returns_decimal(http_get):
    http_get.return_value.json.return_value = quote_body("123.4567")

    price = price_service.fetch_market_price(" ibm ")

    assert isinstance(price, Decimal)
    assert price == Decimal("123.4567")

    http_get.assert_called_once()

    options = http_get.call_args.kwargs

    assert options["params"]["function"] == "GLOBAL_QUOTE"
    assert options["params"]["symbol"] == "IBM"
    assert options["timeout"] == price_service.REQUEST_TIMEOUT > 0


@pytest.mark.parametrize("failure", [
    requests.exceptions.Timeout,
    requests.exceptions.ConnectionError,
])
def test_network_failure_is_safe(http_get, failure, caplog):
    http_get.side_effect = failure(
        "URL contains apikey=test-only"
    )

    with pytest.raises(PriceUnavailableError) as exc:
        price_service.fetch_market_price("IBM")

    assert "IBM" in caplog.text
    assert "test-only" not in caplog.text
    assert "test-only" not in str(exc.value)


@pytest.mark.parametrize("status", [429, 503])
def test_http_failure_rejects_even_a_valid_body(
    http_get, status
):
    http_get.return_value.status_code = status
    http_get.return_value.json.return_value = quote_body("100.00")

    with pytest.raises(PriceUnavailableError):
        price_service.fetch_market_price("IBM")


def test_invalid_json_is_rejected(http_get):
    http_get.return_value.json.side_effect = ValueError(
        "Bad JSON"
    )

    with pytest.raises(PriceUnavailableError):
        price_service.fetch_market_price("IBM")


@pytest.mark.parametrize("body", [
    None,
    {},
    {"Note": "Rate limit"},
    {"Information": "Quota reached"},
    {"Error Message": "Unknown symbol"},
    {"Global Quote": {}},
    {"Global Quote": {"01. symbol": "IBM"}},
    quote_body("100.00", "MSFT"),
])
def test_bad_response_with_status_200(http_get, body):
    http_get.return_value.json.return_value = body

    with pytest.raises(PriceUnavailableError):
        price_service.fetch_market_price("IBM")


@pytest.mark.parametrize("value", [
    None,
    "",
    " ",
    "bad",
    "0",
    "-1",
    "NaN",
    "Infinity",
    1.0,
    True,
])
def test_invalid_quote_price(http_get, value):
    http_get.return_value.json.return_value = quote_body(value)

    with pytest.raises(PriceUnavailableError):
        price_service.fetch_market_price("IBM")


def test_missing_key_skips_http(monkeypatch, http_get):
    monkeypatch.setattr(
        price_service,
        "dotenv_values",
        Mock(return_value={})
    )

    with pytest.raises(PriceUnavailableError):
        price_service.fetch_market_price("IBM")

    http_get.assert_not_called()