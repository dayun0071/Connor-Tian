from portfolio_tracker.errors import (
    InvalidDepositError,
    DuplicateAssetError,
    InvalidAssetError,
    DuplicatePortfolioError,
    InvalidPortfolioError,
    PortfolioNotFoundError,
    PortfolioNotEmptyError,
    PriceUnavailableError
)
from werkzeug.exceptions import HTTPException
from json import JSONDecodeError
from flask import jsonify, request
from pydantic import ValidationError

def make_error(message, status_code, details=None):
    if details is None:
        details = []

    return jsonify({
        "error": {
            "message": message,
            "details": details
        }
    }), status_code

def register_error_handlers(app):

    @app.errorhandler(ValidationError)
    def handle_validation_error(error):
        details = []

        for issue in error.errors():
            field = ".".join(str(x) for x in issue["loc"])
            message = issue["msg"]

            details.append({
                "field": field or "body",
                "message": message
            })

        return make_error(
            "Invalid request data.",
            422,
            details
        )
    @app.errorhandler(JSONDecodeError)
    @app.errorhandler(UnicodeDecodeError)
    def handle_invalid_json(error):
        return make_error("Invalid JSON body.", 400)

    @app.errorhandler(HTTPException)
    def handle_http_error(error):
        response = error.get_response()
        response.set_data(app.json.dumps({
            "error": {
                "message": error.description,
                "details": []
            }
        }))
        response.content_type = "application/json"
        return response

    @app.errorhandler(InvalidDepositError)
    def handle_invalid_deposit(error):
        return make_error(str(error), 422)

    @app.errorhandler(DuplicateAssetError)
    def handle_duplicate_asset(error):
        return make_error(str(error), 409)

    @app.errorhandler(InvalidAssetError)
    def handle_invalid_asset(error):
        return make_error(str(error), 422)

    @app.errorhandler(DuplicatePortfolioError)
    def handle_duplicate_portfolio(error):
        return make_error(str(error), 409)

    @app.errorhandler(InvalidPortfolioError)
    def handle_invalid_portfolio(error):
        return make_error(str(error), 422)

    @app.errorhandler(PortfolioNotFoundError)
    def handle_portfolio_not_found(error):
        return make_error(str(error), 404)

    @app.errorhandler(PortfolioNotEmptyError)
    def handle_portfolio_not_empty(error):
        return make_error(str(error), 409)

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
                response.status_code
            )

        return response