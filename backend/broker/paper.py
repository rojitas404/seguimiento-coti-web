import uuid
from datetime import datetime

import yfinance as yf

from .base import BrokerBase, Order, OrderSide, OrderStatus, Position


class PaperBroker(BrokerBase):
    """Simulación sin dinero real — ideal para probar estrategias."""

    def __init__(self, initial_balance: float = 100_000.0):
        self._balance = initial_balance
        self._initial_balance = initial_balance
        self._positions: dict[str, Position] = {}
        self._orders: list[Order] = []
        self._price_cache: dict[str, float] = {}

    @property
    def name(self) -> str:
        return "Paper Trading (Simulación)"

    async def connect(self) -> None:
        pass

    async def get_price(self, symbol: str) -> float:
        ticker = yf.Ticker(symbol)
        data = ticker.fast_info
        price = float(data.last_price or data.previous_close or 0)
        self._price_cache[symbol] = price
        return price

    async def get_account_balance(self) -> float:
        return self._balance

    async def place_order(self, symbol: str, side: OrderSide, qty: float, price: float) -> Order:
        order = Order(
            id=str(uuid.uuid4())[:8],
            symbol=symbol,
            side=side,
            qty=qty,
            price=price,
            status=OrderStatus.FILLED,
            filled_at=datetime.now(),
            filled_price=price,
        )
        self._orders.append(order)

        if side == OrderSide.BUY:
            cost = qty * price
            self._balance -= cost
            if symbol in self._positions:
                pos = self._positions[symbol]
                total_qty = pos.qty + qty
                avg_price = (pos.qty * pos.avg_entry_price + qty * price) / total_qty
                pos.qty = total_qty
                pos.avg_entry_price = avg_price
                pos.current_price = price
                pos.peak_price = max(pos.peak_price, price)
            else:
                self._positions[symbol] = Position(
                    symbol=symbol,
                    qty=qty,
                    avg_entry_price=price,
                    current_price=price,
                    peak_price=price,
                )
        else:
            if symbol in self._positions:
                pos = self._positions[symbol]
                sell_qty = min(qty, pos.qty)
                self._balance += sell_qty * price
                pos.qty -= sell_qty
                if pos.qty <= 0:
                    del self._positions[symbol]

        return order

    async def get_positions(self) -> dict[str, Position]:
        for symbol, pos in self._positions.items():
            try:
                price = await self.get_price(symbol)
                pos.current_price = price
                pos.peak_price = max(pos.peak_price, price)
            except Exception:
                pass
        return self._positions

    async def get_order_history(self) -> list[Order]:
        return self._orders
