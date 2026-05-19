"""
Order placement logic for the Binance Futures Trading Bot.

This module sits between the CLI layer and the raw API client.
It handles validation, delegates to BinanceClient, and formats the response.
"""

from __future__ import annotations

import logging
from typing import Optional

from bot.client import BinanceClient, BinanceAPIError
from bot.validators import validate_all

logger = logging.getLogger("trading_bot.orders")


# ---------------------------------------------------------------------------
# Pretty-print helpers
# ---------------------------------------------------------------------------

def _print_separator(char: str = "─", width: int = 60) -> None:
    print(char * width)


def print_order_summary(params: dict) -> None:
    """Print a human-readable summary of what is about to be sent."""
    _print_separator()
    print("  ORDER REQUEST SUMMARY")
    _print_separator()
    print(f"  Symbol     : {params['symbol']}")
    print(f"  Side       : {params['side']}")
    print(f"  Order Type : {params['order_type']}")
    print(f"  Quantity   : {params['quantity']}")
    if params.get("price"):
        print(f"  Price      : {params['price']}")
    _print_separator()


def print_order_response(response: dict) -> None:
    """Print the key fields from a successful order response."""
    _print_separator()
    print("  ORDER RESPONSE")
    _print_separator()
    print(f"  Order ID      : {response.get('orderId', 'N/A')}")
    print(f"  Client OID    : {response.get('clientOrderId', 'N/A')}")
    print(f"  Symbol        : {response.get('symbol', 'N/A')}")
    print(f"  Side          : {response.get('side', 'N/A')}")
    print(f"  Type          : {response.get('type', 'N/A')}")
    print(f"  Status        : {response.get('status', 'N/A')}")
    print(f"  Orig Qty      : {response.get('origQty', 'N/A')}")
    print(f"  Executed Qty  : {response.get('executedQty', 'N/A')}")
    avg_price = response.get("avgPrice") or response.get("price", "N/A")
    print(f"  Avg Price     : {avg_price}")
    print(f"  Time In Force : {response.get('timeInForce', 'N/A')}")
    _print_separator()


# ---------------------------------------------------------------------------
# Core order functions
# ---------------------------------------------------------------------------

def place_market_order(
    client: BinanceClient,
    symbol: str,
    side: str,
    quantity: str | float,
) -> dict:
    """
    Validate inputs and place a MARKET order.

    Returns the raw API response dict on success.
    Raises ValueError for bad inputs, BinanceAPIError for API failures.
    """
    params = validate_all(symbol=symbol, side=side, order_type="MARKET", quantity=quantity)

    logger.info(
        "Submitting MARKET order: symbol=%s side=%s qty=%s",
        params["symbol"],
        params["side"],
        params["quantity"],
    )
    print_order_summary(params)

    response = client.place_order(
        symbol=params["symbol"],
        side=params["side"],
        order_type="MARKET",
        quantity=params["quantity"],
    )

    print_order_response(response)
    print("  ✅  MARKET order placed successfully!")
    _print_separator()
    return response


def place_limit_order(
    client: BinanceClient,
    symbol: str,
    side: str,
    quantity: str | float,
    price: str | float,
    time_in_force: str = "GTC",
) -> dict:
    """
    Validate inputs and place a LIMIT order.

    Returns the raw API response dict on success.
    Raises ValueError for bad inputs, BinanceAPIError for API failures.
    """
    params = validate_all(symbol=symbol, side=side, order_type="LIMIT", quantity=quantity, price=price)

    logger.info(
        "Submitting LIMIT order: symbol=%s side=%s qty=%s price=%s tif=%s",
        params["symbol"],
        params["side"],
        params["quantity"],
        params["price"],
        time_in_force,
    )
    print_order_summary(params)

    response = client.place_order(
        symbol=params["symbol"],
        side=params["side"],
        order_type="LIMIT",
        quantity=params["quantity"],
        price=params["price"],
        time_in_force=time_in_force,
    )

    print_order_response(response)
    print("  ✅  LIMIT order placed successfully!")
    _print_separator()
    return response


def place_stop_market_order(
    client: BinanceClient,
    symbol: str,
    side: str,
    quantity: str | float,
    stop_price: str | float,
) -> dict:
    """
    Validate inputs and place a STOP_MARKET order (bonus order type).

    Returns the raw API response dict on success.
    Raises ValueError for bad inputs, BinanceAPIError for API failures.
    """
    # Re-use LIMIT validation path for stop_price check (same "price required" rule)
    params = validate_all(symbol=symbol, side=side, order_type="STOP_MARKET", quantity=quantity, price=stop_price)

    logger.info(
        "Submitting STOP_MARKET order: symbol=%s side=%s qty=%s stopPrice=%s",
        params["symbol"],
        params["side"],
        params["quantity"],
        params["price"],
    )

    # Override display for stop order
    params_display = dict(params)
    params_display["order_type"] = "STOP_MARKET"
    print_order_summary(params_display)

    response = client.place_order(
        symbol=params["symbol"],
        side=params["side"],
        order_type="STOP_MARKET",
        quantity=params["quantity"],
        stop_price=params["price"],
    )

    print_order_response(response)
    print("  ✅  STOP_MARKET order placed successfully!")
    _print_separator()
    return response


# ---------------------------------------------------------------------------
# Dispatcher used by the CLI
# ---------------------------------------------------------------------------

def place_order(
    client: BinanceClient,
    symbol: str,
    side: str,
    order_type: str,
    quantity: str | float,
    price: Optional[str | float] = None,
    stop_price: Optional[str | float] = None,
    time_in_force: str = "GTC",
) -> dict:
    """
    Dispatch to the correct order function based on order_type.

    This is the single entry point called by cli.py.
    """
    ot = order_type.strip().upper()

    try:
        if ot == "MARKET":
            return place_market_order(client, symbol, side, quantity)
        elif ot == "LIMIT":
            if price is None:
                raise ValueError("--price is required for LIMIT orders.")
            return place_limit_order(client, symbol, side, quantity, price, time_in_force)
        elif ot == "STOP_MARKET":
            sp = stop_price or price
            if sp is None:
                raise ValueError("--stop-price (or --price) is required for STOP_MARKET orders.")
            return place_stop_market_order(client, symbol, side, quantity, sp)
        else:
            raise ValueError(f"Unsupported order type: '{order_type}'.")

    except ValueError as exc:
        logger.error("Validation error: %s", exc)
        print(f"\n  ❌  Validation error: {exc}\n")
        raise

    except BinanceAPIError as exc:
        logger.error("Binance API error: code=%s message=%s", exc.code, exc.message)
        print(f"\n  ❌  Binance API error [{exc.code}]: {exc.message}\n")
        raise

    except Exception as exc:
        logger.exception("Unexpected error while placing order: %s", exc)
        print(f"\n  ❌  Unexpected error: {exc}\n")
        raise
