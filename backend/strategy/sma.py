import pandas as pd

from .base import Signal, SignalType, StrategyBase


class SMAStrategy(StrategyBase):
    """Cruza de medias móviles simples (SMA 20 / SMA 50)."""

    def __init__(self, fast: int = 20, slow: int = 50):
        self.fast = fast
        self.slow = slow

    @property
    def name(self) -> str:
        return f"SMA {self.fast}/{self.slow}"

    def analyze(self, symbol: str, df: pd.DataFrame) -> Signal:
        if len(df) < self.slow + 2:
            return Signal(SignalType.HOLD, symbol, float(df["Close"].iloc[-1]), "Datos insuficientes", 0)

        close = df["Close"]
        sma_fast = close.rolling(self.fast).mean()
        sma_slow = close.rolling(self.slow).mean()

        price = float(close.iloc[-1])
        prev_fast = float(sma_fast.iloc[-2])
        prev_slow = float(sma_slow.iloc[-2])
        curr_fast = float(sma_fast.iloc[-1])
        curr_slow = float(sma_slow.iloc[-1])

        # Golden cross: fast cruza slow hacia arriba
        if prev_fast <= prev_slow and curr_fast > curr_slow:
            return Signal(SignalType.BUY, symbol, price,
                          f"Golden cross SMA{self.fast} > SMA{self.slow}", 0.8)

        # Death cross: fast cruza slow hacia abajo
        if prev_fast >= prev_slow and curr_fast < curr_slow:
            return Signal(SignalType.SELL, symbol, price,
                          f"Death cross SMA{self.fast} < SMA{self.slow}", 0.8)

        # Tendencia alcista sin cruce: hold con tendencia
        if curr_fast > curr_slow:
            return Signal(SignalType.HOLD, symbol, price,
                          f"Tendencia alcista (SMA{self.fast} > SMA{self.slow})", 0.4)

        return Signal(SignalType.HOLD, symbol, price,
                      f"Tendencia bajista (SMA{self.fast} < SMA{self.slow})", 0.3)
