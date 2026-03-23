import sys
import os
import logging
import threading
import time
import dash
from dash import dcc, html, dash_table, Input, Output, State
import pandas as pd
import plotly.graph_objects as go

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from config import DASH_PORT
from api.client import SynthesisClient
from agent.portfolio import AgentPortfolio
from agent.executor import AgentExecutor

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
log = logging.getLogger(__name__)

# ── Init Agent ──────────────────────────────────
client = SynthesisClient()
portfolio = AgentPortfolio()
executor = AgentExecutor(client, portfolio)

def _bg_agent_loop():
    """Background thread running the autonomous agent."""
    log.info("Agent Background Loop Started")
    # small delay to ensure dash starts
    time.sleep(2)
    while True:
        try:
            executor.run_iteration()
        except Exception as e:
            log.error("Agent loop crashed: %s", e)
            executor._add_log(f"FATAL ERROR: {e}", "ERROR")
            time.sleep(10)

threading.Thread(target=_bg_agent_loop, daemon=True).start()

# ── Colors ──────────────────────────────────────
C = {
    "bg": "#09090b",           # Zinc 950 (True deep dark)
    "card": "#18181b",         # Zinc 900
    "border": "#27272a",       # Zinc 800
    "text": "#f4f4f5",         # Zinc 50
    "muted": "#a1a1aa",        # Zinc 400
    "accent": "#06b6d4",       # Cyan 500
    "accent_glow": "#0891b2",  # Cyan 600
    "term_bg": "#000000",      # Pure black for terminal
    "term_text": "#00ff41",    # Hacker green
    "green": "#10b981",        # Emerald 500
    "red": "#ef4444",          # Red 500
    "yellow": "#f59e0b",       # Amber 500
}

app = dash.Dash(__name__, title="STRATEX AI Agent", external_stylesheets=[
    "https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500;700&display=swap"
])

# ── Layout Styles ───────────────────────────────
BTN = {"backgroundColor": C["card"], "color": C["accent"], "border": f"1px solid {C['accent']}", 
       "padding": "10px 20px", "borderRadius": "6px", "cursor": "pointer", "fontWeight": "bold", 
       "fontFamily": "'Inter', sans-serif"}
INPUT = {"backgroundColor": C["bg"], "color": C["text"], "border": f"1px solid {C['border']}",
         "padding": "10px 15px", "borderRadius": "6px", "flex": "1", "fontFamily": "'Inter', sans-serif"}
TAB = {"backgroundColor": C["card"], "border": "none", "color": C["muted"],
       "padding": "16px 32px", "fontWeight": "600", "fontFamily": "'Inter', sans-serif", "cursor": "pointer", "transition": "all 0.2sease"}
TAB_SEL = {**TAB, "color": C["accent"], "borderBottom": f"3px solid {C['accent']}",
           "backgroundColor": C["bg"]}
CARD = {"backgroundColor": C["card"], "border": f"1px solid {C['border']}",
        "borderRadius": "12px", "padding": "24px", "margin": "12px 0", "boxShadow": "0 4px 6px -1px rgba(0, 0, 0, 0.5)"}
TH = {"backgroundColor": "#09090b", "color": C["text"], "fontWeight": "600",
      "borderBottom": f"1px solid {C['border']}", "padding": "12px 16px", "textAlign": "left", "fontFamily": "'Inter', sans-serif"}
TD = {"backgroundColor": C["card"], "color": C["text"], "borderBottom": f"1px solid {C['border']}", 
      "padding": "12px 16px", "fontSize": "14px", "fontFamily": "'Inter', sans-serif"}

# ── Dash Layout ─────────────────────────────────
app.layout = html.Div(style={"backgroundColor": C["bg"], "minHeight": "100vh", "color": C["text"], "fontFamily": "'Inter', sans-serif"}, children=[
    html.Div(style={"padding": "24px 40px", "borderBottom": f"1px solid {C['border']}", "display": "flex", "justifyContent": "space-between"}, children=[
        html.Div([
            html.H1("STRATEX Autonomous Agent", style={"margin": "0", "color": C["text"], "fontWeight": "700", "letterSpacing": "-0.02em"}),
            html.P("AI-Augmented Trading System — Orderflow 001", style={"margin": "6px 0 0", "color": C["muted"], "fontSize": "15px"})
        ]),
        html.Div(id="status-indicator", style={"color": C["accent"], "fontWeight": "bold", "marginTop": "10px"})
    ]),
    
    html.Div(style={"padding": "0 40px 40px"}, children=[
        html.Div(style={"display": "flex", "flexDirection": "column", "gap": "5px", "marginBottom": "20px", "marginTop": "20px"}, children=[
            html.Div(style={"display": "flex", "gap": "15px"}, children=[
                html.Button("⏸️ Pause Agent", id="btn-pause", style=BTN),
                dcc.Input(id="input-manual-market", placeholder="Manual Override: Enter a market question to force AI analysis...", style=INPUT),
                html.Button("🔍 Force Analysis", id="btn-force", style=BTN)
            ]),
            html.Div("Example: 'Will SpaceX launch Starship in April?' — The agent will instantly search the web for this question, calculate the true probability using Gemini 2.5, and execute a paper trade.", 
                     style={"color": C["accent"], "fontSize": "13px", "marginLeft": "165px", "fontStyle": "italic"})
        ]),
        
        dcc.Tabs(id="tabs", value="t1", style={"borderBottom": "none"}, children=[
            dcc.Tab(label="🖥️ Live Agent Terminal", value="t1", style=TAB, selected_style=TAB_SEL),
            dcc.Tab(label="💼 Portfolio & Positions", value="t2", style=TAB, selected_style=TAB_SEL),
        ]),
        html.Div(id="content", style={"marginTop": "20px"}),
        dcc.Interval(id="poll", interval=1000, n_intervals=0) # Poll every 1 second for snappy terminal
    ])
])

# ── Callbacks ───────────────────────────────────
@app.callback(
    Output("btn-pause", "children"),
    Input("btn-pause", "n_clicks"),
    prevent_initial_call=True
)
def toggle_pause(n):
    executor.is_paused = not executor.is_paused
    return "▶️ Resume Agent" if executor.is_paused else "⏸️ Pause Agent"

@app.callback(
    Output("input-manual-market", "value"),
    Input("btn-force", "n_clicks"),
    State("input-manual-market", "value"),
    prevent_initial_call=True
)
def force_analysis(n, val):
    if val:
        with executor._data_lock:
            executor.manual_queue.append(val)
        executor._add_log(f"MANUAL OVERRIDE: Queued '{val}'", "SYSTEM")
    return ""

@app.callback(
    [Output("content", "children"), Output("status-indicator", "children")],
    [Input("tabs", "value"), Input("poll", "n_intervals")]
)
def render(tab, _):
    with executor._data_lock:
        status = executor.cache.get("status", "Offline")
        logs = list(executor.cache.get("logs", []))
        port = dict(executor.cache.get("portfolio", {}))
        positions = list(executor.cache.get("positions", []))
        
    status_ui = f"Status: {status}"

    if tab == "t1":
        return _tab_terminal(logs), status_ui
    else:
        return _tab_portfolio(port, positions), status_ui

def _tab_terminal(logs):
    # Format terminal lines with colors based on level
    log_divs = []
    for l in logs:
        color = C["term_text"]
        if l["level"] == "ERROR": color = C["red"]
        elif l["level"] == "WARN": color = C["yellow"]
        elif l["level"] == "SYSTEM": color = "#38BDF8"
        elif l["level"] == "REASONING": color = "#F472B6" 
        elif l["level"] == "SUCCESS": color = C["green"]
        
        log_divs.append(html.Div(l["text"], style={"color": color, "marginBottom": "4px"}))

    if not log_divs:
        log_divs = [html.Div("Agent booting sequence initiated...", style={"color": C["term_text"]})]

    return html.Div(style={**CARD, "backgroundColor": C["term_bg"], "border": f"1px solid {C['accent_glow']}", 
                           "height": "600px", "overflowY": "auto", "fontFamily": "'JetBrains Mono', monospace", 
                           "fontSize": "14px", "lineHeight": "1.6", "boxShadow": f"0 0 20px {C['accent_glow']}20"}, children=[
        html.Div(id="terminal-output", children=log_divs)
    ])

def _tab_portfolio(port, positions):
    nav = port.get("nav", 1000.0)
    cash = port.get("cash", 1000.0)
    roi = port.get("roi", 0.0)
    avg_ev = port.get("avg_ev", 0.0)
    
    metrics = html.Div(style={"display": "flex", "gap": "16px", "marginBottom": "20px"}, children=[
        _metric_card("Net Asset Value", f"${nav:.2f}", C["accent"]),
        _metric_card("Available Cash", f"${cash:.2f}", C["green"]),
        _metric_card("Avg EV / Trade", f"+{avg_ev*100:.2f}%" if avg_ev >= 0 else f"{avg_ev*100:.2f}%", C["accent_glow"]),
        _metric_card("Unrealized ROI", f"{roi:+.2f}%", C["green"] if roi >= 0 else C["red"]),
    ])

    rows = []
    for p in positions:
        rows.append({
            "Time": time.strftime("%H:%M:%S", time.localtime(p["timestamp"])),
            "Market": p["question"][:60],
            "Venue": p["venue"],
            "Direction": p["direction"],
            "Entry": f"{p['entry_price']:.3f}",
            "AI Prob": f"{p['ai_probability']:.3f}",
            "Edge (EV)": f"+{p.get('edge', 0)*100:.1f}%",
            "Bet Size": f"${p['amount']:.2f}",
            "Reasoning": p["reasoning"][:80] + "..."
        })

    table = dash_table.DataTable(
        columns=[{"name": c, "id": c} for c in ["Time", "Market", "Venue", "Direction", "Entry", "AI Prob", "Edge (EV)", "Bet Size", "Reasoning"]] if rows else [],
        data=rows,
        style_header=TH, style_cell=TD,
        style_table={"overflowX": "auto", "borderRadius": "8px"},
        style_cell_conditional=[
            {"if": {"column_id": "Reasoning"}, "width": "40%", "whiteSpace": "normal", "textAlign": "left"}
        ],
        style_data_conditional=[
            {"if": {"row_index": "odd"}, "backgroundColor": C["bg"]},
            {"if": {"filter_query": '{Direction} contains "BUY YES"'}, "color": C["green"], "fontWeight": "600"},
            {"if": {"filter_query": '{Direction} contains "BUY NO"'}, "color": C["red"], "fontWeight": "600"},
        ]
    )
    
    if not rows:
        table = html.Div("No active positions.", style={"padding": "20px", "color": C["muted"]})

    return html.Div([
        metrics,
        html.Div(style=CARD, children=[
            html.H3("Active Holdings Ledger", style={"margin": "0 0 16px 0"}),
            table
        ])
    ])

def _metric_card(label, value, clr):
    return html.Div(style={**CARD, "flex": "1", "textAlign": "center", "borderTop": f"4px solid {clr}", "boxShadow": f"0 10px 15px -3px rgba(0,0,0,0.5), 0 0 10px {clr}15"}, children=[
        html.H2(value, style={"margin": "0 0 10px 0", "color": clr, "fontFamily": "'JetBrains Mono', monospace", "fontWeight": "700"}),
        html.P(label, style={"margin": "0", "color": C["text"], "fontSize": "14px", "fontWeight": "500", "textTransform": "uppercase", "letterSpacing": "0.05em"})
    ])

if __name__ == "__main__":
    app.run(debug=False, port=DASH_PORT, host="0.0.0.0")
