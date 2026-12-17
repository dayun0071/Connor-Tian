import json
from decimal import Decimal, InvalidOperation

from flask import Blueprint, jsonify, request
from werkzeug.exceptions import BadRequest, UnsupportedMediaType

from portfolio_tracker.services.asset_service import list_assets, add_asset
from portfolio_tracker.web.schemas import AssetRequest


assets_bp = Blueprint("assets", __name__, url_prefix="/assets")


def _reject_constant(value):
    # Reject bare NaN and infinities even in fields the model ignores.
    raise BadRequest("Invalid JSON body.")


@assets_bp.get("")
def show_assets():
    assets = list_assets()
    result = []

    for asset in assets:
        result.append({
            "ticker": asset.ticker,
            "name": asset.name
        })

    return jsonify({"assets": result})


@assets_bp.post("")
def create_asset():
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

    validated = AssetRequest.model_validate(data)

    asset = add_asset(validated.ticker, validated.name)

    return jsonify({
        "ticker": asset.ticker,
        "name": asset.name
    }), 201
