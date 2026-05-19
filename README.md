# Binance Futures Testnet Trading Bot

A clean Python CLI application that places orders on the **Binance USDT-M Futures Testnet** (`https://testnet.binancefuture.com`).

---

## Features

| Feature | Details |
|---|---|
| Order types | `MARKET`, `LIMIT`, `STOP_MARKET` (bonus) |
| Sides | `BUY` / `SELL` |
| CLI | `argparse`-powered with clear `--help` output |
| **Interactive TUI** | **Full menu-driven wizard — launch with `python cli.py`** |
| **Colour output** | **ANSI colours, BUY=green, SELL=red, errors highlighted** |
| **Spinner** | **Animated spinner during API calls** |
| **Live validation** | **Inline re-prompt on bad input; never hard-exits mid-wizard** |
| Logging | Structured file + console logger (DEBUG to file, INFO to console) |
| Error handling | Validation errors, Binance API errors, network failures all caught & reported cleanly |
| Extra commands | `account`, `open-orders`, `cancel-order` |

---

## Project Structure

```
trading_bot/
├── bot/
│   ├── __init__.py
│   ├── client.py          # Binance REST API wrapper (signs requests, handles responses)
│   ├── orders.py          # Order placement logic + pretty-print formatting
│   ├── validators.py      # Input validation (symbol, side, type, qty, price)
│   ├── logging_config.py  # Structured logger (file + console)
│   └── tui.py             # Enhanced interactive TUI (menus, wizard, spinner, colours)
├── logs/
│   ├── sample_market_order.log
│   └── sample_limit_order.log
├── cli.py                 # CLI entry point — TUI (no args) or argparse sub-commands
├── requirements.txt
└── README.md
```

---

## Setup

### 1. Get a Binance Futures Testnet account

1. Visit <https://testnet.binancefuture.com>
2. Log in with GitHub.
3. On the dashboard click **"API Key"** → **"Generate HMAC_SHA256 Key"**.
4. Copy your **API Key** and **Secret Key**.

### 2. Clone / download this repo

```bash
git clone https://github.com/namratacodes/binance-futures-bot.git
cd binance-futures-bot
```

### 3. Install dependencies

Python **3.8+** is required. The only third-party dependency is `requests`.

```bash
pip install -r requirements.txt
```

### 4. Set environment variables

```bash
export BINANCE_API_KEY="your_api_key_here"
export BINANCE_API_SECRET="your_secret_key_here"
```

On Windows (PowerShell):

```powershell
$env:BINANCE_API_KEY = "your_api_key_here"
$env:BINANCE_API_SECRET = "your_secret_key_here"
```

---

## How to Run

All commands are run from the **project root** (the folder containing `cli.py`).

### Interactive TUI Mode (menu-driven)

Run with **no arguments** to enter the full interactive terminal UI:

```bash
python cli.py
```

Or explicitly:

```bash
python cli.py --interactive
```

Features of TUI mode:
- Colour-coded output (BUY in green, SELL in red, errors highlighted)
- Animated spinner during API calls
- Step-by-step order wizard with inline validation and live re-prompting
- Confirmation screen before every order is submitted
- Main menu loop — place multiple orders without restarting
- Credential prompt if env vars are not set (API Secret input is hidden)

---

### Direct / Scriptable Mode (argparse)

### Place a MARKET order

```bash
# Buy 0.001 BTC at market price
python cli.py place-order --symbol BTCUSDT --side BUY --type MARKET --qty 0.001

# Sell 0.001 BTC at market price
python cli.py place-order --symbol BTCUSDT --side SELL --type MARKET --qty 0.001
```

### Place a LIMIT order

```bash
# Sell 0.001 BTC at $100,000 (GTC)
python cli.py place-order --symbol BTCUSDT --side SELL --type LIMIT --qty 0.001 --price 100000

# Buy 0.001 BTC at $90,000 (IOC)
python cli.py place-order --symbol BTCUSDT --side BUY --type LIMIT --qty 0.001 --price 90000 --tif IOC
```

### Place a STOP_MARKET order (bonus)

```bash
# Stop-market sell triggered at $90,000
python cli.py place-order --symbol BTCUSDT --side SELL --type STOP_MARKET --qty 0.001 --stop-price 90000
```

### View account balance

```bash
python cli.py account
```

### View open orders

```bash
# All symbols
python cli.py open-orders

# Filter by symbol
python cli.py open-orders --symbol BTCUSDT
```

### Cancel an order

```bash
python cli.py cancel-order --symbol BTCUSDT --order-id 3946543891
```

### Help

```bash
python cli.py --help
python cli.py place-order --help
```

---

## Example Output

```
────────────────────────────────────────────────────────────
  ORDER REQUEST SUMMARY
────────────────────────────────────────────────────────────
  Symbol     : BTCUSDT
  Side       : BUY
  Order Type : MARKET
  Quantity   : 0.001
────────────────────────────────────────────────────────────
────────────────────────────────────────────────────────────
  ORDER RESPONSE
────────────────────────────────────────────────────────────
  Order ID      : 3946543210
  Client OID    : web_abc123
  Symbol        : BTCUSDT
  Side          : BUY
  Type          : MARKET
  Status        : FILLED
  Orig Qty      : 0.001
  Executed Qty  : 0.001
  Avg Price     : 97842.50
  Time In Force : GTC
────────────────────────────────────────────────────────────
  ✅  MARKET order placed successfully!
────────────────────────────────────────────────────────────
```

---

## Logging

Each run creates a timestamped log file in the `logs/` directory:

```
logs/trading_bot_20250115_102341.log
```

- **File**: captures `DEBUG` and above (full request params, HTTP status codes, API responses).
- **Console**: shows `INFO` and above (human-readable summaries and errors).

Sample log files from testnet runs are included in `logs/`.

---

## Error Handling

| Scenario | Behaviour |
|---|---|
| Missing `--price` for LIMIT order | `❌ Validation error: Price is required for LIMIT orders.` |
| Negative quantity | `❌ Validation error: Quantity must be greater than zero.` |
| Invalid symbol characters | `❌ Validation error: Invalid symbol '123'. Expected alphabetic string.` |
| Binance API error (e.g. insufficient margin) | `❌ Binance API error [-2019]: Margin is insufficient.` |
| Network timeout / connection refused | `❌ Unexpected error: ...` (full traceback logged to file) |
| Missing env vars | Clear instructions printed; process exits with code 1 |

---

## Assumptions

1. The bot targets **USDT-M Futures Testnet** only. For mainnet, change `BINANCE_BASE_URL`.
2. Testnet account must have **funds loaded** (click "Add Funds" on the testnet dashboard).
3. `STOP_MARKET` orders require that the stop price is **above current price** for SELL and **below** for BUY, or Binance returns an error — this is exchange-side validation.
4. Quantity precision must match the symbol's lot size filter; if an error occurs, adjust `--qty` to the correct decimal places for that symbol (e.g. `0.001` for BTCUSDT).
5. No `.env` file support is included intentionally (keep the dependency list minimal). Use shell exports or a secrets manager.

---

## Dependencies

```
requests>=2.31.0
```

No `python-binance` or other Binance-specific library is used; all API calls are raw HMAC-signed REST requests for full transparency and minimal footprint.

## License

This project is for educational and portfolio purposes.

