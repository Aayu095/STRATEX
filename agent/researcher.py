import logging
import json
import google.generativeai as genai
from duckduckgo_search import DDGS

log = logging.getLogger(__name__)

class AgentResearcher:
    """
    The Brain of the Autonomous Agent.
    Searches the web for market context and uses Gemini to calculate true probability.
    """
    def __init__(self, api_key: str):
        if not api_key:
            log.warning("GEMINI_API_KEY is missing! Agent will not work properly.")
        else:
            genai.configure(api_key=api_key)
            self.model = genai.GenerativeModel(
                model_name="gemini-2.5-flash"
            )
        self.ddgs = DDGS()

    def _get_news(self, query: str, limit=3) -> str:
        try:
            results = self.ddgs.text(query + " news", max_results=limit)
            if not results:
                return "No recent news found."
            return "\n".join([f"- {r.get('title')}: {r.get('body')}" for r in results])
        except Exception as e:
            log.warning("Web search failed for '%s': %s", query, e)
            return "News search failed."

    def analyze_market(self, market_question: str, market_price: float) -> dict:
        """
        Analyzes a market returning the true probability and reasoning.
        """
        log.info("Agent researching: %s", market_question[:40])
        news_context = self._get_news(market_question)

        prompt = f"""
You are an elite quantitative trader analyzing a prediction market. The event resolves to exactly YES (1) or NO (0).

Market Question: "{market_question}"
Current Market Implied Probability: {market_price * 100:.1f}%

Recent News Context:
{news_context}

Task:
Calculate the TRUE probability of this event occurring based on the news context and logical reasoning. 
Do not agree with the market price by default. Identify mispricings.

Output strictly as JSON with this exact schema:
{{
  "true_probability": <float between 0.0 and 1.0>,
  "reasoning": "<1 paragraph explaining why you chose this probability, specifically referencing the news>"
}}
"""
        try:
            response = self.model.generate_content(prompt)
            # Clean markdown formatting if present
            raw_text = response.text.strip()
            if raw_text.startswith("```json"):
                raw_text = raw_text[7:]
            if raw_text.startswith("```"):
                raw_text = raw_text[3:]
            if raw_text.endswith("```"):
                raw_text = raw_text[:-3]
            
            data = json.loads(raw_text.strip())
            
            # Ensure probability is a float between 0 and 1
            prob = float(data.get("true_probability", market_price))
            prob = max(0.0, min(1.0, prob))
            
            return {
                "true_probability": prob,
                "reasoning": data.get("reasoning", "No reasoning provided.")
            }
        except Exception as e:
            log.error("Gemini analysis failed: %s", e)
            return {
                "true_probability": market_price, 
                "reasoning": "AI Analysis failed or API key invalid. Defaulting to market price."
            }
