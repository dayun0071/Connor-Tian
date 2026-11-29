import logging
from decimal import Decimal, DecimalException, Inexact, localcontext

from ..errors import InvalidDepositError

logger = logging.getLogger(__name__)

_balance = Decimal("0")


def get_balance():
    return _balance


def deposit(amount):
    global _balance

    if not isinstance(amount, Decimal) or not amount.is_finite():
        raise InvalidDepositError("Deposit must be a finite number.")

    if amount <= 0:
        raise InvalidDepositError("Deposit must be greater than zero.")

    try:
        with localcontext() as context:
            context.traps[Inexact] = True
            new_balance = _balance + amount
    except DecimalException as error:
        raise InvalidDepositError(
            "Deposit exceeds the supported range or precision."
        ) from error

    _balance = new_balance
    logger.info("Deposited %s; shared cash balance is %s", amount, _balance)
    return _balance