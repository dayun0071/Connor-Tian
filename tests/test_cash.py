from decimal import Decimal

import pytest

from portfolio_tracker.errors import InvalidDepositError
from portfolio_tracker.services.cash_service import deposit, get_balance
from portfolio_tracker.services.trading_service import buy_asset
from portfolio_tracker.services.portfolio_service import create_portfolio


def test_an_empty_account_has_zero_cash():
    balance = get_balance()

    assert isinstance(balance, Decimal)
    assert balance == Decimal("0")


def test_deposits_add_exact_decimal_amounts():
    deposit(Decimal("0.1"))
    result = deposit(Decimal("0.2"))

    assert result == Decimal("0.3")
    assert get_balance() == Decimal("0.3")


@pytest.mark.parametrize(
    "amount,expected",
    [
        (Decimal("0.0001"), Decimal("0.0001")),
        (Decimal("1.23000"), Decimal("1.23")),
        (
            Decimal("922337203685477.5807"),
            Decimal("922337203685477.5807"),
        ),
    ],
)
def test_supported_deposit_is_saved_without_rounding(amount, expected):
    result = deposit(amount)

    assert result == expected
    assert get_balance() == expected


def test_cash_is_shared_between_portfolios(funded_account, mock_market_price):
    create_portfolio("Other", "Different strategy")

    assert get_balance() == Decimal("1000")

    deposit(Decimal("25"))

    assert get_balance() == Decimal("1025")

    mock_market_price.return_value = Decimal("100")
    buy_asset("Other", funded_account["ticker"], Decimal("2"))
    assert get_balance() == Decimal("825")
    buy_asset(funded_account["portfolio"], funded_account["ticker"], Decimal("1"))
    assert get_balance() == Decimal("725")


def test_total_balance_can_exceed_one_entry_storage_limit():
    deposit(Decimal("922337203685477.5807"))
    result = deposit(Decimal("0.0001"))

    assert result == Decimal("922337203685477.5808")
    assert get_balance() == Decimal("922337203685477.5808")


@pytest.mark.parametrize(
    "amount",
    [
        Decimal("0"),
        Decimal("-1"),
        Decimal("0.00001"),
        Decimal("NaN"),
        Decimal("Infinity"),
        Decimal("922337203685477.5808"),
        1.0,
        True,
    ],
)
def test_invalid_deposit_is_rejected_without_changing_state(
    funded_account,
    app_snapshot,
    amount,
):
    before = app_snapshot()

    with pytest.raises(InvalidDepositError):
        deposit(amount)

    assert app_snapshot() == before
