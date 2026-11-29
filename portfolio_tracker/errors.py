class PortfolioTrackerError(Exception):
    pass



class DuplicateAssetError(PortfolioTrackerError):
    pass



class AssetNotFoundError(PortfolioTrackerError):
    pass


class InvalidPriceError(PortfolioTrackerError):
    pass

class InvalidPortfolioError(PortfolioTrackerError):
    pass


class DuplicatePortfolioError(PortfolioTrackerError):
    pass


class PortfolioNotFoundError(PortfolioTrackerError):
    pass

class InvalidDepositError(PortfolioTrackerError):
    pass