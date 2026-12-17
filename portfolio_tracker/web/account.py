from portfolio_tracker.services.cash_service import get_balance
from flask import Blueprint, jsonify


account_bp = Blueprint("account", __name__, url_prefix="/account")


@account_bp.get("/balance")
def show_balance():
    balance = get_balance()
    return jsonify({"balance": str(balance)})