import json
from decimal import Decimal, InvalidOperation

from flask import Blueprint, jsonify, request
from werkzeug.exceptions import BadRequest, UnsupportedMediaType

from portfolio_tracker.services.cash_service import deposit, get_balance
from portfolio_tracker.web.schemas import DepositRequest


account_bp = Blueprint("account", __name__, url_prefix="/account")


def _reject_constant(value):
    # Reject bare NaN and infinities even in fields the model ignores.
    raise BadRequest("Invalid JSON body.")


@account_bp.get("/balance")
def show_balance():
    balance = get_balance()
    return jsonify({"balance": str(balance)})


@account_bp.post("/deposits")
def deposit_funds():
    if not request.is_json:
        raise UnsupportedMediaType("JSON body required.")

    try:
        data = json.loads(
            request.get_data(),
            parse_float=Decimal,
            parse_int=Decimal,
            parse_constant=_reject_constant,
        )
    except (InvalidOperation, RecursionError) as error:
        raise BadRequest("Invalid JSON body.") from error

    validated = DepositRequest.model_validate(data)
    balance = deposit(validated.amount)
    return jsonify({"balance": str(balance)}), 201
