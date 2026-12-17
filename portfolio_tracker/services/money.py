from decimal import (
    Context,
    Decimal,
    DecimalException,
    Inexact,
    InvalidOperation,
    Overflow,
    localcontext,
)

from ..errors import InvalidAmountError


SCALE = Decimal("10000")
STEP = Decimal("0.0001")

MIN_AMOUNT = Decimal("-922337203685477.5808")
MAX_AMOUNT = Decimal("922337203685477.5807")

_MONEY_CONTEXT = Context(
    prec=28,
    Emin=-999999,
    Emax=999999,
    traps=[Inexact, InvalidOperation, Overflow],
)


def to_units(amount):
    if not isinstance(amount, Decimal) or not amount.is_finite():
        raise InvalidAmountError(
            "Amount must be a finite Decimal."
        )

    if not MIN_AMOUNT <= amount <= MAX_AMOUNT:
        raise InvalidAmountError(
            "Amount is outside the supported storage range."
        )

    try:
        with localcontext(_MONEY_CONTEXT):
            fixed_amount = amount.quantize(STEP)
            return int(fixed_amount * SCALE)
    except DecimalException as error:
        raise InvalidAmountError(
            "Amount cannot require more than four decimal places."
        ) from error


def from_units(units):
    if type(units) is not int:
        raise InvalidAmountError(
            "Units must be an integer."
        )

    parts = Decimal(units).as_tuple()

    return Decimal((parts.sign, parts.digits, -4))