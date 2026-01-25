"""
센티먼트 분석 에이전트

뉴스, 공시, 수급 정보를 기반으로 시장 심리를 분석합니다.
"""

from datetime import datetime, timedelta
from typing import Any, Literal

from pydantic import BaseModel

from src.data.fundamental_data import FundamentalDataCollector
from src.data.news_collector import NewsCollector


class SentimentSignal(BaseModel):
    """센티먼트 분석 시그널"""

    ticker: str
    signal: Literal["strong_buy", "buy", "hold", "sell", "strong_sell"]
    score: float
    news_sentiment: dict[str, Any]
    flow_sentiment: dict[str, Any]
    overall_sentiment: str
    reasons: list[str]
    analyzed_at: datetime


class SentimentAgent:
    """센티먼트 분석 에이전트"""

    def __init__(self) -> None:
        self.news_collector = NewsCollector()
        self.fundamental_data = FundamentalDataCollector()

    async def analyze(self, ticker: str) -> SentimentSignal:
        """종목의 센티먼트를 분석합니다."""
        try:
            news_sentiment = await self._analyze_news(ticker)
            flow_sentiment = await self._analyze_flow(ticker)
            score, signal, overall, reasons = self._calc_score(news_sentiment, flow_sentiment)

            return SentimentSignal(
                ticker=ticker, signal=signal, score=score,
                news_sentiment=news_sentiment, flow_sentiment=flow_sentiment,
                overall_sentiment=overall, reasons=reasons, analyzed_at=datetime.now(),
            )
        except Exception as e:
            return SentimentSignal(
                ticker=ticker, signal="hold", score=0,
                news_sentiment={}, flow_sentiment={},
                overall_sentiment="neutral", reasons=[str(e)], analyzed_at=datetime.now(),
            )

    async def _analyze_news(self, ticker: str) -> dict[str, Any]:
        news = await self.news_collector.get_stock_news(ticker, limit=20)
        if not news:
            return {"score": 0, "sentiment": "neutral", "news_count": 0}
        result = self.news_collector.analyze_sentiment(news)
        return {"score": result["score"], "sentiment": result["sentiment"], "news_count": result["total_count"]}

    async def _analyze_flow(self, ticker: str) -> dict[str, Any]:
        end = datetime.now()
        start = end - timedelta(days=20)
        try:
            df = self.fundamental_data.get_trading_value_by_investor(ticker, start.strftime("%Y-%m-%d"))
            if len(df) == 0:
                return {"score": 0, "trend": "neutral"}
            foreign = df["외국인"].sum() if "외국인" in df.columns else 0
            inst = df["기관합계"].sum() if "기관합계" in df.columns else 0
            total = foreign + inst
            score = min(50, max(-50, total / 1e9 * 10))
            trend = "accumulation" if total > 0 else "distribution" if total < 0 else "neutral"
            return {"score": score, "foreign_net": foreign, "institution_net": inst, "trend": trend}
        except:
            return {"score": 0, "trend": "neutral"}

    def _calc_score(self, news: dict, flow: dict) -> tuple[float, str, str, list[str]]:
        reasons = []
        news_score = news.get("score", 0) * 0.4
        flow_score = flow.get("score", 0) * 0.6
        if news.get("sentiment") == "positive":
            reasons.append("긍정적 뉴스")
        elif news.get("sentiment") == "negative":
            reasons.append("부정적 뉴스")
        if flow.get("trend") == "accumulation":
            reasons.append("외국인/기관 순매수")
        elif flow.get("trend") == "distribution":
            reasons.append("외국인/기관 순매도")
        total = max(-100, min(100, news_score + flow_score))
        if total >= 40: return total, "strong_buy", "very_positive", reasons
        if total >= 15: return total, "buy", "positive", reasons
        if total <= -40: return total, "strong_sell", "very_negative", reasons
        if total <= -15: return total, "sell", "negative", reasons
        return total, "hold", "neutral", reasons

    async def batch_analyze(self, tickers: list[str]) -> list[SentimentSignal]:
        return [await self.analyze(t) for t in tickers]
