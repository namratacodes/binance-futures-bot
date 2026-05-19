#!/usr/bin/env python3
"""
cli.py – Command-line entry point for the Binance Futures Testnet Trading Bot.

  Run with NO arguments to launch the interactive menu-driven TUI:
      python cli.py

  Or use direct sub-commands (scriptable / CI-friendly):

      python cli.py place-order --symbol BTCUSDT --side BUY --type MARKET --qty 0.001
      python cli.py place-order --symbol BTCUSDT --side SELL --type LIMIT --qty 0.001 --price 100000
      python cli.py place-order --symbol BTCUSDT --side SELL --type STOP_MARKET --qty 0.001 --stop-price 90000
      python cli.py open-orders --symbol BTCUSDT
      python cli.py account
      python cli.py cancel-order --symbol BTCUSDT --order-id 123456
"""

from __future__ import annotations

import os
import sys
import argparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def _get_logger():
    from bot.logging_config import setup_logger
    return setup_logger()


def _get_client():
    from bot.client import BinanceClient
    api_key = os.environ.get("BINANCE_API_KEY", "").strip()
    api_secret = os.environ.get("BINANCE_API_SECRET", "").strip()
    if not api_key or not api_secret:
        print(
            "\n  BINANCE_API_KEY and BINANCE_API_SECRET environment variables must be set.\n"
            "     Set them in PowerShell:\n\n"
            "       $env:BINANCE_API_KEY = \"your_key\"\n"
            "       $env:BINANCE_API_SECRET = \"your_secret\"\n"
        )
        sys.exit(1)
    base_url = os.environ.get("BINANCE_BASE_URL", "https://testnet.binancefuture.com")
    return BinanceClient(api_key=api_key, api_secret=api_secret, base_url=base_url)


def cmd_place_order(args):
    from bot.orders import place_order
    from bot.client import BinanceAPIError
    logger = _get_logger()
    client = _get_client()
    place_order(
        client=client,
        symbol=args.symbol,
        side=args.side,
        order_type=args.type,
        quantity=args.qty,
        price=args.price,
        stop_price=args.stop_price,
        time_in_force=args.tif,
    )


def cmd_account(args):
    from bot.client import BinanceAPIError
    logger = _get_logger()
    client = _get_client()
    try:
        info = client.get_account_info()
        print("\n  ACCOUNT OVERVIEW")
        print("─" * 60)
        print(f"  Total Wallet Balance   : {info.get('totalWalletBalance', 'N/A')} USDT")
        print(f"  Total Unrealised PnL   : {info.get('totalUnrealizedProfit', 'N/A')} USDT")
        print(f"  Total Margin Balance   : {info.get('totalMarginBalance', 'N/A')} USDT")
        print(f"  Available Balance      : {info.get('availableBalance', 'N/A')} USDT")
        print("─" * 60)
    except BinanceAPIError as exc:
        print(f"\n  API error [{exc.code}]: {exc.message}\n")
        sys.exit(1)
    except Exception as exc:
        print(f"\n  Unexpected error: {exc}\n")
        sys.exit(1)


def cmd_open_orders(args):
    from bot.client import BinanceAPIError
    logger = _get_logger()
    client = _get_client()
    try:
        orders = client.get_open_orders(symbol=args.symbol if args.symbol else None)
        if not orders:
            print("\n  No open orders found.\n")
            return
        print(f"\n  OPEN ORDERS ({len(orders)} found)")
        print("─" * 60)
        for o in orders:
            print(
                f"  [{o.get('orderId')}] {o.get('symbol')} "
                f"{o.get('side')} {o.get('type')} "
                f"qty={o.get('origQty')} price={o.get('price')} "
                f"status={o.get('status')}"
            )
        print("─" * 60)
    except BinanceAPIError as exc:
        print(f"\n  API error [{exc.code}]: {exc.message}\n")
        sys.exit(1)
    except Exception as exc:
        print(f"\n  Unexpected error: {exc}\n")
        sys.exit(1)


def cmd_cancel_order(args):
    from bot.client import BinanceAPIError
    logger = _get_logger()
    client = _get_client()
    try:
        result = client.cancel_order(symbol=args.symbol, order_id=args.order_id)
        print(f"\n  Order {args.order_id} cancelled. Status: {result.get('status')}\n")
    except BinanceAPIError as exc:
        print(f"\n  API error [{exc.code}]: {exc.message}\n")
        sys.exit(1)
    except Exception as exc:
        print(f"\n  Unexpected error: {exc}\n")
        sys.exit(1)


def build_parser():
    parser = argparse.ArgumentParser(
        prog="trading_bot",
        description="Binance Futures Testnet Trading Bot",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = parser.add_subparsers(dest="command")

    po = sub.add_parser("place-order", help="Place a new order")
    po.add_argument("--symbol", required=True)
    po.add_argument("--side", required=True, choices=["BUY", "SELL"])
    po.add_argument("--type", required=True, choices=["MARKET", "LIMIT", "STOP_MARKET"])
    po.add_argument("--qty", required=True, type=float)
    po.add_argument("--price", type=float, default=None)
    po.add_argument("--stop-price", type=float, default=None)
    po.add_argument("--tif", default="GTC", choices=["GTC", "IOC", "FOK"])
    po.set_defaults(func=cmd_place_order)

    acc = sub.add_parser("account", help="Display account balance")
    acc.set_defaults(func=cmd_account)

    oo = sub.add_parser("open-orders", help="List open orders")
    oo.add_argument("--symbol", default=None)
    oo.set_defaults(func=cmd_open_orders)

    co = sub.add_parser("cancel-order", help="Cancel an open order")
    co.add_argument("--symbol", required=True)
    co.add_argument("--order-id", required=True, type=int)
    co.set_defaults(func=cmd_cancel_order)

    return parser


def main():
    # No arguments OR --interactive flag → launch the TUI
    if len(sys.argv) == 1 or (len(sys.argv) > 1 and sys.argv[1] in ("-i", "--interactive")):
        from bot.tui import run_interactive
        run_interactive()
        return

    parser = build_parser()
    args = parser.parse_args()

    if not args.command:
        from bot.tui import run_interactive
        run_interactive()
        return

    args.func(args)


if __name__ == "__main__":
    main()
