from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional


class OrderSide(str, Enum):
    BUY = "buy"
    SELL = "sell"


class OrderStatus(str, Enum):
    PENDING = "pending"
    FILLED = "filled"
    CANCELLED = "cancelled"
    REJECTED = "rejected"


@dataclass
class Order:
    id: str
    symbol: str
    side: OrderSide
    qty: float
    price: float
    status: OrderStatus
    filled_at: Optional[datetime] = None
    filled_price: Optional[float] = None


@dataclass
class Position:
    symbol: str
    qty: float
    avg_entry_price: float
    current_price: float
    peak_price: float = field(default=0.0)

    @property
    def market_value(self) -> float:
        return self.qty * self.current_price

    @property
    def cost_basis(self) -> float:
        return self.qty * self.avg_entry_price

    @property
    def unrealized_pnl(self) -> float:
        return self.market_value - self.cost_basis

    @property
    def unrealized_pnl_pct(self) -> float:
        if self.cost_basis == 0:
            return 0.0
        return (self.unrealized_pnl / self.cost_basis) * 100


class BrokerBase(ABC):
    @abstractmethod
    async def connect(self) -> None: ...

    @abstractmethod
    async def get_price(self, symbol: str) -> float: ...

    @abstractmethod
    async def get_account_balance(self) -> float: ...

    @abstractmethod
    async def place_order(self, symbol: str, side: OrderSide, qty: float, price: float) -> Order: ...

    @abstractmethod
    async def get_positions(self) -> dict[str, Position]: ...

    @abstractmethod
    async def get_order_history(self) -> list[Order]: ...

    @property
    @abstractmethod
    def name(self) -> str: ...
