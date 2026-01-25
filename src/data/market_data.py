"""
시장 데이터 수집 모듈

pykrx와 FinanceDataReader를 사용하여 KOSPI/KOSDAQ 시장 데이터를 수집합니다.
"""

from datetime import datetime, timedelta
from functools import lru_cache
from typing import Literal

import pandas as pd
from pykrx import stock as pykrx_stock

# FinanceDataReader는 fdr로 줄여서 사용하는 것이 관례
import FinanceDataReader as fdr


class MarketDataCollector:
    """
    시장 데이터 수집기

    pykrx와 FinanceDataReader를 활용하여 한국 주식 시장 데이터를 수집합니다.

    사용 예시:
        collector = MarketDataCollector()

        # 전체 종목 리스트
        stocks = collector.get_stock_list()

        # OHLCV 데이터
        ohlcv = collector.get_ohlcv("005930", "2024-01-01", "2024-12-31")
    """

    def __init__(self) -> None:
        """초기화"""
        pass

    @staticmethod
    @lru_cache(maxsize=2)
    def get_stock_list(
        market: Literal["KOSPI", "KOSDAQ", "ALL"] = "ALL",
        date: str | None = None,
    ) -> pd.DataFrame:
        """
        KOSPI/KOSDAQ 전체 종목 리스트를 반환합니다.

        Args:
            market: 시장 구분 ("KOSPI", "KOSDAQ", "ALL")
            date: 기준일 (기본값: 오늘)

        Returns:
            DataFrame: 종목 코드, 종목명, 시장 구분이 포함된 데이터프레임
        """
        if date is None:
            date = datetime.now().strftime("%Y%m%d")
        else:
            date = date.replace("-", "")

        stocks_list = []

        if market in ("KOSPI", "ALL"):
            kospi_tickers = pykrx_stock.get_market_ticker_list(date, market="KOSPI")
            for ticker in kospi_tickers:
                name = pykrx_stock.get_market_ticker_name(ticker)
                stocks_list.append({
                    "ticker": ticker,
                    "name": name,
                    "market": "KOSPI",
                })

        if market in ("KOSDAQ", "ALL"):
            kosdaq_tickers = pykrx_stock.get_market_ticker_list(date, market="KOSDAQ")
            for ticker in kosdaq_tickers:
                name = pykrx_stock.get_market_ticker_name(ticker)
                stocks_list.append({
                    "ticker": ticker,
                    "name": name,
                    "market": "KOSDAQ",
                })

        return pd.DataFrame(stocks_list)

    @staticmethod
    def get_ohlcv(
        ticker: str,
        start_date: str,
        end_date: str | None = None,
    ) -> pd.DataFrame:
        """
        일별 OHLCV(시가, 고가, 저가, 종가, 거래량) 데이터를 반환합니다.

        Args:
            ticker: 종목 코드 (예: "005930")
            start_date: 시작일 ("YYYY-MM-DD" 또는 "YYYYMMDD")
            end_date: 종료일 (기본값: 오늘)

        Returns:
            DataFrame: 일별 OHLCV 데이터
        """
        if end_date is None:
            end_date = datetime.now().strftime("%Y%m%d")

        start_date = start_date.replace("-", "")
        end_date = end_date.replace("-", "")

        df = pykrx_stock.get_market_ohlcv_by_date(start_date, end_date, ticker)

        # 컬럼명 영문으로 변경
        df.columns = ["open", "high", "low", "close", "volume"]

        return df

    @staticmethod
    def get_market_cap(
        ticker: str,
        start_date: str,
        end_date: str | None = None,
    ) -> pd.DataFrame:
        """
        시가총액 데이터를 반환합니다.

        Args:
            ticker: 종목 코드
            start_date: 시작일
            end_date: 종료일

        Returns:
            DataFrame: 시가총액 데이터
        """
        if end_date is None:
            end_date = datetime.now().strftime("%Y%m%d")

        start_date = start_date.replace("-", "")
        end_date = end_date.replace("-", "")

        df = pykrx_stock.get_market_cap_by_date(start_date, end_date, ticker)

        # 컬럼명 영문으로 변경
        df.columns = ["market_cap", "volume", "trade_value", "shares_outstanding"]

        return df

    @staticmethod
    def get_market_cap_by_ticker(
        date: str | None = None,
        market: Literal["KOSPI", "KOSDAQ", "ALL"] = "ALL",
    ) -> pd.DataFrame:
        """
        특정 날짜의 전체 종목 시가총액을 반환합니다.

        Args:
            date: 기준일 (기본값: 오늘)
            market: 시장 구분

        Returns:
            DataFrame: 종목별 시가총액
        """
        if date is None:
            date = datetime.now().strftime("%Y%m%d")
        else:
            date = date.replace("-", "")

        result_dfs = []

        if market in ("KOSPI", "ALL"):
            df_kospi = pykrx_stock.get_market_cap_by_ticker(date, market="KOSPI")
            df_kospi["market"] = "KOSPI"
            result_dfs.append(df_kospi)

        if market in ("KOSDAQ", "ALL"):
            df_kosdaq = pykrx_stock.get_market_cap_by_ticker(date, market="KOSDAQ")
            df_kosdaq["market"] = "KOSDAQ"
            result_dfs.append(df_kosdaq)

        df = pd.concat(result_dfs)
        df.columns = ["close", "change", "change_pct", "volume", "trade_value",
                      "market_cap", "shares_outstanding", "market"]

        return df

    @staticmethod
    def get_sector_info(date: str | None = None) -> pd.DataFrame:
        """
        섹터별 종목 분류 정보를 반환합니다.

        Args:
            date: 기준일 (기본값: 오늘)

        Returns:
            DataFrame: 섹터별 종목 정보
        """
        # FinanceDataReader의 KRX 종목 정보 활용
        krx_stocks = fdr.StockListing("KRX")

        # 필요한 컬럼만 선택
        columns = ["Code", "Name", "Market", "Sector", "Industry"]
        available_cols = [c for c in columns if c in krx_stocks.columns]

        return krx_stocks[available_cols].rename(columns={
            "Code": "ticker",
            "Name": "name",
            "Market": "market",
            "Sector": "sector",
            "Industry": "industry",
        })

    @staticmethod
    def get_index_ohlcv(
        index: Literal["KOSPI", "KOSDAQ"] = "KOSPI",
        start_date: str | None = None,
        end_date: str | None = None,
    ) -> pd.DataFrame:
        """
        KOSPI/KOSDAQ 지수 OHLCV를 반환합니다.

        Args:
            index: 지수 구분
            start_date: 시작일 (기본값: 1년 전)
            end_date: 종료일 (기본값: 오늘)

        Returns:
            DataFrame: 지수 OHLCV
        """
        if end_date is None:
            end_date = datetime.now().strftime("%Y-%m-%d")
        if start_date is None:
            start_date = (datetime.now() - timedelta(days=365)).strftime("%Y-%m-%d")

        symbol = "KS11" if index == "KOSPI" else "KQ11"
        df = fdr.DataReader(symbol, start_date, end_date)

        # 컬럼명 소문자로 통일
        df.columns = [c.lower() for c in df.columns]

        return df
