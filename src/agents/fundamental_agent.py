"""
펀더멘털 분석 에이전트

밸류에이션, 수익성, 성장성, 재무안정성을 분석합니다.
"""

from datetime import datetime, timedelta
from typing import Any, Literal

import numpy as np
import pandas as pd
from pydantic import BaseModel

from src.data.fundamental_data import FundamentalDataCollector
from src.data.market_data import MarketDataCollector


class FundamentalSignal(BaseModel):
    """펀더멘털 분석 시그널"""

    ticker: str
    signal: Literal["strong_buy", "buy", "hold", "sell", "strong_sell"]
    score: float  # -100 ~ +100
    valuation: dict[str, Any]
    profitability: dict[str, Any]
    growth: dict[str, Any]
    stability: dict[str, Any]
    reasons: list[str]
    analyzed_at: datetime


class FundamentalAgent:
    """
    펀더멘털 분석 에이전트

    기업의 가치와 재무 상태를 분석합니다.

    분석 항목:
    - 밸류에이션: PER, PBR 동종업계 비교
    - 수익성: ROE, 영업이익률
    - 성장성: 매출/이익 성장률
    - 재무안정성: 부채비율, 유동비율

    사용 예시:
        agent = FundamentalAgent()
        signal = await agent.analyze("005930")
    """

    def __init__(self) -> None:
        """초기화"""
        self.fundamental_data = FundamentalDataCollector()
        self.market_data = MarketDataCollector()

    async def analyze(
        self,
        ticker: str,
    ) -> FundamentalSignal:
        """
        종목의 펀더멘털 분석을 수행합니다.

        Args:
            ticker: 종목 코드

        Returns:
            FundamentalSignal: 펀더멘털 분석 결과
        """
        # 데이터 조회
        end_date = datetime.now()
        start_date = end_date - timedelta(days=365)

        try:
            # 개별 종목 펀더멘털
            df = self.fundamental_data.get_fundamental(
                ticker,
                start_date.strftime("%Y-%m-%d"),
                end_date.strftime("%Y-%m-%d"),
            )

            # 전체 시장 펀더멘털 (비교용)
            market_fundamental = self.fundamental_data.get_fundamental_by_ticker()

            if len(df) == 0:
                return self._empty_signal(ticker, "펀더멘털 데이터 없음")

            # 분석 수행
            valuation = self._analyze_valuation(df, market_fundamental, ticker)
            profitability = self._analyze_profitability(df)
            growth = self._analyze_growth(df, ticker)
            stability = self._analyze_stability(df)

            # 종합 점수 계산
            score, signal, reasons = self._calculate_score(
                valuation, profitability, growth, stability
            )

            return FundamentalSignal(
                ticker=ticker,
                signal=signal,
                score=score,
                valuation=valuation,
                profitability=profitability,
                growth=growth,
                stability=stability,
                reasons=reasons,
                analyzed_at=datetime.now(),
            )

        except Exception as e:
            return self._empty_signal(ticker, f"분석 실패: {str(e)}")

    def _empty_signal(self, ticker: str, reason: str) -> FundamentalSignal:
        """빈 시그널 반환"""
        return FundamentalSignal(
            ticker=ticker,
            signal="hold",
            score=0,
            valuation={},
            profitability={},
            growth={},
            stability={},
            reasons=[reason],
            analyzed_at=datetime.now(),
        )

    def _analyze_valuation(
        self,
        df: pd.DataFrame,
        market_df: pd.DataFrame,
        ticker: str,
    ) -> dict[str, Any]:
        """밸류에이션 분석"""
        latest = df.iloc[-1]

        per = latest.get("per", 0)
        pbr = latest.get("pbr", 0)
        div_yield = latest.get("div", 0)

        # 시장 평균
        market_per = market_df["per"].median()
        market_pbr = market_df["pbr"].median()

        return {
            "per": per,
            "pbr": pbr,
            "div_yield": div_yield,
            "market_per": market_per,
            "market_pbr": market_pbr,
            "per_discount": (market_per - per) / market_per * 100 if market_per > 0 else 0,
            "pbr_discount": (market_pbr - pbr) / market_pbr * 100 if market_pbr > 0 else 0,
        }

    def _analyze_profitability(self, df: pd.DataFrame) -> dict[str, Any]:
        """수익성 분석"""
        latest = df.iloc[-1]

        eps = latest.get("eps", 0)
        bps = latest.get("bps", 0)

        # ROE 계산 (EPS / BPS * 100)
        roe = (eps / bps * 100) if bps > 0 else 0

        return {
            "eps": eps,
            "bps": bps,
            "roe": roe,
        }

    def _analyze_growth(
        self,
        df: pd.DataFrame,
        ticker: str,
    ) -> dict[str, Any]:
        """성장성 분석"""
        if len(df) < 2:
            return {"eps_growth": None, "bps_growth": None}

        first_eps = df["eps"].iloc[0]
        last_eps = df["eps"].iloc[-1]

        first_bps = df["bps"].iloc[0]
        last_bps = df["bps"].iloc[-1]

        eps_growth = None
        if first_eps > 0 and last_eps > 0:
            years = len(df) / 252  # 대략적인 연도
            if years > 0:
                eps_growth = ((last_eps / first_eps) ** (1 / years) - 1) * 100

        bps_growth = None
        if first_bps > 0 and last_bps > 0:
            years = len(df) / 252
            if years > 0:
                bps_growth = ((last_bps / first_bps) ** (1 / years) - 1) * 100

        return {
            "eps_growth": eps_growth,
            "bps_growth": bps_growth,
        }

    def _analyze_stability(self, df: pd.DataFrame) -> dict[str, Any]:
        """재무안정성 분석"""
        # pykrx에서 직접적인 부채비율 데이터를 제공하지 않음
        # 추후 DART API 연동 시 확장 가능
        return {
            "note": "상세 재무 데이터 필요 (DART API 연동 권장)",
        }

    def _calculate_score(
        self,
        valuation: dict,
        profitability: dict,
        growth: dict,
        stability: dict,
    ) -> tuple[float, str, list[str]]:
        """종합 점수 계산"""
        score = 0
        reasons = []

        # 1. 밸류에이션 점수 (가중치: 30점)
        per = valuation.get("per", 0)
        pbr = valuation.get("pbr", 0)
        per_discount = valuation.get("per_discount", 0)
        pbr_discount = valuation.get("pbr_discount", 0)

        if per > 0:
            if per < 10:
                score += 15
                reasons.append(f"저PER 매력 (PER: {per:.1f})")
            elif per < 15:
                score += 10
                reasons.append(f"적정 PER (PER: {per:.1f})")
            elif per > 30:
                score -= 10
                reasons.append(f"고PER 부담 (PER: {per:.1f})")

        if pbr > 0:
            if pbr < 1:
                score += 15
                reasons.append(f"자산가치 대비 저평가 (PBR: {pbr:.2f})")
            elif pbr < 1.5:
                score += 5
                reasons.append(f"적정 PBR (PBR: {pbr:.2f})")
            elif pbr > 3:
                score -= 10
                reasons.append(f"고PBR 부담 (PBR: {pbr:.2f})")

        # 2. 수익성 점수 (가중치: 30점)
        roe = profitability.get("roe", 0)
        if roe > 20:
            score += 20
            reasons.append(f"높은 ROE ({roe:.1f}%)")
        elif roe > 15:
            score += 15
            reasons.append(f"양호한 ROE ({roe:.1f}%)")
        elif roe > 10:
            score += 10
            reasons.append(f"적정 ROE ({roe:.1f}%)")
        elif roe < 5:
            score -= 10
            reasons.append(f"낮은 ROE ({roe:.1f}%)")

        # 3. 성장성 점수 (가중치: 25점)
        eps_growth = growth.get("eps_growth")
        if eps_growth is not None:
            if eps_growth > 20:
                score += 20
                reasons.append(f"높은 EPS 성장률 ({eps_growth:.1f}%)")
            elif eps_growth > 10:
                score += 10
                reasons.append(f"양호한 EPS 성장률 ({eps_growth:.1f}%)")
            elif eps_growth < 0:
                score -= 10
                reasons.append(f"EPS 역성장 ({eps_growth:.1f}%)")

        # 4. 배당 점수 (가중치: 15점)
        div_yield = valuation.get("div_yield", 0)
        if div_yield > 4:
            score += 15
            reasons.append(f"높은 배당수익률 ({div_yield:.1f}%)")
        elif div_yield > 2:
            score += 10
            reasons.append(f"적정 배당수익률 ({div_yield:.1f}%)")
        elif div_yield > 0:
            score += 5

        # 점수 제한
        score = max(-100, min(100, score))

        # 시그널 결정
        if score >= 50:
            signal = "strong_buy"
        elif score >= 20:
            signal = "buy"
        elif score <= -50:
            signal = "strong_sell"
        elif score <= -20:
            signal = "sell"
        else:
            signal = "hold"

        return score, signal, reasons

    async def batch_analyze(
        self,
        tickers: list[str],
    ) -> list[FundamentalSignal]:
        """
        여러 종목을 일괄 분석합니다.

        Args:
            tickers: 종목 코드 리스트

        Returns:
            list[FundamentalSignal]: 분석 결과 리스트
        """
        results = []
        for ticker in tickers:
            try:
                signal = await self.analyze(ticker)
                results.append(signal)
            except Exception as e:
                print(f"펀더멘털 분석 실패 ({ticker}): {e}")
                results.append(self._empty_signal(ticker, f"분석 실패: {str(e)}"))
        return results
