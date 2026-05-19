"""
Adaptador para Alpaca Markets — https://alpaca.markets
Requiere: ALPACA_API_KEY, ALPACA_SECRET_KEY, ALPACA_BASE_URL en .env
"""
import uuid
from datetime import datetime

import httpx

from .base import BrokerBase, Order, OrderSide, OrderStatus, Position


class AlpacaBroker(BrokerBase):
    def __init__(self, api_key: str, secret_key: str, base_url: str):
        self._api_key = api_key
        self._secret_key = secret_key
        self._base_url = base_url.rstrip("/")
        self._data_url = "https://data.alpaca.markets"
        self._client = httpx.AsyncClient(timeout=30)

    @property
    def name(self) -> str:
        return "Alpaca Markets"

    def _headers(self) -> dict:
        return {
            "APCA-API-KEY-ID": self._api_key,
            "APCA-API-SECRET-KEY": self._secret_key,
        }

    async def connect(self) -> None:
        resp = await self._client.get(f"{self._base_url}/v2/account", headers=self._headers())
        resp.raise_for_status()

    async def get_price(self, symbol: str) -> float:
        resp = await self._client.get(
            f"{self._data_url}/v2/stocks/{symbol}/quotes/latest",
            headers=self._headers(),
        )
        resp.raise_for_status()
        quote = resp.json().get("quote", {})
        return float(quote.get("ap", quote.get("bp", 0)))

    async def get_account_balance(self) -> float:
        resp = await self._client.get(f"{self._base_url}/v2/account", headers=self._headers())
        resp.raise_for_status()
        return float(resp.json().get("cash", 0))

    async def place_order(self, symbol: str, side: OrderSide, qty: float, price: float) -> Order:
        body = {
            "symbol": symbol,
            "qty": str(int(qty)),
            "side": side.value,
            "type": "limit",
            "time_in_force": "day",
            "limit_price": str(round(price, 2)),
        }
        resp = await self._client.post(
            f"{self._base_url}/v2/orders",
            json=body,
            headers=self._headers(),
        )
        resp.raise_for_status()
        data = resp.json()
        return Order(
            id=data["id"],
            symbol=symbol,
            side=side,
            qty=qty,
            price=price,
            status=OrderStatus.PENDING,
            filled_at=datetime.now(),
            filled_price=price,
        )

    async def get_positions(self) -> dict[str, Position]:
        resp = await self._client.get(f"{self._base_url}/v2/positions", headers=self._headers())
        resp.raise_for_status()
        positions = {}
        for item in resp.json():
            symbol = item["symbol"]
            current = float(item["current_price"])
            positions[symbol] = Position(
                symbol=symbol,
                qty=float(item["qty"]),
                avg_entry_price=float(item["avg_entry_price"]),
                current_price=current,
                peak_price=current,
            )
        return positions

    async def get_order_history(self) -> list[Order]:
        resp = await self._client.get(
            f"{self._base_url}/v2/orders",
            params={"status": "closed", "limit": 50},
            headers=self._headers(),
        )
        resp.raise_for_status()
        orders = []
        for item in resp.json():
            orders.append(Order(
                id=item["id"],
                symbol=item["symbol"],
                side=OrderSide(item["side"]),
                qty=float(item.get("filled_qty") or item.get("qty", 0)),
                price=float(item.get("limit_price") or 0),
                status=OrderStatus.FILLED if item["status"] == "filled" else OrderStatus.CANCELLED,
                filled_at=datetime.now(),
                filled_price=float(item.get("filled_avg_price") or 0),
            ))
        return orders
