"""
Binance Futures Testnet REST client.

Wraps raw HTTP calls to the Binance USDT-M Futures Testnet API.
Uses only the standard library + `requests` so the dependency footprint is small.
"""

from __future__ import annotations

import hashlib
import hmac
import logging
import time
from typing import Any, Optional
from urllib.parse import urlencode

import requests

TESTNET_BASE_URL = "https://testnet.binancefuture.com"

logger = logging.getLogger("trading_bot.client")


class BinanceAPIError(Exception):
    """Raised when the Binance API returns an error response."""

    def __init__(self, code: int, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(f"Binance API error {code}: {message}")


class BinanceClient:
    """
    Lightweight wrapper around the Binance Futures Testnet REST API.

    Parameters
    ----------
    api_key : str
        Your Binance Testnet API key.
    api_secret : str
        Your Binance Testnet API secret.
    base_url : str
        Base URL for the API (defaults to testnet).
    timeout : int
        HTTP request timeout in seconds.
    """

    def __init__(
        self,
        api_key: str,
        api_secret: str,
        base_url: str = TESTNET_BASE_URL,
        timeout: int = 10,
    ) -> None:
        if not api_key or not api_secret:
            raise ValueError("api_key and api_secret must not be empty.")
        self.api_key = api_key
        self.api_secret = api_secret
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self._session = requests.Session()
        self._session.headers.update(
            {
                "X-MBX-APIKEY": self.api_key,
                "Content-Type": "application/x-www-form-urlencoded",
            }
        )
        logger.debug("BinanceClient initialised against %s", self.base_url)

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _sign(self, params: dict) -> dict:
        """Append a HMAC-SHA256 signature to the params dict and return it."""
        query_string = urlencode(params)
        signature = hmac.new(
            self.api_secret.encode("utf-8"),
            query_string.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        params["signature"] = signature
        return params

    def _timestamp(self) -> int:
        """Current UTC time in milliseconds."""
        return int(time.time() * 1000)

    def _handle_response(self, response: requests.Response) -> Any:
        """Parse JSON response; raise BinanceAPIError on non-2xx or error body."""
        logger.debug(
            "HTTP %s %s → status %d",
            response.request.method,
            response.url,
            response.status_code,
        )
        try:
            data = response.json()
        except ValueError:
            response.raise_for_status()
            return response.text

        if isinstance(data, dict) and "code" in data and data["code"] != 200:
            logger.error("API error response: %s", data)
            raise BinanceAPIError(data["code"], data.get("msg", "Unknown error"))

        if not response.ok:
            logger.error("Non-OK HTTP response (%d): %s", response.status_code, data)
            response.raise_for_status()

        return data

    # ------------------------------------------------------------------
    # Public API methods
    # ------------------------------------------------------------------

    def get_server_time(self) -> dict:
        """Return Binance server time (no auth required)."""
        url = f"{self.base_url}/fapi/v1/time"
        logger.debug("GET %s", url)
        resp = self._session.get(url, timeout=self.timeout)
        return self._handle_response(resp)

    def get_exchange_info(self) -> dict:
        """Return exchange info including all trading pairs (no auth required)."""
        url = f"{self.base_url}/fapi/v1/exchangeInfo"
        logger.debug("GET %s", url)
        resp = self._session.get(url, timeout=self.timeout)
        return self._handle_response(resp)

    def get_account_info(self) -> dict:
        """Return account information (signed)."""
        params = {"timestamp": self._timestamp()}
        params = self._sign(params)
        url = f"{self.base_url}/fapi/v2/account"
        logger.debug("GET %s params=%s", url, {k: v for k, v in params.items() if k != "signature"})
        resp = self._session.get(url, params=params, timeout=self.timeout)
        return self._handle_response(resp)

    def place_order(
        self,
        symbol: str,
        side: str,
        order_type: str,
        quantity: str,
        price: Optional[str] = None,
        stop_price: Optional[str] = None,
        time_in_force: str = "GTC",
        reduce_only: bool = False,
    ) -> dict:
        """
        Place an order on Binance Futures Testnet.

        Parameters
        ----------
        symbol       : Trading pair, e.g. 'BTCUSDT'
        side         : 'BUY' or 'SELL'
        order_type   : 'MARKET', 'LIMIT', or 'STOP_MARKET'
        quantity     : Order quantity as a string
        price        : Limit price (required for LIMIT orders)
        stop_price   : Trigger price (required for STOP_MARKET orders)
        time_in_force: 'GTC' (default), 'IOC', 'FOK' – only for LIMIT
        reduce_only  : If True, order can only reduce a position
        """
        params: dict[str, Any] = {
            "symbol": symbol,
            "side": side,
            "type": order_type,
            "quantity": quantity,
            "timestamp": self._timestamp(),
        }

        if order_type == "LIMIT":
            if price is None:
                raise ValueError("price is required for LIMIT orders.")
            params["price"] = price
            params["timeInForce"] = time_in_force

        if order_type == "STOP_MARKET":
            if stop_price is None:
                raise ValueError("stop_price is required for STOP_MARKET orders.")
            params["stopPrice"] = stop_price

        if reduce_only:
            params["reduceOnly"] = "true"

        params = self._sign(params)

        url = f"{self.base_url}/fapi/v1/order"
        logger.info(
            "Placing order → symbol=%s side=%s type=%s qty=%s price=%s",
            symbol,
            side,
            order_type,
            quantity,
            price or stop_price or "N/A",
        )
        logger.debug("POST %s params=%s", url, {k: v for k, v in params.items() if k != "signature"})

        resp = self._session.post(url, data=params, timeout=self.timeout)
        result = self._handle_response(resp)

        logger.info(
            "Order placed → orderId=%s status=%s executedQty=%s avgPrice=%s",
            result.get("orderId"),
            result.get("status"),
            result.get("executedQty"),
            result.get("avgPrice"),
        )
        return result

    def cancel_order(self, symbol: str, order_id: int) -> dict:
        """Cancel an existing open order."""
        params = {
            "symbol": symbol,
            "orderId": order_id,
            "timestamp": self._timestamp(),
        }
        params = self._sign(params)
        url = f"{self.base_url}/fapi/v1/order"
        logger.info("Cancelling orderId=%s for %s", order_id, symbol)
        resp = self._session.delete(url, params=params, timeout=self.timeout)
        return self._handle_response(resp)

    def get_open_orders(self, symbol: Optional[str] = None) -> list:
        """Return a list of open orders (optionally filtered by symbol)."""
        params: dict[str, Any] = {"timestamp": self._timestamp()}
        if symbol:
            params["symbol"] = symbol
        params = self._sign(params)
        url = f"{self.base_url}/fapi/v1/openOrders"
        logger.debug("GET open orders for symbol=%s", symbol or "ALL")
        resp = self._session.get(url, params=params, timeout=self.timeout)
        return self._handle_response(resp)
