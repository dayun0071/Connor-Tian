import logging

from ..errors import (
    DuplicatePortfolioError,
    InvalidPortfolioError,
    PortfolioNotEmptyError,
    PortfolioNotFoundError,
)
from ..storage.transactions import transaction
from .portfolio_rebuild import rebuild_portfolio


logger = logging.getLogger(__name__)


def _find_metadata(work, name):
    if not isinstance(name, str):
        raise InvalidPortfolioError(
            "Portfolio name must be text."
        )

    key = name.strip().casefold()

    for metadata in work.portfolios.list_all():
        if metadata["name"].casefold() == key:
            return metadata

    return None


def require_metadata(work, name):
    """Look up the named portfolio inside the caller's transaction."""
    metadata = _find_metadata(work, name)

    if metadata is None:
        raise PortfolioNotFoundError(
            f"No portfolio named '{name.strip()}'."
        )

    return metadata


def _rebuild(work, metadata):
    rows = work.trades.list_for_portfolio(metadata["id"])
    return rebuild_portfolio(metadata, rows)


def create_portfolio(name, strategy):
    if not isinstance(name, str) or not isinstance(strategy, str):
        raise InvalidPortfolioError(
            "Portfolio name and strategy must be text."
        )

    name = name.strip()
    strategy = strategy.strip()

    if not 1 <= len(name) <= 120:
        raise InvalidPortfolioError(
            "Portfolio name must contain 1 to 120 characters."
        )

    # A leading slash can redirect a request to a different portfolio.
    if name.startswith("/"):
        raise InvalidPortfolioError("Portfolio name cannot start with '/'.")

    if not 1 <= len(strategy) <= 255:
        raise InvalidPortfolioError(
            "Strategy must contain 1 to 255 characters."
        )

    with transaction() as work:
        if _find_metadata(work, name) is not None:
            raise DuplicatePortfolioError(
                f"Portfolio '{name}' already exists."
            )

        metadata = work.portfolios.add(name, strategy)
        portfolio = rebuild_portfolio(metadata, [])

    logger.info("Created portfolio: %s", name)
    return portfolio


def list_portfolios():
    with transaction() as work:
        portfolios = [
            _rebuild(work, metadata)
            for metadata in work.portfolios.list_all()
        ]

    return portfolios


def get_portfolio(name):
    with transaction() as work:
        portfolio = _rebuild(
            work,
            require_metadata(work, name),
        )

    return portfolio


def delete_portfolio(name):
    with transaction() as work:
        metadata = require_metadata(work, name)
        portfolio = _rebuild(work, metadata)

        if portfolio.positions:
            raise PortfolioNotEmptyError(
                "Sell all shares before deleting this portfolio."
            )

        work.portfolios.delete(metadata["id"])

    logger.info(
        "Deleted portfolio and its trade history: %s",
        metadata["name"],
    )
