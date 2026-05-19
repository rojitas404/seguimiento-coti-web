"""
Adaptador para IOL (Invertir Online) — https://api.invertironline.com
Requiere: IOL_USERNAME y IOL_PASSWORD en .env
"""
import uuid
from datetime import datetime

import httpx

from .base import BrokerBase, Order, OrderSide, OrderStatus, Position


class IOLBroker(BrokerBase):
    BASE_URL = "https://api.invertironline.com"

    def __init__(self, username: str, password: str):
        self._username = username
        self._password = password
        self._token: str | None = None
        self._client = httpx.AsyncClient(timeout=30)

    @property
    def name(self) -> str:
        return "IOL - Invertir Online"

    async def connect(self) -> None:
        resp = await self._client.post(
            f"{self.BASE_URL}/token",
            data={
                "username": self._username,
                "password": self._password,
                "grant_type": "password",
            },
        )
        resp.raise_for_status()
        self._token = resp.json()["access_token"]

    def _headers(self) -> dict:
        return {"Authorization": f"Bearer {self._token}"}

    async def get_price(self, symbol: str) -> float:
        resp = await self._client.get(
            f"{self.BASE_URL}/api/v2/Titulos/{symbol}/Cotizacion",
            params={"mercado": "bCBA"},
            headers=self._headers(),
        )
        resp.raise_for_status()
        data = resp.json()
        return float(data.get("ultimoPrecio", data.get("apertura", 0)))

    async def get_account_balance(self) -> float:
        resp = await self._client.get(
            f"{self.BASE_URL}/api/v2/estadocuenta",
            headers=self._headers(),
        )
        resp.raise_for_status()
        data = resp.json()
        return float(data.get("saldos", [{}])[0].get("disponible", 0))

    async def place_order(self, symbol: str, side: OrderSide, qty: float, price: float) -> Order:
        body = {
            "mercado": "bCBA",
            "simbolo": symbol,
            "cantidad": int(qty),
            "precio": price,
            "plazo": "t2",
            "operacion": "compra" if side == OrderSide.BUY else "venta",
            "tipoOrden": "precioLimite",
        }
        resp = await self._client.post(
            f"{self.BASE_URL}/api/v2/operar/Orden",
            json=body,
            headers=self._headers(),
        )
        resp.raise_for_status()
        data = resp.json()
        return Order(
            id=str(data.get("numerOrden", uuid.uuid4())),
            symbol=symbol,
            side=side,
            qty=qty,
            price=price,
            status=OrderStatus.PENDING,
            filled_at=datetime.now(),
            filled_price=price,
        )

    async def get_positions(self) -> dict[str, Position]:
        resp = await self._client.get(
            f"{self.BASE_URL}/api/v2/portafolio/argentina",
            headers=self._headers(),
        )
        resp.raise_for_status()
        positions = {}
        for item in resp.json().get("activos", []):
            symbol = item["titulo"]["simbolo"]
            positions[symbol] = Position(
                symbol=symbol,
                qty=float(item["cantidad"]),
                avg_entry_price=float(item["precioPromedio"]),
                current_price=float(item["ultimoPrecio"]),
                peak_price=float(item["ultimoPrecio"]),
            )
        return positions

    async def get_order_history(self) -> list[Order]:
        resp = await self._client.get(
            f"{self.BASE_URL}/api/v2/operaciones",
            headers=self._headers(),
        )
        resp.raise_for_status()
        orders = []
        for item in resp.json():
            orders.append(Order(
                id=str(item.get("numero", "")),
                symbol=item.get("simbolo", ""),
                side=OrderSide.BUY if item.get("tipo") == "compra" else OrderSide.SELL,
                qty=float(item.get("cantidad", 0)),
                price=float(item.get("precio", 0)),
                status=OrderStatus.FILLED,
                filled_at=datetime.now(),
                filled_price=float(item.get("precioPromedio", 0)),
            ))
        return orders
