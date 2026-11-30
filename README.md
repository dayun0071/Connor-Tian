# Portfolio Tracker — Assignment 1

A command-line application for managing assets, named investment portfolios, shared cash, trades, and gains or losses.

This version stores data in memory. Assets, prices, portfolios, cash, and trade history are lost when the program exits.

## Setup and run

The current development environment uses Python 3.13.17 on Windows. The application uses only the Python standard library.

For a new checkout, run these commands from a directory where you want to create the project folder:

```powershell
git clone --branch assignment1-resubmission https://github.com/dayun0071/Connor-Tian.git
cd Connor-Tian
```

If you already have this submission checked out, start from the repository root.

Create a virtual environment and install the listed dependencies:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Start the application:

```powershell
.\.venv\Scripts\python.exe -m portfolio_tracker.main
```

These commands use the virtual environment's interpreter directly. If the environment is already activated, the application can also be started with:

```powershell
python -m portfolio_tracker.main
```

There are currently no third-party dependencies, so `requirements.txt` contains only an explanatory comment.

Logs are written to `portfolio_tracker.log` in the working directory. When following these instructions, that is the repository root. The virtual environment, Python caches, and log files are excluded from Git.

## Using the application

| Option | Action |
| --- | --- |
| 0 | Quit |
| 1 | View assets and their current prices |
| 2 | Add an asset |
| 3 | Set an asset's current price |
| 4 | Create a portfolio |
| 5 | List portfolios and identify the selected portfolio |
| 6 | Select a portfolio |
| 7 | Deposit funds |
| 8 | View the shared cash balance |
| 9 | Buy shares in the selected portfolio |
| 10 | Sell shares from the selected portfolio |
| 11 | View the selected portfolio's holdings and valuation |
| 12 | Delete a portfolio that has no remaining shares |

Creating a portfolio does not automatically select it. Select a portfolio before trading.

All portfolios share one cash balance, but each portfolio has independent holdings and average costs.

Trade prices and current market prices are separate. Buying or selling does not update an asset's current market price.

## Package layout and responsibilities

| Module or package | Responsibility |
| --- | --- |
| `portfolio_tracker` | Top-level package; its initializer marks the application as a Python package. |
| `portfolio_tracker.main` | Configures file logging, starts the CLI, and handles clean shutdown and unexpected failures. |
| `portfolio_tracker.cli` | Reads input, converts numeric text, calls services, displays results, and handles expected errors. |
| `portfolio_tracker.errors` | Defines the application error hierarchy and specific business errors. |
| `portfolio_tracker.domain` | Package containing domain objects. |
| `portfolio_tracker.domain.asset` | Defines an asset's ticker and name, without a current price. |
| `portfolio_tracker.domain.portfolio` | Defines portfolios, positions, and trade records. |
| `portfolio_tracker.services` | Package containing business rules and calculations. |
| `portfolio_tracker.services.asset_service` | Adds, lists, and finds assets; normalizes tickers and rejects duplicates. |
| `portfolio_tracker.services.price_service` | Stores and validates current prices separately from asset definitions. |
| `portfolio_tracker.services.portfolio_service` | Creates, lists, finds, selects, and deletes portfolios. |
| `portfolio_tracker.services.cash_service` | Maintains shared cash and validates deposits and trading cash movements. |
| `portfolio_tracker.services.trading_service` | Validates buys and sells, updates holdings, records trades, and calculates average cost and realized gains. |
| `portfolio_tracker.services.valuation_service` | Calculates position values and portfolio totals, including incomplete valuations when prices are missing. |

Business services do not call `input()` or `print()`. Trading and valuation calculations remain outside the CLI.

## Five design decisions

### 1. Whole shares only

Fractional shares are not supported. Trade quantities must be positive, finite whole numbers. Fractional quantities are rejected rather than rounded.

This keeps quantity validation straightforward and makes the supported trading behavior explicit.

### 2. Tickers are case-insensitive

Tickers have surrounding whitespace removed and are converted to uppercase. For example, `aapl`, `AAPL`, and ` AAPL ` identify the same asset.

This prevents duplicate assets caused by differences in capitalization or accidental spaces.

Portfolio names also ignore surrounding whitespace and case when matching, while preserving their display spelling.

### 3. Fully sold positions are hidden

Selling the last share removes the position from the portfolio's current holdings.

Its trade records and realized gains remain in the portfolio. This keeps the holdings view focused on investments still owned while preserving the result of completed trades.

Buying the same asset again starts a new position with a new average cost. Deleting an empty portfolio removes its history and accumulated realized gains without changing shared cash.

### 4. Missing prices are unknown, not zero

The asset list displays `Not set` when no current price exists. In the portfolio report, unavailable prices, market values, and unrealized gains display as `N/A`.

If any holding lacks a price, the report is marked `Valuation INCOMPLETE`. The displayed market value and unrealized gain are explicitly labeled as known-price subtotals.

An unknown price does not establish that an asset is worthless. A price of zero is therefore treated differently: it is valid and participates in the calculations normally.

Realized gains remain available even when current prices are missing.

### 5. User messages and logs serve different purposes

Expected input errors and business refusals are explained to the user and recorded as warnings where the CLI handles them.

Successful state-changing operations are recorded at the information level in their service modules. Startup and normal shutdown are also recorded.

Unexpected exceptions are handled at the application entry point. The user sees a friendly message, while the full traceback is written to the log for diagnosis.

This gives users understandable feedback while preserving technical details for troubleshooting. Ctrl+C and end-of-input are handled as clean exits.

## Calculation rules

- Buy cost = quantity × buy price.
- New average cost = (old quantity × old average cost + buy cost) ÷ new quantity.
- Selling reduces quantity but leaves the remaining position's average cost unchanged.
- Realized gain on a sale = (sell price − average cost) × quantity sold.
- Market value = current price × quantity held.
- Unrealized gain = (current price − average cost) × quantity held.

Deposits and buy prices must be greater than zero. Current prices and sell prices may be zero.

Cash, quantities, and prices use `Decimal`, created from text rather than floating-point values. Cash updates and trade cost/quantity calculations reject inexact arithmetic. Average costs, gains, and valuations use Decimal's default 28-significant-digit arithmetic. Displaying a value does not impose a fixed number of decimal places.

## Manual verification guide

The following steps describe a manual check and its expected results.

Start a fresh application session:

1. Add `AAPL` with the name `Apple`.
2. Create and select a portfolio named `Growth`.
3. Deposit `1000`.
4. Buy 10 shares at 20, then 5 shares at 26.
   - Holding: 15 shares.
   - Average cost: 22.
   - Cash: 670.
5. Sell 4 shares at 25.
   - Remaining holding: 11 shares.
   - Average cost: still 22.
   - Realized gain: 12.
   - Cash: 770.
6. Set the current price to 30 and view the portfolio.
   - Market value: 330.
   - Unrealized gain: 88.
   - Realized gain: 12.
7. Attempt to delete the portfolio. Deletion should be refused while shares remain.
8. Sell the remaining 11 shares at zero.
   - No remaining position.
   - Accumulated realized gain/loss: −230.
   - Cash: still 770.
9. Delete the portfolio.
   - The portfolio is removed.
   - Its selection is cleared.
   - Cash remains 770.

Also check duplicate names, unknown assets, missing portfolio selection, insufficient cash, insufficient shares, invalid numeric input, zero boundaries, missing current prices, and independent holdings in separate portfolios.

No automated test suite is included in this Assignment 1 version.