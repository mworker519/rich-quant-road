"""
포트폴리오 최적화

Mean-Variance 및 리스크 패리티 최적화를 제공합니다.
"""

from datetime import datetime, timedelta
from typing import Literal

import numpy as np
import pandas as pd
from pydantic import BaseModel

from src.data.market_data import MarketDataCollector


class OptimizedPortfolio(BaseModel):
    """최적화된 포트폴리오"""
    tickers: list[str]
    weights: list[float]
    expected_return: float
    volatility: float
    sharpe_ratio: float
    method: str


class PortfolioOptimizer:
    """
    포트폴리오 최적화
    
    Mean-Variance, 리스크 패리티 등 다양한 최적화 기법을 제공합니다.
    """

    def __init__(self) -> None:
        self.market_data = MarketDataCollector()

    def optimize(
        self,
        tickers: list[str],
        method: Literal["mean_variance", "risk_parity", "equal_weight"] = "mean_variance",
        lookback_days: int = 252,
        risk_free_rate: float = 0.03,
    ) -> OptimizedPortfolio:
        """
        포트폴리오를 최적화합니다.
        
        Args:
            tickers: 종목 코드 리스트
            method: 최적화 방법
            lookback_days: 분석 기간
            risk_free_rate: 무위험 이자율
            
        Returns:
            OptimizedPortfolio: 최적화된 포트폴리오
        """
        # 수익률 데이터 수집
        returns_df = self._get_returns(tickers, lookback_days)
        
        if len(returns_df) < 30 or len(returns_df.columns) < 2:
            # 데이터 부족 시 동일 가중
            n = len(tickers)
            return OptimizedPortfolio(
                tickers=tickers,
                weights=[1/n] * n,
                expected_return=0,
                volatility=0,
                sharpe_ratio=0,
                method="equal_weight",
            )
        
        if method == "mean_variance":
            return self._mean_variance(returns_df, tickers, risk_free_rate)
        elif method == "risk_parity":
            return self._risk_parity(returns_df, tickers)
        else:
            n = len(tickers)
            weights = [1/n] * n
            return self._calc_portfolio_stats(returns_df, tickers, weights, risk_free_rate, "equal_weight")

    def _get_returns(self, tickers: list[str], days: int) -> pd.DataFrame:
        """수익률 데이터 수집"""
        end = datetime.now()
        start = end - timedelta(days=days + 30)
        
        returns = {}
        for ticker in tickers:
            try:
                df = self.market_data.get_ohlcv(ticker, start.strftime("%Y-%m-%d"))
                ret = df["close"].pct_change().dropna()
                returns[ticker] = ret
            except:
                continue
        
        if not returns:
            return pd.DataFrame()
        
        return pd.DataFrame(returns).dropna()

    def _mean_variance(
        self,
        returns: pd.DataFrame,
        tickers: list[str],
        rf: float,
    ) -> OptimizedPortfolio:
        """Mean-Variance 최적화 (최대 샤프 비율)"""
        n = len(returns.columns)
        
        # 수익률 통계
        mean_returns = returns.mean() * 252
        cov_matrix = returns.cov() * 252
        
        # 시뮬레이션으로 최적 포트폴리오 탐색
        best_sharpe = -np.inf
        best_weights = np.array([1/n] * n)
        
        np.random.seed(42)
        for _ in range(10000):
            weights = np.random.random(n)
            weights /= weights.sum()
            
            port_return = np.dot(weights, mean_returns)
            port_vol = np.sqrt(np.dot(weights.T, np.dot(cov_matrix, weights)))
            sharpe = (port_return - rf) / port_vol if port_vol > 0 else 0
            
            if sharpe > best_sharpe:
                best_sharpe = sharpe
                best_weights = weights
        
        tickers_list = list(returns.columns)
        return self._calc_portfolio_stats(returns, tickers_list, best_weights.tolist(), rf, "mean_variance")

    def _risk_parity(
        self,
        returns: pd.DataFrame,
        tickers: list[str],
    ) -> OptimizedPortfolio:
        """리스크 패리티 최적화"""
        cov_matrix = returns.cov() * 252
        n = len(returns.columns)
        
        # 역분산 가중
        inv_vol = 1 / np.sqrt(np.diag(cov_matrix))
        weights = inv_vol / inv_vol.sum()
        
        tickers_list = list(returns.columns)
        return self._calc_portfolio_stats(returns, tickers_list, weights.tolist(), 0.03, "risk_parity")

    def _calc_portfolio_stats(
        self,
        returns: pd.DataFrame,
        tickers: list[str],
        weights: list[float],
        rf: float,
        method: str,
    ) -> OptimizedPortfolio:
        """포트폴리오 통계 계산"""
        weights_arr = np.array(weights)
        mean_returns = returns.mean() * 252
        cov_matrix = returns.cov() * 252
        
        exp_return = float(np.dot(weights_arr, mean_returns))
        volatility = float(np.sqrt(np.dot(weights_arr.T, np.dot(cov_matrix, weights_arr))))
        sharpe = (exp_return - rf) / volatility if volatility > 0 else 0
        
        return OptimizedPortfolio(
            tickers=tickers,
            weights=weights,
            expected_return=exp_return * 100,
            volatility=volatility * 100,
            sharpe_ratio=sharpe,
            method=method,
        )

    def suggest_rebalance(
        self,
        current_holdings: dict[str, float],
        target_weights: dict[str, float],
        total_value: float,
        threshold: float = 0.05,
    ) -> dict[str, dict]:
        """
        리밸런싱 제안
        
        Args:
            current_holdings: 현재 보유 {ticker: value}
            target_weights: 목표 비중 {ticker: weight}
            total_value: 전체 자산 가치
            threshold: 리밸런싱 임계값
            
        Returns:
            dict: 매수/매도 제안
        """
        suggestions = {}
        
        for ticker, target_weight in target_weights.items():
            current_value = current_holdings.get(ticker, 0)
            current_weight = current_value / total_value if total_value > 0 else 0
            target_value = total_value * target_weight
            
            diff = target_weight - current_weight
            if abs(diff) > threshold:
                action = "buy" if diff > 0 else "sell"
                amount = abs(target_value - current_value)
                suggestions[ticker] = {
                    "action": action,
                    "current_weight": current_weight,
                    "target_weight": target_weight,
                    "amount": amount,
                }
        
        return suggestions
