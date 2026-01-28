"""
에이전트 테스트
"""

import pytest
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch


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


class TestSentimentAgent:
    """센티먼트 분석 에이전트 테스트"""

    @pytest.mark.asyncio
    async def test_analyze(self):
        """센티먼트 분석 테스트"""
        from src.agents.sentiment_agent import SentimentAgent
        
        agent = SentimentAgent(use_llm=False)
        signal = await agent.analyze("005930")
        
        assert signal.ticker == "005930"
        assert signal.signal in ["strong_buy", "buy", "hold", "sell", "strong_sell"]

    @pytest.mark.asyncio
    async def test_analyze_with_mock_llm(self):
        """LLM 기반 뉴스 분석 테스트 (Mock)"""
        from src.agents.sentiment_agent import SentimentAgent
        
        with patch('src.agents.sentiment_agent.SentimentAgent._get_llm') as mock_get_llm:
            mock_llm = AsyncMock()
            mock_llm.chat = AsyncMock(return_value=MagicMock(
                content='{"score": 25, "sentiment": "positive", "summary": "긍정적인 뉴스"}'
            ))
            mock_get_llm.return_value = mock_llm
            
            agent = SentimentAgent(use_llm=True)
            agent._llm = mock_llm
            
            signal = await agent.analyze("005930")
            
            assert signal.ticker == "005930"


class TestRiskAgent:
    """리스크 분석 에이전트 테스트"""

    @pytest.mark.asyncio
    async def test_analyze(self):
        """리스크 분석 테스트"""
        from src.agents.risk_agent import RiskAgent
        
        agent = RiskAgent()
        signal = await agent.analyze("005930")
        
        assert signal.ticker == "005930"
        assert signal.risk_level in ["low", "medium", "high", "very_high"]


class TestSupervisorAgent:
    """Supervisor 에이전트 테스트"""

    @pytest.mark.asyncio
    async def test_workflow(self):
        """멀티에이전트 워크플로우 테스트"""
        from src.agents.supervisor import SupervisorAgent
        
        agent = SupervisorAgent(use_llm=False)
        decision = await agent.analyze("005930")
        
        assert decision.ticker == "005930"
        assert decision.action in ["strong_buy", "buy", "hold", "sell", "strong_sell"]
        assert 0 <= decision.confidence <= 1
        assert isinstance(decision.reasons, list)

    @pytest.mark.asyncio
    async def test_workflow_with_mock_llm(self):
        """LLM 통합 워크플로우 테스트 (Mock)"""
        from src.agents.supervisor import SupervisorAgent
        
        with patch('src.agents.supervisor.SupervisorAgent._get_llm') as mock_get_llm:
            mock_llm = AsyncMock()
            mock_llm.chat = AsyncMock(return_value=MagicMock(
                content="삼성전자는 기술적/펀더멘털 분석 결과 매수를 권장합니다."
            ))
            mock_get_llm.return_value = mock_llm
            
            agent = SupervisorAgent(use_llm=True)
            agent._llm = mock_llm
            
            decision = await agent.analyze("005930")
            
            assert decision.ticker == "005930"
            assert isinstance(decision.summary, str)

