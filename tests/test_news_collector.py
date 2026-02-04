"""
NewsCollector 유닛 테스트

NewsCollector 모듈의 뉴스 수집 및 감성 분석 기능을 테스트합니다.
"""

import pytest
import sys
import os
from unittest.mock import AsyncMock, MagicMock, patch
from datetime import datetime

# pytest-asyncio 설정
pytest_plugins = ('pytest_asyncio',)

# 직접 모듈을 import하여 config.py 로드 문제 회피
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src', 'data'))
from news_collector import NewsCollector, NewsItem, DisclosureItem


# --- Fixtures ---

@pytest.fixture
def collector():
    """NewsCollector 인스턴스 생성"""
    return NewsCollector()


@pytest.fixture
def sample_news_items():
    """테스트용 뉴스 아이템 리스트"""
    return [
        NewsItem(title="삼성전자 주가 상승 기대", source="테스트"),
        NewsItem(title="반도체 업황 호재 지속", source="테스트"),
        NewsItem(title="글로벌 경기 우려 확산", source="테스트"),
        NewsItem(title="코스피 급락 마감", source="테스트"),
        NewsItem(title="시장 혼조세 마감", source="테스트"),
    ]


@pytest.fixture
def mock_success_response():
    """성공적인 HTTP 응답 mock"""
    mock_response = MagicMock()
    mock_response.raise_for_status = MagicMock()
    return mock_response


# --- NewsItem / DisclosureItem 모델 테스트 ---

class TestDataModels:
    """데이터 모델 테스트"""

    def test_news_item_creation(self):
        """NewsItem 생성 테스트"""
        news = NewsItem(
            title="테스트 뉴스",
            source="테스트 소스",
            published_at=datetime.now(),
            url="https://example.com",
            summary="요약"
        )
        assert news.title == "테스트 뉴스"
        assert news.source == "테스트 소스"

    def test_news_item_optional_fields(self):
        """NewsItem 선택적 필드 테스트"""
        news = NewsItem(title="제목", source="소스")
        assert news.published_at is None
        assert news.url is None
        assert news.summary is None

    def test_disclosure_item_creation(self):
        """DisclosureItem 생성 테스트"""
        disclosure = DisclosureItem(
            ticker="005930",
            company_name="삼성전자",
            title="분기보고서 제출",
            disclosed_at=datetime.now(),
            report_type="정기공시",
            url="https://kind.krx.co.kr"
        )
        assert disclosure.ticker == "005930"
        assert disclosure.company_name == "삼성전자"


# --- _get_client 테스트 ---

class TestGetClient:
    """HTTP 클라이언트 관리 테스트"""

    @pytest.mark.asyncio
    async def test_get_client_creates_client(self, collector):
        """클라이언트가 없을 때 새로 생성"""
        assert collector._client is None
        client = await collector._get_client()
        assert client is not None
        assert collector._client is client
        await collector.close()

    @pytest.mark.asyncio
    async def test_get_client_reuses_client(self, collector):
        """기존 클라이언트 재사용"""
        client1 = await collector._get_client()
        client2 = await collector._get_client()
        assert client1 is client2
        await collector.close()

    @pytest.mark.asyncio
    async def test_client_has_correct_headers(self, collector):
        """클라이언트 헤더 확인"""
        client = await collector._get_client()
        assert "User-Agent" in client.headers
        await collector.close()


# --- analyze_sentiment 테스트 ---

class TestAnalyzeSentiment:
    """감성 분석 테스트"""

    def test_positive_sentiment(self, collector):
        """긍정적 뉴스에 대한 감성 분석"""
        news = [
            NewsItem(title="삼성전자 주가 급등 상승세", source="테스트"),
            NewsItem(title="실적 호재로 목표가 상향", source="테스트"),
        ]
        result = collector.analyze_sentiment(news)

        assert result["positive_count"] == 2
        assert result["negative_count"] == 0
        assert result["score"] > 0
        assert result["sentiment"] == "positive"

    def test_negative_sentiment(self, collector):
        """부정적 뉴스에 대한 감성 분석"""
        news = [
            NewsItem(title="주가 급락 우려 확산", source="테스트"),
            NewsItem(title="실적 악재로 매도 경고", source="테스트"),
        ]
        result = collector.analyze_sentiment(news)

        assert result["positive_count"] == 0
        assert result["negative_count"] == 2
        assert result["score"] < 0
        assert result["sentiment"] == "negative"

    def test_neutral_sentiment(self, collector):
        """중립적 뉴스에 대한 감성 분석"""
        news = [
            NewsItem(title="삼성전자 신제품 발표 예정", source="테스트"),
            NewsItem(title="내일 실적 발표 예정", source="테스트"),
        ]
        result = collector.analyze_sentiment(news)

        assert result["neutral_count"] == 2
        assert result["sentiment"] == "neutral"

    def test_mixed_sentiment(self, collector, sample_news_items):
        """혼합 뉴스에 대한 감성 분석"""
        result = collector.analyze_sentiment(sample_news_items)

        assert result["total_count"] == 5
        assert result["positive_count"] + result["negative_count"] + result["neutral_count"] == 5

    def test_empty_news_list(self, collector):
        """빈 뉴스 리스트에 대한 감성 분석"""
        result = collector.analyze_sentiment([])

        assert result["score"] == 0
        assert result["total_count"] == 0
        assert result["sentiment"] == "neutral"

    def test_score_calculation(self, collector):
        """점수 계산 정확성 테스트"""
        # 2 positive, 1 negative, 1 neutral = 4 total
        # score = ((2 - 1) / 4) * 100 = 25
        news = [
            NewsItem(title="주가 상승", source="테스트"),
            NewsItem(title="급등 기대", source="테스트"),
            NewsItem(title="하락 우려", source="테스트"),
            NewsItem(title="일반 뉴스", source="테스트"),
        ]
        result = collector.analyze_sentiment(news)
        assert result["score"] == 25.0

    def test_all_positive_keywords(self, collector):
        """모든 긍정 키워드 테스트"""
        positive_titles = [
            "상승", "급등", "호재", "성장", "수혜", "기대", "최고",
            "돌파", "강세", "매수", "추천", "목표가", "상향"
        ]
        for title in positive_titles:
            news = [NewsItem(title=title, source="테스트")]
            result = collector.analyze_sentiment(news)
            assert result["positive_count"] >= 1, f"'{title}'이 긍정으로 분류되지 않음"

    def test_all_negative_keywords(self, collector):
        """모든 부정 키워드 테스트"""
        negative_titles = [
            "하락", "급락", "악재", "우려", "리스크", "손실",
            "최저", "폭락", "약세", "매도", "경고", "하향"
        ]
        for title in negative_titles:
            news = [NewsItem(title=title, source="테스트")]
            result = collector.analyze_sentiment(news)
            assert result["negative_count"] >= 1, f"'{title}'이 부정으로 분류되지 않음"

    def test_conflicting_keywords_neutral(self, collector):
        """긍정과 부정 키워드가 동시에 있으면 중립으로 분류"""
        news = [NewsItem(title="상승 기대하지만 하락 우려도", source="테스트")]
        result = collector.analyze_sentiment(news)
        assert result["neutral_count"] == 1

    def test_sentiment_threshold_positive(self, collector):
        """긍정 임계값(20) 경계 테스트"""
        # 21% positive score -> positive sentiment
        # 3 positive, 2 negative, 5 neutral = 10 total
        # score = ((3-2)/10)*100 = 10 -> neutral (not > 20)
        # Need: score > 20, so (p-n)/total > 0.2
        # With 10 items: need (p-n) > 2, so p=4, n=1 gives (4-1)/10*100=30
        news = [
            NewsItem(title="상승", source="t"),
            NewsItem(title="급등", source="t"),
            NewsItem(title="호재", source="t"),
            NewsItem(title="성장", source="t"),
            NewsItem(title="하락", source="t"),
            NewsItem(title="뉴스1", source="t"),
            NewsItem(title="뉴스2", source="t"),
            NewsItem(title="뉴스3", source="t"),
            NewsItem(title="뉴스4", source="t"),
            NewsItem(title="뉴스5", source="t"),
        ]
        result = collector.analyze_sentiment(news)
        assert result["sentiment"] == "positive"

    def test_sentiment_threshold_negative(self, collector):
        """부정 임계값(-20) 경계 테스트"""
        news = [
            NewsItem(title="하락", source="t"),
            NewsItem(title="급락", source="t"),
            NewsItem(title="악재", source="t"),
            NewsItem(title="우려", source="t"),
            NewsItem(title="상승", source="t"),
            NewsItem(title="뉴스1", source="t"),
            NewsItem(title="뉴스2", source="t"),
            NewsItem(title="뉴스3", source="t"),
            NewsItem(title="뉴스4", source="t"),
            NewsItem(title="뉴스5", source="t"),
        ]
        result = collector.analyze_sentiment(news)
        assert result["sentiment"] == "negative"


# --- get_stock_news 테스트 ---

class TestGetStockNews:
    """종목 뉴스 수집 테스트"""

    @pytest.mark.asyncio
    async def test_get_stock_news_success(self, collector, mock_success_response):
        """정상적인 뉴스 수집"""
        mock_success_response.text = '''
        <a href="/item/news_read.naver?article_id=123" title="삼성전자 주가 상승">
        <a href="/item/news_read.naver?article_id=456" title="반도체 업황 개선">
        '''

        with patch.object(collector, '_get_client') as mock_get_client:
            mock_client = AsyncMock()
            mock_client.get = AsyncMock(return_value=mock_success_response)
            mock_get_client.return_value = mock_client

            news = await collector.get_stock_news("005930", limit=10)

            assert len(news) == 2
            assert news[0].title == "삼성전자 주가 상승"
            assert news[1].title == "반도체 업황 개선"
            assert "네이버금융" in news[0].source

    @pytest.mark.asyncio
    async def test_get_stock_news_respects_limit(self, collector, mock_success_response):
        """limit 파라미터 존중 테스트"""
        mock_success_response.text = '''
        <a href="/item/news_read.naver?article_id=1" title="뉴스1">
        <a href="/item/news_read.naver?article_id=2" title="뉴스2">
        <a href="/item/news_read.naver?article_id=3" title="뉴스3">
        <a href="/item/news_read.naver?article_id=4" title="뉴스4">
        <a href="/item/news_read.naver?article_id=5" title="뉴스5">
        '''

        with patch.object(collector, '_get_client') as mock_get_client:
            mock_client = AsyncMock()
            mock_client.get = AsyncMock(return_value=mock_success_response)
            mock_get_client.return_value = mock_client

            news = await collector.get_stock_news("005930", limit=3)
            assert len(news) == 3

    @pytest.mark.asyncio
    async def test_get_stock_news_url_format(self, collector, mock_success_response):
        """올바른 URL 형식 테스트"""
        mock_success_response.text = '''
        <a href="/item/news_read.naver?article_id=123" title="테스트">
        '''

        with patch.object(collector, '_get_client') as mock_get_client:
            mock_client = AsyncMock()
            mock_client.get = AsyncMock(return_value=mock_success_response)
            mock_get_client.return_value = mock_client

            news = await collector.get_stock_news("005930")
            assert news[0].url.startswith("https://finance.naver.com")

    @pytest.mark.asyncio
    async def test_get_stock_news_calls_correct_url(self, collector, mock_success_response):
        """올바른 API URL 호출 테스트"""
        mock_success_response.text = '<html></html>'

        with patch.object(collector, '_get_client') as mock_get_client:
            mock_client = AsyncMock()
            mock_client.get = AsyncMock(return_value=mock_success_response)
            mock_get_client.return_value = mock_client

            await collector.get_stock_news("005930")

            mock_client.get.assert_called_once()
            call_url = mock_client.get.call_args[0][0]
            assert "005930" in call_url
            assert "finance.naver.com" in call_url

    @pytest.mark.asyncio
    async def test_get_stock_news_empty(self, collector, mock_success_response):
        """뉴스가 없는 경우"""
        mock_success_response.text = '<html><body>No news</body></html>'

        with patch.object(collector, '_get_client') as mock_get_client:
            mock_client = AsyncMock()
            mock_client.get = AsyncMock(return_value=mock_success_response)
            mock_get_client.return_value = mock_client

            news = await collector.get_stock_news("005930")
            assert len(news) == 0

    @pytest.mark.asyncio
    async def test_get_stock_news_network_error(self, collector):
        """네트워크 에러 시 빈 리스트 반환"""
        with patch.object(collector, '_get_client') as mock_get_client:
            mock_client = AsyncMock()
            mock_client.get = AsyncMock(side_effect=Exception("Network error"))
            mock_get_client.return_value = mock_client

            news = await collector.get_stock_news("005930")
            assert news == []

    @pytest.mark.asyncio
    async def test_get_stock_news_http_error(self, collector):
        """HTTP 에러 시 빈 리스트 반환"""
        mock_response = MagicMock()
        mock_response.raise_for_status = MagicMock(
            side_effect=Exception("404 Not Found")
        )

        with patch.object(collector, '_get_client') as mock_get_client:
            mock_client = AsyncMock()
            mock_client.get = AsyncMock(return_value=mock_response)
            mock_get_client.return_value = mock_client

            news = await collector.get_stock_news("INVALID")
            assert news == []


# --- get_market_news 테스트 ---

class TestGetMarketNews:
    """시장 뉴스 수집 테스트"""

    @pytest.mark.asyncio
    async def test_get_market_news_success(self, collector, mock_success_response):
        """정상적인 시장 뉴스 수집"""
        mock_success_response.text = '''
        <a href="/news/news_read.naver?article_id=123">코스피 상승 마감</a>
        <a href="/news/news_read.naver?article_id=456">외국인 순매수 확대</a>
        '''

        with patch.object(collector, '_get_client') as mock_get_client:
            mock_client = AsyncMock()
            mock_client.get = AsyncMock(return_value=mock_success_response)
            mock_get_client.return_value = mock_client

            news = await collector.get_market_news(limit=10)
            assert len(news) == 2
            assert news[0].title == "코스피 상승 마감"

    @pytest.mark.asyncio
    async def test_get_market_news_respects_limit(self, collector, mock_success_response):
        """limit 파라미터 존중 테스트"""
        mock_success_response.text = '''
        <a href="/news/news_read.naver?article_id=1">뉴스1 테스트</a>
        <a href="/news/news_read.naver?article_id=2">뉴스2 테스트</a>
        <a href="/news/news_read.naver?article_id=3">뉴스3 테스트</a>
        '''

        with patch.object(collector, '_get_client') as mock_get_client:
            mock_client = AsyncMock()
            mock_client.get = AsyncMock(return_value=mock_success_response)
            mock_get_client.return_value = mock_client

            news = await collector.get_market_news(limit=2)
            assert len(news) == 2

    @pytest.mark.asyncio
    async def test_get_market_news_filters_short_titles(self, collector, mock_success_response):
        """짧은 제목 필터링 테스트 (5자 이하 제외)"""
        mock_success_response.text = '''
        <a href="/news/news_read.naver?article_id=1">짧음</a>
        <a href="/news/news_read.naver?article_id=2">긴 제목의 뉴스입니다</a>
        '''

        with patch.object(collector, '_get_client') as mock_get_client:
            mock_client = AsyncMock()
            mock_client.get = AsyncMock(return_value=mock_success_response)
            mock_get_client.return_value = mock_client

            news = await collector.get_market_news()
            assert len(news) == 1
            assert news[0].title == "긴 제목의 뉴스입니다"

    @pytest.mark.asyncio
    async def test_get_market_news_empty(self, collector, mock_success_response):
        """뉴스가 없는 경우"""
        mock_success_response.text = '<html></html>'

        with patch.object(collector, '_get_client') as mock_get_client:
            mock_client = AsyncMock()
            mock_client.get = AsyncMock(return_value=mock_success_response)
            mock_get_client.return_value = mock_client

            news = await collector.get_market_news()
            assert len(news) == 0

    @pytest.mark.asyncio
    async def test_get_market_news_error(self, collector):
        """에러 시 빈 리스트 반환"""
        with patch.object(collector, '_get_client') as mock_get_client:
            mock_client = AsyncMock()
            mock_client.get = AsyncMock(side_effect=Exception("Error"))
            mock_get_client.return_value = mock_client

            news = await collector.get_market_news()
            assert news == []


# --- get_disclosures 테스트 ---

class TestGetDisclosures:
    """공시 수집 테스트"""

    @pytest.mark.asyncio
    async def test_get_disclosures_returns_list(self, collector, mock_success_response):
        """공시 수집이 리스트를 반환하는지 확인"""
        mock_success_response.text = "{}"

        with patch.object(collector, '_get_client') as mock_get_client:
            mock_client = AsyncMock()
            mock_client.get = AsyncMock(return_value=mock_success_response)
            mock_get_client.return_value = mock_client

            disclosures = await collector.get_disclosures()
            assert isinstance(disclosures, list)

    @pytest.mark.asyncio
    async def test_get_disclosures_with_date(self, collector, mock_success_response):
        """특정 날짜로 공시 조회 - ticker 없으면 빈 리스트 반환"""
        # ticker 없이 호출하면 즉시 빈 리스트 반환 (HTTP 요청 없음)
        disclosures = await collector.get_disclosures(date="2024-01-15")
        assert disclosures == []
        assert isinstance(disclosures, list)

    @pytest.mark.asyncio
    async def test_get_disclosures_with_ticker(self, collector, mock_success_response):
        """특정 종목으로 공시 조회"""
        mock_success_response.text = "{}"

        with patch.object(collector, '_get_client') as mock_get_client:
            mock_client = AsyncMock()
            mock_client.get = AsyncMock(return_value=mock_success_response)
            mock_get_client.return_value = mock_client

            disclosures = await collector.get_disclosures(ticker="005930")
            assert isinstance(disclosures, list)

    @pytest.mark.asyncio
    async def test_get_disclosures_with_date_and_ticker(self, collector, mock_success_response):
        """날짜와 종목 모두 지정하여 공시 조회"""
        mock_success_response.text = "{}"

        with patch.object(collector, '_get_client') as mock_get_client:
            mock_client = AsyncMock()
            mock_client.get = AsyncMock(return_value=mock_success_response)
            mock_get_client.return_value = mock_client

            disclosures = await collector.get_disclosures(
                date="2024-01-15",
                ticker="005930"
            )
            assert isinstance(disclosures, list)

    @pytest.mark.asyncio
    async def test_get_disclosures_error(self, collector):
        """에러 시 빈 리스트 반환"""
        with patch.object(collector, '_get_client') as mock_get_client:
            mock_client = AsyncMock()
            mock_client.get = AsyncMock(side_effect=Exception("Error"))
            mock_get_client.return_value = mock_client

            disclosures = await collector.get_disclosures()
            assert disclosures == []


# --- get_foreign_institution_flow 테스트 ---

class TestGetForeignInstitutionFlow:
    """외국인/기관 수급 테스트"""

    @pytest.mark.asyncio
    async def test_get_flow_returns_dict(self, collector, mock_success_response):
        """수급 정보가 딕셔너리를 반환하는지 확인"""
        mock_success_response.text = "<html></html>"

        with patch.object(collector, '_get_client') as mock_get_client:
            mock_client = AsyncMock()
            mock_client.get = AsyncMock(return_value=mock_success_response)
            mock_get_client.return_value = mock_client

            flow = await collector.get_foreign_institution_flow("005930")

            assert isinstance(flow, dict)
            assert flow["ticker"] == "005930"
            assert "foreign_net_buy" in flow
            assert "institution_net_buy" in flow

    @pytest.mark.asyncio
    async def test_get_flow_with_custom_days(self, collector, mock_success_response):
        """custom days 파라미터 테스트"""
        mock_success_response.text = "<html></html>"

        with patch.object(collector, '_get_client') as mock_get_client:
            mock_client = AsyncMock()
            mock_client.get = AsyncMock(return_value=mock_success_response)
            mock_get_client.return_value = mock_client

            flow = await collector.get_foreign_institution_flow("005930", days=30)

            assert flow["days_analyzed"] == 30

    @pytest.mark.asyncio
    async def test_get_flow_calls_correct_url(self, collector, mock_success_response):
        """올바른 URL 호출 테스트"""
        mock_success_response.text = "<html></html>"

        with patch.object(collector, '_get_client') as mock_get_client:
            mock_client = AsyncMock()
            mock_client.get = AsyncMock(return_value=mock_success_response)
            mock_get_client.return_value = mock_client

            await collector.get_foreign_institution_flow("005930")

            call_url = mock_client.get.call_args[0][0]
            assert "005930" in call_url
            assert "frgn" in call_url

    @pytest.mark.asyncio
    async def test_get_flow_error_returns_error_dict(self, collector):
        """에러 시 error 필드가 포함된 딕셔너리 반환"""
        with patch.object(collector, '_get_client') as mock_get_client:
            mock_client = AsyncMock()
            mock_client.get = AsyncMock(side_effect=Exception("Network error"))
            mock_get_client.return_value = mock_client

            flow = await collector.get_foreign_institution_flow("005930")

            assert "error" in flow
            assert flow["ticker"] == "005930"
            assert flow["foreign_net_buy"] == 0
            assert flow["institution_net_buy"] == 0


# --- close 테스트 ---

class TestClose:
    """리소스 정리 테스트"""

    @pytest.mark.asyncio
    async def test_close_client(self, collector):
        """클라이언트 종료 테스트"""
        mock_client = AsyncMock()
        collector._client = mock_client

        await collector.close()

        mock_client.aclose.assert_called_once()
        assert collector._client is None

    @pytest.mark.asyncio
    async def test_close_without_client(self, collector):
        """클라이언트가 없을 때 close 호출"""
        await collector.close()  # Should not raise
        assert collector._client is None

    @pytest.mark.asyncio
    async def test_close_can_be_called_multiple_times(self, collector):
        """close를 여러 번 호출해도 안전"""
        mock_client = AsyncMock()
        collector._client = mock_client

        await collector.close()
        await collector.close()  # Should not raise

        assert collector._client is None


# --- 통합 테스트 ---

class TestIntegration:
    """통합 테스트"""

    @pytest.mark.asyncio
    async def test_full_workflow(self, collector, mock_success_response):
        """전체 워크플로우 테스트: 뉴스 수집 -> 감성 분석"""
        mock_success_response.text = '''
        <a href="/item/news_read.naver?article_id=1" title="삼성전자 주가 급등">
        <a href="/item/news_read.naver?article_id=2" title="반도체 호재 지속">
        <a href="/item/news_read.naver?article_id=3" title="외국인 매수 확대">
        '''

        with patch.object(collector, '_get_client') as mock_get_client:
            mock_client = AsyncMock()
            mock_client.get = AsyncMock(return_value=mock_success_response)
            mock_get_client.return_value = mock_client

            # 뉴스 수집
            news = await collector.get_stock_news("005930")
            assert len(news) == 3

            # 감성 분석
            sentiment = collector.analyze_sentiment(news)
            assert sentiment["total_count"] == 3
            assert sentiment["positive_count"] > 0
            assert sentiment["sentiment"] == "positive"

    @pytest.mark.asyncio
    async def test_collector_lifecycle(self, collector, mock_success_response):
        """컬렉터 생명주기 테스트"""
        mock_success_response.text = '<a href="/item/news_read.naver?id=1" title="test">'

        # 초기 상태
        assert collector._client is None

        with patch.object(collector, '_get_client') as mock_get_client:
            mock_client = AsyncMock()
            mock_client.get = AsyncMock(return_value=mock_success_response)
            mock_get_client.return_value = mock_client

            # 사용
            await collector.get_stock_news("005930")

        # 종료
        collector._client = AsyncMock()
        await collector.close()
        assert collector._client is None


# --- 실제 네트워크 통합 테스트 ---
# pytest -m integration -s 으로 실행 (출력 확인)
# 네트워크 연결이 필요하며, 외부 서비스 상태에 따라 실패할 수 있음

@pytest.mark.integration
class TestRealNetworkIntegration:
    """실제 네트워크 연결 통합 테스트"""

    @pytest.mark.asyncio
    async def test_real_get_stock_news(self):
        """실제 네이버 금융에서 여러 종목 뉴스 수집"""
        collector = NewsCollector()
        try:
            # 여러 종목 테스트
            tickers = [
                ("005930", "삼성전자"),
                ("000660", "SK하이닉스"),
                ("035720", "카카오"),
            ]
            
            total_collected = 0
            for code, name in tickers:
                news = await collector.get_stock_news(code, limit=5)
                
                assert isinstance(news, list)
                total_collected += len(news)
                
                print(f"\n📰 [{name}({code})] {len(news)}건 수집")
                for i, item in enumerate(news[:2], 1):
                    title = item.title[:35] + "..." if len(item.title) > 35 else item.title
                    print(f"  {i}. {title}")
                
                if len(news) > 0:
                    assert news[0].title is not None
                    assert news[0].source == "네이버금융"
                    assert news[0].url is not None
                    assert "finance.naver.com" in news[0].url or "n.news.naver.com" in news[0].url
            
            # 최소 1개 종목에서는 뉴스가 있어야 함
            print(f"\n✅ 총 {total_collected}건 수집")
            assert total_collected > 0, "모든 종목에서 뉴스가 0건입니다. 파싱 로직을 확인하세요."
            
        finally:
            await collector.close()

    @pytest.mark.asyncio
    async def test_real_get_market_news(self):
        """실제 네이버 금융에서 시장 뉴스 수집"""
        collector = NewsCollector()
        try:
            news = await collector.get_market_news(limit=5)
            
            assert isinstance(news, list)
            
            # 결과 출력
            print(f"\n📈 [시장뉴스] {len(news)}건 수집")
            for i, item in enumerate(news[:3], 1):
                print(f"  {i}. {item.title[:40]}..." if len(item.title) > 40 else f"  {i}. {item.title}")
            
            if len(news) > 0:
                assert news[0].title is not None
                assert len(news[0].title) > 5  # 짧은 제목 필터링 확인
        finally:
            await collector.close()

    @pytest.mark.asyncio
    async def test_real_get_foreign_institution_flow(self):
        """실제 네이버 금융에서 외국인/기관 수급 조회"""
        collector = NewsCollector()
        try:
            flow = await collector.get_foreign_institution_flow("005930", days=10)
            
            assert isinstance(flow, dict)
            
            # 결과 출력
            print(f"\n💰 [수급정보] 삼성전자(005930) - 최근 {flow.get('days_analyzed', 10)}일")
            print(f"  외국인 순매수: {flow.get('foreign_net_buy', 0):,}주")
            print(f"  기관 순매수: {flow.get('institution_net_buy', 0):,}주")
            
            assert flow["ticker"] == "005930"
            assert "foreign_net_buy" in flow
            assert "institution_net_buy" in flow
            assert flow["days_analyzed"] == 10
        finally:
            await collector.close()

    @pytest.mark.asyncio
    async def test_real_get_disclosures(self):
        """실제 네이버 금융에서 공시 조회"""
        collector = NewsCollector()
        try:
            disclosures = await collector.get_disclosures(ticker="005930")
            
            # 결과 출력
            print(f"\n📋 [공시] 삼성전자 {len(disclosures)}건 수집")
            for i, item in enumerate(disclosures[:3], 1):
                print(f"  {i}. {item.title[:40]}..." if len(item.title) > 40 else f"  {i}. {item.title}")
            
            # 현재 구현은 빈 리스트 반환 (placeholder)
            assert isinstance(disclosures, list)
        finally:
            await collector.close()

    @pytest.mark.asyncio
    async def test_real_full_workflow(self):
        """실제 데이터로 전체 워크플로우 테스트"""
        collector = NewsCollector()
        try:
            print("\n🔄 [전체 워크플로우 테스트]")
            
            # 1. 뉴스 수집
            news = await collector.get_stock_news("005930", limit=10)
            assert isinstance(news, list)
            print(f"  1️⃣ 뉴스 수집: {len(news)}건")
            
            # 2. 감성 분석 (뉴스가 있는 경우)
            if len(news) > 0:
                sentiment = collector.analyze_sentiment(news)
                print(f"  2️⃣ 감성 분석: {sentiment['sentiment']} (점수: {sentiment['score']:.1f})")
                print(f"     긍정 {sentiment['positive_count']} / 부정 {sentiment['negative_count']} / 중립 {sentiment['neutral_count']}")
                
                assert "score" in sentiment
                assert "positive_count" in sentiment
                assert "negative_count" in sentiment
                assert "neutral_count" in sentiment
                assert sentiment["total_count"] == len(news)
                assert sentiment["sentiment"] in ["positive", "negative", "neutral"]
                
            # 3. 수급 정보 조회
            flow = await collector.get_foreign_institution_flow("005930")
            assert isinstance(flow, dict)
            print(f"  3️⃣ 수급 정보: 외국인 {flow.get('foreign_net_buy', 0):,}주, 기관 {flow.get('institution_net_buy', 0):,}주")
            
        finally:
            await collector.close()

    @pytest.mark.asyncio
    async def test_real_invalid_ticker(self):
        """존재하지 않는 종목 코드로 조회"""
        collector = NewsCollector()
        try:
            # 잘못된 종목 코드로 조회해도 에러 없이 빈 결과 반환
            news = await collector.get_stock_news("INVALID_TICKER_12345")
            
            print(f"\n⚠️ [잘못된 종목코드] 결과: {len(news)}건 (에러 없이 빈 리스트 반환)")
            
            assert isinstance(news, list)
        finally:
            await collector.close()

    @pytest.mark.asyncio
    async def test_real_client_reuse(self):
        """실제 연결에서 클라이언트 재사용 확인"""
        collector = NewsCollector()
        try:
            # 첫 번째 요청
            await collector.get_stock_news("005930", limit=1)
            client1 = collector._client
            
            # 두 번째 요청
            await collector.get_market_news(limit=1)
            client2 = collector._client
            
            print(f"\n🔗 [클라이언트 재사용] 동일 클라이언트: {client1 is client2}")
            
            # 동일 클라이언트 재사용 확인
            assert client1 is client2
        finally:
            await collector.close()
