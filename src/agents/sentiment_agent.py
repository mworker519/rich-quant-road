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

    def __init__(self, use_llm: bool = False) -> None:
        self.news_collector = NewsCollector()
        self.fundamental_data = FundamentalDataCollector()
        self.use_llm = use_llm
        self._llm = None

    def _get_llm(self) -> Any:
        """LLM 프로바이더 인스턴스 반환 (lazy loading)"""
        if self._llm is None and self.use_llm:
            try:
                from src.llm import create_llm
                self._llm = create_llm()
            except Exception as e:
                print(f"LLM 초기화 실패: {e}")
                self._llm = None
        return self._llm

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
        """뉴스 감성 분석 - LLM 또는 키워드 기반"""
        news = await self.news_collector.get_stock_news(ticker, limit=20)
        if not news:
            return {"score": 0, "sentiment": "neutral", "news_count": 0}
        
        # LLM 기반 분석 시도
        if self.use_llm:
            llm_result = await self._analyze_news_with_llm(news)
            if llm_result:
                return llm_result
        
        # 폴백: 키워드 기반 분석
        result = self.news_collector.analyze_sentiment(news)
        return {
            "score": result["score"], 
            "sentiment": result["sentiment"], 
            "news_count": result["total_count"]
        }

    async def _analyze_news_with_llm(self, news: list) -> dict[str, Any] | None:
        """LLM을 사용한 뉴스 감성 분석"""
        llm = self._get_llm()
        if llm is None:
            return None
        
        try:
            # 뉴스 제목 목록 생성
            news_titles = [n.title for n in news[:15]]  # 최대 15개
            news_list = "\n".join([f"- {title}" for title in news_titles])
            
            prompt = f"""다음은 한국 주식 종목에 대한 최근 뉴스 헤드라인입니다:

{news_list}

위 뉴스들의 전반적인 감성을 분석하고, 다음 형식으로 정확히 응답해주세요:
1. 감성 점수: -100 (매우 부정) ~ +100 (매우 긍정) 사이의 숫자
2. 감성 분류: positive, negative, neutral 중 하나
3. 한 줄 요약: 뉴스 동향을 한 문장으로 요약

응답 형식 (JSON):
{{"score": 숫자, "sentiment": "positive/negative/neutral", "summary": "요약문"}}"""

            from src.llm.base import Message
            response = await llm.chat([Message(role="user", content=prompt)])
            
            # JSON 파싱 시도
            import json
            import re
            
            # JSON 추출
            json_match = re.search(r'\{[^}]+\}', response.content)
            if json_match:
                result = json.loads(json_match.group())
                return {
                    "score": float(result.get("score", 0)),
                    "sentiment": result.get("sentiment", "neutral"),
                    "news_count": len(news),
                    "llm_summary": result.get("summary", ""),
                    "analyzed_by": "llm"
                }
        except Exception as e:
            print(f"LLM 뉴스 분석 실패: {e}")
        
        return None

    async def _analyze_flow(self, ticker: str) -> dict[str, Any]:
        """외국인/기관 수급 분석"""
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
        """종합 점수 계산"""
        reasons = []
        news_score = news.get("score", 0) * 0.4
        flow_score = flow.get("score", 0) * 0.6
        
        # 뉴스 감성
        if news.get("sentiment") == "positive":
            reasons.append("긍정적 뉴스")
        elif news.get("sentiment") == "negative":
            reasons.append("부정적 뉴스")
        
        # LLM 요약이 있으면 추가
        if news.get("llm_summary"):
            reasons.append(f"뉴스 요약: {news['llm_summary']}")
        
        # 수급 동향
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
        """여러 종목 일괄 분석"""
        return [await self.analyze(t) for t in tickers]
