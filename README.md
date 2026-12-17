# Portfolio Tracker — Assignment 3

This Flask API tracks investments across named portfolios. All portfolios share one cash balance. Each portfolio has its own holdings, average costs and realized gains. The URL identifies the portfolio for each request. Alpha Vantage supplies the market prices for trades and valuations.

## Set up the project

These instructions use PowerShell on Windows, Python 3.13 and MySQL 8.0 with InnoDB. For a fresh checkout, run the following commands. If you already have the project, open its root folder on the `assignment3` branch and use your existing virtual environment.

```powershell
git clone --branch assignment3 https://github.com/dayun0071/Connor-Tian.git
Set-Location Connor-Tian
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

The requirements include Flask, Pydantic, Requests, SQLAlchemy, PyMySQL, python-dotenv and pytest. You can run the offline tests as soon as the dependencies are installed.

## Run the tests

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

Each test starts with an isolated SQLite database in memory. The API tests use Flask's test client. The test suite mocks market prices or HTTP responses and blocks real HTTP requests. It runs without a Flask server, MySQL, a local `.env` file or an Alpha Vantage key.

The suite covers successful operations, rejected requests, unchanged state after refusals, transaction rollback, missing quotes and error logs.

## Create the database and application account

Start MySQL Server. If you already have the Assignment 2 database and application account, reuse them and skip the creation commands. Use a separate development database if you want to try the examples with an empty account.

The MySQL example uses port `3307`. If your server uses another port, use that port in both the connection command and `.env`.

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

## Configure the API

On a new checkout, copy `.env.example` to `.env` in the project root. Skip this command if you already have a local `.env`.

```powershell
Copy-Item -LiteralPath .env.example -Destination .env
```

Use your MySQL application account and your own Alpha Vantage key. Keep real credentials in the ignored `.env` file. Commit only placeholders in `.env.example`.

```dotenv
DB_HOST=127.0.0.1
DB_PORT=3307
DB_USER=portfolio_app
DB_PASSWORD='REPLACE_WITH_YOUR_PASSWORD'
DB_NAME=portfolioa2
ALPHA_VANTAGE_API_KEY='REPLACE_WITH_YOUR_API_KEY'
```

## Start the server

From the project root, run the web entry point and leave the terminal open.

```powershell
.\.venv\Scripts\python.exe -m portfolio_tracker.web.main
```

The server creates missing tables in the configured database at startup. If initialization fails, it prints a message and exits. Check the MySQL service, the database name, the port and the application account. Details are in `portfolio_tracker.log`.

Open [the balance endpoint](http://127.0.0.1:5000/account/balance) in a browser, or use a second PowerShell terminal.

```powershell
curl.exe -i http://127.0.0.1:5000/account/balance
```

A new account returns HTTP 200 with `{"balance":"0.0000"}`. An existing account returns its saved balance. The root path `/` has no page and returns a JSON 404. Press Ctrl+C in the server terminal to stop Flask.

## API reference

Base URL: `http://127.0.0.1:5000`. For POST requests, use `Content-Type: application/json`. In Postman, choose **Body → raw → JSON**. Send money and share quantities as strings. For example, use `"2"` for two shares. The server obtains the price.

Replace `{name}` with the portfolio name, such as `Tech`. URL-encode spaces as `%20`.

| Method | Path | Example JSON body | Success |
| --- | --- | --- | --- |
| GET | `/account/balance` | — | 200 · Shared cash balance |
| POST | `/account/deposits` | `{"amount":"1000.00"}` | 201 · Updated balance |
| GET | `/assets` | — | 200 · List under `assets` |
| POST | `/assets` | `{"ticker":"IBM","name":"IBM"}` | 201 · Ticker and name |
| GET | `/portfolios` | — | 200 · List under `portfolios` |
| POST | `/portfolios` | `{"name":"Tech","strategy":"Growth"}` | 201 · Name and strategy |
| POST | `/portfolios/{name}/purchases` | `{"ticker":"IBM","quantity":"2"}` | 201 · Ticker, total quantity and average cost |
| POST | `/portfolios/{name}/sales` | `{"ticker":"IBM","quantity":"1"}` | 201 · Sale price, shares sold and remaining, gain on this sale and total realized gain |
| GET | `/portfolios/{name}/summary` | — | 200 · Positions, totals and `missing_prices` |
| DELETE | `/portfolios/{name}` | — | 200 · Confirmation if no shares remain |

### Try a trade

On an empty development database, use the example bodies to deposit funds, add IBM and create Tech. Buy two shares if the cash covers the current quote. Sell one share, then request `GET /portfolios/Tech/summary` and `GET /account/balance`. These requests use actual supplier quotes and the trades change the saved account. A successful sequence leaves one IBM share in Tech. Sell the last share before deleting the portfolio.

### Trading and valuation rules

- Deposits must be positive. Trades require positive whole shares. Stored cash movements and execution prices use integer units of 0.0001. Amounts that would require rounding are refused.
- A purchase updates the quantity-weighted average cost. A sale keeps the average cost of the remaining shares. The realized gain is the sale price minus average cost, multiplied by shares sold.
- Selling the last share removes the holding. Deleting an empty portfolio removes its trades and realized gains while preserving the shared cash balance.
- The price service requests `GLOBAL_QUOTE` with a 10-second timeout. A failed quote stops a trade with HTTP 503 and leaves the account unchanged.
- A summary still returns HTTP 200 when a quote is missing. The affected position has `null` for current price, market value and unrealized gain. The `missing_prices` list identifies the tickers excluded from market value and unrealized gain totals. Realized gains come from recorded sales.

## Errors and logs

A POST to `/account/deposits` with `{}` returns HTTP 422.

```json
{
  "error": {
    "message": "Invalid request data.",
    "details": [{"field": "amount", "message": "Field required"}]
  }
}
```

| Status | Meaning |
| --- | --- |
| 400 | Malformed JSON |
| 404 | Unknown URL, asset or portfolio |
| 405 | Method not allowed for this URL |
| 409 | Duplicate, insufficient cash or shares, or a portfolio still holding shares |
| 415 | A POST request needs a JSON content type |
| 422 | Invalid fields or values outside the supported range |
| 500 | Unexpected server error |
| 503 | Market price unavailable or unusable for a trade |

The server records refused requests with the method, path and status in `portfolio_tracker.log`. It logs the reason for failed quotes and the traceback for unexpected exceptions. Clients receive a general message for unexpected errors. Debug mode is off.

## Project structure

| Location | Responsibility |
| --- | --- |
| `portfolio_tracker/web/main.py` | Configure logging, initialize the database and start Flask |
| `portfolio_tracker/web/app.py` | Create the app and register blueprints and error handlers |
| `portfolio_tracker/web/` | Handle HTTP requests, validate inputs with Pydantic and return JSON |
| `portfolio_tracker/services/` | Apply business rules, fetch quotes and calculate holdings and gains |
| `portfolio_tracker/domain/` | Represent assets, portfolios, positions and trades |
| `portfolio_tracker/storage/` | Manage SQLAlchemy models, transactions and database access |
| `tests/` | Exercise services, supplier responses and the HTTP API |

MySQL stores assets, portfolios, trades and cash entries. The service rebuilds holdings and gains from trades and calculates cash from cash entries. A trade and its cash movement share one transaction so a failure rolls back both changes.