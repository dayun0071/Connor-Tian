from json import JSONDecodeError

from flask import jsonify, request
from pydantic import ValidationError
from werkzeug.exceptions import HTTPException

from portfolio_tracker.errors import (
    AssetNotFoundError,
    DuplicateAssetError,
    DuplicatePortfolioError,
    InsufficientFundsError,
    InsufficientSharesError,
    InvalidAssetError,
    InvalidDepositError,
    InvalidPortfolioError,
    InvalidPriceError,
    InvalidQuantityError,
    InvalidTradeError,
    PortfolioNotEmptyError,
    PortfolioNotFoundError,
    PriceUnavailableError,
)


def make_error(message, status_code, details=None):
    return jsonify({
        "error": {
            "message": message,
            "details": details if details is not None else [],
        }
    }), status_code


def register_error_handlers(app):
    @app.errorhandler(ValidationError)
    def handle_validation_error(error):
        details = []
        for issue in error.errors(include_input=False):
            field = ".".join(str(part) for part in issue["loc"])
            details.append({
                "field": field or "body",
                "message": issue["msg"],
            })

        return make_error("Invalid request data.", 422, details)

    @app.errorhandler(JSONDecodeError)
    @app.errorhandler(UnicodeDecodeError)
    def handle_invalid_json(error):
        return make_error("Invalid JSON body.", 400)

    @app.errorhandler(HTTPException)
    def handle_http_error(error):
        # Keep headers such as Allow on a 405 response.
        response = error.get_response()
        response.set_data(app.json.dumps({
            "error": {
                "message": error.description,
                "details": [],
            }
        }))
        response.content_type = "application/json"
        return response

    @app.errorhandler(AssetNotFoundError)
    @app.errorhandler(PortfolioNotFoundError)
    def handle_not_found(error):
        return make_error(str(error), 404)

    @app.errorhandler(DuplicateAssetError)
    @app.errorhandler(DuplicatePortfolioError)
    @app.errorhandler(PortfolioNotEmptyError)
    @app.errorhandler(InsufficientFundsError)
    @app.errorhandler(InsufficientSharesError)
    def handle_conflict(error):
        return make_error(str(error), 409)

    @app.errorhandler(InvalidDepositError)
    @app.errorhandler(InvalidAssetError)
    @app.errorhandler(InvalidPortfolioError)
    @app.errorhandler(InvalidQuantityError)
    def handle_invalid_value(error):
        return make_error(str(error), 422)

    @app.errorhandler(InvalidTradeError)
    def handle_invalid_trade(error):
        return make_error("Trade value is outside the supported range.", 422)

    @app.errorhandler(InvalidPriceError)
    def handle_invalid_price(error):
        app.logger.warning("Unusable market quote: %s", error)
        return make_error("Market price is currently unavailable.", 503)

    @app.errorhandler(PriceUnavailableError)
    def handle_price_unavailable(error):
        return make_error(str(error), 503)

    @app.errorhandler(Exception)
    def handle_unexpected_error(error):
        app.logger.exception("Unexpected server error")
        return make_error("An unexpected error occurred.", 500)

    @app.after_request
    def log_response(response):
        if response.status_code >= 400:
            app.logger.warning(
                "%s %s %s",
                request.method,
                request.path,
                response.status_code,
            )
        return response
