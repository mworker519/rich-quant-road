"""
전략 테스트
"""

import pytest
import pandas as pd


class TestFactorStrategy:
    """팩터 전략 테스트"""

    def test_calculate_scores(self):
        """팩터 점수 계산 테스트"""
        from src.strategy.factor_strategy import FactorStrategy
        
        strategy = FactorStrategy()
        scores = strategy.calculate_scores(market="KOSPI", top_n=10)
        
        assert isinstance(scores, list)
        if len(scores) > 0:
            assert scores[0].rank == 1


class TestBacktester:
    """백테스터 테스트"""

    def test_run(self):
        """백테스트 실행 테스트"""
        from src.strategy.backtester import Backtester
        
        backtester = Backtester(initial_capital=100_000_000)
        result = backtester.run(
            tickers=["005930", "000660"],
            weights=[0.5, 0.5],
            start_date="2024-01-01",
            end_date="2024-06-30",
        )
        
        assert result.initial_capital == 100_000_000
        assert result.final_value > 0


class TestPortfolioOptimizer:
    """포트폴리오 최적화 테스트"""

    def test_optimize(self):
        """최적화 테스트"""
        from src.strategy.portfolio import PortfolioOptimizer
        
        optimizer = PortfolioOptimizer()
        result = optimizer.optimize(
            tickers=["005930", "000660", "035420"],
            method="equal_weight",
        )
        
        assert len(result.tickers) == 3
        assert abs(sum(result.weights) - 1.0) < 0.01
