"""
리스크 관리 에이전트

변동성, VaR, MDD, 포지션 사이징을 분석합니다.
"""

from datetime import datetime, timedelta
from typing import Any, Literal

import numpy as np
import pandas as pd
from pydantic import BaseModel

from src.config import get_settings
from src.data.market_data import MarketDataCollector


class RiskSignal(BaseModel):
    """리스크 분석 시그널"""

    ticker: str
    risk_level: Literal["low", "medium", "high", "very_high"]
    risk_score: float  # 0 ~ 100 (높을수록 위험)
    volatility: dict[str, Any]
    drawdown: dict[str, Any]
    position_sizing: dict[str, Any]
    stop_loss: dict[str, Any]
    reasons: list[str]
    analyzed_at: datetime


class RiskAgent:
    """
    리스크 관리 에이전트

    종목과 포트폴리오의 리스크를 분석하고 관리 방안을 제시합니다.

    분석 항목:
    - 변동성 (표준편차, 베타)
    - VaR (Value at Risk)
    - MDD (최대낙폭)
    - 포지션 사이징 권고
    - 손절/익절 라인 제안

    사용 예시:
        agent = RiskAgent()
        signal = await agent.analyze("005930")
    """

    def __init__(self) -> None:
        """초기화"""
        self.market_data = MarketDataCollector()
        self.settings = get_settings()

    async def analyze(
        self,
        ticker: str,
        lookback_days: int = 252,  # 1년
    ) -> RiskSignal:
        """
        종목의 리스크를 분석합니다.

        Args:
            ticker: 종목 코드
            lookback_days: 분석 기간 (일)

        Returns:
            RiskSignal: 리스크 분석 결과
        """
        end_date = datetime.now()
        start_date = end_date - timedelta(days=lookback_days + 30)

        try:
            # 종목 데이터
            df = self.market_data.get_ohlcv(
                ticker,
                start_date.strftime("%Y-%m-%d"),
                end_date.strftime("%Y-%m-%d"),
            )

            # KOSPI 지수 데이터 (베타 계산용)
            index_df = self.market_data.get_index_ohlcv(
                "KOSPI",
                start_date.strftime("%Y-%m-%d"),
                end_date.strftime("%Y-%m-%d"),
            )

            if len(df) < 60:
                return self._empty_signal(ticker, "데이터 부족")

            # 분석 수행
            volatility = self._analyze_volatility(df, index_df)
            drawdown = self._analyze_drawdown(df)
            position_sizing = self._calculate_position_sizing(volatility, drawdown)
            stop_loss = self._calculate_stop_loss(df, volatility)

            # 리스크 점수 계산
            risk_score, risk_level, reasons = self._calculate_risk_score(
                volatility, drawdown
            )

            return RiskSignal(
                ticker=ticker,
                risk_level=risk_level,
                risk_score=risk_score,
                volatility=volatility,
                drawdown=drawdown,
                position_sizing=position_sizing,
                stop_loss=stop_loss,
                reasons=reasons,
                analyzed_at=datetime.now(),
            )

        except Exception as e:
            return self._empty_signal(ticker, f"분석 실패: {str(e)}")

    def _empty_signal(self, ticker: str, reason: str) -> RiskSignal:
        """빈 시그널 반환"""
        return RiskSignal(
            ticker=ticker,
            risk_level="high",
            risk_score=50,
            volatility={},
            drawdown={},
            position_sizing={},
            stop_loss={},
            reasons=[reason],
            analyzed_at=datetime.now(),
        )

    def _analyze_volatility(
        self,
        df: pd.DataFrame,
        index_df: pd.DataFrame,
    ) -> dict[str, Any]:
        """변동성 분석"""
        # 일별 수익률
        returns = df["close"].pct_change().dropna()

        # 일별 변동성 (표준편차)
        daily_vol = returns.std()
        # 연간화
        annual_vol = daily_vol * np.sqrt(252)

        # 20일 변동성 (단기)
        short_vol = returns.tail(20).std() * np.sqrt(252)

        # VaR 계산 (95% 신뢰수준)
        var_95 = np.percentile(returns, 5)  # 하위 5%
        var_99 = np.percentile(returns, 1)  # 하위 1%

        # 베타 계산
        beta = None
        if len(index_df) > 0:
            index_returns = index_df["close"].pct_change().dropna()

            # 날짜 정렬 및 매칭
            common_dates = returns.index.intersection(index_returns.index)
            if len(common_dates) > 30:
                stock_ret = returns.loc[common_dates]
                market_ret = index_returns.loc[common_dates]

                covariance = np.cov(stock_ret, market_ret)[0, 1]
                market_variance = market_ret.var()
                if market_variance > 0:
                    beta = covariance / market_variance

        return {
            "daily_volatility": daily_vol,
            "annual_volatility": annual_vol,
            "short_term_volatility": short_vol,
            "var_95": var_95,
            "var_99": var_99,
            "beta": beta,
            "volatility_trend": "increasing" if short_vol > annual_vol else "decreasing",
        }

    def _analyze_drawdown(self, df: pd.DataFrame) -> dict[str, Any]:
        """낙폭 분석"""
        close = df["close"]

        # 누적 최고점
        cummax = close.cummax()

        # 낙폭
        drawdown = (close - cummax) / cummax

        # 최대 낙폭 (MDD)
        mdd = drawdown.min()

        # 현재 낙폭
        current_dd = drawdown.iloc[-1]

        # MDD 발생일
        mdd_date = drawdown.idxmin()

        # 회복 여부
        is_recovered = current_dd > mdd * 0.5

        return {
            "mdd": mdd,
            "mdd_percent": mdd * 100,
            "mdd_date": str(mdd_date),
            "current_drawdown": current_dd,
            "current_drawdown_percent": current_dd * 100,
            "is_recovered": is_recovered,
        }

    def _calculate_position_sizing(
        self,
        volatility: dict,
        drawdown: dict,
    ) -> dict[str, Any]:
        """포지션 사이징 권고"""
        max_position = self.settings.investment.max_position_ratio

        annual_vol = volatility.get("annual_volatility", 0.3)
        mdd = abs(drawdown.get("mdd", -0.2))

        # 변동성 기반 조정
        # 변동성이 30% 이상이면 비중 축소
        vol_factor = min(1.0, 0.3 / annual_vol) if annual_vol > 0 else 1.0

        # MDD 기반 조정
        # MDD가 30% 이상이면 비중 축소
        mdd_factor = min(1.0, 0.3 / mdd) if mdd > 0 else 1.0

        # 권장 비중
        recommended_ratio = max_position * vol_factor * mdd_factor
        recommended_ratio = max(0.01, min(max_position, recommended_ratio))

        # 켈리 비율 (단순화 버전)
        # f = (예상수익률 / 변동성^2) - 간단한 근사
        kelly_fraction = min(0.2, 0.1 / (annual_vol ** 2)) if annual_vol > 0 else 0.1

        return {
            "max_position_ratio": max_position,
            "recommended_ratio": recommended_ratio,
            "volatility_factor": vol_factor,
            "mdd_factor": mdd_factor,
            "kelly_fraction": kelly_fraction,
        }

    def _calculate_stop_loss(
        self,
        df: pd.DataFrame,
        volatility: dict,
    ) -> dict[str, Any]:
        """손절/익절 라인 계산"""
        current_price = df["close"].iloc[-1]
        atr = df["high"].tail(14).values - df["low"].tail(14).values
        avg_atr = atr.mean()

        # ATR 기반 손절
        atr_stop = current_price - (avg_atr * 2)
        atr_stop_pct = (atr_stop - current_price) / current_price

        # 고정 비율 손절
        fixed_stop_pct = self.settings.investment.stop_loss_stock  # -7%
        fixed_stop = current_price * (1 + fixed_stop_pct)

        # 최근 저점 기반
        recent_low = df["low"].tail(20).min()
        swing_stop = recent_low * 0.98  # 최근 저점 2% 하회

        # 익절 라인 (손절의 2~3배)
        take_profit_1 = current_price * (1 + abs(fixed_stop_pct) * 2)
        take_profit_2 = current_price * (1 + abs(fixed_stop_pct) * 3)

        return {
            "current_price": current_price,
            "atr_stop": atr_stop,
            "atr_stop_pct": atr_stop_pct * 100,
            "fixed_stop": fixed_stop,
            "fixed_stop_pct": fixed_stop_pct * 100,
            "swing_stop": swing_stop,
            "take_profit_1": take_profit_1,
            "take_profit_2": take_profit_2,
            "risk_reward_ratio": 2.0,
        }

    def _calculate_risk_score(
        self,
        volatility: dict,
        drawdown: dict,
    ) -> tuple[float, str, list[str]]:
        """리스크 점수 계산"""
        score = 0
        reasons = []

        # 1. 변동성 점수 (0~40점)
        annual_vol = volatility.get("annual_volatility", 0.3)
        if annual_vol > 0.5:
            score += 40
            reasons.append(f"매우 높은 변동성 (연간 {annual_vol*100:.1f}%)")
        elif annual_vol > 0.4:
            score += 30
            reasons.append(f"높은 변동성 (연간 {annual_vol*100:.1f}%)")
        elif annual_vol > 0.3:
            score += 20
            reasons.append(f"보통 변동성 (연간 {annual_vol*100:.1f}%)")
        else:
            score += 10
            reasons.append(f"낮은 변동성 (연간 {annual_vol*100:.1f}%)")

        # 2. MDD 점수 (0~30점)
        mdd = abs(drawdown.get("mdd", -0.2))
        if mdd > 0.4:
            score += 30
            reasons.append(f"매우 큰 MDD ({mdd*100:.1f}%)")
        elif mdd > 0.3:
            score += 20
            reasons.append(f"큰 MDD ({mdd*100:.1f}%)")
        elif mdd > 0.2:
            score += 15
            reasons.append(f"보통 MDD ({mdd*100:.1f}%)")
        else:
            score += 5
            reasons.append(f"낮은 MDD ({mdd*100:.1f}%)")

        # 3. 베타 점수 (0~20점)
        beta = volatility.get("beta")
        if beta is not None:
            if beta > 1.5:
                score += 20
                reasons.append(f"높은 베타 ({beta:.2f})")
            elif beta > 1.2:
                score += 15
                reasons.append(f"시장 대비 높은 베타 ({beta:.2f})")
            elif beta < 0.5:
                score += 5
                reasons.append(f"방어적 베타 ({beta:.2f})")
            else:
                score += 10

        # 4. 현재 낙폭 상태 (0~10점)
        current_dd = abs(drawdown.get("current_drawdown", 0))
        if current_dd > 0.2:
            score += 10
            reasons.append(f"현재 상당한 낙폭 상태 ({current_dd*100:.1f}%)")

        # 점수 제한 (0~100)
        score = max(0, min(100, score))

        # 리스크 레벨 결정
        if score >= 70:
            risk_level = "very_high"
        elif score >= 50:
            risk_level = "high"
        elif score >= 30:
            risk_level = "medium"
        else:
            risk_level = "low"

        return score, risk_level, reasons

    async def batch_analyze(
        self,
        tickers: list[str],
    ) -> list[RiskSignal]:
        """
        여러 종목을 일괄 분석합니다.

        Args:
            tickers: 종목 코드 리스트

        Returns:
            list[RiskSignal]: 분석 결과 리스트
        """
        results = []
        for ticker in tickers:
            try:
                signal = await self.analyze(ticker)
                results.append(signal)
            except Exception as e:
                print(f"리스크 분석 실패 ({ticker}): {e}")
                results.append(self._empty_signal(ticker, f"분석 실패: {str(e)}"))
        return results
