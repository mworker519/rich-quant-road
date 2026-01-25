"""
에이전트 테스트
"""

import pytest
from datetime import datetime


class TestTechnicalAgent:
    """기술적 분석 에이전트 테스트"""

    @pytest.mark.asyncio
    async def test_analyze(self):
        """기술적 분석 테스트"""
        from src.agents.technical_agent import TechnicalAgent
        
        agent = TechnicalAgent()
        signal = await agent.analyze("005930")
        
        assert signal.ticker == "005930"
        assert signal.signal in ["strong_buy", "buy", "hold", "sell", "strong_sell"]
        assert -100 <= signal.score <= 100


class TestFundamentalAgent:
    """펀더멘털 분석 에이전트 테스트"""

    @pytest.mark.asyncio
    async def test_analyze(self):
        """펀더멘털 분석 테스트"""
        from src.agents.fundamental_agent import FundamentalAgent
        
        agent = FundamentalAgent()
        signal = await agent.analyze("005930")
        
        assert signal.ticker == "005930"
        assert signal.signal in ["strong_buy", "buy", "hold", "sell", "strong_sell"]


class TestSupervisorAgent:
    """Supervisor 에이전트 테스트"""

    @pytest.mark.asyncio
    async def test_workflow(self):
        """멀티에이전트 워크플로우 테스트"""
        from src.agents.supervisor import SupervisorAgent
        
        agent = SupervisorAgent()
        decision = await agent.analyze("005930")
        
        assert decision.ticker == "005930"
        assert decision.action in ["strong_buy", "buy", "hold", "sell", "strong_sell"]
        assert 0 <= decision.confidence <= 1
        assert isinstance(decision.reasons, list)
