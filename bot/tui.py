"""
bot/tui.py – Enhanced interactive CLI/TUI for the Binance Futures Trading Bot.

Provides a full menu-driven experience with:
  - Colour output (ANSI, gracefully degraded on Windows)
  - Animated spinner for API calls
  - Step-by-step guided order wizard with inline validation
  - Confirmation prompts before submitting orders
  - Live re-prompt on invalid input (no hard exits)

Run via:  python cli.py  (no arguments)
"""

from __future__ import annotations

import itertools
import os
import sys
import threading
import time
from typing import Callable, Optional, Tuple

# ── optional readline for nicer input editing ────────────────────────────────
try:
    import readline  # noqa: F401  (side-effect: better line editing on Unix)
except ImportError:
    pass

# ─────────────────────────────────────────────────────────────────────────────
# ANSI colours – disabled automatically on Windows without ANSI support
# ─────────────────────────────────────────────────────────────────────────────

def _supports_colour() -> bool:
    if os.name == "nt":
        try:
            import ctypes
            kernel32 = ctypes.windll.kernel32  # type: ignore[attr-defined]
            kernel32.SetConsoleMode(kernel32.GetStdHandle(-11), 7)
            return True
        except Exception:
            return False
    return hasattr(sys.stdout, "isatty") and sys.stdout.isatty()


_COLOUR = _supports_colour()


class C:
    """ANSI colour helpers."""
    RESET   = "\033[0m"   if _COLOUR else ""
    BOLD    = "\033[1m"   if _COLOUR else ""
    DIM     = "\033[2m"   if _COLOUR else ""
    RED     = "\033[91m"  if _COLOUR else ""
    GREEN   = "\033[92m"  if _COLOUR else ""
    YELLOW  = "\033[93m"  if _COLOUR else ""
    CYAN    = "\033[96m"  if _COLOUR else ""
    WHITE   = "\033[97m"  if _COLOUR else ""
    BLUE    = "\033[94m"  if _COLOUR else ""
    MAGENTA = "\033[95m"  if _COLOUR else ""

    @staticmethod
    def ok(text: str) -> str:
        return f"{C.GREEN}{C.BOLD}{text}{C.RESET}"

    @staticmethod
    def err(text: str) -> str:
        return f"{C.RED}{C.BOLD}{text}{C.RESET}"

    @staticmethod
    def warn(text: str) -> str:
        return f"{C.YELLOW}{text}{C.RESET}"

    @staticmethod
    def hi(text: str) -> str:
        return f"{C.CYAN}{C.BOLD}{text}{C.RESET}"

    @staticmethod
    def dim(text: str) -> str:
        return f"{C.DIM}{text}{C.RESET}"

    @staticmethod
    def label(text: str) -> str:
        return f"{C.WHITE}{C.BOLD}{text}{C.RESET}"


# ─────────────────────────────────────────────────────────────────────────────
# Spinner
# ─────────────────────────────────────────────────────────────────────────────

class Spinner:
    """Thread-based spinner shown during blocking API calls."""

    FRAMES = ["⠋", "⠙", "⠹", "⠸", "⠼", "⠴", "⠦", "⠧", "⠇", "⠏"]

    def __init__(self, message: str = "Working") -> None:
        self.message = message
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._spin, daemon=True)

    def _spin(self) -> None:
        for frame in itertools.cycle(self.FRAMES):
            if self._stop.is_set():
                break
            sys.stdout.write(f"\r  {C.CYAN}{frame}{C.RESET}  {self.message} ")
            sys.stdout.flush()
            time.sleep(0.08)
        sys.stdout.write("\r" + " " * (len(self.message) + 10) + "\r")
        sys.stdout.flush()

    def __enter__(self) -> "Spinner":
        if _COLOUR:
            self._thread.start()
        return self

    def __exit__(self, *_) -> None:
        self._stop.set()
        if _COLOUR:
            self._thread.join()


# ─────────────────────────────────────────────────────────────────────────────
# Low-level input helpers
# ─────────────────────────────────────────────────────────────────────────────

def _clear() -> None:
    os.system("cls" if os.name == "nt" else "clear")


def _sep(char: str = "─", width: int = 62) -> None:
    print(C.dim(char * width))


def _header() -> None:
    _sep("═")
    title = "  ₿  BINANCE FUTURES TESTNET  ·  TRADING BOT"
    print(f"{C.CYAN}{C.BOLD}{title}{C.RESET}")
    _sep("═")
    print()


def _prompt(label: str, hint: str = "", default: str = "") -> str:
    """Print a styled prompt and return stripped input."""
    hint_str = f"  {C.dim(hint)}" if hint else ""
    default_str = f"  {C.dim(f'[{default}]')}" if default else ""
    arrow = f"{C.CYAN}❯{C.RESET}"
    try:
        value = input(f"\n  {C.label(label)}{hint_str}{default_str}\n  {arrow} ").strip()
    except (EOFError, KeyboardInterrupt):
        print()
        return "__EXIT__"
    return value or default


def _choose(label: str, options: list[Tuple[str, str]], default: int = 0) -> str:
    """
    Display a numbered menu and return the chosen option value.
    `options` is a list of (value, description) tuples.
    """
    print(f"\n  {C.label(label)}")
    _sep(width=40)
    for i, (val, desc) in enumerate(options, 1):
        marker = f"{C.GREEN}▶{C.RESET}" if i - 1 == default else " "
        num = f"{C.CYAN}{i}{C.RESET}"
        print(f"  {marker} {num}  {C.BOLD}{val:<14}{C.RESET}  {C.dim(desc)}")
    _sep(width=40)

    while True:
        raw = _prompt(
            "Enter number",
            hint=f"1–{len(options)}",
            default=str(default + 1),
        )
        if raw == "__EXIT__":
            return "__EXIT__"
        try:
            idx = int(raw) - 1
            if 0 <= idx < len(options):
                chosen = options[idx][0]
                print(f"  {C.ok('✔')}  {chosen}")
                return chosen
        except ValueError:
            pass
        print(C.err(f"  ✗  Please enter a number between 1 and {len(options)}."))


def _validated_prompt(
    label: str,
    validator: Callable[[str], str],
    hint: str = "",
    default: str = "",
) -> str:
    """
    Repeatedly prompt until `validator(value)` succeeds.
    Returns the validated (cleaned) value, or '__EXIT__' on Ctrl-C.
    """
    while True:
        raw = _prompt(label, hint=hint, default=default)
        if raw == "__EXIT__":
            return "__EXIT__"
        try:
            clean = validator(raw)
            print(f"  {C.ok('✔')}  {clean}")
            return clean
        except ValueError as exc:
            print(f"  {C.err('✗')}  {exc}")


def _confirm(message: str) -> bool:
    """Ask yes/no; returns True for yes."""
    while True:
        raw = _prompt(message, hint="y/n").lower()
        if raw in ("y", "yes"):
            return True
        if raw in ("n", "no", "__EXIT__"):
            return False
        print(C.err("  ✗  Please enter y or n."))


# ─────────────────────────────────────────────────────────────────────────────
# Wizards
# ─────────────────────────────────────────────────────────────────────────────

def _wizard_place_order(client) -> None:
    """Interactive step-by-step order wizard."""
    from bot.validators import validate_symbol, validate_quantity, validate_price
    from bot.orders import place_order
    from bot.client import BinanceAPIError

    print()
    _sep()
    print(f"  {C.hi('PLACE ORDER WIZARD')}")
    _sep()

    # Step 1 – Symbol
    symbol = _validated_prompt(
        "Step 1 / 5  ·  Symbol",
        hint="e.g. BTCUSDT, ETHUSDT",
        validator=validate_symbol,
    )
    if symbol == "__EXIT__":
        return

    # Step 2 – Side
    side = _choose(
        "Step 2 / 5  ·  Side",
        [
            ("BUY",  "Go long / open buy position"),
            ("SELL", "Go short / open sell position"),
        ],
    )
    if side == "__EXIT__":
        return

    # Step 3 – Order type
    order_type = _choose(
        "Step 3 / 5  ·  Order Type",
        [
            ("MARKET",      "Execute immediately at best available price"),
            ("LIMIT",       "Execute only at your specified price (GTC)"),
            ("STOP_MARKET", "Trigger a market order when stop price is hit"),
        ],
    )
    if order_type == "__EXIT__":
        return

    # Step 4 – Quantity
    quantity = _validated_prompt(
        "Step 4 / 5  ·  Quantity",
        hint="e.g. 0.001",
        validator=validate_quantity,
    )
    if quantity == "__EXIT__":
        return

    # Step 5 – Price (only for LIMIT / STOP_MARKET)
    price: Optional[str] = None
    stop_price: Optional[str] = None

    if order_type == "LIMIT":
        price = _validated_prompt(
            "Step 5 / 5  ·  Limit Price",
            hint="e.g. 100000",
            validator=lambda v: validate_price(v, "LIMIT"),
        )
        if price == "__EXIT__":
            return

    elif order_type == "STOP_MARKET":
        stop_price = _validated_prompt(
            "Step 5 / 5  ·  Stop Trigger Price",
            hint="e.g. 90000",
            validator=lambda v: validate_price(v, "STOP_MARKET"),
        )
        if stop_price == "__EXIT__":
            return
    else:
        print(f"\n  {C.dim('Step 5 / 5  ·  Price — not required for MARKET orders. Skipped.')}")

    # Confirmation
    print()
    _sep("·")
    print(f"  {C.label('ORDER SUMMARY — please confirm')}")
    _sep("·")
    print(f"  Symbol      :  {C.hi(symbol)}")
    side_colour = C.ok(side) if side == "BUY" else C.err(side)
    print(f"  Side        :  {side_colour}")
    print(f"  Type        :  {C.BOLD}{order_type}{C.RESET}")
    print(f"  Quantity    :  {quantity}")
    if price:
        print(f"  Price       :  {price}")
    if stop_price:
        print(f"  Stop Price  :  {stop_price}")
    _sep("·")

    if not _confirm("Submit this order?"):
        print(C.warn("\n  ↩  Order cancelled.\n"))
        return

    print()
    with Spinner("Placing order on Binance Testnet"):
        try:
            place_order(
                client=client,
                symbol=symbol,
                side=side,
                order_type=order_type,
                quantity=quantity,
                price=price,
                stop_price=stop_price,
            )
        except (ValueError, BinanceAPIError):
            pass  # already printed by place_order
        except Exception as exc:
            print(C.err(f"\n  ❌  Unexpected error: {exc}\n"))


def _wizard_account(client) -> None:
    """Display account balance with spinner."""
    from bot.client import BinanceAPIError

    print()
    with Spinner("Fetching account info"):
        try:
            info = client.get_account_info()
        except BinanceAPIError as exc:
            print(C.err(f"\n  ❌  API error [{exc.code}]: {exc.message}\n"))
            return
        except Exception as exc:
            print(C.err(f"\n  ❌  Unexpected error: {exc}\n"))
            return

    _sep()
    print(f"  {C.hi('ACCOUNT OVERVIEW')}")
    _sep()
    print(f"  {'Wallet Balance':<26}  {C.BOLD}{info.get('totalWalletBalance', 'N/A'):>14}{C.RESET}  USDT")
    print(f"  {'Unrealised PnL':<26}  {C.BOLD}{info.get('totalUnrealizedProfit', 'N/A'):>14}{C.RESET}  USDT")
    print(f"  {'Margin Balance':<26}  {C.BOLD}{info.get('totalMarginBalance', 'N/A'):>14}{C.RESET}  USDT")
    print(f"  {'Available Balance':<26}  {C.BOLD}{info.get('availableBalance', 'N/A'):>14}{C.RESET}  USDT")
    _sep()


def _wizard_open_orders(client) -> None:
    """Display open orders with optional symbol filter."""
    from bot.client import BinanceAPIError
    from bot.validators import validate_symbol

    raw = _prompt("Filter by symbol?", hint="leave blank for all symbols")
    if raw == "__EXIT__":
        return

    symbol: Optional[str] = None
    if raw:
        try:
            symbol = validate_symbol(raw)
        except ValueError as exc:
            print(C.err(f"  ✗  {exc}"))
            return

    print()
    with Spinner("Fetching open orders"):
        try:
            orders = client.get_open_orders(symbol=symbol)
        except BinanceAPIError as exc:
            print(C.err(f"\n  ❌  API error [{exc.code}]: {exc.message}\n"))
            return
        except Exception as exc:
            print(C.err(f"\n  ❌  Unexpected error: {exc}\n"))
            return

    _sep()
    label = f"OPEN ORDERS — {symbol or 'ALL SYMBOLS'}  ({len(orders)} found)"
    print(f"  {C.hi(label)}")
    _sep()

    if not orders:
        print(C.warn("  No open orders found."))
    else:
        header = f"  {'ID':<14}  {'Symbol':<10}  {'Side':<5}  {'Type':<12}  {'Qty':>8}  {'Price':>10}  {'Status'}"
        print(C.dim(header))
        _sep(char="·", width=62)
        for o in orders:
            side_col = C.ok(o.get("side", "")) if o.get("side") == "BUY" else C.err(o.get("side", ""))
            print(
                f"  {str(o.get('orderId','')):<14}  "
                f"{o.get('symbol',''):<10}  "
                f"{side_col:<5}  "
                f"{o.get('type',''):<12}  "
                f"{o.get('origQty',''):>8}  "
                f"{o.get('price',''):>10}  "
                f"{o.get('status','')}"
            )
    _sep()


def _wizard_cancel_order(client) -> None:
    """Guided cancel-order flow."""
    from bot.client import BinanceAPIError
    from bot.validators import validate_symbol

    symbol = _validated_prompt(
        "Symbol",
        hint="e.g. BTCUSDT",
        validator=validate_symbol,
    )
    if symbol == "__EXIT__":
        return

    def _validate_order_id(v: str) -> str:
        try:
            oid = int(v)
            if oid <= 0:
                raise ValueError
            return str(oid)
        except ValueError:
            raise ValueError(f"'{v}' is not a valid order ID. Enter a positive integer.")

    order_id_str = _validated_prompt(
        "Order ID",
        hint="numeric order ID",
        validator=_validate_order_id,
    )
    if order_id_str == "__EXIT__":
        return

    if not _confirm(f"Cancel order {order_id_str} for {symbol}?"):
        print(C.warn("\n  ↩  Cancelled.\n"))
        return

    print()
    with Spinner(f"Cancelling order {order_id_str}"):
        try:
            result = client.cancel_order(symbol=symbol, order_id=int(order_id_str))
            print(f"\n  {C.ok('✅')}  Order {order_id_str} cancelled. "
                  f"Status: {result.get('status', 'N/A')}\n")
        except BinanceAPIError as exc:
            print(C.err(f"\n  ❌  API error [{exc.code}]: {exc.message}\n"))
        except Exception as exc:
            print(C.err(f"\n  ❌  Unexpected error: {exc}\n"))


# ─────────────────────────────────────────────────────────────────────────────
# Credential setup helper
# ─────────────────────────────────────────────────────────────────────────────

def _setup_credentials() -> Tuple[str, str]:
    """
    If env vars are missing, interactively prompt for credentials.
    Returns (api_key, api_secret).  Values are NOT stored to disk.
    """
    api_key = os.environ.get("BINANCE_API_KEY", "").strip()
    api_secret = os.environ.get("BINANCE_API_SECRET", "").strip()

    if api_key and api_secret:
        return api_key, api_secret

    print()
    _sep("·")
    print(f"  {C.warn('⚠  API credentials not found in environment variables.')}")
    print(f"  {C.dim('You can also set them before launching:')}")
    print(f"  {C.dim('  export BINANCE_API_KEY=...   export BINANCE_API_SECRET=...')}")
    _sep("·")
    print()

    import getpass

    while not api_key:
        try:
            api_key = input(f"  {C.label('API Key')}  {C.CYAN}❯{C.RESET} ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            sys.exit(0)
        if not api_key:
            print(C.err("  ✗  API Key cannot be empty."))

    while not api_secret:
        try:
            api_secret = getpass.getpass(
                prompt=f"  {C.label('API Secret')} (hidden) {C.CYAN}❯{C.RESET} "
            ).strip()
        except (EOFError, KeyboardInterrupt):
            print()
            sys.exit(0)
        if not api_secret:
            print(C.err("  ✗  API Secret cannot be empty."))

    return api_key, api_secret


# ─────────────────────────────────────────────────────────────────────────────
# Main interactive loop
# ─────────────────────────────────────────────────────────────────────────────

MAIN_MENU: list[Tuple[str, str]] = [
    ("Place Order",    "Market · Limit · Stop-Market wizard"),
    ("Account Info",   "Wallet balance & margin overview"),
    ("Open Orders",    "List all or symbol-filtered open orders"),
    ("Cancel Order",   "Cancel an open order by ID"),
    ("Exit",           "Quit the trading bot"),
]


def run_interactive() -> None:
    """
    Entry point for the full interactive TUI.
    Called by cli.py when no sub-command arguments are passed.
    """
    from bot.client import BinanceClient
    import logging

    # Silence logger console output inside TUI to keep display clean
    logging.getLogger("trading_bot").setLevel(logging.WARNING)

    _clear()
    _header()
    print(f"  {C.dim('Welcome! Use the menus below to manage your Binance Futures Testnet orders.')}")
    print(f"  {C.dim('Press Ctrl-C at any prompt to return to the main menu.')}")
    print()

    # Credential check / entry
    api_key, api_secret = _setup_credentials()
    base_url = os.environ.get("BINANCE_BASE_URL", "https://testnet.binancefuture.com")

    try:
        client = BinanceClient(api_key=api_key, api_secret=api_secret, base_url=base_url)
    except ValueError as exc:
        print(C.err(f"\n  ❌  {exc}\n"))
        sys.exit(1)

    print()
    print(f"  {C.ok('✔')}  Connected to {C.hi(base_url)}")

    while True:
        print()
        _sep("═")
        print(f"  {C.hi('MAIN MENU')}")
        _sep("═")

        for i, (label, desc) in enumerate(MAIN_MENU, 1):
            num = f"{C.CYAN}{i}{C.RESET}"
            is_exit = label == "Exit"
            label_str = C.err(label) if is_exit else f"{C.BOLD}{label}{C.RESET}"
            print(f"  {num}  {label_str:<18}  {C.dim(desc)}")

        _sep("═")

        raw = _prompt("Choose an option", hint=f"1–{len(MAIN_MENU)}")

        if raw == "__EXIT__":
            # Ctrl-C at main menu
            print(C.warn("\n  Goodbye! 👋\n"))
            sys.exit(0)

        try:
            choice = int(raw) - 1
        except ValueError:
            print(C.err("  ✗  Please enter a valid number."))
            continue

        if not (0 <= choice < len(MAIN_MENU)):
            print(C.err(f"  ✗  Please enter a number between 1 and {len(MAIN_MENU)}."))
            continue

        label = MAIN_MENU[choice][0]

        try:
            if label == "Place Order":
                _wizard_place_order(client)
            elif label == "Account Info":
                _wizard_account(client)
            elif label == "Open Orders":
                _wizard_open_orders(client)
            elif label == "Cancel Order":
                _wizard_cancel_order(client)
            elif label == "Exit":
                print(C.warn("\n  Goodbye! 👋\n"))
                sys.exit(0)
        except KeyboardInterrupt:
            print(C.warn("\n\n  ↩  Returning to main menu...\n"))
            continue
