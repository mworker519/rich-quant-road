"""
대시보드 통합 테스트
"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from datetime import datetime


class TestPortfolioPage:
    """포트폴리오 현황 페이지 테스트"""

    @pytest.mark.asyncio
    async def test_get_balance_structure(self):
        """잔고 조회 구조 테스트"""
        from src.data.broker_api import AccountBalance, BalanceItem
        
        # 구조 확인
        balance = AccountBalance(
            cash=10000000,
            total_eval=50000000,
            total_profit_loss=5000000,
            profit_loss_rate=10.0,
            holdings=[
                BalanceItem(
                    ticker="005930",
                    name="삼성전자",
                    quantity=100,
                    avg_price=70000,
                    current_price=75000,
                    eval_amount=7500000,
                    profit_loss=500000,
                    profit_loss_rate=7.14,
                )
            ]
        )
        
        assert balance.cash == 10000000
        assert len(balance.holdings) == 1
        assert balance.holdings[0].ticker == "005930"


class TestAnalysisPage:
    """종목 분석 페이지 테스트"""

    @pytest.mark.asyncio
    async def test_supervisor_agent_analysis(self):
        """SupervisorAgent 분석 테스트"""
        from src.agents.supervisor import SupervisorAgent
        
        agent = SupervisorAgent(use_llm=False)
        decision = await agent.analyze("005930")
        
        assert decision.ticker == "005930"
        assert decision.action in ["strong_buy", "buy", "hold", "sell", "strong_sell"]
        assert 0 <= decision.confidence <= 1
        assert isinstance(decision.reasons, list)

    @pytest.mark.asyncio
    async def test_supervisor_agent_with_mock_llm(self):
        """SupervisorAgent LLM 통합 테스트 (Mock)"""
        from src.agents.supervisor import SupervisorAgent
        
        with patch('src.agents.supervisor.SupervisorAgent._get_llm') as mock_get_llm:
            mock_llm = AsyncMock()
            mock_llm.chat = AsyncMock(return_value=MagicMock(
                content="삼성전자는 현재 기술적으로 매수 신호를 보이고 있습니다."
            ))
            mock_get_llm.return_value = mock_llm
            
            agent = SupervisorAgent(use_llm=True)
            agent._llm = mock_llm
            
            # LLM 호출이 포함된 분석
            decision = await agent.analyze("005930")
            
            assert decision.ticker == "005930"


class TestScreeningPage:
    """팩터 스크리닝 페이지 테스트"""

    def test_factor_strategy_initialization(self):
        """FactorStrategy 초기화 테스트"""
        from src.strategy.factor_strategy import FactorStrategy
        
        strategy = FactorStrategy()
        
        assert strategy.weights["value"] == 0.3
        assert strategy.weights["momentum"] == 0.3
        assert strategy.weights["quality"] == 0.25
        assert strategy.weights["size"] == 0.15

    def test_custom_weights(self):
        """커스텀 가중치 테스트"""
        from src.strategy.factor_strategy import FactorStrategy
        
        weights = {
            "value": 0.5,
            "momentum": 0.2,
            "quality": 0.2,
            "size": 0.1,
        }
        strategy = FactorStrategy(weights=weights)
        
        assert strategy.weights["value"] == 0.5


class TestBacktestPage:
    """백테스팅 페이지 테스트"""

    def test_backtester_initialization(self):
        """Backtester 초기화 테스트"""
        from src.strategy.backtester import Backtester
        
        backtester = Backtester(initial_capital=100_000_000)
        
        assert backtester.initial_capital == 100_000_000

    def test_backtest_result_structure(self):
        """백테스트 결과 구조 테스트"""
        from src.strategy.backtester import BacktestResult
        
        result = BacktestResult(
            start_date="2024-01-01",
            end_date="2024-12-31",
            initial_capital=100_000_000,
            final_value=130_000_000,
            total_return=30.0,
            cagr=30.0,
            sharpe_ratio=1.5,
            mdd=-10.0,
            win_rate=0.6,
            total_trades=50,
            benchmark_return=20.0,
        )
        
        assert result.total_return == 30.0
        assert result.benchmark_return == 20.0
