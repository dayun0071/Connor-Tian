import json
from decimal import Decimal, InvalidOperation

from flask import Blueprint, jsonify, request
from werkzeug.exceptions import BadRequest, UnsupportedMediaType

from portfolio_tracker.services.trading_service import buy_asset, sell_asset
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


@trading_bp.post("/<path:name>/sales")
def sale_asset(name):
    trade = _read_trade_request()
    sale, position, total_gain = sell_asset(name, trade.ticker, trade.quantity)

    # Selling the last share removes the position from the portfolio.
    remaining = "0" if position is None else str(position.quantity)

    return jsonify({
        "ticker": sale.ticker,
        "quantity_sold": str(sale.quantity),
        "sale_price": str(sale.price),
        "remaining_quantity": remaining,
        "realized_gain": str(sale.realized_gain),
        "total_realized_gain": str(total_gain),
    }), 201
