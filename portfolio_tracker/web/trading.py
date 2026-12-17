import json
from decimal import Decimal, InvalidOperation

from flask import Blueprint, jsonify, request
from werkzeug.exceptions import BadRequest, UnsupportedMediaType

from portfolio_tracker.services.trading_service import buy_asset
from .schemas import TradeRequest


trading_bp = Blueprint("trading", __name__, url_prefix="/portfolios")


def _reject_constant(value):
    # Python's JSON decoder otherwise accepts NaN and Infinity.
    raise BadRequest("Invalid JSON body.")


def _read_trade_request():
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

    return TradeRequest.model_validate(data)


@trading_bp.post("/<path:name>/purchases")
def purchase_asset(name):
    trade = _read_trade_request()
    position = buy_asset(name, trade.ticker, trade.quantity)

    # Return the complete holding after the purchase.
    return jsonify({
        "ticker": position.ticker,
        "quantity": str(position.quantity),
        "average_cost": str(position.average_cost),
    }), 201
