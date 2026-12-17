from flask import Blueprint, jsonify
from portfolio_tracker.services.asset_service import list_assets


assets_bp = Blueprint("assets", __name__, url_prefix="/assets")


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