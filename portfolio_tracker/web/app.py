from flask import Flask

from .account import account_bp
from .assets import assets_bp
from .error_handlers import register_error_handlers
from .portfolios import portfolios_bp
from .trading import trading_bp


def create_app():
    app = Flask(__name__)
    app.register_blueprint(account_bp)
    app.register_blueprint(assets_bp)
    app.register_blueprint(portfolios_bp)
    app.register_blueprint(trading_bp)
    register_error_handlers(app)
    return app
