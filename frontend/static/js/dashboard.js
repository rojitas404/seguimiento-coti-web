// ── Estado ──────────────────────────────────────────────────────────────────
const pnlHistory = { labels: [], data: [] };
let pnlChart = null;
const MAX_LOG = 200;

// ── Chart P&L ───────────────────────────────────────────────────────────────
function initChart() {
  const ctx = document.getElementById("chart-pnl").getContext("2d");
  pnlChart = new Chart(ctx, {
    type: "line",
    data: {
      labels: pnlHistory.labels,
      datasets: [{
        label: "P&L",
        data: pnlHistory.data,
        borderColor: "#58a6ff",
        backgroundColor: "rgba(88,166,255,0.1)",
        borderWidth: 2,
        pointRadius: 2,
        fill: true,
        tension: 0.3,
      }],
    },
    options: {
      responsive: true,
      maintainAspectRatio: true,
      animation: { duration: 300 },
      scales: {
        x: {
          type: "time",
          time: { unit: "minute", tooltipFormat: "HH:mm:ss" },
          ticks: { color: "#8b949e", maxTicksLimit: 6 },
          grid: { color: "#21262d" },
        },
        y: {
          ticks: {
            color: "#8b949e",
            callback: v => fmt(v),
          },
          grid: { color: "#21262d" },
        },
      },
      plugins: {
        legend: { display: false },
        tooltip: {
          callbacks: {
            label: ctx => ` P&L: ${fmt(ctx.raw)}`,
          },
        },
      },
    },
  });
}

// ── Formateo ─────────────────────────────────────────────────────────────────
function fmt(n) {
  if (n === null || n === undefined || isNaN(n)) return "—";
  return new Intl.NumberFormat("es-AR", { style: "currency", currency: "ARS", maximumFractionDigits: 0 }).format(n);
}

function fmtPct(n) {
  if (n === null || n === undefined || isNaN(n)) return "—";
  return (n >= 0 ? "+" : "") + n.toFixed(2) + "%";
}

function colorClass(n) {
  if (n > 0) return "positive";
  if (n < 0) return "negative";
  return "neutral";
}

function timeStr(iso) {
  if (!iso) return "—";
  const d = new Date(iso);
  return d.toLocaleTimeString("es-AR");
}

// ── Actualizar UI ─────────────────────────────────────────────────────────────
function updateStatus(data) {
  // Broker / estrategia
  document.getElementById("broker-badge").textContent = data.broker || "—";
  document.getElementById("strategy-badge").textContent = data.strategy || "—";

  // Dot
  const dot = document.getElementById("status-dot");
  dot.className = "dot " + (data.running ? "dot-running" : "dot-idle");

  // KPIs
  document.getElementById("kpi-initial").textContent = fmt(data.initial_balance);
  document.getElementById("kpi-portfolio").textContent = fmt(data.total_portfolio);
  document.getElementById("kpi-cash").textContent = fmt(data.balance);

  const pnlEl = document.getElementById("kpi-pnl");
  pnlEl.textContent = fmt(data.total_pnl);
  pnlEl.className = "kpi-value " + colorClass(data.total_pnl);

  const pctEl = document.getElementById("kpi-pct");
  pctEl.textContent = fmtPct(data.pnl_pct);
  pctEl.className = "kpi-value " + colorClass(data.pnl_pct);

  const unrealEl = document.getElementById("kpi-unrealized");
  unrealEl.textContent = fmt(data.unrealized_pnl);
  unrealEl.className = "kpi-value " + colorClass(data.unrealized_pnl);

  // Posiciones
  const posContainer = document.getElementById("positions-container");
  if (!data.positions || data.positions.length === 0) {
    posContainer.innerHTML = '<p class="empty-msg">Sin posiciones abiertas</p>';
  } else {
    posContainer.innerHTML = data.positions.map(p => `
      <div class="pos-row ${p.pnl_pct >= 0 ? "pos-positive" : "pos-negative"}">
        <div>
          <div class="pos-symbol">${p.symbol}</div>
          <div class="pos-detail">
            ${p.qty} u · entrada ${fmt(p.avg_entry)} · actual ${fmt(p.current_price)}
          </div>
        </div>
        <div class="pos-pnl">
          <div class="pos-pnl-val ${colorClass(p.pnl_pct)}">${fmt(p.pnl)}</div>
          <div class="pos-pnl-pct ${colorClass(p.pnl_pct)}">${fmtPct(p.pnl_pct)}</div>
        </div>
      </div>
    `).join("");
  }

  // Órdenes
  const tbody = document.getElementById("orders-body");
  const orders = (data.recent_orders || []).slice().reverse();
  tbody.innerHTML = orders.map(o => `
    <tr>
      <td>${timeStr(o.filled_at)}</td>
      <td><b>${o.symbol}</b></td>
      <td class="side-${o.side}">${o.side.toUpperCase()}</td>
      <td>${o.qty}</td>
      <td>${fmt(o.price)}</td>
      <td>${o.status}</td>
    </tr>
  `).join("");

  // P&L chart
  const now = new Date().toISOString();
  pnlHistory.labels.push(now);
  pnlHistory.data.push(data.total_pnl);
  if (pnlHistory.labels.length > 300) {
    pnlHistory.labels.shift();
    pnlHistory.data.shift();
  }
  if (pnlChart) pnlChart.update("none");
}

// ── Log de actividad ──────────────────────────────────────────────────────────
const logEntries = [];

function addLogEntry(event) {
  const skip = ["scan_start", "scan_end"];
  if (skip.includes(event.type)) return;

  const msg = buildMsg(event);
  logEntries.unshift({ ts: event.ts, type: event.type, msg });
  if (logEntries.length > MAX_LOG) logEntries.pop();
  renderLog();
}

function buildMsg(e) {
  switch (e.type) {
    case "order_placed":
      return `${e.side?.toUpperCase()} ${e.symbol} × ${e.qty} @ ${fmt(e.price)} — ${e.reason || ""}`;
    case "signal":
      return `${e.symbol}: ${e.signal?.toUpperCase()} (conf. ${e.confidence}) — ${e.reason}`;
    case "risk_check":
      if (e.action !== "hold")
        return `⚠ ${e.symbol} ${e.action?.toUpperCase()}: ${e.reason} | P&L: ${fmtPct(e.pnl_pct)}`;
      return `${e.symbol} risk OK | P&L: ${fmtPct(e.pnl_pct)} @ ${fmt(e.price)}`;
    case "bot_start":
      return `Bot iniciado — broker: ${e.broker} | estrategia: ${e.strategy} | balance: ${fmt(e.balance)}`;
    case "error":
      return `Error${e.symbol ? " en " + e.symbol : ""}: ${e.message}`;
    default:
      return JSON.stringify(e).slice(0, 120);
  }
}

function renderLog() {
  const container = document.getElementById("log-container");
  container.innerHTML = logEntries.map(e => `
    <div class="log-entry">
      <span class="log-time">${timeStr(e.ts)}</span>
      <span class="log-type type-${e.type}">${e.type.replace("_", " ")}</span>
      <span class="log-msg">${e.msg}</span>
    </div>
  `).join("");
}

// ── WebSocket ─────────────────────────────────────────────────────────────────
function connect() {
  const proto = location.protocol === "https:" ? "wss" : "ws";
  const ws = new WebSocket(`${proto}://${location.host}/ws`);

  ws.onopen = () => console.log("WS conectado");

  ws.onmessage = ({ data }) => {
    const msg = JSON.parse(data);
    if (msg.type === "status") {
      updateStatus(msg.data);
      // Recargar log desde status
      (msg.data.log || []).forEach(addLogEntry);
    } else {
      addLogEntry(msg);
    }
  };

  ws.onclose = () => {
    console.log("WS desconectado — reconectando en 3s");
    setTimeout(connect, 3000);
  };

  ws.onerror = err => console.error("WS error", err);
}

// ── Controles ─────────────────────────────────────────────────────────────────
document.getElementById("btn-stop").addEventListener("click", async () => {
  await fetch("/api/bot/stop", { method: "POST" });
  document.getElementById("btn-stop").style.display = "none";
  document.getElementById("btn-start").style.display = "inline-block";
});

document.getElementById("btn-start").addEventListener("click", async () => {
  await fetch("/api/bot/start", { method: "POST" });
  document.getElementById("btn-start").style.display = "none";
  document.getElementById("btn-stop").style.display = "inline-block";
});

// ── Init ──────────────────────────────────────────────────────────────────────
initChart();
connect();
