# STRATEX: Autonomous AI Agent
**Orderflow 001 Hackathon Submission**
* **Track:** AI-Augmented Systems
* **Bounty:** Synthesis API Prize

![License](https://img.shields.io/badge/License-MIT-blue.svg) ![Python](https://img.shields.io/badge/Python-3.10%2B-green.svg) ![Synthesis](https://img.shields.io/badge/Powered%20By-Synthesis%20API-purple) ![Gemini](https://img.shields.io/badge/AI-Gemini%202.5%20Flash-orange)

## What It Does
STRATEX is a fully autonomous, real-time trading agent designed for prediction markets. We abandoned static historical backtesting for active forward-testing. The agent:
1. **Ingests Live Orderflow:** Streams active markets from Polymarket and Kalshi using the Synthesis API exclusively.
2. **Generates AI Edge:** Uses `duckduckgo-search` to pull live news context, and prompts **Gemini 2.5 Flash** to synthesize a mathematically rigorous "True Probability" for the event.
3. **Calculates Expected Value (EV):** Identifies edge by comparing the AI's True Probability against the market's Implied Probability. 
4. **Executes with Quant Logic:** Dynamically calculates trade sizing using the **Kelly Criterion**, logging the theoretical edge to a paper-trading ledger.

## The Strategy Edge: Why It Works
* **Information Velocity:** Human traders on Polymarket cannot manually read 10 articles and synthesize a rigorous probability in 3 seconds. The AI Agent can scale this across hundreds of markets simultaneously.
* **Mathematical Discipline:** While retail traders bet flat dollar amounts, STRATEX uses the **Half-Kelly Criterion formula** (`f* = p - (q/b)`) to dynamically size its bets based on confidence. It scales capital aggressively on massive inefficiencies and minimally weakly-priced markets.

## Architecture
```mermaid
graph LR
A[Synthesis API] -->|Live Markets| B(Agent Executor)
B -->|Live News Search| C{DuckDuckGo}
C --> D[Gemini 2.5 Flash]
D -->|True Probability| B
B -->|Edge > 5%| E(Kelly Sizer)
E -->|Paper Trade| F[Portfolio EV Ledger]
F -->|Real-Time Data| G((Cyber/Quant Dashboard))
```

## Advanced Risk Mechanics
- **Drawdown Circuit Breaker:** An automated infrastructure rule forces the agent into a `SYSTEM_HALTED` state if the portfolio Net Asset Value (NAV) loses 20% of its starting capital ($800 Floor).
- **Continuous EV Pipeline:** A rolling metric on the terminal tracks the Average Edge (+EV) captured per dollar risked across the lifetime of the portfolio.

## Command & Control (C2) Overrides
Judges shouldn't have to evaluate a black box without interaction. STRATEX features a custom-built Dash UI with **Manual Interactivity**.
- **Automated Mode:** Watch the terminal scroll as the AI autonomously fetches, thinks, sizes, and trades.
- **Manual C2 Override:** **"Pause"** the agent workflow and inject custom questions (e.g., *"Will SpaceX launch Starship in April?"*). The agent intercepts the query, searches the web, scores the forced market, and executes the simulated trade immediately.

---

## Built With
* **Python 3.10+**: Core asynchronous event loop and execution engine.
* **Synthesis API**: Exclusive real-time data pipeline for Polymarket and Kalshi orderbook modeling.
* **Google Gemini 2.5 Flash**: Inference engine for synthesizing live news context into rigorous probability scoring.
* **DuckDuckGo Search API**: Real-time web scraping to feed the LLM accurate context.
* **Dash & Plotly**: The "Cyber/Quant" Command & Control visual frontend.

---

## Technical Setup (How to Demo)

1. Clone repository and install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
2. Create a `.env` file in the root directory:
   ```env
   SYNTHESIS_API_KEY=your_synthesis_key
   GEMINI_API_KEY=your_gemini_2.5_key
   ```
3. Run the complete agent dashboard:
   ```bash
   python dashboard/app.py
   ```
4. Open your browser to `http://127.0.0.1:8050`
5. Watch the Live Agent Terminal spool up, track the AI's reasoning, observe the Kelly-sized paper execution, or interact with the C2 Panel directly.
