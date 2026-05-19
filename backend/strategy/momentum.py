import pandas as pd

from .base import Signal, SignalType, StrategyBase


class MomentumStrategy(StrategyBase):
    """
    Momentum basado en ROC (Rate of Change) + volumen.
    Compra cuando el precio sube con volumen creciente.
    """

    def __init__(self, period: int = 10, threshold: float = 2.0):
        self.period = period
        self.threshold = threshold  # % mínimo de cambio para señal

    @property
    def name(self) -> str:
        return f"Momentum({self.period})"

    def analyze(self, symbol: str, df: pd.DataFrame) -> Signal:
        if len(df) < self.period + 2:
            return Signal(SignalType.HOLD, symbol, float(df["Close"].iloc[-1]), "Datos insuficientes", 0)

        close = df["Close"]
        price = float(close.iloc[-1])

        # Rate of Change
        roc = ((close - close.shift(self.period)) / close.shift(self.period)) * 100
        curr_roc = float(roc.iloc[-1])

        # Confirmación con volumen si está disponible
        vol_confirm = True
        if "Volume" in df.columns:
            vol = df["Volume"]
            avg_vol = float(vol.rolling(20).mean().iloc[-1])
            curr_vol = float(vol.iloc[-1])
            vol_confirm = curr_vol > avg_vol * 0.8

        if curr_roc > self.threshold and vol_confirm:
            confidence = min(1.0, curr_roc / (self.threshold * 3))
            return Signal(SignalType.BUY, symbol, price,
                          f"Momentum alcista: ROC={curr_roc:.1f}%", confidence)

        if curr_roc < -self.threshold:
            confidence = min(1.0, abs(curr_roc) / (self.threshold * 3))
            return Signal(SignalType.SELL, symbol, price,
                          f"Momentum bajista: ROC={curr_roc:.1f}%", confidence)

        return Signal(SignalType.HOLD, symbol, price,
                      f"Momentum neutro: ROC={curr_roc:.1f}%", 0.3)
