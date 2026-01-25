"""
백테스팅 엔진

Backtrader 기반으로 전략 성과를 테스트합니다.
"""

from datetime import datetime
from typing import Any

import pandas as pd
from pydantic import BaseModel

from src.data.market_data import MarketDataCollector


class BacktestResult(BaseModel):
    """백테스트 결과"""
    start_date: str
    end_date: str
    initial_capital: float
    final_value: float
    total_return: float
    cagr: float
    sharpe_ratio: float
    mdd: float
    win_rate: float
    total_trades: int
    benchmark_return: float


class Backtester:
    """
    백테스팅 엔진
    
    Backtrader를 활용하여 전략 성과를 테스트합니다.
    """

    def __init__(self, initial_capital: float = 100_000_000) -> None:
        self.initial_capital = initial_capital
        self.market_data = MarketDataCollector()

    def run(
        self,
        tickers: list[str],
        weights: list[float],
        start_date: str,
        end_date: str,
        rebalance_freq: str = "M",  # M: 월간, Q: 분기
    ) -> BacktestResult:
        """
        백테스트를 실행합니다.
        
        Args:
            tickers: 종목 코드 리스트
            weights: 종목별 비중
            start_date: 시작일
            end_date: 종료일
            rebalance_freq: 리밸런싱 주기
            
        Returns:
            BacktestResult: 백테스트 결과
        """
        # 데이터 수집
        portfolio_returns = self._calc_portfolio_returns(
            tickers, weights, start_date, end_date
        )
        
        # 벤치마크 (KOSPI)
        benchmark = self.market_data.get_index_ohlcv("KOSPI", start_date, end_date)
        benchmark_ret = benchmark["close"].pct_change().dropna()
        
        # 성과 지표 계산
        cumulative = (1 + portfolio_returns).cumprod()
        final_value = self.initial_capital * cumulative.iloc[-1]
        total_return = (final_value / self.initial_capital - 1) * 100
        
        # CAGR
        years = len(portfolio_returns) / 252
        cagr = ((final_value / self.initial_capital) ** (1/years) - 1) * 100 if years > 0 else 0
        
        # Sharpe Ratio (무위험 이자율 3% 가정)
        rf = 0.03 / 252
        excess_ret = portfolio_returns - rf
        sharpe = (excess_ret.mean() / excess_ret.std()) * (252 ** 0.5) if excess_ret.std() > 0 else 0
        
        # MDD
        cummax = cumulative.cummax()
        drawdown = (cumulative - cummax) / cummax
        mdd = drawdown.min() * 100
        
        # 벤치마크 수익률
        bench_cum = (1 + benchmark_ret).cumprod()
        bench_return = (bench_cum.iloc[-1] - 1) * 100 if len(bench_cum) > 0 else 0
        
        return BacktestResult(
            start_date=start_date,
            end_date=end_date,
            initial_capital=self.initial_capital,
            final_value=final_value,
            total_return=total_return,
            cagr=cagr,
            sharpe_ratio=sharpe,
            mdd=mdd,
            win_rate=0,  # TODO: 거래 기반 계산
            total_trades=0,
            benchmark_return=bench_return,
        )

    def _calc_portfolio_returns(
        self,
        tickers: list[str],
        weights: list[float],
        start_date: str,
        end_date: str,
    ) -> pd.Series:
        """포트폴리오 수익률 계산"""
        returns_list = []
        
        for ticker in tickers:
            try:
                df = self.market_data.get_ohlcv(ticker, start_date, end_date)
                ret = df["close"].pct_change().dropna()
                returns_list.append(ret)
            except:
                continue
        
        if not returns_list:
            return pd.Series(dtype=float)
        
        # 수익률 데이터프레임 생성
        returns_df = pd.concat(returns_list, axis=1)
        returns_df.columns = tickers[:len(returns_list)]
        
        # 가중 평균 수익률
        weights_arr = weights[:len(returns_list)]
        weights_arr = [w / sum(weights_arr) for w in weights_arr]
        
        portfolio_ret = (returns_df * weights_arr).sum(axis=1)
        return portfolio_ret.fillna(0)
