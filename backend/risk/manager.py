from dataclasses import dataclass
from enum import Enum

from broker.base import Position


class RiskAction(str, Enum):
    HOLD = "hold"
    STOP_LOSS = "stop_loss"
    TAKE_PROFIT = "take_profit"
    TRAILING_STOP = "trailing_stop"


@dataclass
class RiskResult:
    action: RiskAction
    reason: str
    symbol: str
    current_price: float
    pnl_pct: float


class RiskManager:
    def __init__(
        self,
        stop_loss_pct: float = 3.0,
        take_profit_pct: float = 5.0,
        trailing_stop_pct: float = 2.0,
    ):
        self.stop_loss_pct = stop_loss_pct
        self.take_profit_pct = take_profit_pct
        self.trailing_stop_pct = trailing_stop_pct

    def evaluate(self, position: Position) -> RiskResult:
        pnl_pct = position.unrealized_pnl_pct
        price = position.current_price

        base = RiskResult(
            action=RiskAction.HOLD,
            reason="Posición dentro de parámetros normales",
            symbol=position.symbol,
            current_price=price,
            pnl_pct=pnl_pct,
        )

        # Stop-loss duro: pérdida supera el límite
        if pnl_pct <= -self.stop_loss_pct:
            base.action = RiskAction.STOP_LOSS
            base.reason = f"STOP-LOSS activado: pérdida {pnl_pct:.2f}% >= -{self.stop_loss_pct}%"
            return base

        # Take-profit: ganancia supera el objetivo
        if pnl_pct >= self.take_profit_pct:
            base.action = RiskAction.TAKE_PROFIT
            base.reason = f"TAKE-PROFIT activado: ganancia {pnl_pct:.2f}% >= {self.take_profit_pct}%"
            return base

        # Trailing stop: el precio cayó X% desde el pico
        if position.peak_price > position.avg_entry_price and position.peak_price > 0:
            drop_from_peak = ((position.peak_price - price) / position.peak_price) * 100
            if drop_from_peak >= self.trailing_stop_pct:
                base.action = RiskAction.TRAILING_STOP
                base.reason = (
                    f"TRAILING STOP: cayó {drop_from_peak:.2f}% desde pico "
                    f"${position.peak_price:.2f} (ganancia actual: {pnl_pct:.2f}%)"
                )
                return base

        return base
