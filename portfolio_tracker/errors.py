class ApplicationError(Exception):
    pass


class PortfolioTrackerError(ApplicationError):
    pass


class DuplicateAssetError(PortfolioTrackerError):
    pass



class AssetNotFoundError(PortfolioTrackerError):
    pass


class InvalidPriceError(PortfolioTrackerError):
    pass

class PriceUnavailableError(PortfolioTrackerError):
    pass

class InvalidPortfolioError(PortfolioTrackerError):
    pass


class DuplicatePortfolioError(PortfolioTrackerError):
    pass


class PortfolioNotFoundError(PortfolioTrackerError):
    pass

class InvalidDepositError(PortfolioTrackerError):
    pass

class NoPortfolioSelectedError(PortfolioTrackerError):
    pass


class InvalidQuantityError(PortfolioTrackerError):
    pass


class InsufficientFundsError(PortfolioTrackerError):
    pass


class InvalidTradeError(PortfolioTrackerError):
    pass

class InsufficientSharesError(PortfolioTrackerError):
    pass

class ValuationError(PortfolioTrackerError):
    pass

class PortfolioNotEmptyError(PortfolioTrackerError):
    pass

class DatabaseError(ApplicationError):
    pass

class InvalidAssetError(PortfolioTrackerError):
    pass

class InvalidAmountError(PortfolioTrackerError):
    pass

class PortfolioHistoryError(ApplicationError):
    pass