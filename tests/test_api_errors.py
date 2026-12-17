"""Check HTTP errors, recovery, and what the Flask app writes to its logs."""

import logging
import traceback
from unittest.mock import Mock

import pytest

from portfolio_tracker.web import account


BALANCE_URL = "/account/balance"
INTERNAL_MESSAGE = "Internal database failure for testing"


def assert_error(response, status, message):
    assert response.status_code == status
    assert response.is_json
    assert response.get_json() == {
        "error": {"message": message, "details": []}
    }


def app_records(caplog, app, level):
    # Some requests run during fixture setup, others in the test itself.
    return [
        record
        for phase in ("setup", "call")
        for record in caplog.get_records(phase)
        if record.name == app.logger.name and record.levelno == level
    ]


def assert_warning(caplog, app, expected):
    warnings = [
        record.getMessage()
        for record in app_records(caplog, app, logging.WARNING)
    ]
    assert expected in warnings


@pytest.fixture
def check_unchanged(client, funded_account, app_snapshot):
    # funded_account provides a nonzero balance, an asset and a portfolio.
    before = app_snapshot()

    def check():
        assert app_snapshot() == before
        balance = client.get(BALANCE_URL)
        assert balance.status_code == 200
        assert balance.get_json() == {"balance": "1000.0000"}

    return check


def test_unknown_url_returns_json_404(client, app, caplog, check_unchanged):
    response = client.get("/does-not-exist")

    assert_error(
        response, 404,
        "The requested URL was not found on the server. "
        "If you entered the URL manually please check your spelling and try again.",
    )
    assert_warning(caplog, app, "GET /does-not-exist 404")
    check_unchanged()


@pytest.fixture
def wrong_method(client, check_unchanged):
    response = client.put(BALANCE_URL, json={"amount": "10"})
    assert_error(response, 405, "The method is not allowed for the requested URL.")
    check_unchanged()
    return response


def test_wrong_method_logs_the_refused_request(wrong_method, app, caplog):
    assert_warning(caplog, app, "PUT /account/balance 405")


def test_wrong_method_keeps_the_allow_header(wrong_method):
    assert "GET" in wrong_method.allow
    assert "PUT" not in wrong_method.allow


@pytest.fixture
def failed_balance(client, monkeypatch, check_unchanged):
    # Replace the name used by the route, then restore it before the next GET.
    failure = Mock(side_effect=RuntimeError(INTERNAL_MESSAGE))
    with monkeypatch.context() as patch:
        patch.setattr(account, "get_balance", failure)
        response = client.get(BALANCE_URL)

    failure.assert_called_once_with()
    assert_error(response, 500, "An unexpected error occurred.")
    check_unchanged()
    return response


def test_unexpected_error_logs_the_failed_request(failed_balance, app, caplog):
    assert_warning(caplog, app, "GET /account/balance 500")


def test_internal_details_stay_out_of_the_response(failed_balance):
    body = failed_balance.get_data(as_text=True)
    headers = str(failed_balance.headers)
    for detail in (INTERNAL_MESSAGE, "RuntimeError", "Traceback"):
        assert detail not in body
        assert detail not in headers


def test_unexpected_error_logs_the_original_traceback(failed_balance, app, caplog):
    errors = [
        record for record in app_records(caplog, app, logging.ERROR)
        if record.getMessage() == "Unexpected server error"
    ]
    assert len(errors) == 1
    info = errors[0].exc_info
    assert info is not None
    assert info[0] is RuntimeError
    assert str(info[1]) == INTERNAL_MESSAGE
    assert info[2] is not None
    frames = traceback.extract_tb(info[2])
    assert any(frame.name == "show_balance" for frame in frames)
