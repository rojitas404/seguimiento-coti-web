import pandas as pd

from .base import Signal, SignalType, StrategyBase


class RSIStrategy(StrategyBase):
    """RSI — compra en sobreventa, vende en sobrecompra."""

    def __init__(self, period: int = 14, oversold: float = 30, overbought: float = 70):
        self.period = period
        self.oversold = oversold
        self.overbought = overbought

    @property
    def name(self) -> str:
        return f"RSI({self.period})"

    def _calc_rsi(self, close: pd.Series) -> pd.Series:
        delta = close.diff()
        gain = delta.clip(lower=0).rolling(self.period).mean()
        loss = (-delta.clip(upper=0)).rolling(self.period).mean()
        rs = gain / loss.replace(0, float("nan"))
        return 100 - (100 / (1 + rs))

    def analyze(self, symbol: str, df: pd.DataFrame) -> Signal:
        if len(df) < self.period + 2:
            return Signal(SignalType.HOLD, symbol, float(df["Close"].iloc[-1]), "Datos insuficientes", 0)

        close = df["Close"]
        rsi = self._calc_rsi(close)
        price = float(close.iloc[-1])
        curr_rsi = float(rsi.iloc[-1])
        prev_rsi = float(rsi.iloc[-2])

        # Salida de sobreventa (compra)
        if prev_rsi < self.oversold and curr_rsi >= self.oversold:
            confidence = min(1.0, (self.oversold - prev_rsi) / 15 + 0.6)
            return Signal(SignalType.BUY, symbol, price,
                          f"RSI salió de sobreventa ({curr_rsi:.1f})", confidence)

        # Salida de sobrecompra (venta)
        if prev_rsi > self.overbought and curr_rsi <= self.overbought:
            confidence = min(1.0, (prev_rsi - self.overbought) / 15 + 0.6)
            return Signal(SignalType.SELL, symbol, price,
                          f"RSI salió de sobrecompra ({curr_rsi:.1f})", confidence)

        if curr_rsi < self.oversold:
            return Signal(SignalType.HOLD, symbol, price,
                          f"RSI en sobreventa ({curr_rsi:.1f}) — esperando rebote", 0.5)

        if curr_rsi > self.overbought:
            return Signal(SignalType.HOLD, symbol, price,
                          f"RSI sobrecomprado ({curr_rsi:.1f}) — esperando corrección", 0.4)

        return Signal(SignalType.HOLD, symbol, price,
                      f"RSI neutro ({curr_rsi:.1f})", 0.3)
