import json
from decimal import Decimal

from flask import Blueprint, jsonify, request
from werkzeug.exceptions import UnsupportedMediaType

from portfolio_tracker.services.portfolio_service import (
    list_portfolios,
    create_portfolio,
    delete_portfolio
)
from portfolio_tracker.services.valuation_service import get_portfolio_view
from portfolio_tracker.web.schemas import PortfolioRequest

portfolios_bp = Blueprint(
    "portfolios", __name__, url_prefix="/portfolios"
)


@portfolios_bp.get("")
def show_portfolios():
    portfolios = list_portfolios()
    result = []

    for portfolio in portfolios:
        result.append({
            "name": portfolio.name,
            "strategy": portfolio.strategy
        })

    return jsonify({"portfolios": result})


@portfolios_bp.post("")
def add_portfolio():
    if not request.is_json:
        raise UnsupportedMediaType("JSON body required.")

    data = json.loads(request.get_data(), parse_float=Decimal)

    validated = PortfolioRequest.model_validate(data)

    portfolio = create_portfolio(
        validated.name,
        validated.strategy
    )

    return jsonify({
        "name": portfolio.name,
        "strategy": portfolio.strategy
    }), 201


@portfolios_bp.delete("/<path:name>")
def remove_portfolio(name):
    delete_portfolio(name)

    return jsonify({
        "message": "Portfolio deleted successfully."
    }), 200


@portfolios_bp.get("/<path:name>/summary")
def show_portfolio_summary(name):
    view = get_portfolio_view(name)
    return jsonify(view), 200
