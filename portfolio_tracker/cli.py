from decimal import Decimal, InvalidOperation
from .services.price_service import set_current_price, get_current_price

import logging
from .services.asset_service import add_asset, list_assets
from .errors import DuplicateAssetError, PortfolioTrackerError
logger = logging.getLogger(__name__)
def show_welcome():
    print("welcome portfolio tracker")

def show_menu():
    print("please take a choose: ")
    print("1. Check assets")
    print("2. Add asset")
    print("3. Set current price")
    print("0. Quit")

def handle_add_asset():
    ticker = input("Enter ticker: ")
    name = input("Enter asset name: ")
    try:
        asset = add_asset(ticker, name)
    except DuplicateAssetError as error:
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
        else:
            logger.warning("Invalid menu choice: %r", choice)
            print("Invalid option. Please choose 0, 1, 2 or 3")