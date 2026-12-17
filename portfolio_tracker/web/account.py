import json
from decimal import Decimal
from flask import request
from werkzeug.exceptions import UnsupportedMediaType
from portfolio_tracker.services.cash_service import deposit, get_balance
from flask import Blueprint, jsonify

from portfolio_tracker.web.schemas import DepositRequest


account_bp = Blueprint("account", __name__, url_prefix="/account")


@account_bp.get("/balance")
def show_balance():
    balance = get_balance()
    return jsonify({"balance": str(balance)})

@account_bp.post("/deposits")
def deposit_funds():
    if not request.is_json:
        raise UnsupportedMediaType("JSON body required.")

    data = json.loads(request.get_data(), parse_float=Decimal)

    validated = DepositRequest.model_validate(data)
    balance = deposit(validated.amount)
    return jsonify({"balance": str(balance)}), 201