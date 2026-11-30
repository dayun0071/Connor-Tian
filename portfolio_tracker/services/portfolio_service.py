import logging

from ..errors import (
    DuplicatePortfolioError,
    InvalidPortfolioError,
    NoPortfolioSelectedError,
    PortfolioNotEmptyError,
    PortfolioNotFoundError,
)
from ..storage.transactions import transaction
from .portfolio_rebuild import rebuild_portfolio


logger = logging.getLogger(__name__)
_selected_portfolio_id = None


def clear_selection():
    global _selected_portfolio_id
    _selected_portfolio_id = None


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


def _require_metadata(work, name):
    metadata = _find_metadata(work, name)

    if metadata is None:
        raise PortfolioNotFoundError(
            f"No portfolio named '{name.strip()}'."
        )

    return metadata


def _rebuild(work, metadata):
    rows = work.trades.list_for_portfolio(metadata["id"])
    return rebuild_portfolio(metadata, rows)


def get_selected_metadata(work):
    if _selected_portfolio_id is None:
        raise NoPortfolioSelectedError(
            "Select a portfolio first."
        )

    metadata = work.portfolios.find_by_id(
        _selected_portfolio_id
    )

    if metadata is None:
        raise PortfolioNotFoundError(
            "The selected portfolio no longer exists."
        )

    return metadata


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
            _require_metadata(work, name),
        )

    return portfolio


def select_portfolio(name):
    global _selected_portfolio_id

    with transaction() as work:
        metadata = _require_metadata(work, name)
        portfolio = _rebuild(work, metadata)

    _selected_portfolio_id = metadata["id"]
    logger.info("Selected portfolio: %s", portfolio.name)
    return portfolio


def get_selected_name():
    if _selected_portfolio_id is None:
        return None

    with transaction() as work:
        metadata = work.portfolios.find_by_id(
            _selected_portfolio_id
        )

    return None if metadata is None else metadata["name"]


def get_selected_portfolio():
    with transaction() as work:
        portfolio = _rebuild(
            work,
            get_selected_metadata(work),
        )

    return portfolio


def delete_portfolio(name):
    with transaction() as work:
        metadata = _require_metadata(work, name)
        portfolio = _rebuild(work, metadata)

        if portfolio.positions:
            raise PortfolioNotEmptyError(
                "Sell all shares before deleting this portfolio."
            )

        work.portfolios.delete(metadata["id"])

    if _selected_portfolio_id == metadata["id"]:
        clear_selection()

    logger.info(
        "Deleted portfolio and its trade history: %s",
        metadata["name"],
    )