"""
Motor principal del bot de trading.
"""
import asyncio
import logging
from datetime import datetime
from typing import Callable, Any

import yfinance as yf

from broker.base import BrokerBase, OrderSide, Position
from risk.manager import RiskAction, RiskManager
from strategy.base import Signal, SignalType, StrategyBase

logger = logging.getLogger("bot")


class TradingBot:
    def __init__(
        self,
        broker: BrokerBase,
        strategy: StrategyBase,
        risk_manager: RiskManager,
        symbols: list[str],
        capital_per_trade: float,
        scan_interval: int = 60,
    ):
        self.broker = broker
        self.strategy = strategy
        self.risk = risk_manager
        self.symbols = symbols
        self.capital_per_trade = capital_per_trade
        self.scan_interval = scan_interval

        self._running = False
        self._log: list[dict] = []
        self._on_event: list[Callable[[dict], Any]] = []

        self.initial_balance: float = 0.0
        self.realized_pnl: float = 0.0

    # ── Eventos ──────────────────────────────────────────────────────────────

    def on_event(self, callback: Callable[[dict], Any]) -> None:
        self._on_event.append(callback)

    def _emit(self, event_type: str, **kwargs) -> None:
        entry = {"type": event_type, "ts": datetime.now().isoformat(), **kwargs}
        self._log.append(entry)
        logger.info("[%s] %s", event_type, kwargs)
        for cb in self._on_event:
            asyncio.create_task(cb(entry) if asyncio.iscoroutinefunction(cb) else asyncio.to_thread(cb, entry))

    # ── Datos históricos ──────────────────────────────────────────────────────

    def _fetch_history(self, symbol: str, period: str = "3mo", interval: str = "1d"):
        df = yf.download(symbol, period=period, interval=interval, progress=False, auto_adjust=True)
        if df.empty:
            raise ValueError(f"No hay datos para {symbol}")
        # Asegurar columnas simples (yfinance a veces devuelve MultiIndex)
        if hasattr(df.columns, "levels"):
            df.columns = df.columns.get_level_values(0)
        return df

    # ── Ciclo principal ───────────────────────────────────────────────────────

    async def start(self) -> None:
        self._running = True
        await self.broker.connect()
        self.initial_balance = await self.broker.get_account_balance()
        self._emit("bot_start", broker=self.broker.name, strategy=self.strategy.name,
                   symbols=self.symbols, balance=self.initial_balance)

        while self._running:
            try:
                await self._scan_cycle()
            except Exception as exc:
                self._emit("error", message=str(exc))
                logger.exception("Error en ciclo de scan")

            await asyncio.sleep(self.scan_interval)

    async def stop(self) -> None:
        self._running = False
        self._emit("bot_stop")

    async def _scan_cycle(self) -> None:
        self._emit("scan_start", symbols=self.symbols)

        # 1. Revisar posiciones abiertas (risk management primero)
        positions = await self.broker.get_positions()
        for symbol, pos in positions.items():
            try:
                price = await self.broker.get_price(symbol)
                pos.current_price = price
                pos.peak_price = max(pos.peak_price, price)
                await self._check_risk(pos)
            except Exception as exc:
                self._emit("error", symbol=symbol, message=str(exc))

        # 2. Buscar nuevas oportunidades
        for symbol in self.symbols:
            if symbol in positions:
                continue  # ya tenemos posición
            try:
                await self._evaluate_entry(symbol)
            except Exception as exc:
                self._emit("error", symbol=symbol, message=str(exc))

        balance = await self.broker.get_account_balance()
        self._emit("scan_end", balance=balance, open_positions=len(positions))

    async def _check_risk(self, pos: Position) -> None:
        result = self.risk.evaluate(pos)
        self._emit("risk_check", symbol=pos.symbol, action=result.action,
                   reason=result.reason, pnl_pct=round(pos.unrealized_pnl_pct, 2),
                   price=pos.current_price)

        if result.action != RiskAction.HOLD:
            order = await self.broker.place_order(
                symbol=pos.symbol,
                side=OrderSide.SELL,
                qty=pos.qty,
                price=pos.current_price,
            )
            self.realized_pnl += pos.unrealized_pnl
            self._emit("order_placed", symbol=pos.symbol, side="sell",
                       qty=pos.qty, price=pos.current_price,
                       reason=result.reason, order_id=order.id,
                       realized_pnl=round(pos.unrealized_pnl, 2))

    async def _evaluate_entry(self, symbol: str) -> None:
        try:
            df = self._fetch_history(symbol)
        except Exception as exc:
            self._emit("skip", symbol=symbol, reason=f"Error obteniendo datos: {exc}")
            return
        if df.empty:
            self._emit("skip", symbol=symbol, reason="Sin datos históricos disponibles")
            return
        signal: Signal = self.strategy.analyze(symbol, df)
        price = await self.broker.get_price(symbol)
        signal.price = price

        self._emit("signal", symbol=symbol, signal=signal.type,
                   reason=signal.reason, confidence=round(signal.confidence, 2),
                   price=price)

        if signal.type == SignalType.BUY and signal.confidence >= 0.5:
            balance = await self.broker.get_account_balance()
            invest = min(self.capital_per_trade, balance * 0.95)
            if invest < 100:
                self._emit("skip", symbol=symbol, reason="Capital insuficiente")
                return
            qty = invest / price
            order = await self.broker.place_order(
                symbol=symbol, side=OrderSide.BUY, qty=qty, price=price
            )
            self._emit("order_placed", symbol=symbol, side="buy",
                       qty=round(qty, 4), price=price,
                       reason=signal.reason, order_id=order.id)

    # ── Estado para la API ────────────────────────────────────────────────────

    async def get_status(self) -> dict:
        try:
            balance = await self.broker.get_account_balance()
            positions = await self.broker.get_positions()
            orders = await self.broker.get_order_history()
        except Exception:
            balance = 0
            positions = {}
            orders = []

        total_market_value = sum(p.market_value for p in positions.values())
        total_unrealized = sum(p.unrealized_pnl for p in positions.values())
        total_portfolio = balance + total_market_value
        total_pnl = total_portfolio - self.initial_balance + self.realized_pnl
        pnl_pct = (total_pnl / self.initial_balance * 100) if self.initial_balance else 0

        return {
            "running": self._running,
            "broker": self.broker.name,
            "strategy": self.strategy.name,
            "balance": round(balance, 2),
            "initial_balance": round(self.initial_balance, 2),
            "total_portfolio": round(total_portfolio, 2),
            "total_pnl": round(total_pnl, 2),
            "pnl_pct": round(pnl_pct, 2),
            "realized_pnl": round(self.realized_pnl, 2),
            "unrealized_pnl": round(total_unrealized, 2),
            "positions": [
                {
                    "symbol": p.symbol,
                    "qty": round(p.qty, 4),
                    "avg_entry": round(p.avg_entry_price, 4),
                    "current_price": round(p.current_price, 4),
                    "market_value": round(p.market_value, 2),
                    "pnl": round(p.unrealized_pnl, 2),
                    "pnl_pct": round(p.unrealized_pnl_pct, 2),
                }
                for p in positions.values()
            ],
            "recent_orders": [
                {
                    "id": o.id,
                    "symbol": o.symbol,
                    "side": o.side,
                    "qty": round(o.qty, 4),
                    "price": round(o.filled_price or o.price, 4),
                    "status": o.status,
                    "filled_at": o.filled_at.isoformat() if o.filled_at else None,
                }
                for o in (orders[-20:] if orders else [])
            ],
            "log": self._log[-100:],
        }
