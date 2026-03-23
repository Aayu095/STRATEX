"""
STRATEX Configuration
"""
import os
from dotenv import load_dotenv

# Load .env from project root (same dir as this file)
load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"))

# ── API ──
SYNTHESIS_API_KEY = os.getenv("SYNTHESIS_API_KEY", "")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
BASE_URL = "https://synthesis.trade"
API_TIMEOUT = 30
MAX_RETRIES = 3
RETRY_BACKOFF = 1.5

# ── Strategy params ──
MOMENTUM_THRESHOLD = 0.08
REVERSION_THRESHOLD = 0.08
VOLUME_SPIKE_MULTIPLIER = 3.0
TOP_TRADER_PROFIT_FLOOR = 10000
TOP_TRADER_DIRECTION_PCT = 0.60
ORDERBOOK_BUY_THRESHOLD = 0.65
ORDERBOOK_SELL_THRESHOLD = 0.35

# ── Backtest ──
BACKTEST_MARKET_LIMIT = 20
MIN_HISTORY_POINTS = 10

# ── Kelly sizing ──
DEFAULT_BANKROLL = 1000.0
KELLY_FRACTION = 0.5
MAX_POSITION_PCT = 0.25
MIN_EDGE = 0.01

# ── Dashboard ──
DASH_PORT = 8050
SIGNAL_REFRESH_MS = 30_000
