"""Panel NASDAQ ALGO SYSTEM (Streamlit). Lanzar: streamlit run src/dashboard/app.py
Separa SIEMPRE: BACKTEST HISTÓRICO · PAPEL · DATOS EN VIVO · OPERACIONES REALES. Nunca presenta simulación como real."""
import sqlite3
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT))
from src.data.days import session_matrices                       # noqa: E402
from src.execution.paper_trading import warmup                   # noqa: E402
from src.risk.manager import RiskLimits, RiskManager             # noqa: E402
from src.signals.live import LiveNoiseEngine                     # noqa: E402

st.set_page_config(page_title="NASDAQ ALGO SYSTEM", layout="wide")
st.title("NASDAQ ALGO SYSTEM · MNQ")
st.caption("Estrategia activa: NOISE BAND MOMENTUM (σ por hora del día · revisiones cada 30 min · última entrada 13:00 ET · 50/100). "
           "Validada fuera de muestra con PF ≈ 1,2 (fase 8). No ejecuta órdenes reales.")

import json                                                        # noqa: E402
from datetime import datetime, timezone                           # noqa: E402
LIVE = ROOT / "data/live_state.json"
vivo = json.loads(LIVE.read_text()) if LIVE.exists() else None
edad = (datetime.now(timezone.utc) - datetime.fromisoformat(vivo["actualizado_utc"])).total_seconds() / 60 if vivo else None
c1, c2, c3, c4 = st.columns(4)
c1.metric("Datos en vivo (TradingView)", "CONECTADO" if edad is not None and edad < 10 else "NO CONECTADO",
          None if edad is None else f"última vela hace {edad:.0f} min")
c2.metric("Operaciones reales", "0 (desactivado)")
c3.metric("Telegram", "solo señales en vivo"); c4.metric("Estrategia", "Banda de ruido")

st.header("EN VIVO · TradingView (señales simuladas, no son órdenes)")
if vivo:
    pos = vivo["posicion"]; uv = vivo.get("ultima_vela", {})
    st.subheader("🟢 LARGO VÁLIDO" if pos == 1 else "🔴 CORTO VÁLIDO" if pos == -1 else "⚪ NO TRADE")
    a, b, c, d, e = st.columns(5)
    a.metric("Última vela 5 min", uv.get("ts_ny", "—")); b.metric("Cierre", f"{uv.get('c', 0):,.2f}")
    c.metric("Banda sup. / inf.", f"{uv.get('ub', 0):,.2f} / {uv.get('lb', 0):,.2f}")
    d.metric("Entrada / SL / TP", "—" if not pos else f"{vivo['entrada']:,.2f} / {vivo['stop']:,.2f} / {vivo['objetivo']:,.2f}")
    e.metric("Riesgo del día", "OK" if vivo["riesgo_ok"] else f"BLOQUEADO: {vivo['motivo_bloqueo']}")
    a, b, c = st.columns(3)
    a.metric("P&L del día (simulado)", f"{vivo['pnl_dia']:+,.0f} $"); b.metric("Operaciones hoy", vivo["ops_dia"])
    c.metric("Saldo simulado", f"{vivo['saldo']:,.0f} $")
    with sqlite3.connect(ROOT / "data/journal.sqlite") as cx:
        tv = pd.read_sql("SELECT * FROM operaciones WHERE modo='EN_VIVO' ORDER BY id DESC LIMIT 50", cx)
    st.dataframe(tv, width='stretch')
else:
    st.info("Aún no ha llegado ninguna vela del webhook de TradingView (python main.py webhook).")
st.header("REPRODUCCIÓN HISTÓRICA")


@st.cache_data
def datos():
    return session_matrices(ROOT / "data/processed/NQ_1m.parquet")


D = datos(); dias = sorted(d for d, x in D.items() if x["n"] == 390)
dia = st.selectbox("Sesión a reproducir (datos históricos)", dias[::-1][:120], format_func=lambda d: str(d.date()))
hasta = st.slider("Minuto de la sesión (desde 09:30 ET)", 30, 389, 389)
hist, pc = warmup(D, dia)
eng = LiveNoiseEngine(hist, pc, RiskManager(RiskLimits(), 50_000)); eng.start_session(dia)
evs = []
for row in D[dia]["m"][: hasta + 1]:
    evs += eng.on_bar(*row)
snap = eng.snapshot()
abierta = snap.get("posicion", 0)
estado = ("🟢 LARGO VÁLIDO" if abierta == 1 else "🔴 CORTO VÁLIDO" if abierta == -1 else "⚪ NO TRADE")
st.subheader(f"Estado a las {(pd.Timestamp(dia) + pd.Timedelta(minutes=570 + hasta + 1)).strftime('%H:%M')} ET · {estado}")
a, b, c, d, e = st.columns(5)
a.metric("Precio", f"{snap['precio']:,.2f}"); b.metric("VWAP", f"{snap['vwap']:,.2f}")
c.metric("Banda superior", f"{snap['banda_sup']:,.2f}"); d.metric("Banda inferior", f"{snap['banda_inf']:,.2f}")
e.metric("ATR 14 (1 min)", f"{snap['atr14_1m']:.1f}")
a, b, c, d, e = st.columns(5)
a.metric("Rango apertura 30 min", f"{snap['or_low']:,.2f} – {snap['or_high']:,.2f}")
b.metric("Entrada / SL / TP", "—" if not abierta else f"{snap['entrada']:,.2f} / {snap['stop']:,.2f} / {snap['objetivo']:,.2f}")
c.metric("P&L del día (simulado)", f"{snap['pnl_dia']:+,.0f} $"); d.metric("Operaciones hoy", snap["ops_dia"])
e.metric("Riesgo del día", "OK" if snap["riesgo_ok"] else f"BLOQUEADO: {snap['motivo_bloqueo']}")

m = D[dia]["m"][: hasta + 1]; t = pd.Timestamp(dia) + pd.to_timedelta(570 + np.arange(len(m)), unit="min")
fig = go.Figure(go.Candlestick(x=t, open=m[:, 0], high=m[:, 1], low=m[:, 2], close=m[:, 3], name="MNQ 1 min"))
from src.strategies.noise_band import bands                      # noqa: E402
up, dn = bands(m[0, 0], eng.pc if False else pc, eng.sig, 1.0)
tb = pd.Timestamp(dia) + pd.to_timedelta(570 + 5 * np.arange(78) + 4, unit="min")
fig.add_trace(go.Scatter(x=tb, y=up, mode="lines", line_shape="hv", name="Banda sup.", line=dict(color="#26a69a")))
fig.add_trace(go.Scatter(x=tb, y=dn, mode="lines", line_shape="hv", name="Banda inf.", line=dict(color="#ef5350")))
for ev in evs:
    if ev["tipo"] == "SEÑAL":
        s = ev["senal"]; fig.add_annotation(x=pd.Timestamp(s.timestamp_ny), y=s.entry, text=s.direction, showarrow=True)
fig.update_layout(height=460, xaxis_rangeslider_visible=False, margin=dict(l=10, r=10, t=30, b=10))
st.plotly_chart(fig, width='stretch')
st.markdown("**Eventos de la sesión (reproducción)**")
st.dataframe(pd.DataFrame([{k: (v.alert_text() if k == "senal" else v) for k, v in e.items()} for e in evs]), width='stretch')

st.header("BACKTEST HISTÓRICO (no es rendimiento real)")
cache = ROOT / "research/cache/hora_780_1.0.parquet"
if cache.exists():
    bt = pd.read_parquet(cache); bt["año"] = pd.to_datetime(bt.session).dt.year
    p = bt.pnl
    x1, x2, x3, x4 = st.columns(4)
    x1.metric("Operaciones 2018-2026", len(bt)); x2.metric("PF", f"{p[p > 0].sum() / -p[p <= 0].sum():.2f}")
    x3.metric("Neto (1 MNQ)", f"{p.sum():+,.0f} $"); x4.metric("PF fuera de muestra (walk-forward)", "1,20")
    st.bar_chart(bt.groupby("año").pnl.sum())

st.header("PAPEL (diario) — reproducción histórica 2025-26")
db = ROOT / "data/journal.sqlite"
if db.exists():
    with sqlite3.connect(db) as c:
        tr = pd.read_sql("SELECT * FROM operaciones WHERE modo='PAPEL' ORDER BY id DESC", c)
    if len(tr):
        st.metric("Operaciones en papel", len(tr), f"{tr.pnl.sum():+,.0f} $ (simulado)")
        st.dataframe(tr.head(50), width='stretch')
else:
    st.info("Sin diario de papel todavía.")
st.header("OPERACIONES REALES"); st.write("Ninguna. La ejecución real está desactivada (fase 12 pendiente de aprobación).")
