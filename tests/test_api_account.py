import pytest


BALANCE_URL = "/account/balance"
DEPOSITS_URL = "/account/deposits"


def assert_balance(client, expected):
    response = client.get(BALANCE_URL)
    assert response.status_code == 200
    assert response.is_json
    assert response.get_json() == {"balance": expected}


@pytest.fixture
def funded_client(client):
    # A nonzero balance catches refusals that accidentally reset the account.
    response = client.post(DEPOSITS_URL, json={"amount": "25.50"})
    assert response.status_code == 201
    assert response.get_json() == {"balance": "25.5000"}
    assert_balance(client, "25.5000")
    return client


def test_new_account_returns_zero_balance_without_writing_data(client, app_snapshot):
    before = app_snapshot()
    assert_balance(client, "0.0000")
    assert app_snapshot() == before


@pytest.mark.parametrize(
    "amount,expected",
    [
        ("25.50", "25.5000"),
        ("0.0001", "0.0001"),
        ("922337203685477.5807", "922337203685477.5807"),
    ],
    ids=["ordinary", "smallest-unit", "largest-deposit"],
)
def test_deposit_returns_and_saves_the_new_balance(client, amount, expected):
    response = client.post(DEPOSITS_URL, json={"amount": amount})

    assert response.status_code == 201
    assert response.is_json
    assert response.get_json() == {"balance": expected}
    assert_balance(client, expected)


def test_second_deposit_returns_the_total_with_exact_decimal_precision(client):
    first = client.post(DEPOSITS_URL, json={"amount": "0.1"})
    assert first.status_code == 201
    assert first.get_json() == {"balance": "0.1000"}

    second = client.post(DEPOSITS_URL, json={"amount": "0.2"})
    assert second.status_code == 201
    assert second.get_json() == {"balance": "0.3000"}
    assert_balance(client, "0.3000")


@pytest.mark.parametrize(
    "body,field,reason",
    [
        pytest.param({}, "amount", "Field required", id="missing-amount"),
        pytest.param([], "body", "valid dictionary", id="array-body"),
        pytest.param({"amount": "0"}, "amount", "greater than 0", id="zero"),
        pytest.param({"amount": "-1"}, "amount", "greater than 0", id="negative"),
        pytest.param({"amount": ""}, "amount", "valid decimal", id="empty-text"),
        pytest.param({"amount": "abc"}, "amount", "valid decimal", id="invalid-text"),
        pytest.param({"amount": "0.00001"}, "amount", "4 decimal places", id="precision"),
        pytest.param({"amount": "NaN"}, "amount", "finite number", id="nan"),
        pytest.param({"amount": "Infinity"}, "amount", "finite number", id="infinity"),
        pytest.param({"amount": "-Infinity"}, "amount", "finite number", id="negative-infinity"),
        pytest.param({"amount": 25}, "amount", "provided as text", id="json-integer"),
        pytest.param({"amount": 1.25}, "amount", "provided as text", id="json-fraction"),
        pytest.param({"amount": True}, "amount", "provided as text", id="boolean"),
        pytest.param({"amount": None}, "amount", "provided as text", id="null"),
    ],
)
def test_invalid_deposit_identifies_the_problem_and_preserves_cash(
    funded_client, body, field, reason,
):
    response = funded_client.post(DEPOSITS_URL, json=body)

    assert response.status_code == 422
    assert response.is_json
    error = response.get_json()["error"]
    assert error["message"] == "Invalid request data."
    assert len(error["details"]) == 1
    detail = error["details"][0]
    assert detail["field"] == field
    assert reason in detail["message"]
    assert_balance(funded_client, "25.5000")


def test_deposit_above_storage_limit_is_rejected_without_changing_cash(funded_client):
    response = funded_client.post(
        DEPOSITS_URL, json={"amount": "922337203685477.5808"},
    )

    assert response.status_code == 422
    assert response.get_json() == {
        "error": {
            "message": "Amount is outside the supported storage range.",
            "details": [],
        }
    }
    assert_balance(funded_client, "25.5000")


@pytest.mark.parametrize(
    "data,content_type,status,message",
    [
        (b'{"amount":', "application/json", 400, "Invalid JSON body."),
        (b"", "application/json", 400, "Invalid JSON body."),
        (b"\xff", "application/json", 400, "Invalid JSON body."),
        (b'{"amount":"10"}', "text/plain", 415, "JSON body required."),
        (b'{"amount":"10"}', None, 415, "JSON body required."),
    ],
    ids=["malformed", "empty", "invalid-encoding", "wrong-type", "missing-type"],
)
def test_unreadable_deposit_returns_json_and_preserves_cash(
    funded_client, data, content_type, status, message,
):
    response = funded_client.post(DEPOSITS_URL, data=data, content_type=content_type)

    assert response.status_code == status
    assert response.is_json
    assert response.get_json() == {"error": {"message": message, "details": []}}
    assert_balance(funded_client, "25.5000")


@pytest.mark.parametrize(
    "url,method,allowed",
    [(BALANCE_URL, "POST", "GET"), (DEPOSITS_URL, "GET", "POST")],
)
def test_wrong_account_method_returns_json_and_preserves_cash(
    funded_client, url, method, allowed,
):
    response = funded_client.open(url, method=method, json={"amount": "10"})

    assert response.status_code == 405
    assert response.is_json
    assert response.get_json() == {
        "error": {
            "message": "The method is not allowed for the requested URL.",
            "details": [],
        }
    }
    assert allowed in response.allow
    assert_balance(funded_client, "25.5000")
