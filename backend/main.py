"""
Servidor FastAPI — dashboard web + WebSocket para tiempo real.
"""
import asyncio
import json
import os
import sys
from contextlib import asynccontextmanager
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

load_dotenv(Path(__file__).parent.parent / ".env")

# ── Configuración ──────────────────────────────────────────────────────────
BROKER_NAME = os.getenv("BROKER", "paper").lower()
SYMBOLS = [s.strip() for s in os.getenv("SYMBOLS", "GGAL,YPFD,BMA").split(",")]
CAPITAL_PER_TRADE = float(os.getenv("CAPITAL_PER_TRADE", "10000"))
STOP_LOSS_PCT = float(os.getenv("STOP_LOSS_PCT", "3.0"))
TAKE_PROFIT_PCT = float(os.getenv("TAKE_PROFIT_PCT", "5.0"))
TRAILING_STOP_PCT = float(os.getenv("TRAILING_STOP_PCT", "2.0"))
STRATEGY_NAME = os.getenv("STRATEGY", "auto").lower()
SCAN_INTERVAL = int(os.getenv("SCAN_INTERVAL", "60"))
INITIAL_BALANCE = float(os.getenv("INITIAL_BALANCE", "100000"))

sys.path.insert(0, str(Path(__file__).parent))

from broker.paper import PaperBroker
from risk.manager import RiskManager
from strategy.adaptive import AdaptiveStrategy
from strategy.sma import SMAStrategy
from strategy.rsi import RSIStrategy
from strategy.momentum import MomentumStrategy
from bot import TradingBot


def build_broker():
    if BROKER_NAME == "iol":
        from broker.iol import IOLBroker
        return IOLBroker(os.getenv("IOL_USERNAME", ""), os.getenv("IOL_PASSWORD", ""))
    if BROKER_NAME == "alpaca":
        from broker.alpaca import AlpacaBroker
        return AlpacaBroker(
            os.getenv("ALPACA_API_KEY", ""),
            os.getenv("ALPACA_SECRET_KEY", ""),
            os.getenv("ALPACA_BASE_URL", "https://paper-api.alpaca.markets"),
        )
    return PaperBroker(INITIAL_BALANCE)


def build_strategy():
    if STRATEGY_NAME == "sma":
        return SMAStrategy()
    if STRATEGY_NAME == "rsi":
        return RSIStrategy()
    if STRATEGY_NAME == "momentum":
        return MomentumStrategy()
    return AdaptiveStrategy()


# ── Estado global ──────────────────────────────────────────────────────────
bot: TradingBot | None = None
bot_task: asyncio.Task | None = None
connected_ws: list[WebSocket] = []


async def broadcast(event: dict) -> None:
    data = json.dumps(event, default=str)
    dead = []
    for ws in connected_ws:
        try:
            await ws.send_text(data)
        except Exception:
            dead.append(ws)
    for ws in dead:
        connected_ws.remove(ws)


@asynccontextmanager
async def lifespan(app: FastAPI):
    global bot, bot_task
    broker = build_broker()
    strategy = build_strategy()
    risk = RiskManager(STOP_LOSS_PCT, TAKE_PROFIT_PCT, TRAILING_STOP_PCT)
    bot = TradingBot(broker, strategy, risk, SYMBOLS, CAPITAL_PER_TRADE, SCAN_INTERVAL)
    bot.on_event(broadcast)
    bot_task = asyncio.create_task(bot.start())
    yield
    if bot:
        await bot.stop()
    if bot_task:
        bot_task.cancel()


app = FastAPI(title="Trading Bot Dashboard", lifespan=lifespan)

FRONTEND = Path(__file__).parent.parent / "frontend"
app.mount("/static", StaticFiles(directory=FRONTEND / "static"), name="static")


@app.get("/", response_class=HTMLResponse)
async def index():
    return (FRONTEND / "templates" / "index.html").read_text()


@app.get("/api/status")
async def status():
    if not bot:
        return {"error": "Bot no iniciado"}
    return await bot.get_status()


@app.post("/api/bot/stop")
async def stop_bot():
    if bot:
        await bot.stop()
    return {"ok": True}


@app.post("/api/bot/start")
async def start_bot():
    global bot_task
    if bot and not bot._running:
        bot._running = True
        bot_task = asyncio.create_task(bot.start())
    return {"ok": True}


@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    await ws.accept()
    connected_ws.append(ws)
    # Enviar estado inicial
    if bot:
        status_data = await bot.get_status()
        await ws.send_text(json.dumps({"type": "status", "data": status_data}, default=str))
    try:
        while True:
            # Mantener conexión viva + actualizar estado cada 5s
            await asyncio.sleep(5)
            if bot:
                status_data = await bot.get_status()
                await ws.send_text(json.dumps({"type": "status", "data": status_data}, default=str))
    except WebSocketDisconnect:
        connected_ws.remove(ws)
    except Exception:
        if ws in connected_ws:
            connected_ws.remove(ws)
