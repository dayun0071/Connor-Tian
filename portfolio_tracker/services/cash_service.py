import logging
from decimal import Decimal, DecimalException, Inexact, localcontext

from ..errors import (
    InvalidDepositError,
    InsufficientFundsError,
    InvalidTradeError,
)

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

def spend_on_purchase(amount):
    global _balance

    if not isinstance(amount, Decimal) or not amount.is_finite():
        raise InvalidTradeError("Purchase cost must be a finite number.")

    if amount <= 0:
        raise InvalidTradeError("Purchase cost must be greater than zero.")

    if amount > _balance:
        raise InsufficientFundsError("Not enough cash for this purchase.")

    try:
        with localcontext() as context:
            context.traps[Inexact] = True
            new_balance = _balance - amount
    except DecimalException as error:
        raise InvalidTradeError(
            "Purchase exceeds the supported cash range or precision."
        ) from error

    _balance = new_balance
    return _balance

def receive_sale_proceeds(amount):
    global _balance

    if not isinstance(amount, Decimal) or not amount.is_finite():
        raise InvalidTradeError("Sale proceeds must be a finite number.")

    if amount < 0:
        raise InvalidTradeError("Sale proceeds cannot be negative.")

    try:
        with localcontext() as context:
            context.traps[Inexact] = True
            new_balance = _balance + amount
    except DecimalException as error:
        raise InvalidTradeError(
            "Sale exceeds the supported cash range or precision."
        ) from error

    _balance = new_balance
    return _balance