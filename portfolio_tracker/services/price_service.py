import logging
import requests

from decimal import Decimal, InvalidOperation
from pathlib import Path
from dotenv import dotenv_values

from .asset_service import get_asset
from ..errors import InvalidPriceError, PriceUnavailableError

logger = logging.getLogger(__name__)
current_prices = {}
API_URL = "https://www.alphavantage.co/query"
REQUEST_TIMEOUT = 10
ENV_PATH = Path(__file__).resolve().parents[2] / ".env"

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
    return fetch_market_price(asset.ticker)

def fetch_market_price(ticker):
    symbol = ticker.strip().upper() if isinstance(ticker, str) else ""

    def unavailable(reason):
        logger.warning(
            "Market price unavailable for %r: %s",
            symbol,
            reason
        )
        return PriceUnavailableError(
            "Market price is currently unavailable."
        )

    if not symbol:
        raise unavailable("Invalid ticker")

    try:
        settings = dotenv_values(ENV_PATH, interpolate=False)
    except (OSError, UnicodeError):
        raise unavailable("Cannot read configuration") from None

    api_key = (settings.get("ALPHA_VANTAGE_API_KEY") or "").strip()

    if not api_key:
        raise unavailable("Missing API key")

    params = {
        "function": "GLOBAL_QUOTE",
        "symbol": symbol,
        "apikey": api_key
    }

    try:
        response = requests.get(
            API_URL,
            params=params,
            timeout=REQUEST_TIMEOUT,
            allow_redirects=False
        )
    except requests.exceptions.Timeout:
        raise unavailable("Request timed out") from None
    except requests.exceptions.RequestException:
        raise unavailable("Network request failed") from None

    if response.status_code != 200:
        raise unavailable(f"HTTP {response.status_code}")

    try:
        data = response.json(parse_float=Decimal)
    except (ValueError, InvalidOperation):
        raise unavailable("Invalid JSON response") from None

    if not isinstance(data, dict):
        raise unavailable("Invalid response format")

    if "Note" in data:
        raise unavailable("API usage notice")

    if "Information" in data:
        raise unavailable("API information message")

    if "Error Message" in data:
        raise unavailable("Supplier rejected the request")

    quote = data.get("Global Quote")

    if not isinstance(quote, dict) or not quote:
        raise unavailable("No quote returned")

    if quote.get("01. symbol") != symbol:
        raise unavailable("Unexpected ticker returned")

    price_text = quote.get("05. price")

    if not isinstance(price_text, str) or not price_text.strip():
        raise unavailable("Missing price")

    try:
        price = Decimal(price_text)
    except InvalidOperation:
        raise unavailable("Invalid price format") from None

    if not price.is_finite() or price <= 0:
        raise unavailable("Invalid market price")

    return price