import logging
import time
import threading
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from config import GEMINI_API_KEY
from api.client import SynthesisClient
from agent.researcher import AgentResearcher
from agent.portfolio import AgentPortfolio

log = logging.getLogger(__name__)

class AgentExecutor:
    """
    The Main Loop of the Autonomous Agent.
    Reads markets -> Uses Researcher to think -> Executes through Portfolio.
    Maintains a shared cache for the Dashboard.
    """
    def __init__(self, client: SynthesisClient, portfolio: AgentPortfolio):
        self.client = client
        self.portfolio = portfolio
        self.researcher = AgentResearcher(GEMINI_API_KEY)
        
        self._data_lock = threading.Lock()
        self.cache = {
            "status": "Initializing Agent...",
            "logs": [],        # Scrolling terminal logs of AI thinking
            "portfolio": {},   # Current NAV, cash, ROI
            "positions": []    # Active trades
        }
        
        self.is_paused = False
        self.manual_queue = []

    def _add_log(self, message: str, level="INFO"):
        """Add a log entry to the dashboard terminal feed."""
        timestamp = time.strftime("%H:%M:%S")
        entry = f"[{timestamp}] {message}"
        with self._data_lock:
            self.cache["logs"].append({"text": entry, "level": level})
            # Keep only last 50 logs for UI performance
            if len(self.cache["logs"]) > 50:
                self.cache["logs"].pop(0)

    def _sync_cache(self):
        """Update portfolio state in cache for the dashboard."""
        with self._data_lock:
            self.cache["portfolio"] = {
                "nav": self.portfolio.get_nav(),
                "cash": self.portfolio.cash,
                "roi": self.portfolio.get_roi(),
                "num_trades": len(self.portfolio.trade_history),
                "avg_ev": self.portfolio.get_avg_ev()
            }
            self.cache["positions"] = list(reversed(self.portfolio.positions)) # newest first

    def run_iteration(self):
        """Run one full cycle of the agent."""
        if self.is_paused:
            with self._data_lock:
                self.cache["status"] = "Agent Paused (Manual Override or Risk Halt)"
            time.sleep(2)
            return

        # Risk Engine: Drawdown Circuit Breaker
        if self.portfolio.get_nav() < 800.0:
            self.is_paused = True
            self._add_log("CRITICAL SYSTEM HALT: Portfolio dropped below $800 (20% Max Drawdown). Trading suspended to protect capital.", "ERROR")
            with self._data_lock:
                self.cache["status"] = "SYSTEM HALTED - MAX DRAWDOWN"
            return

        # Check for manual overrides first
        override_q = None
        with self._data_lock:
            if self.manual_queue:
                override_q = self.manual_queue.pop(0)
        
        if override_q:
            self._handle_market(override_q, venue="manual_override")
            time.sleep(2)
            return

        self._sync_cache()
        self._add_log("Starting new market scan cycle...")
        with self._data_lock:
            self.cache["status"] = "Fetching active markets from Synthesis API..."
            
        markets = self.client.get_markets(limit=10) # process top 10 per cycle
        if not markets:
            self._add_log("No markets found or API error.", "ERROR")
            time.sleep(10)
            return

        self._add_log(f"Fetched {len(markets)} markets. Beginning AI analysis.")
        
        for m in markets:
            if self.is_paused: return
            question = m.get("question", "Unknown Market")
            venue = m.get("venue", "unknown")
            self._handle_market(question, venue, m)
            time.sleep(2) # small delay between markets to not spam UI/API

        self._add_log("Cycle complete. Waiting 30 seconds...")
        with self._data_lock:
            self.cache["status"] = "Sleeping..."
        time.sleep(30)
        
    def _handle_market(self, question: str, venue: str, market_obj: dict = None):
        """Logic to analyze a single market, abstracting it so manual overrides work."""
        with self._data_lock:
            self.cache["status"] = f"Analyzing: {question[:50]}..."
            
        self._add_log(f"Researching: '{question}' ({venue})", "SYSTEM")
        
        # Determine price (manual overrides default to 50%)
        current_price = 0.50
        if market_obj and venue != "manual_override":
            prices = self.client.get_price_series(market_obj)
            if not prices:
                self._add_log(f"Could not fetch price history for {question[:30]}", "WARN")
                return
            current_price = prices[-1]
            if current_price <= 0.01 or current_price >= 0.99:
                self._add_log(f"Skipping {question[:30]} (Price {current_price} too extreme)", "INFO")
                return

        # Run AI Analysis
        self._add_log("Querying Gemini 2.5 Flash for true probability...", "SYSTEM")
        analysis = self.researcher.analyze_market(question, current_price)
        
        true_prob = analysis.get("true_probability", current_price)
        reasoning = analysis.get("reasoning", "")
        
        edge = true_prob - current_price
        
        self._add_log(f"Market says: {current_price*100:.1f}% | AI says: {true_prob*100:.1f}% | Edge: {edge*100:.1f}%")
        self._add_log(f"AI Reasoning: {reasoning}", "REASONING")
        
        # Execute Trade if edge is significant (> 5%)
        if abs(edge) > 0.05:
            direction = "BUY YES" if edge > 0 else "BUY NO"
            
            # --- Dynamic Kelly Criterion Sizing ---
            if direction == "BUY YES":
                bet_p = true_prob
                net_odds = (1.0 - current_price) / current_price if current_price > 0 else 0.01
            else:
                bet_p = 1.0 - true_prob
                no_price = 1.0 - current_price
                net_odds = (1.0 - no_price) / no_price if no_price > 0 else 0.01

            q = 1.0 - bet_p
            kelly_f = bet_p - (q / net_odds) if net_odds > 0 else 0
            
            # Use Half-Kelly for safety and cap at 25% of bankroll
            kelly_pct = max(0.0, min(0.25, kelly_f * 0.5))
            bet_amount = self.portfolio.cash * kelly_pct
            
            # Ensure minimum bet of $10 to ignore dust
            if bet_amount < 10.0:
                self._add_log(f"Kelly allocated ${bet_amount:.2f} (Under $10 minimum). Skipping.", "WARN")
                self._sync_cache()
                return

            # Mock market object if manual
            trade_mkt = market_obj if market_obj else {"question": question, "venue": "manual"}
            
            trade = self.portfolio.execute_trade(
                market=trade_mkt,
                direction=direction,
                amount=bet_amount,
                price=current_price,
                ai_prob=true_prob,
                edge=edge,
                reasoning=reasoning
            )
            
            if trade:
                self._add_log(f"EXECUTED {direction} for ${bet_amount:.2f} (Kelly: {kelly_pct*100:.1f}%)", "SUCCESS")
            else:
                self._add_log("Insufficient funds to execute trade.", "WARN")
        else:
            self._add_log("Edge too small. Skipping trade.")
            
        self._sync_cache()
