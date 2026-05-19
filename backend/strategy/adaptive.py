"""
Estrategia adaptativa: elige automáticamente la mejor estrategia
según las condiciones de mercado (volatilidad + tendencia).
"""
import pandas as pd

from .base import Signal, SignalType, StrategyBase
from .sma import SMAStrategy
from .rsi import RSIStrategy
from .momentum import MomentumStrategy


class AdaptiveStrategy(StrategyBase):
    def __init__(self):
        self._sma = SMAStrategy()
        self._rsi = RSIStrategy()
        self._momentum = MomentumStrategy()

    @property
    def name(self) -> str:
        return "Adaptativa (Auto)"

    def _detect_regime(self, df: pd.DataFrame) -> str:
        """Detecta el régimen de mercado: trending | ranging | volatile."""
        close = df["Close"]
        if len(close) < 50:
            return "ranging"

        # Tendencia: precio vs SMA50
        sma50 = close.rolling(50).mean().iloc[-1]
        price = close.iloc[-1]
        trend_strength = abs(price - sma50) / sma50 * 100

        # Volatilidad: desviación estándar relativa
        volatility = close.pct_change().rolling(20).std().iloc[-1] * 100

        if volatility > 3:
            return "volatile"
        if trend_strength > 2:
            return "trending"
        return "ranging"

    def _vote(self, symbol: str, df: pd.DataFrame) -> Signal:
        """Voto ponderado entre las 3 estrategias."""
        signals = [
            self._sma.analyze(symbol, df),
            self._rsi.analyze(symbol, df),
            self._momentum.analyze(symbol, df),
        ]
        buy_score = sum(s.confidence for s in signals if s.type == SignalType.BUY)
        sell_score = sum(s.confidence for s in signals if s.type == SignalType.SELL)
        price = signals[0].price

        reasons = [s.reason for s in signals]

        if buy_score > 1.0 and buy_score > sell_score:
            return Signal(SignalType.BUY, symbol, price,
                          f"Consenso BUY [{'; '.join(reasons)}]",
                          min(1.0, buy_score / 3))

        if sell_score > 1.0 and sell_score > buy_score:
            return Signal(SignalType.SELL, symbol, price,
                          f"Consenso SELL [{'; '.join(reasons)}]",
                          min(1.0, sell_score / 3))

        return Signal(SignalType.HOLD, symbol, price,
                      f"Sin consenso [{'; '.join(reasons)}]", 0.3)

    def analyze(self, symbol: str, df: pd.DataFrame) -> Signal:
        if len(df) < 52:
            return Signal(SignalType.HOLD, symbol, float(df["Close"].iloc[-1]),
                          "Datos insuficientes para análisis adaptativo", 0)

        regime = self._detect_regime(df)

        if regime == "trending":
            sig = self._sma.analyze(symbol, df)
            sig.reason = f"[{regime.upper()}] {sig.reason}"
            return sig

        if regime == "ranging":
            sig = self._rsi.analyze(symbol, df)
            sig.reason = f"[{regime.upper()}] {sig.reason}"
            return sig

        # volatile: consenso
        sig = self._vote(symbol, df)
        sig.reason = f"[{regime.upper()}] {sig.reason}"
        return sig
