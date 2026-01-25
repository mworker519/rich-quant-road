"""
데이터 수집 테스트
"""

import pytest
import pandas as pd


class TestMarketData:
    """시장 데이터 테스트"""

    def test_get_stock_list(self):
        """종목 리스트 조회 테스트"""
        from src.data.market_data import MarketDataCollector
        
        collector = MarketDataCollector()
        stocks = collector.get_stock_list(market="KOSPI")
        
        assert isinstance(stocks, pd.DataFrame)
        assert len(stocks) > 0
        assert "ticker" in stocks.columns
        assert "name" in stocks.columns

    def test_get_ohlcv(self):
        """OHLCV 데이터 조회 테스트"""
        from src.data.market_data import MarketDataCollector
        
        collector = MarketDataCollector()
        df = collector.get_ohlcv("005930", "2024-01-01", "2024-01-31")
        
        assert isinstance(df, pd.DataFrame)
        assert "open" in df.columns
        assert "close" in df.columns
        assert "volume" in df.columns


class TestFundamentalData:
    """재무 데이터 테스트"""

    def test_get_fundamental(self):
        """펀더멘털 데이터 조회 테스트"""
        from src.data.fundamental_data import FundamentalDataCollector
        
        collector = FundamentalDataCollector()
        df = collector.get_fundamental("005930", "2024-01-01", "2024-01-31")
        
        assert isinstance(df, pd.DataFrame)


class TestKISAPI:
    """KIS API 테스트"""

    @pytest.mark.asyncio
    async def test_api_initialization(self):
        """API 초기화 테스트"""
        from src.data.broker_api import KISBrokerAPI
        
        api = KISBrokerAPI()
        assert api.is_paper == True  # 기본값 모의투자
