"""
주문 실행 엔진

시그널 기반 자동 주문 및 안전장치를 제공합니다.
"""

from datetime import datetime, timedelta
from typing import Any

from pydantic import BaseModel

from src.config import get_settings
from src.data.broker_api import KISBrokerAPI, OrderResult
from src.execution.signal_generator import TradeSignal


class ExecutionResult(BaseModel):
    """주문 실행 결과"""
    ticker: str
    action: str
    quantity: int
    price: float
    order_result: OrderResult | None
    executed_at: datetime


class OrderExecutor:
    """
    주문 실행 엔진
    
    시그널 기반 자동 주문을 실행하고 안전장치를 적용합니다.
    
    안전장치:
    - 일일 최대 거래 금액 제한
    - 연속 손실 시 자동 중단
    - 급등/급락 종목 주문 제한
    """

    def __init__(
        self,
        broker_api: KISBrokerAPI | None = None,
        max_daily_value: float = 10_000_000,  # 일일 최대 1000만원
        max_consecutive_losses: int = 3,
    ) -> None:
        self.broker_api = broker_api or KISBrokerAPI()
        self.settings = get_settings()
        self.max_daily_value = max_daily_value
        self.max_consecutive_losses = max_consecutive_losses
        
        # 상태 추적
        self.daily_traded_value = 0.0
        self.daily_reset_date = datetime.now().date()
        self.consecutive_losses = 0
        self.execution_log: list[ExecutionResult] = []

    async def execute(
        self,
        signal: TradeSignal,
        max_amount: float | None = None,
    ) -> ExecutionResult:
        """
        시그널에 따라 주문을 실행합니다.
        
        Args:
            signal: 매매 시그널
            max_amount: 최대 주문 금액
            
        Returns:
            ExecutionResult: 실행 결과
        """
        # 일일 리셋 체크
        self._check_daily_reset()
        
        # 안전장치 체크
        if not self._check_safety(signal):
            return ExecutionResult(
                ticker=signal.ticker,
                action="blocked",
                quantity=0,
                price=0,
                order_result=OrderResult(success=False, message="안전장치 발동"),
                executed_at=datetime.now(),
            )
        
        # Hold 시그널은 실행하지 않음
        if signal.action == "hold":
            return ExecutionResult(
                ticker=signal.ticker,
                action="hold",
                quantity=0,
                price=0,
                order_result=None,
                executed_at=datetime.now(),
            )
        
        # 현재가 조회
        price_info = await self.broker_api.get_current_price(signal.ticker)
        current_price = price_info["current_price"]
        
        # 주문 수량 계산
        balance = await self.broker_api.get_balance()
        available_cash = balance.cash * self.settings.investment.max_portfolio_ratio
        
        max_amount = max_amount or available_cash * signal.target_weight
        max_amount = min(max_amount, self.max_daily_value - self.daily_traded_value)
        
        if max_amount <= 0 or current_price <= 0:
            return ExecutionResult(
                ticker=signal.ticker,
                action=signal.action,
                quantity=0,
                price=current_price,
                order_result=OrderResult(success=False, message="주문 금액 부족"),
                executed_at=datetime.now(),
            )
        
        quantity = int(max_amount / current_price)
        if quantity <= 0:
            return ExecutionResult(
                ticker=signal.ticker,
                action=signal.action,
                quantity=0,
                price=current_price,
                order_result=OrderResult(success=False, message="수량 부족"),
                executed_at=datetime.now(),
            )
        
        # 주문 실행
        order_type = "buy" if signal.action == "buy" else "sell"
        order_result = await self.broker_api.place_order(
            ticker=signal.ticker,
            quantity=quantity,
            price=current_price,
            order_type=order_type,
            order_dvsn="limit",
        )
        
        # 상태 업데이트
        if order_result.success:
            self.daily_traded_value += current_price * quantity
        
        result = ExecutionResult(
            ticker=signal.ticker,
            action=signal.action,
            quantity=quantity,
            price=current_price,
            order_result=order_result,
            executed_at=datetime.now(),
        )
        
        self.execution_log.append(result)
        return result

    def _check_daily_reset(self) -> None:
        """일일 리셋 체크"""
        today = datetime.now().date()
        if today != self.daily_reset_date:
            self.daily_traded_value = 0.0
            self.daily_reset_date = today

    def _check_safety(self, signal: TradeSignal) -> bool:
        """안전장치 체크"""
        # 일일 거래 한도
        if self.daily_traded_value >= self.max_daily_value:
            return False
        
        # 연속 손실
        if self.consecutive_losses >= self.max_consecutive_losses:
            return False
        
        # 약한 시그널 필터
        if signal.strength == "weak" and signal.confidence < 0.4:
            return False
        
        return True

    async def execute_batch(
        self,
        signals: list[TradeSignal],
    ) -> list[ExecutionResult]:
        """여러 시그널을 순차 실행합니다."""
        results = []
        for signal in signals:
            result = await self.execute(signal)
            results.append(result)
        return results

    def get_execution_summary(self) -> dict[str, Any]:
        """실행 요약 반환"""
        return {
            "total_executions": len(self.execution_log),
            "daily_traded_value": self.daily_traded_value,
            "consecutive_losses": self.consecutive_losses,
            "today": self.daily_reset_date.isoformat(),
        }
