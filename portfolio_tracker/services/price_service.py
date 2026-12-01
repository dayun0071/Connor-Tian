import logging
from decimal import Decimal

from .asset_service import get_asset
from ..errors import InvalidPriceError

logger = logging.getLogger(__name__)
current_prices = {}


def set_current_price(ticker, price):
    asset = get_asset(ticker)

    if not isinstance(price, Decimal) or not price.is_finite():
        raise InvalidPriceError("Price must be a finite number.")

    if price < 0:
        raise InvalidPriceError("Price must be zero or greater.")

    current_prices[asset.ticker] = price
    logger.info("Set current price for %s to %s", asset.ticker, price)


def get_current_price(ticker):
    asset = get_asset(ticker)
    return current_prices.get(asset.ticker)