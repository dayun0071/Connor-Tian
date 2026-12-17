import logging

from ..domain.asset import Asset
from ..errors import (
    AssetNotFoundError,
    DuplicateAssetError,
    InvalidAssetError,
)
from ..storage.transactions import transaction


logger = logging.getLogger(__name__)


def add_asset(ticker, name):
    if not isinstance(ticker, str) or not isinstance(name, str):
        raise InvalidAssetError(
            "Ticker and asset name must be text."
        )

    ticker = ticker.strip().upper()
    name = name.strip()

    if not 1 <= len(ticker) <= 32:
        raise InvalidAssetError(
            "Ticker must contain between 1 and 32 characters."
        )

    if not 1 <= len(name) <= 120:
        raise InvalidAssetError(
            "Asset name must contain between 1 and 120 characters."
        )

    asset = Asset(ticker, name)

    with transaction() as work:
        existing_asset = work.assets.find_by_ticker(ticker)

        if existing_asset is not None:
            raise DuplicateAssetError(
                f"Asset {ticker} already exists"
            )

        work.assets.add(ticker, name)

    logger.info("Added asset: %s", ticker)
    return asset


def list_assets():
    with transaction() as work:
        assets = work.assets.list_all()

    return assets


def get_asset(ticker):
    ticker = ticker.strip().upper()

    with transaction() as work:
        asset = work.assets.find_by_ticker(ticker)

        if asset is None:
            raise AssetNotFoundError(
                f"No asset with ticker {ticker}"
            )

    return asset