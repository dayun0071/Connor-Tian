from decimal import Decimal


class Position:
    def __init__(self, ticker, quantity, average_cost):
        self.ticker = ticker
        self.quantity = quantity
        self.average_cost = average_cost


class Trade:
    def __init__(self, side, ticker, quantity, price,
                 realized_gain=Decimal("0")):
        self.side = side
        self.ticker = ticker
        self.quantity = quantity
        self.price = price
        self.realized_gain = realized_gain


class Portfolio:
    def __init__(self, name, strategy):
        self.name = name
        self.strategy = strategy
        self.positions = {}
        self.trades = []
        self.realized_gain = Decimal("0")