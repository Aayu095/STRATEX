"""
Synthesis API Client — CRASH-PROOF version.
- HTTPAdapter limits connection pool to 10
- Rate limiter (0.2s between calls) prevents floods
- Catches ALL exceptions (including OSError, urllib3 errors)
- Market lists capped after flattening
"""

import time, logging
from typing import Optional, Dict, Any, List
import requests
from requests.adapters import HTTPAdapter
import sys, os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from config import SYNTHESIS_API_KEY, BASE_URL, API_TIMEOUT, MAX_RETRIES, RETRY_BACKOFF

log = logging.getLogger(__name__)

# Max markets returned after flattening (events expand into many markets)
MAX_FLAT_MARKETS = 15


class SynthesisClient:

    def __init__(self, api_key: str = None, base_url: str = None):
        self.api_key = api_key or SYNTHESIS_API_KEY
        self.base = (base_url or BASE_URL).rstrip("/")
        self.s = requests.Session()
        adapter = HTTPAdapter(pool_connections=5, pool_maxsize=10, max_retries=0)
        self.s.mount("https://", adapter)
        self.s.mount("http://", adapter)
        self.s.headers.update({"X-API-KEY": self.api_key, "Accept": "application/json"})
        self._last_call = 0.0
        log.info("SynthesisClient ready — %s", self.base)

    def _req(self, method: str, path: str, params=None, json_body=None):
        # Rate limit — max ~5 req/sec
        now = time.time()
        gap = now - self._last_call
        if gap < 0.2:
            time.sleep(0.2 - gap)
        self._last_call = time.time()

        url = f"{self.base}{path}"
        for attempt in range(1, MAX_RETRIES + 1):
            try:
                r = self.s.request(method, url, params=params, json=json_body, timeout=API_TIMEOUT)
                if r.status_code == 429:
                    time.sleep(RETRY_BACKOFF ** attempt)
                    continue
                if r.status_code >= 400:
                    log.debug("HTTP %d: %s", r.status_code, path)
                    return None
                d = r.json()
                if not d.get("success"):
                    return None
                return d.get("response")
            except Exception as e:
                log.debug("req err %s: %s", path, e)
                if attempt < MAX_RETRIES:
                    time.sleep(RETRY_BACKOFF ** attempt)
        return None

    def _get(self, path, params=None):
        return self._req("GET", path, params=params)

    def _post(self, path, body=None):
        return self._req("POST", path, json_body=body)

    # ── flatten ─────────────────────────────────

    @staticmethod
    def _flatten_poly(events):
        out = []
        for e in (events or []):
            ev = e.get("event", {})
            for m in e.get("markets", []):
                r = {**m, "venue": "polymarket",
                     "event_title": ev.get("title", ""),
                     "event_volume": ev.get("volume", 0),
                     "event_volume24hr": ev.get("volume24hr", 0),
                     "event_volume1wk": ev.get("volume1wk", 0)}
                r.setdefault("question", m.get("question", ev.get("title", "")))
                out.append(r)
        return out

    @staticmethod
    def _flatten_kalshi(events):
        out = []
        for e in (events or []):
            ev = e.get("event", {})
            for m in e.get("markets", []):
                r = {**m, "venue": "kalshi",
                     "event_title": ev.get("title", ""),
                     "event_volume": ev.get("volume", 0)}
                r.setdefault("question", m.get("title", ev.get("title", "")))
                out.append(r)
        return out

    # ── markets ─────────────────────────────────

    def get_markets(self, limit=20, **kw) -> List[dict]:
        resp = self._get("/api/v1/markets", {"limit": limit, **kw})
        if not resp:
            return []
        flat = []
        for entry in resp:
            v = entry.get("venue", "polymarket")
            flat.extend(self._flatten_kalshi([entry]) if v == "kalshi"
                        else self._flatten_poly([entry]))
        return flat[:MAX_FLAT_MARKETS * 2]

    def get_polymarket_markets(self, limit=20) -> List[dict]:
        resp = self._get("/api/v1/polymarket/markets", {"limit": limit})
        return (self._flatten_poly(resp) if resp else [])[:MAX_FLAT_MARKETS]

    def get_kalshi_markets(self, limit=20) -> List[dict]:
        resp = self._get("/api/v1/kalshi/markets", {"limit": limit})
        return (self._flatten_kalshi(resp) if resp else [])[:MAX_FLAT_MARKETS]

    # ── polymarket detail ───────────────────────

    def get_poly_price_history(self, token_id: str, interval="all"):
        return self._get(f"/api/v1/polymarket/market/{token_id}/price-history",
                         {"interval": interval})

    def get_poly_trades(self, condition_id: str, limit=100):
        return self._get(f"/api/v1/polymarket/market/{condition_id}/trades",
                         {"limit": limit})

    def get_poly_statistics(self, token_id: str):
        return self._get(f"/api/v1/polymarket/market/{token_id}/statistics")

    # ── kalshi detail ───────────────────────────

    def get_kalshi_price_history(self, series_id: str, kalshi_id: str):
        return self._get(f"/api/v1/kalshi/market/{series_id}/{kalshi_id}/price-history")

    def get_kalshi_trades(self, market_id: str, limit=100):
        return self._get(f"/api/v1/kalshi/market/{market_id}/trades", {"limit": limit})

    def get_kalshi_leaderboard(self, metric="profit", limit=50, since=7):
        return self._get("/api/v1/kalshi/leaderboard",
                         {"metric": metric, "limit": limit, "since": since})

    # ── orderbook ───────────────────────────────

    def get_orderbooks(self, market_ids: List[str]):
        return self._post("/api/v1/markets/orderbooks", {"markets": market_ids})

    # ── price helper ────────────────────────────

    def get_price_series(self, mkt: dict) -> List[float]:
        """Get close prices for any market. Returns [] on any failure."""
        try:
            venue = mkt.get("venue", "polymarket")
            if venue == "kalshi":
                sid = mkt.get("series_id", "")
                kid = mkt.get("kalshi_id", "")
                if not sid or not kid:
                    return []
                resp = self.get_kalshi_price_history(sid, kid)
                if isinstance(resp, list):
                    return [float(p["yes_price"]) for p in resp
                            if p.get("yes_price") is not None]
                return []
            else:
                tid = mkt.get("left_token_id", "")
                if not tid:
                    return []
                resp = self.get_poly_price_history(tid)
                if isinstance(resp, dict):
                    ohlc = resp.get("ohlc", [])
                    if ohlc:
                        return [float(c["close"]) for c in ohlc
                                if c.get("close") is not None]
                    prices = resp.get("prices", [])
                    return [float(p) for p in prices if p is not None]
                return []
        except Exception:
            return []
