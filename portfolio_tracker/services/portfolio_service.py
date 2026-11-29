import logging

from ..domain.portfolio import Portfolio
from ..errors import (
    InvalidPortfolioError,
    DuplicatePortfolioError,
    PortfolioNotFoundError,
)

logger = logging.getLogger(__name__)

portfolios = {}
_selected_portfolio = None


def create_portfolio(name, strategy):
    name = name.strip()
    strategy = strategy.strip()

    if not name:
        raise InvalidPortfolioError("Portfolio name cannot be blank.")

    if not strategy:
        raise InvalidPortfolioError("Investment strategy cannot be blank.")

    key = name.casefold()

    if key in portfolios:
        raise DuplicatePortfolioError(
            f"Portfolio '{name}' already exists."
        )

    portfolio = Portfolio(name, strategy)
    portfolios[key] = portfolio
    logger.info("Created portfolio: %s", name)
    return portfolio


def list_portfolios():
    return list(portfolios.values())


def get_portfolio(name):
    key = name.strip().casefold()

    if key not in portfolios:
        raise PortfolioNotFoundError(
            f"No portfolio named '{name.strip()}'."
        )

    return portfolios[key]


def select_portfolio(name):
    global _selected_portfolio

    portfolio = get_portfolio(name)
    _selected_portfolio = portfolio
    logger.info("Selected portfolio: %s", portfolio.name)
    return portfolio


def get_selected_name():
    if _selected_portfolio is None:
        return None

    return _selected_portfolio.name