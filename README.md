# Portfolio Tracker — Assignment 2

A command-line portfolio tracker with MySQL persistence, SQLAlchemy models, and pytest tests.

The database stores assets, portfolio details, trades, and cash entries. Holdings, average costs, realized gains, and cash balances are calculated from these records.

Current market prices and the selected portfolio are kept in memory. After restarting the application, select a portfolio again and re-enter its current prices.

## Requirements

The development environment uses:

- Python 3.13.17 on Windows.
- MySQL Server 8.0.43 with InnoDB.
- SQLAlchemy, PyMySQL, python-dotenv, and pytest, installed from `requirements.txt`.

MySQL Workbench is optional. The commands below use PowerShell and the MySQL command-line client.

## Set up a new checkout

```powershell
git clone --branch assignment2 https://github.com/dayun0071/Connor-Tian.git
cd Connor-Tian
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Run the remaining PowerShell commands from this project folder.

## Create the database and application account

Install and configure MySQL Server, and keep it running.

The development server uses port `3307`. If your server uses another port, use that port in both the connection command and `.env`.

Connect with a MySQL administrator account:

```powershell
& "C:\Program Files\MySQL\MySQL Server 8.0\bin\mysql.exe" -h 127.0.0.1 -P 3307 -u root -p
```

For a new database and account, run the following at the `mysql>` prompt. Replace the password placeholder with your own password.

```sql
CREATE DATABASE portfolioa2
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_0900_bin;

CREATE USER 'portfolio_app'@'127.0.0.1'
    IDENTIFIED BY 'REPLACE_WITH_YOUR_PASSWORD';

GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, INDEX, REFERENCES
    ON portfolioa2.*
    TO 'portfolio_app'@'127.0.0.1';
```

Account creation and permission assignment are separate operations. See the MySQL documentation for [CREATE USER](https://dev.mysql.com/doc/refman/8.0/en/create-user.html) and [GRANT](https://dev.mysql.com/doc/refman/8.0/en/grant.html).

Exit the MySQL client:

```text
exit
```

## Configure the application

On a fresh checkout, copy the example settings file:

```powershell
Copy-Item -LiteralPath .env.example -Destination .env
```

Edit `.env` to match your database account:

```dotenv
DB_HOST=127.0.0.1
DB_PORT=3307
DB_USER=portfolio_app
DB_PASSWORD='REPLACE_WITH_YOUR_PASSWORD'
DB_NAME=portfolioa2
```

Use the application account's password, rather than the administrator password.

The real `.env` file is ignored by Git. `.env.example` contains placeholders and is committed.

## Run the application

```powershell
.\.venv\Scripts\python.exe -m portfolio_tracker.main
```

The database and account must already exist. The application creates missing tables at startup. It does not migrate the structure of existing tables.

Database connection or initialization failures produce a readable message and an error exit status. Details are recorded in `portfolio_tracker.log`.

## Menu

| Option | Action |
|---|---|
| 0 | Quit |
| 1 | View assets and current prices |
| 2 | Add an asset |
| 3 | Set a current price |
| 4 | Create a portfolio |
| 5 | List portfolios |
| 6 | Select a portfolio |
| 7 | Deposit cash |
| 8 | View shared cash |
| 9 | Buy shares |
| 10 | Sell shares |
| 11 | View the selected portfolio |
| 12 | Delete a portfolio with no remaining shares |

Creating a portfolio does not select it automatically. Select one before trading.

All portfolios share one cash balance. Each portfolio has separate holdings, average costs, trade history, and realized gains.

## Application structure

| Area | Responsibility |
|---|---|
| Entry point | Logging, database initialization, application startup and shutdown |
| CLI | Input conversion, menu handling, output, and expected error messages |
| Domain objects | Assets, portfolios, positions, and trades |
| Services | Business rules, calculations, and operation boundaries |
| Storage | SQLAlchemy models, database configuration, repositories, and transactions |
| Money conversion | Exact conversion between Decimal amounts and integer storage units |
| Portfolio rebuilding | Reconstruct holdings and realized gains from ordered trades |
| Tests | Isolated service tests, controlled quotes, refusal checks, and rollback checks |

A business operation uses one transaction. Storage methods do not independently commit. If an operation fails, its pending changes are rolled back.

## Data design

There are four tables:

- `assets`: asset ticker and name.
- `portfolios`: portfolio name and strategy.
- `trades`: portfolio, asset, side, quantity, execution price, and timestamp.
- `cash_entries`: deposit and trading cash movements.

Every table has a surrogate integer primary key.

Balances, holdings, average costs, and gains are derived from stored facts rather than stored as additional totals.

## Design decisions

### 1. Current prices remain in memory

Manually entered current prices are separate from execution prices.

Current prices must be finite, nonnegative Decimal values. They are not restricted to four decimal places because they are not stored in the database.

This keeps the temporary manual price source separate from durable trading history. The trade-off is that prices must be entered again after restarting.

### 2. Exact storage units and whole shares

Trade quantities are positive whole shares stored as integers. Fractional quantities are rejected.

Deposits, execution prices, and cash entries use integer units representing `0.0001`. For example, `12.3456` is stored as `123456` units.

Amounts requiring more than four decimal places are rejected instead of silently rounded. Extra trailing zeros are accepted.

Buying 3 shares at `33.3333` costs exactly `99.9999`.

Individual stored quantities and monetary entries must fit their supported integer ranges. The shared balance is summed using Python integers and may exceed the range of one cash entry.

Average costs and realized gains use a separate Decimal context with 28 significant digits and half-even rounding. Valuations use the active Decimal context, normally 28 significant digits. Display values are not forced to two decimal places.

This preserves exact cash movements while allowing derived averages that cannot always be represented with four decimal places.

### 3. Database constraints support service validation

The database enforces:

- Primary keys and required fields.
- Unique stored asset tickers and portfolio names.
- Foreign keys between related records.
- Valid trade sides, positive quantities, and permitted execution-price signs.
- Valid cash-entry kinds and amount signs.
- At most one cash entry linked to a particular trade.

Services normalize tickers and match portfolio names using `casefold()`. The database's binary uniqueness constraint does not perform that Python normalization.

Services also enforce sufficient cash, sufficient shares, and the rule that a portfolio must have no remaining holdings before deletion.

Database constraints protect stored record integrity. Service checks provide understandable business errors and enforce rules involving multiple records.

## Rules carried over from Assignment 1

- Tickers ignore surrounding whitespace and are stored in uppercase.
- Portfolio-name matching ignores surrounding whitespace and case while preserving display spelling.
- Buys use quantity-weighted average cost.
- Selling leaves the remaining position's average cost unchanged.
- Selling the final share removes the position but retains its history and realized gains.
- Buying again after a full exit starts a new position with a new average cost.
- Missing current prices are unknown, not zero. Reports mark incomplete valuations and show known-price subtotals.
- Zero is a valid current price and sell price.
- Expected refusals are shown to the user and logged. Unexpected failures are logged with diagnostic details.

Deleting a portfolio removes its trades and realized gains. Its cash entries remain, with their deleted-trade links cleared, so shared cash does not change.

## Run the tests

From the project folder:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

With the virtual environment activated, the equivalent command is:

```powershell
python -m pytest -q
```

MySQL does not need to be running for these tests. They use isolated SQLite databases in memory.

The current suite contains 153 tests covering assets, cash, buying, selling, portfolio management, prices, valuations, transaction rollback, and storage reinitialization.

Storage reinitialization tests retain the same in-memory database. They are separate from manually exiting and restarting the MySQL-backed application.

## How the tests work
Each test starts with a new, empty SQLite database in memory. The test fixture creates the tables and connects the services to this database. This means the tests do not use my real MySQL database.

Fixtures also prepare data that several tests need, such as an asset, a selected portfolio, and a cash balance of 1000. When a test finishes, the setup clears the selected portfolio and current prices and closes the test database. The next test starts fresh, so earlier tests cannot change its results.

## Intentional bug experiment
For this experiment, I temporarily changed the average-cost calculation in `portfolio_rebuild.py`. Instead of using the quantities to calculate a weighted average, I changed it to take the simple average of the previous average cost and the new purchase price.

The test buys 2 shares at 100 and another 3 shares at 150. The correct average cost is `(2 × 100 + 3 × 150) ÷ 5 = 130`. The incorrect formula gives `(100 + 150) ÷ 2 = 125`.

The test `test_repeat_buy_uses_quantity_weighted_average` failed at the average-cost assertion. The failure report showed:
AssertionError: assert Decimal('125.0000') == Decimal('130')
This showed that the test could detect a calculation that ignored the number of shares bought. After restoring the weighted-average formula, the full test suite passed all 153 tests.