import pytest


ASSETS_URL = "/assets"
APPLE = {"ticker": "AAPL", "name": "Apple"}
MICROSOFT = {"ticker": "MSFT", "name": "Microsoft"}


def assert_assets(client, expected):
    response = client.get(ASSETS_URL)
    assert response.status_code == 200
    assert response.is_json

    body = response.get_json()
    assert set(body) == {"assets"}
    assert isinstance(body["assets"], list)

    # Compare every record without requiring a particular listing order.
    actual = sorted(body["assets"], key=lambda asset: asset["ticker"])
    assert actual == sorted(expected, key=lambda asset: asset["ticker"])


@pytest.fixture
def client_with_asset(client):
    # Start refusal tests with a real record so an accidental overwrite is visible.
    response = client.post(ASSETS_URL, json=APPLE)
    assert response.status_code == 201
    assert response.get_json() == APPLE
    assert_assets(client, [APPLE])
    return client


def test_get_assets_returns_empty_list_without_changing_data(client, app_snapshot):
    before = app_snapshot()
    assert_assets(client, [])
    assert app_snapshot() == before


def test_get_assets_returns_every_saved_asset_without_writing_data(
    client_with_asset, app_snapshot,
):
    response = client_with_asset.post(ASSETS_URL, json=MICROSOFT)
    assert response.status_code == 201
    assert response.get_json() == MICROSOFT

    before = app_snapshot()
    assert_assets(client_with_asset, [APPLE, MICROSOFT])
    assert app_snapshot() == before


@pytest.mark.parametrize(
    "body,expected",
    [
        (APPLE, APPLE),
        ({"ticker": " aApL ", "name": " Apple "}, APPLE),
        ({"ticker": "X", "name": "Y"}, {"ticker": "X", "name": "Y"}),
        (
            {"ticker": "t" * 32, "name": "N" * 120},
            {"ticker": "T" * 32, "name": "N" * 120},
        ),
    ],
    ids=["ordinary", "trim-and-uppercase", "minimum-length", "maximum-length"],
)
def test_post_asset_returns_and_saves_the_normalized_asset(
    client, body, expected, mock_market_price,
):
    response = client.post(ASSETS_URL, json=body)

    assert response.status_code == 201
    assert response.is_json
    assert response.get_json() == expected
    assert_assets(client, [expected])
    mock_market_price.assert_not_called()


@pytest.mark.parametrize("ticker", ["AAPL", "aapl", "  AaPl  "])
def test_duplicate_ticker_does_not_replace_the_original_asset(
    client_with_asset, ticker, app_snapshot,
):
    before = app_snapshot()
    response = client_with_asset.post(
        ASSETS_URL, json={"ticker": ticker, "name": "Different name"},
    )

    assert response.status_code == 409
    assert response.is_json
    assert response.get_json() == {
        "error": {"message": "Asset AAPL already exists", "details": []}
    }
    assert_assets(client_with_asset, [APPLE])
    assert app_snapshot() == before


@pytest.mark.parametrize(
    "body,field,reason",
    [
        ({"name": "Microsoft"}, "ticker", "Field required"),
        ({"ticker": "MSFT"}, "name", "Field required"),
        ({"ticker": "", "name": "Microsoft"}, "ticker", "at least 1"),
        ({"ticker": "  ", "name": "Microsoft"}, "ticker", "at least 1"),
        ({"ticker": "MSFT", "name": ""}, "name", "at least 1"),
        ({"ticker": "MSFT", "name": "  "}, "name", "at least 1"),
        ({"ticker": "T" * 33, "name": "Microsoft"}, "ticker", "at most 32"),
        ({"ticker": "MSFT", "name": "N" * 121}, "name", "at most 120"),
        ({"ticker": 123, "name": "Microsoft"}, "ticker", "valid string"),
        ({"ticker": "MSFT", "name": True}, "name", "valid string"),
        ({"ticker": None, "name": "Microsoft"}, "ticker", "valid string"),
        ({"ticker": "MSFT", "name": None}, "name", "valid string"),
        ([], "body", "valid dictionary"),
    ],
    ids=[
        "missing-ticker", "missing-name", "empty-ticker", "blank-ticker",
        "empty-name", "blank-name", "long-ticker", "long-name",
        "numeric-ticker", "boolean-name", "null-ticker", "null-name",
        "array-body",
    ],
)
def test_invalid_asset_reports_the_field_and_preserves_saved_assets(
    client_with_asset, body, field, reason, app_snapshot,
):
    before = app_snapshot()
    response = client_with_asset.post(ASSETS_URL, json=body)

    assert response.status_code == 422
    assert response.is_json
    error = response.get_json()["error"]
    assert error["message"] == "Invalid request data."
    assert len(error["details"]) == 1
    detail = error["details"][0]
    assert detail["field"] == field
    assert reason in detail["message"]
    assert_assets(client_with_asset, [APPLE])
    assert app_snapshot() == before


def test_empty_object_reports_both_missing_fields(client_with_asset, app_snapshot):
    before = app_snapshot()
    response = client_with_asset.post(ASSETS_URL, json={})

    assert response.status_code == 422
    assert response.is_json
    error = response.get_json()["error"]
    assert error["message"] == "Invalid request data."
    assert len(error["details"]) == 2
    problems = {item["field"]: item["message"] for item in error["details"]}
    assert problems == {"ticker": "Field required", "name": "Field required"}
    assert_assets(client_with_asset, [APPLE])
    assert app_snapshot() == before


def test_ticker_cannot_exceed_the_limit_after_uppercasing(
    client_with_asset, app_snapshot,
):
    # Each German sharp s becomes two letters (SS) when uppercased.
    before = app_snapshot()
    response = client_with_asset.post(
        ASSETS_URL, json={"ticker": "\u00df" * 17, "name": "Example"},
    )

    assert response.status_code == 422
    assert response.is_json
    assert response.get_json() == {
        "error": {
            "message": "Ticker must contain between 1 and 32 characters.",
            "details": [],
        }
    }
    assert_assets(client_with_asset, [APPLE])
    assert app_snapshot() == before


@pytest.mark.parametrize(
    "data,content_type,status,message",
    [
        (b'{"ticker":', "application/json", 400, "Invalid JSON body."),
        (b"", "application/json", 400, "Invalid JSON body."),
        (b"\xff", "application/json", 400, "Invalid JSON body."),
        (b'{"ticker":"X","name":"Y"}', "text/plain", 415, "JSON body required."),
        (b'{"ticker":"X","name":"Y"}', None, 415, "JSON body required."),
    ],
    ids=["broken-json", "empty-body", "invalid-encoding", "wrong-type", "no-type"],
)
def test_unreadable_asset_request_returns_json_and_preserves_saved_assets(
    client_with_asset, data, content_type, status, message, app_snapshot,
):
    before = app_snapshot()
    response = client_with_asset.post(
        ASSETS_URL, data=data, content_type=content_type,
    )

    assert response.status_code == status
    assert response.is_json
    assert response.get_json() == {"error": {"message": message, "details": []}}
    assert_assets(client_with_asset, [APPLE])
    assert app_snapshot() == before


def test_put_is_rejected_without_changing_assets(client_with_asset, app_snapshot):
    before = app_snapshot()
    response = client_with_asset.put(ASSETS_URL, json=MICROSOFT)

    assert response.status_code == 405
    assert response.is_json
    assert response.get_json() == {
        "error": {
            "message": "The method is not allowed for the requested URL.",
            "details": [],
        }
    }
    assert "GET" in response.allow
    assert "POST" in response.allow
    assert_assets(client_with_asset, [APPLE])
    assert app_snapshot() == before
