from .services.valuation_service import get_selected_portfolio_view
from .services.trading_service import buy_asset, sell_asset
from .services.cash_service import deposit, get_balance
from .services.portfolio_service import (
    create_portfolio,
    list_portfolios,
    select_portfolio,
    get_selected_name,
    delete_portfolio,
)
from decimal import Decimal, InvalidOperation
from .services.price_service import set_current_price, get_current_price

import logging
from .services.asset_service import add_asset, list_assets
from .errors import (
    DuplicateAssetError,
    InvalidAssetError,
    PortfolioTrackerError,
)
logger = logging.getLogger(__name__)
def show_welcome():
    print("welcome portfolio tracker")

def show_menu():
    print("please take a choose: ")
    print("1. Check assets")
    print("2. Add asset")
    print("3. Set current price")
    print("4. Create portfolio")
    print("5. View portfolios")
    print("6. Select portfolio")
    print("7. Deposit funds")
    print("8. View cash balance")
    print("9. Buy shares")
    print("10. Sell shares")
    print("11. View selected portfolio")
    print("12. Delete empty portfolio")
    print("0. Quit")

def handle_add_asset():
    ticker = input("Enter ticker: ")
    name = input("Enter asset name: ")
    try:
        asset = add_asset(ticker, name)
    except (DuplicateAssetError, InvalidAssetError) as error:
        logger.warning("Asset addition rejected: %s", error)
        print(error)
    else:
        print(f"Asset {asset.ticker} added successfully.")

def handle_view_assets():
    asset_list = list_assets()

    if not asset_list:
        print("No assets yet")
        return

    for asset in asset_list:
        price = get_current_price(asset.ticker)
        price_text = "Not set" if price is None else str(price)
        print(f"{asset.ticker} | {asset.name} | Price: {price_text}")

def handle_set_price():
    ticker = input("Enter ticker: ")
    price_text = input("Enter current price: ")

    try:
        price = Decimal(price_text.strip())
    except InvalidOperation:
        logger.warning("Set price rejected: invalid number %r", price_text)
        print("Please enter a valid number, such as 150.50.")
        return

    try:
        set_current_price(ticker, price)
    except PortfolioTrackerError as error:
        logger.warning("Set price rejected: %s", error)
        print(error)
    else:
        print("Current price updated.")

def handle_create_portfolio():
    name = input("Portfolio name: ")
    strategy = input("Investment strategy: ")

    try:
        portfolio = create_portfolio(name, strategy)
    except PortfolioTrackerError as error:
        logger.warning("Create portfolio rejected: %s", error)
        print(error)
    else:
        print(f"Portfolio '{portfolio.name}' created.")
        print("Use option 6 to select it before trading.")


def handle_view_portfolios():
    portfolio_list = list_portfolios()

    if not portfolio_list:
        print("No portfolios yet.")
        return

    selected_name = get_selected_name()

    for portfolio in portfolio_list:
        marker = " [selected]" if portfolio.name == selected_name else ""
        print(f"{portfolio.name}{marker} | Strategy: {portfolio.strategy}")


def handle_select_portfolio():
    name = input("Portfolio name to select: ")

    try:
        portfolio = select_portfolio(name)
    except PortfolioTrackerError as error:
        logger.warning("Select portfolio rejected: %s", error)
        print(error)
    else:
        print(f"Selected portfolio: {portfolio.name}")

def handle_deposit():
    amount_text = input("Deposit amount: ")

    try:
        amount = Decimal(amount_text.strip())
    except InvalidOperation:
        logger.warning("Deposit rejected: invalid number %r", amount_text)
        print("Please enter a valid number, such as 100 or 25.50.")
        return

    try:
        balance = deposit(amount)
    except PortfolioTrackerError as error:
        logger.warning("Deposit rejected: %s", error)
        print(error)
    else:
        print(f"Deposit accepted. Shared cash balance: {balance}")


def handle_view_cash():
    print(f"Shared cash balance: {get_balance()}")

def handle_buy():
    ticker = input("Enter ticker: ")

    try:
        quantity = Decimal(input("Number of whole shares: ").strip())
        price = Decimal(input("Buy price per share: ").strip())
    except InvalidOperation:
        logger.warning("Buy rejected: invalid numeric input")
        print("Enter valid numbers for quantity and price.")
        return

    try:
        position = buy_asset(ticker, quantity, price)
    except PortfolioTrackerError as error:
        logger.warning("Buy rejected: %s", error)
        print(error)
    else:
        print(f"Bought {quantity} shares of {position.ticker} at {price}.")
        print(f"Current total holding: {position.quantity}")
        print(f"Average cost: {position.average_cost}")
        print(f"Shared cash balance: {get_balance()}")

def handle_sell():
    ticker = input("Enter ticker: ")

    try:
        quantity = Decimal(input("Number of whole shares to sell: ").strip())
        price = Decimal(input("Sell price per share: ").strip())
    except InvalidOperation:
        logger.warning("Sell rejected: invalid numeric input")
        print("Enter valid numbers for quantity and price.")
        return

    try:
        trade, remaining_position, total_gain = sell_asset(
            ticker, quantity, price
        )
    except PortfolioTrackerError as error:
        logger.warning("Sell rejected: %s", error)
        print(error)
    else:
        print(f"Sold {trade.quantity} shares of {trade.ticker} at {trade.price}.")
        print(f"Realized gain/loss on this sale: {trade.realized_gain}")

        if remaining_position is None:
            print("No shares of this asset remain in the selected portfolio.")
        else:
            print(f"Remaining shares: {remaining_position.quantity}")
            print(f"Average cost: {remaining_position.average_cost}")

        print(f"Portfolio total realized gain/loss: {total_gain}")
        print(f"Shared cash balance: {get_balance()}")

def _display_value(value):
    return "N/A" if value is None else str(value)


def handle_view_selected_portfolio():
    try:
        view = get_selected_portfolio_view()
    except PortfolioTrackerError as error:
        logger.warning("View portfolio rejected: %s", error)
        print(error)
        return

    print(f"\nPortfolio: {view['name']}")
    print(f"Strategy: {view['strategy']}")

    if not view["positions"]:
        print("No shares held.")

    for row in view["positions"]:
        print(f"\nAsset: {row['ticker']}")
        print(f"Quantity: {row['quantity']}")
        print(f"Average cost: {row['average_cost']}")
        print(f"Current price: {_display_value(row['current_price'])}")
        print(f"Market value: {_display_value(row['market_value'])}")
        print(f"Unrealized gain/loss: {_display_value(row['unrealized_gain'])}")

    if view["missing_prices"]:
        print(
            "\nValuation INCOMPLETE: missing prices for "
            + ", ".join(view["missing_prices"])
        )
        print(f"Known-price market value subtotal: {view['market_value']}")
        print(
            "Known-price unrealized gain/loss subtotal: "
            f"{view['unrealized_gain']}"
        )
    else:
        print(f"\nTotal market value: {view['market_value']}")
        print(f"Total unrealized gain/loss: {view['unrealized_gain']}")

    print(f"Total realized gain/loss: {view['realized_gain']}")

def handle_delete_portfolio():
    name = input("Empty portfolio to delete: ")

    try:
        delete_portfolio(name)
    except PortfolioTrackerError as error:
        logger.warning("Delete portfolio rejected: %s", error)
        print(error)
    else:
        print("Portfolio, its trade history and realized gains removed.")
        print("Shared cash is unchanged.")

def run_cli():
    show_welcome()
    while True:
        show_menu()
        choice = input("Enter your choice: ")
        if choice == "0":
            print("Goodbye")
            logger.info("User selected quit")
            break
        elif choice == "1":
            handle_view_assets()
        elif choice == "2":
            handle_add_asset()
        elif choice == "3":
            handle_set_price()
        elif choice == "4":
            handle_create_portfolio()
        elif choice == "5":
            handle_view_portfolios()
        elif choice == "6":
            handle_select_portfolio()
        elif choice == "7":
            handle_deposit()
        elif choice == "8":
            handle_view_cash()
        elif choice == "9":
            handle_buy()
        elif choice == "10":
            handle_sell()
        elif choice == "11":
            handle_view_selected_portfolio()
        elif choice == "12":
            handle_delete_portfolio()
        else:
            logger.warning("Invalid menu choice: %r", choice)
            print("Invalid option. Please choose a number from 0 to 12.")