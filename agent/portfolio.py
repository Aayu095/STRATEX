import logging
import time

log = logging.getLogger(__name__)

class AgentPortfolio:
    """
    Paper Trading Ledger for the Autonomous Agent.
    Tracks virtual USD balance and active positions.
    """
    def __init__(self, starting_bankroll=1000.0):
        self.cash = starting_bankroll
        self.positions = []
        self.trade_history = []
        self.start_time = time.time()

    def get_nav(self) -> float:
        """Calculate Net Asset Value (cash + value of positions at entry price for simplicity)"""
        pos_value = sum(p["amount"] for p in self.positions)
        return self.cash + pos_value

    def get_roi(self) -> float:
        nav = self.get_nav()
        return ((nav - 1000.0) / 1000.0) * 100.0

    def get_avg_ev(self) -> float:
        """Calculate the average Expected Value (Edge) across all executed trades."""
        if not self.trade_history: return 0.0
        total_ev = sum(t.get("edge", 0) for t in self.trade_history)
        return total_ev / len(self.trade_history)

    def execute_trade(self, market: dict, direction: str, amount: float, price: float, 
                      ai_prob: float, edge: float, reasoning: str):
        """
        Record a paper trade.
        """
        if amount > self.cash:
            amount = self.cash  # all in if not enough cash left
            
        if amount <= 0:
            return None

        self.cash -= amount
        
        trade = {
            "timestamp": time.time(),
            "market_id": market.get("condition_id") or market.get("token_id") or market.get("kalshi_id", "unknown"),
            "question": market.get("question", "Unknown Market"),
            "venue": market.get("venue", "unknown"),
            "direction": direction,
            "entry_price": price,
            "ai_probability": ai_prob,
            "edge": edge,
            "amount": amount,
            "reasoning": reasoning
        }
        
        self.positions.append(trade)
        self.trade_history.append(trade)
        
        log.info("EXECUTED %s: $%.2f on %s @ %.2f", direction, amount, trade["question"][:30], price)
        return trade
