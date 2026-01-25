"""
시그널 생성기

에이전트 분석 결과를 매매 시그널로 변환합니다.
"""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel

from src.agents.supervisor import InvestmentDecision


class TradeSignal(BaseModel):
    """매매 시그널"""
    ticker: str
    action: Literal["buy", "sell", "hold"]
    strength: Literal["strong", "moderate", "weak"]
    target_weight: float
    target_price: float | None
    stop_loss: float
    take_profit: float
    confidence: float
    reasons: list[str]
    generated_at: datetime


class SignalGenerator:
    """
    매매 시그널 생성기
    
    에이전트의 투자 판단을 구체적인 매매 시그널로 변환합니다.
    """

    def __init__(self, min_confidence: float = 0.3) -> None:
        """
        Args:
            min_confidence: 시그널 생성 최소 신뢰도
        """
        self.min_confidence = min_confidence

    def generate(
        self,
        decision: InvestmentDecision,
        current_price: float | None = None,
    ) -> TradeSignal:
        """
        투자 판단을 매매 시그널로 변환합니다.
        
        Args:
            decision: 투자 판단
            current_price: 현재가 (없으면 None)
            
        Returns:
            TradeSignal: 매매 시그널
        """
        # 액션 변환
        if decision.action in ("strong_buy", "buy"):
            action = "buy"
        elif decision.action in ("strong_sell", "sell"):
            action = "sell"
        else:
            action = "hold"
        
        # 강도
        if decision.action in ("strong_buy", "strong_sell"):
            strength = "strong"
        elif decision.confidence >= 0.5:
            strength = "moderate"
        else:
            strength = "weak"
        
        # 신뢰도 체크
        if decision.confidence < self.min_confidence:
            action = "hold"
            strength = "weak"
        
        return TradeSignal(
            ticker=decision.ticker,
            action=action,
            strength=strength,
            target_weight=decision.target_weight,
            target_price=current_price,
            stop_loss=decision.stop_loss,
            take_profit=decision.take_profit,
            confidence=decision.confidence,
            reasons=decision.reasons,
            generated_at=datetime.now(),
        )

    def generate_batch(
        self,
        decisions: list[InvestmentDecision],
        prices: dict[str, float] | None = None,
    ) -> list[TradeSignal]:
        """
        여러 투자 판단을 시그널로 변환합니다.
        
        Args:
            decisions: 투자 판단 리스트
            prices: 종목별 현재가 {ticker: price}
            
        Returns:
            list[TradeSignal]: 시그널 리스트
        """
        prices = prices or {}
        return [
            self.generate(d, prices.get(d.ticker))
            for d in decisions
        ]

    def filter_signals(
        self,
        signals: list[TradeSignal],
        action: Literal["buy", "sell", "all"] = "all",
        min_strength: Literal["strong", "moderate", "weak"] = "weak",
    ) -> list[TradeSignal]:
        """
        시그널을 필터링합니다.
        
        Args:
            signals: 시그널 리스트
            action: 필터링할 액션
            min_strength: 최소 강도
            
        Returns:
            list[TradeSignal]: 필터링된 시그널
        """
        strength_order = {"strong": 3, "moderate": 2, "weak": 1}
        min_strength_val = strength_order[min_strength]
        
        filtered = []
        for signal in signals:
            if action != "all" and signal.action != action:
                continue
            if strength_order[signal.strength] < min_strength_val:
                continue
            filtered.append(signal)
        
        return sorted(filtered, key=lambda s: s.confidence, reverse=True)
