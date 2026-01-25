"""
재무 데이터 수집 모듈

pykrx를 사용하여 재무제표, 밸류에이션 지표 등을 수집합니다.
"""

from datetime import datetime
from typing import Literal

import pandas as pd
from pykrx import stock as pykrx_stock


class FundamentalDataCollector:
    """
    재무 데이터 수집기

    PER, PBR, ROE, 배당수익률 등 펀더멘털 지표를 수집합니다.

    사용 예시:
        collector = FundamentalDataCollector()

        # 종목별 밸류에이션
        fundamental = collector.get_fundamental("005930")

        # 전체 종목 펀더멘털
        all_fundamental = collector.get_fundamental_by_ticker()
    """

    def __init__(self) -> None:
        """초기화"""
        pass

    @staticmethod
    def get_fundamental(
        ticker: str,
        start_date: str,
        end_date: str | None = None,
    ) -> pd.DataFrame:
        """
        개별 종목의 펀더멘털 지표를 반환합니다.

        Args:
            ticker: 종목 코드
            start_date: 시작일
            end_date: 종료일

        Returns:
            DataFrame: PER, PBR, EPS, BPS, DIV(배당수익률) 등
        """
        if end_date is None:
            end_date = datetime.now().strftime("%Y%m%d")

        start_date = start_date.replace("-", "")
        end_date = end_date.replace("-", "")

        df = pykrx_stock.get_market_fundamental_by_date(start_date, end_date, ticker)

        # 컬럼명 영문으로 변경
        df.columns = ["bps", "per", "pbr", "eps", "div", "dps"]

        return df

    @staticmethod
    def get_fundamental_by_ticker(
        date: str | None = None,
        market: Literal["KOSPI", "KOSDAQ", "ALL"] = "ALL",
    ) -> pd.DataFrame:
        """
        특정 날짜의 전체 종목 펀더멘털을 반환합니다.

        Args:
            date: 기준일 (기본값: 오늘)
            market: 시장 구분

        Returns:
            DataFrame: 종목별 펀더멘털 지표
        """
        if date is None:
            date = datetime.now().strftime("%Y%m%d")
        else:
            date = date.replace("-", "")

        result_dfs = []

        if market in ("KOSPI", "ALL"):
            df_kospi = pykrx_stock.get_market_fundamental_by_ticker(date, market="KOSPI")
            df_kospi["market"] = "KOSPI"
            result_dfs.append(df_kospi)

        if market in ("KOSDAQ", "ALL"):
            df_kosdaq = pykrx_stock.get_market_fundamental_by_ticker(date, market="KOSDAQ")
            df_kosdaq["market"] = "KOSDAQ"
            result_dfs.append(df_kosdaq)

        df = pd.concat(result_dfs)
        df.columns = ["bps", "per", "pbr", "eps", "div", "dps", "market"]

        return df

    @staticmethod
    def get_financial_statements(
        ticker: str,
        report_type: Literal["annual", "quarter"] = "annual",
    ) -> dict[str, pd.DataFrame]:
        """
        재무제표 데이터를 반환합니다.

        Note:
            pykrx는 상세 재무제표를 직접 제공하지 않으므로,
            FinanceDataReader의 재무데이터 수집 또는 DART API 연동 필요.
            현재는 기본 지표만 제공합니다.

        Args:
            ticker: 종목 코드
            report_type: 보고서 유형 (연간/분기)

        Returns:
            dict: 재무제표 데이터 (손익계산서, 재무상태표 등)
        """
        # TODO: DART API 또는 다른 소스 연동 시 확장
        # 현재는 placeholder 반환
        return {
            "income_statement": pd.DataFrame(),
            "balance_sheet": pd.DataFrame(),
            "cash_flow": pd.DataFrame(),
        }

    @staticmethod
    def get_trading_value_by_investor(
        ticker: str,
        start_date: str,
        end_date: str | None = None,
    ) -> pd.DataFrame:
        """
        투자자별 매매동향을 반환합니다.

        Args:
            ticker: 종목 코드
            start_date: 시작일
            end_date: 종료일

        Returns:
            DataFrame: 기관/외국인/개인 순매수
        """
        if end_date is None:
            end_date = datetime.now().strftime("%Y%m%d")

        start_date = start_date.replace("-", "")
        end_date = end_date.replace("-", "")

        df = pykrx_stock.get_market_trading_value_by_date(
            start_date, end_date, ticker
        )

        return df

    @staticmethod
    def get_trading_volume_by_investor(
        ticker: str,
        start_date: str,
        end_date: str | None = None,
    ) -> pd.DataFrame:
        """
        투자자별 거래량을 반환합니다.

        Args:
            ticker: 종목 코드
            start_date: 시작일
            end_date: 종료일

        Returns:
            DataFrame: 기관/외국인/개인 거래량
        """
        if end_date is None:
            end_date = datetime.now().strftime("%Y%m%d")

        start_date = start_date.replace("-", "")
        end_date = end_date.replace("-", "")

        df = pykrx_stock.get_market_trading_volume_by_date(
            start_date, end_date, ticker
        )

        return df

    @staticmethod
    def calculate_growth_rate(
        ticker: str,
        metric: Literal["eps", "bps"] = "eps",
        years: int = 3,
    ) -> float | None:
        """
        지표의 성장률을 계산합니다.

        Args:
            ticker: 종목 코드
            metric: 측정 지표 (eps, bps)
            years: 기간 (년)

        Returns:
            float: 연평균 성장률 (CAGR), 계산 불가 시 None
        """
        end_date = datetime.now().strftime("%Y%m%d")
        start_year = datetime.now().year - years
        start_date = f"{start_year}0101"

        try:
            df = pykrx_stock.get_market_fundamental_by_date(start_date, end_date, ticker)
            df.columns = ["bps", "per", "pbr", "eps", "div", "dps"]

            if len(df) < 2:
                return None

            # 첫 값과 마지막 값으로 CAGR 계산
            first_value = df[metric].iloc[0]
            last_value = df[metric].iloc[-1]

            if first_value <= 0 or last_value <= 0:
                return None

            cagr = (last_value / first_value) ** (1 / years) - 1
            return cagr

        except Exception:
            return None
