import logging

from ..errors import (
    InvalidAmountError,
    InvalidDepositError,
    PortfolioHistoryError,
)
from ..storage.transactions import transaction
from .money import from_units, to_units


logger = logging.getLogger(__name__)


def balance_units(work):
    entries = work.cash.list_all()

    if any(
        type(entry["amount_units"]) is not int
        for entry in entries
    ):
        raise PortfolioHistoryError(
            "Saved cash amounts must use integer units."
        )

    total = sum(
        entry["amount_units"]
        for entry in entries
    )

    if total < 0:
        raise PortfolioHistoryError(
            "Saved cash balance is negative."
        )

    return total


def get_balance():
    with transaction() as work:
        balance = from_units(balance_units(work))

    return balance


def deposit(amount):
    try:
        units = to_units(amount)
    except InvalidAmountError as error:
        raise InvalidDepositError(str(error)) from error

    if units <= 0:
        raise InvalidDepositError(
            "Deposit must be greater than zero."
        )

    with transaction() as work:
        previous = balance_units(work)
        work.cash.add_deposit(units)
        balance = from_units(previous + units)

    logger.info(
        "Deposited %s; shared cash balance is %s",
        amount,
        balance,
    )

    return balance