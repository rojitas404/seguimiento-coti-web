from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import Enum

import pandas as pd


class SignalType(str, Enum):
    BUY = "buy"
    SELL = "sell"
    HOLD = "hold"


@dataclass
class Signal:
    type: SignalType
    symbol: str
    price: float
    reason: str
    confidence: float = 1.0  # 0-1

    def __post_init__(self):
        self.confidence = max(0.0, min(1.0, self.confidence))


class StrategyBase(ABC):
    @abstractmethod
    def analyze(self, symbol: str, df: pd.DataFrame) -> Signal: ...

    @property
    @abstractmethod
    def name(self) -> str: ...
