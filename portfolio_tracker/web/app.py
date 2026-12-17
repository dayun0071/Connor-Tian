from flask import Flask
from .account import account_bp


def create_app():
    app = Flask(__name__)
    app.register_blueprint(account_bp)
    return app