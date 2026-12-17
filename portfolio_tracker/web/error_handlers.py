from json import JSONDecodeError
from flask import jsonify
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
        