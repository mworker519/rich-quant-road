"""
팩터 투자 전략

멀티팩터 스코어링으로 종목을 선정합니다.
"""

from datetime import datetime
from typing import Literal

import numpy as np
import pandas as pd
from pydantic import BaseModel

from src.data.fundamental_data import FundamentalDataCollector
from src.data.market_data import MarketDataCollector


class FactorScore(BaseModel):
    """팩터 점수"""
    ticker: str
    name: str
    value_score: float
    momentum_score: float
    quality_score: float
    size_score: float
    total_score: float
    rank: int


class FactorStrategy:
    """
    팩터 투자 전략
    
    구현 팩터:
    - Value: 저PER, 저PBR
    - Momentum: 3개월/6개월 수익률
    - Quality: 높은 ROE
    - Size: 시가총액 (소형주 프리미엄)
    """

    def __init__(
        self,
        weights: dict[str, float] | None = None,
    ) -> None:
        self.market_data = MarketDataCollector()
        self.fundamental_data = FundamentalDataCollector()
        self.weights = weights or {
            "value": 0.3,
            "momentum": 0.3,
            "quality": 0.25,
            "size": 0.15,
        }

    def calculate_scores(
        self,
        market: Literal["KOSPI", "KOSDAQ", "ALL"] = "ALL",
        top_n: int = 50,
    ) -> list[FactorScore]:
        """
        전체 종목의 팩터 점수를 계산합니다.
        
        Args:
            market: 시장 구분
            top_n: 상위 N개 종목 반환
            
        Returns:
            list[FactorScore]: 팩터 점수 리스트
        """
        # 데이터 수집
        fund_df = self.fundamental_data.get_fundamental_by_ticker(market=market)
        cap_df = self.market_data.get_market_cap_by_ticker(market=market)
        
        # 데이터 병합
        df = fund_df.join(cap_df[["market_cap"]], how="inner")
        df = df.dropna(subset=["per", "pbr", "market_cap"])
        
        # 이상치 제거
        df = df[(df["per"] > 0) & (df["per"] < 100)]
        df = df[(df["pbr"] > 0) & (df["pbr"] < 10)]
        
        if len(df) < 10:
            return []
        
        # 팩터별 Z-Score 계산
        df["value_score"] = self._calc_value_score(df)
        df["momentum_score"] = self._calc_momentum_score(df)
        df["quality_score"] = self._calc_quality_score(df)
        df["size_score"] = self._calc_size_score(df)
        
        # 종합 점수
        df["total_score"] = (
            df["value_score"] * self.weights["value"] +
            df["momentum_score"] * self.weights["momentum"] +
            df["quality_score"] * self.weights["quality"] +
            df["size_score"] * self.weights["size"]
        )
        
        # 순위 및 정렬
        df = df.sort_values("total_score", ascending=False)
        df["rank"] = range(1, len(df) + 1)
        
        # 종목명 추가
        stocks = self.market_data.get_stock_list(market=market)
        stock_names = dict(zip(stocks["ticker"], stocks["name"]))
        
        results = []
        for ticker in df.head(top_n).index:
            row = df.loc[ticker]
            results.append(FactorScore(
                ticker=ticker,
                name=stock_names.get(ticker, ticker),
                value_score=row["value_score"],
                momentum_score=row["momentum_score"],
                quality_score=row["quality_score"],
                size_score=row["size_score"],
                total_score=row["total_score"],
                rank=int(row["rank"]),
            ))
        
        return results

    def _calc_value_score(self, df: pd.DataFrame) -> pd.Series:
        """Value 팩터: 저PER, 저PBR"""
        # 낮을수록 좋음 -> 역수 Z-Score
        per_z = self._zscore(-df["per"])
        pbr_z = self._zscore(-df["pbr"])
        return (per_z + pbr_z) / 2

    def _calc_momentum_score(self, df: pd.DataFrame) -> pd.Series:
        """Momentum 팩터: 최근 수익률"""
        # 현재는 데이터 부족으로 0 반환
        # TODO: OHLCV 데이터로 3개월/6개월 수익률 계산
        return pd.Series(0, index=df.index)

    def _calc_quality_score(self, df: pd.DataFrame) -> pd.Series:
        """Quality 팩터: ROE"""
        if "eps" in df.columns and "bps" in df.columns:
            roe = df["eps"] / df["bps"].replace(0, np.nan) * 100
            return self._zscore(roe.fillna(0))
        return pd.Series(0, index=df.index)

    def _calc_size_score(self, df: pd.DataFrame) -> pd.Series:
        """Size 팩터: 시가총액 (소형주 프리미엄)"""
        # 작을수록 좋음 -> 역수
        return self._zscore(-np.log(df["market_cap"] + 1))

    @staticmethod
    def _zscore(series: pd.Series) -> pd.Series:
        """Z-Score 계산"""
        mean = series.mean()
        std = series.std()
        if std == 0:
            return pd.Series(0, index=series.index)
        return (series - mean) / std

    def get_portfolio(
        self,
        top_n: int = 20,
        market: Literal["KOSPI", "KOSDAQ", "ALL"] = "ALL",
    ) -> pd.DataFrame:
        """
        팩터 기반 포트폴리오를 구성합니다.
        
        Args:
            top_n: 포트폴리오 종목 수
            market: 시장 구분
            
        Returns:
            DataFrame: 포트폴리오 구성 종목
        """
        scores = self.calculate_scores(market=market, top_n=top_n)
        
        data = [{
            "ticker": s.ticker,
            "name": s.name,
            "total_score": s.total_score,
            "weight": 1 / top_n,  # 동일 가중
        } for s in scores]
        
        return pd.DataFrame(data)
