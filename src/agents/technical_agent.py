"""
기술적 분석 에이전트

이동평균선, RSI, MACD, 볼린저밴드 등 기술적 지표를 분석합니다.
"""

from datetime import datetime, timedelta
from typing import Any, Literal

import numpy as np
import pandas as pd
import ta
from pydantic import BaseModel

from src.data.market_data import MarketDataCollector


class TechnicalSignal(BaseModel):
    """기술적 분석 시그널"""

    ticker: str
    signal: Literal["strong_buy", "buy", "hold", "sell", "strong_sell"]
    score: float  # -100 ~ +100
    indicators: dict[str, Any]
    reasons: list[str]
    analyzed_at: datetime


class TechnicalAgent:
    """
    기술적 분석 에이전트

    다양한 기술적 지표를 계산하고 매매 시그널을 생성합니다.

    분석 지표:
    - 이동평균선 (5, 20, 60, 120일)
    - RSI (14일)
    - MACD
    - 볼린저밴드
    - 거래량 분석

    사용 예시:
        agent = TechnicalAgent()
        signal = await agent.analyze("005930")
    """

    def __init__(self) -> None:
        """초기화"""
        self.market_data = MarketDataCollector()

    async def analyze(
        self,
        ticker: str,
        lookback_days: int = 200,
    ) -> TechnicalSignal:
        """
        종목의 기술적 분석을 수행합니다.

        Args:
            ticker: 종목 코드
            lookback_days: 분석 기간 (일)

        Returns:
            TechnicalSignal: 기술적 분석 결과
        """
        # 데이터 조회
        end_date = datetime.now()
        start_date = end_date - timedelta(days=lookback_days)

        df = self.market_data.get_ohlcv(
            ticker,
            start_date.strftime("%Y-%m-%d"),
            end_date.strftime("%Y-%m-%d"),
        )

        if len(df) < 60:
            return TechnicalSignal(
                ticker=ticker,
                signal="hold",
                score=0,
                indicators={},
                reasons=["데이터 부족"],
                analyzed_at=datetime.now(),
            )

        # 지표 계산
        indicators = self._calculate_indicators(df)

        # 시그널 생성
        signal, score, reasons = self._generate_signal(df, indicators)

        return TechnicalSignal(
            ticker=ticker,
            signal=signal,
            score=score,
            indicators=indicators,
            reasons=reasons,
            analyzed_at=datetime.now(),
        )

    def _calculate_indicators(self, df: pd.DataFrame) -> dict[str, Any]:
        """기술적 지표를 계산합니다."""
        close = df["close"]
        high = df["high"]
        low = df["low"]
        volume = df["volume"]

        indicators = {}

        # 이동평균선
        indicators["ma5"] = ta.trend.sma_indicator(close, window=5).iloc[-1]
        indicators["ma20"] = ta.trend.sma_indicator(close, window=20).iloc[-1]
        indicators["ma60"] = ta.trend.sma_indicator(close, window=60).iloc[-1]

        if len(df) >= 120:
            indicators["ma120"] = ta.trend.sma_indicator(close, window=120).iloc[-1]
        else:
            indicators["ma120"] = None

        # 현재가
        indicators["current_price"] = close.iloc[-1]

        # RSI
        indicators["rsi"] = ta.momentum.rsi(close, window=14).iloc[-1]

        # MACD
        macd = ta.trend.MACD(close)
        indicators["macd"] = macd.macd().iloc[-1]
        indicators["macd_signal"] = macd.macd_signal().iloc[-1]
        indicators["macd_diff"] = macd.macd_diff().iloc[-1]

        # 볼린저밴드
        bb = ta.volatility.BollingerBands(close, window=20, window_dev=2)
        indicators["bb_upper"] = bb.bollinger_hband().iloc[-1]
        indicators["bb_middle"] = bb.bollinger_mavg().iloc[-1]
        indicators["bb_lower"] = bb.bollinger_lband().iloc[-1]
        indicators["bb_pband"] = bb.bollinger_pband().iloc[-1]  # %B

        # 거래량
        indicators["volume_ma20"] = volume.rolling(window=20).mean().iloc[-1]
        indicators["volume_ratio"] = volume.iloc[-1] / indicators["volume_ma20"]

        # ATR (Average True Range) - 변동성
        indicators["atr"] = ta.volatility.average_true_range(
            high, low, close, window=14
        ).iloc[-1]

        # 스토캐스틱
        stoch = ta.momentum.StochasticOscillator(high, low, close)
        indicators["stoch_k"] = stoch.stoch().iloc[-1]
        indicators["stoch_d"] = stoch.stoch_signal().iloc[-1]

        return indicators

    def _generate_signal(
        self,
        df: pd.DataFrame,
        indicators: dict[str, Any],
    ) -> tuple[str, float, list[str]]:
        """
        지표를 기반으로 매매 시그널을 생성합니다.

        Returns:
            tuple: (시그널, 점수, 근거 리스트)
        """
        score = 0
        reasons = []

        price = indicators["current_price"]

        # 1. 이동평균선 분석 (가중치: 25점)
        ma_score = 0
        if price > indicators["ma5"]:
            ma_score += 5
            reasons.append("현재가가 5일 이동평균선 상회")
        if price > indicators["ma20"]:
            ma_score += 10
            reasons.append("현재가가 20일 이동평균선 상회")
        if price > indicators["ma60"]:
            ma_score += 10
            reasons.append("현재가가 60일 이동평균선 상회")

        if indicators["ma5"] > indicators["ma20"]:
            ma_score += 5
            reasons.append("5일선이 20일선 상회 (단기 골든크로스)")
        elif indicators["ma5"] < indicators["ma20"]:
            ma_score -= 5
            reasons.append("5일선이 20일선 하회 (단기 데드크로스)")

        score += ma_score - 15  # 중앙 정규화

        # 2. RSI 분석 (가중치: 20점)
        rsi = indicators["rsi"]
        if rsi < 30:
            score += 20
            reasons.append(f"RSI 과매도 구간 ({rsi:.1f})")
        elif rsi < 40:
            score += 10
            reasons.append(f"RSI 매수 유리 구간 ({rsi:.1f})")
        elif rsi > 70:
            score -= 20
            reasons.append(f"RSI 과매수 구간 ({rsi:.1f})")
        elif rsi > 60:
            score -= 10
            reasons.append(f"RSI 매도 유리 구간 ({rsi:.1f})")

        # 3. MACD 분석 (가중치: 20점)
        macd_diff = indicators["macd_diff"]
        if macd_diff > 0:
            if indicators["macd"] > indicators["macd_signal"]:
                score += 15
                reasons.append("MACD 골든크로스")
            else:
                score += 5
        else:
            if indicators["macd"] < indicators["macd_signal"]:
                score -= 15
                reasons.append("MACD 데드크로스")
            else:
                score -= 5

        # 4. 볼린저밴드 분석 (가중치: 15점)
        bb_pband = indicators["bb_pband"]
        if bb_pband < 0:
            score += 15
            reasons.append("볼린저밴드 하단 돌파 (과매도)")
        elif bb_pband < 0.2:
            score += 10
            reasons.append("볼린저밴드 하단 근접")
        elif bb_pband > 1:
            score -= 15
            reasons.append("볼린저밴드 상단 돌파 (과매수)")
        elif bb_pband > 0.8:
            score -= 10
            reasons.append("볼린저밴드 상단 근접")

        # 5. 거래량 분석 (가중치: 10점)
        volume_ratio = indicators["volume_ratio"]
        if volume_ratio > 2:
            if score > 0:
                score += 10
                reasons.append(f"거래량 급증으로 상승 신호 강화 (평균 대비 {volume_ratio:.1f}배)")
            else:
                score -= 10
                reasons.append(f"거래량 급증으로 하락 신호 강화 (평균 대비 {volume_ratio:.1f}배)")

        # 6. 스토캐스틱 분석 (가중치: 10점)
        stoch_k = indicators["stoch_k"]
        stoch_d = indicators["stoch_d"]
        if stoch_k < 20 and stoch_k > stoch_d:
            score += 10
            reasons.append("스토캐스틱 과매도 후 반등 신호")
        elif stoch_k > 80 and stoch_k < stoch_d:
            score -= 10
            reasons.append("스토캐스틱 과매수 후 하락 신호")

        # 점수 제한 (-100 ~ +100)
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

        return signal, score, reasons

    async def batch_analyze(
        self,
        tickers: list[str],
    ) -> list[TechnicalSignal]:
        """
        여러 종목을 일괄 분석합니다.

        Args:
            tickers: 종목 코드 리스트

        Returns:
            list[TechnicalSignal]: 분석 결과 리스트
        """
        results = []
        for ticker in tickers:
            try:
                signal = await self.analyze(ticker)
                results.append(signal)
            except Exception as e:
                print(f"기술적 분석 실패 ({ticker}): {e}")
                results.append(TechnicalSignal(
                    ticker=ticker,
                    signal="hold",
                    score=0,
                    indicators={},
                    reasons=[f"분석 실패: {str(e)}"],
                    analyzed_at=datetime.now(),
                ))
        return results
