"""
Supervisor Agent - LangGraph 기반 멀티에이전트 관리자

모든 분석 에이전트를 조율하고 최종 투자 판단을 내립니다.
"""

from datetime import datetime
from typing import Any, Literal, TypedDict

from langgraph.graph import END, StateGraph
from pydantic import BaseModel

from src.agents.fundamental_agent import FundamentalAgent, FundamentalSignal
from src.agents.risk_agent import RiskAgent, RiskSignal
from src.agents.sentiment_agent import SentimentAgent, SentimentSignal
from src.agents.technical_agent import TechnicalAgent, TechnicalSignal


class AnalysisState(TypedDict):
    """LangGraph 상태"""
    ticker: str
    technical: TechnicalSignal | None
    fundamental: FundamentalSignal | None
    risk: RiskSignal | None
    sentiment: SentimentSignal | None
    final_decision: dict | None
    error: str | None


class InvestmentDecision(BaseModel):
    """최종 투자 판단"""
    ticker: str
    action: Literal["strong_buy", "buy", "hold", "sell", "strong_sell"]
    confidence: float
    target_weight: float
    stop_loss: float
    take_profit: float
    summary: str
    reasons: list[str]
    analyzed_at: datetime


class SupervisorAgent:
    """
    LangGraph 기반 Supervisor Agent
    
    여러 분석 에이전트를 조율하고 결과를 종합하여
    최종 투자 판단을 내립니다.
    """

    def __init__(self, use_llm: bool = False) -> None:
        self.technical_agent = TechnicalAgent()
        self.fundamental_agent = FundamentalAgent()
        self.risk_agent = RiskAgent()
        self.sentiment_agent = SentimentAgent()
        self.use_llm = use_llm
        self._llm = None
        self._graph = self._build_graph()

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

    def _build_graph(self) -> StateGraph:
        """LangGraph 워크플로우 구성"""
        graph = StateGraph(AnalysisState)
        
        # 노드 추가
        graph.add_node("technical", self._run_technical)
        graph.add_node("fundamental", self._run_fundamental)
        graph.add_node("risk", self._run_risk)
        graph.add_node("sentiment", self._run_sentiment)
        graph.add_node("synthesize", self._synthesize)
        
        # 엣지 정의 (병렬 실행 후 종합)
        graph.set_entry_point("technical")
        graph.add_edge("technical", "fundamental")
        graph.add_edge("fundamental", "risk")
        graph.add_edge("risk", "sentiment")
        graph.add_edge("sentiment", "synthesize")
        graph.add_edge("synthesize", END)
        
        return graph.compile()

    async def _run_technical(self, state: AnalysisState) -> AnalysisState:
        """기술적 분석 실행"""
        try:
            result = await self.technical_agent.analyze(state["ticker"])
            state["technical"] = result
        except Exception as e:
            state["error"] = f"Technical: {e}"
        return state

    async def _run_fundamental(self, state: AnalysisState) -> AnalysisState:
        """펀더멘털 분석 실행"""
        try:
            result = await self.fundamental_agent.analyze(state["ticker"])
            state["fundamental"] = result
        except Exception as e:
            state["error"] = f"Fundamental: {e}"
        return state

    async def _run_risk(self, state: AnalysisState) -> AnalysisState:
        """리스크 분석 실행"""
        try:
            result = await self.risk_agent.analyze(state["ticker"])
            state["risk"] = result
        except Exception as e:
            state["error"] = f"Risk: {e}"
        return state

    async def _run_sentiment(self, state: AnalysisState) -> AnalysisState:
        """센티먼트 분석 실행"""
        try:
            result = await self.sentiment_agent.analyze(state["ticker"])
            state["sentiment"] = result
        except Exception as e:
            state["error"] = f"Sentiment: {e}"
        return state

    async def _synthesize(self, state: AnalysisState) -> AnalysisState:
        """분석 결과 종합"""
        scores = []
        reasons = []
        weights = {"technical": 0.3, "fundamental": 0.3, "risk": 0.2, "sentiment": 0.2}
        
        if state.get("technical"):
            scores.append((state["technical"].score, weights["technical"]))
            reasons.extend(state["technical"].reasons[:2])
        if state.get("fundamental"):
            scores.append((state["fundamental"].score, weights["fundamental"]))
            reasons.extend(state["fundamental"].reasons[:2])
        if state.get("sentiment"):
            scores.append((state["sentiment"].score, weights["sentiment"]))
            reasons.extend(state["sentiment"].reasons[:2])
        
        # 가중 평균 점수
        if scores:
            total_weight = sum(w for _, w in scores)
            final_score = sum(s * w for s, w in scores) / total_weight
        else:
            final_score = 0
        
        # 리스크 조정
        risk = state.get("risk")
        target_weight = 0.1
        if risk:
            sizing = risk.position_sizing
            target_weight = sizing.get("recommended_ratio", 0.1)
            if risk.risk_level == "very_high":
                final_score *= 0.5
                reasons.append("높은 리스크로 시그널 약화")
        
        # 액션 결정
        if final_score >= 50: action = "strong_buy"
        elif final_score >= 20: action = "buy"
        elif final_score <= -50: action = "strong_sell"
        elif final_score <= -20: action = "sell"
        else: action = "hold"
        
        stop_loss = risk.stop_loss.get("fixed_stop", 0) if risk else 0
        take_profit = risk.stop_loss.get("take_profit_1", 0) if risk else 0
        
        # LLM 기반 투자 의견 생성
        summary = await self._generate_llm_summary(state, action, final_score, reasons)
        
        state["final_decision"] = {
            "ticker": state["ticker"],
            "action": action,
            "confidence": abs(final_score) / 100,
            "target_weight": target_weight,
            "stop_loss": stop_loss,
            "take_profit": take_profit,
            "summary": summary,
            "reasons": reasons,
            "analyzed_at": datetime.now().isoformat(),
        }
        return state

    async def _generate_llm_summary(
        self, 
        state: AnalysisState, 
        action: str, 
        score: float, 
        reasons: list[str]
    ) -> str:
        """LLM을 사용하여 투자 의견 요약을 생성합니다."""
        # 기본 요약 (LLM 미사용 시)
        default_summary = f"{state['ticker']}: {action} (점수: {score:.1f})"
        
        if not self.use_llm:
            return default_summary
        
        llm = self._get_llm()
        if llm is None:
            return default_summary
        
        try:
            # 분석 정보 수집
            analysis_info = []
            
            if state.get("technical"):
                tech = state["technical"]
                analysis_info.append(
                    f"- 기술적 분석: {tech.signal} (점수: {tech.score:.1f})"
                )
            
            if state.get("fundamental"):
                fund = state["fundamental"]
                analysis_info.append(
                    f"- 펀더멘털 분석: {fund.signal} (점수: {fund.score:.1f})"
                )
                if fund.valuation:
                    analysis_info.append(
                        f"  - PER: {fund.valuation.get('per', 'N/A')}, "
                        f"PBR: {fund.valuation.get('pbr', 'N/A')}"
                    )
            
            if state.get("risk"):
                risk = state["risk"]
                analysis_info.append(
                    f"- 리스크 분석: {risk.risk_level} (점수: {risk.risk_score:.1f})"
                )
                if risk.volatility:
                    analysis_info.append(
                        f"  - 연간 변동성: {risk.volatility.get('annual_volatility', 0)*100:.1f}%"
                    )
            
            if state.get("sentiment"):
                sent = state["sentiment"]
                analysis_info.append(
                    f"- 센티먼트 분석: {sent.overall_sentiment} (점수: {sent.score:.1f})"
                )
            
            prompt = f"""다음은 한국 주식 종목 {state['ticker']}에 대한 퀀트 분석 결과입니다.

분석 결과:
{chr(10).join(analysis_info)}

주요 판단 근거:
{chr(10).join([f'- {r}' for r in reasons[:5]])}

종합 점수: {score:.1f}
추천 액션: {action}

위 분석 결과를 바탕으로, 투자자에게 도움이 되는 간결하고 명확한 투자 의견을 한국어로 2-3문장으로 작성해주세요. 
구체적인 수치를 포함하고, 투자 시 주의할 점도 언급해주세요."""

            from src.llm.base import Message
            response = await llm.chat([Message(role="user", content=prompt)])
            
            return response.content
            
        except Exception as e:
            print(f"LLM 요약 생성 실패: {e}")
            return default_summary

    async def analyze(self, ticker: str) -> InvestmentDecision:
        """종목 분석 실행"""
        initial_state: AnalysisState = {
            "ticker": ticker,
            "technical": None,
            "fundamental": None,
            "risk": None,
            "sentiment": None,
            "final_decision": None,
            "error": None,
        }
        
        result = await self._graph.ainvoke(initial_state)
        decision = result.get("final_decision", {})
        
        return InvestmentDecision(
            ticker=decision.get("ticker", ticker),
            action=decision.get("action", "hold"),
            confidence=decision.get("confidence", 0),
            target_weight=decision.get("target_weight", 0.1),
            stop_loss=decision.get("stop_loss", 0),
            take_profit=decision.get("take_profit", 0),
            summary=decision.get("summary", ""),
            reasons=decision.get("reasons", []),
            analyzed_at=datetime.now(),
        )

    async def batch_analyze(self, tickers: list[str]) -> list[InvestmentDecision]:
        """여러 종목 분석"""
        return [await self.analyze(t) for t in tickers]


async def run_analysis(ticker: str, use_llm: bool = False) -> InvestmentDecision:
    """단일 종목 분석 헬퍼"""
    agent = SupervisorAgent(use_llm=use_llm)
    return await agent.analyze(ticker)
