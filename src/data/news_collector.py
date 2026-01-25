"""
뉴스 및 공시 수집 모듈

뉴스 헤드라인과 공시 정보를 수집합니다.
"""

import re
from datetime import datetime, timedelta
from typing import Any

import httpx
from pydantic import BaseModel


class NewsItem(BaseModel):
    """뉴스 아이템"""

    title: str
    source: str
    published_at: datetime | None = None
    url: str | None = None
    summary: str | None = None


class DisclosureItem(BaseModel):
    """공시 아이템"""

    ticker: str
    company_name: str
    title: str
    disclosed_at: datetime
    report_type: str
    url: str | None = None


class NewsCollector:
    """
    뉴스 및 공시 수집기

    네이버 금융 뉴스, DART 공시 등을 수집합니다.

    사용 예시:
        collector = NewsCollector()

        # 종목 뉴스
        news = await collector.get_stock_news("005930")

        # 오늘 공시
        disclosures = await collector.get_disclosures()
    """

    def __init__(self) -> None:
        """초기화"""
        self._client: httpx.AsyncClient | None = None

    async def _get_client(self) -> httpx.AsyncClient:
        """HTTP 클라이언트 반환"""
        if self._client is None:
            self._client = httpx.AsyncClient(
                timeout=30.0,
                headers={
                    "User-Agent": (
                        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                        "AppleWebKit/537.36 (KHTML, like Gecko) "
                        "Chrome/120.0.0.0 Safari/537.36"
                    ),
                },
            )
        return self._client

    async def close(self) -> None:
        """HTTP 클라이언트 종료"""
        if self._client:
            await self._client.aclose()
            self._client = None

    async def get_stock_news(
        self,
        ticker: str,
        limit: int = 10,
    ) -> list[NewsItem]:
        """
        특정 종목의 뉴스를 수집합니다.

        Args:
            ticker: 종목 코드
            limit: 수집할 뉴스 수

        Returns:
            list[NewsItem]: 뉴스 목록
        """
        client = await self._get_client()

        # 네이버 금융 뉴스 페이지
        url = f"https://finance.naver.com/item/news.naver?code={ticker}"

        try:
            response = await client.get(url)
            response.raise_for_status()
            html = response.text

            # 간단한 파싱 (실제로는 BeautifulSoup 사용 권장)
            news_items = []

            # 뉴스 제목 패턴
            pattern = r'<a href="(/item/news_read\.naver\?[^"]+)"[^>]*title="([^"]+)"'
            matches = re.findall(pattern, html)

            for match in matches[:limit]:
                news_url, title = match
                news_items.append(NewsItem(
                    title=title,
                    source="네이버금융",
                    url=f"https://finance.naver.com{news_url}",
                ))

            return news_items

        except Exception as e:
            # 에러 시 빈 리스트 반환
            print(f"뉴스 수집 실패: {e}")
            return []

    async def get_market_news(
        self,
        limit: int = 20,
    ) -> list[NewsItem]:
        """
        시장 전체 뉴스를 수집합니다.

        Args:
            limit: 수집할 뉴스 수

        Returns:
            list[NewsItem]: 뉴스 목록
        """
        client = await self._get_client()

        # 네이버 금융 시장 뉴스
        url = "https://finance.naver.com/news/mainnews.naver"

        try:
            response = await client.get(url)
            response.raise_for_status()
            html = response.text

            news_items = []

            # 메인 뉴스 패턴
            pattern = r'<a href="(/news/news_read\.naver\?[^"]+)"[^>]*>([^<]+)</a>'
            matches = re.findall(pattern, html)

            for match in matches[:limit]:
                news_url, title = match
                title = title.strip()
                if title and len(title) > 5:
                    news_items.append(NewsItem(
                        title=title,
                        source="네이버금융",
                        url=f"https://finance.naver.com{news_url}",
                    ))

            return news_items

        except Exception as e:
            print(f"시장 뉴스 수집 실패: {e}")
            return []

    async def get_disclosures(
        self,
        date: str | None = None,
        ticker: str | None = None,
    ) -> list[DisclosureItem]:
        """
        공시 정보를 수집합니다.

        Note:
            DART API 연동 시 더 상세한 정보를 얻을 수 있습니다.
            현재는 KRX 공시를 통한 기본 정보만 제공합니다.

        Args:
            date: 기준일 (기본값: 오늘)
            ticker: 특정 종목 필터 (None이면 전체)

        Returns:
            list[DisclosureItem]: 공시 목록
        """
        if date is None:
            date = datetime.now().strftime("%Y%m%d")
        else:
            date = date.replace("-", "")

        client = await self._get_client()

        # KIND 공시 정보
        url = "https://kind.krx.co.kr/disclosure/todaydisclosure.do"
        params = {
            "method": "searchTodayDisclosureSub",
            "currentPageSize": "100",
            "pageIndex": "1",
            "orderMode": "0",
            "orderStat": "D",
            "marketType": "",
            "searchCodeType": "",
            "searchCorpName": ticker or "",
            "repIsuSrtCd": "",
        }

        try:
            response = await client.get(url, params=params)
            response.raise_for_status()

            # KIND는 JSON 형식으로 응답
            # 실제 구현 시 응답 형식에 맞게 파싱 필요
            disclosures = []

            # Placeholder - 실제 파싱 로직 필요
            # 현재는 빈 리스트 반환
            return disclosures

        except Exception as e:
            print(f"공시 수집 실패: {e}")
            return []

    async def get_foreign_institution_flow(
        self,
        ticker: str,
        days: int = 20,
    ) -> dict[str, Any]:
        """
        외국인/기관 수급 동향을 수집합니다.

        Args:
            ticker: 종목 코드
            days: 조회 일수

        Returns:
            dict: 수급 동향 정보
        """
        client = await self._get_client()

        # 네이버 금융 외국인/기관 매매 동향
        url = f"https://finance.naver.com/item/frgn.naver?code={ticker}"

        try:
            response = await client.get(url)
            response.raise_for_status()
            html = response.text

            # 간단한 분석 결과 반환
            # 실제로는 상세 파싱 필요
            return {
                "ticker": ticker,
                "foreign_net_buy": 0,  # 외국인 순매수
                "institution_net_buy": 0,  # 기관 순매수
                "days_analyzed": days,
            }

        except Exception as e:
            print(f"수급 정보 수집 실패: {e}")
            return {
                "ticker": ticker,
                "foreign_net_buy": 0,
                "institution_net_buy": 0,
                "error": str(e),
            }

    def analyze_sentiment(
        self,
        news_items: list[NewsItem],
    ) -> dict[str, Any]:
        """
        뉴스 목록의 감성을 분석합니다.

        Note:
            간단한 키워드 기반 분석입니다.
            더 정확한 분석을 위해서는 LLM을 활용하세요.

        Args:
            news_items: 뉴스 목록

        Returns:
            dict: 감성 분석 결과
        """
        positive_keywords = [
            "상승", "급등", "호재", "성장", "수혜", "기대", "최고",
            "돌파", "강세", "매수", "추천", "목표가", "상향",
        ]
        negative_keywords = [
            "하락", "급락", "악재", "우려", "리스크", "손실",
            "최저", "폭락", "약세", "매도", "경고", "하향",
        ]

        positive_count = 0
        negative_count = 0
        neutral_count = 0

        for news in news_items:
            title = news.title
            is_positive = any(kw in title for kw in positive_keywords)
            is_negative = any(kw in title for kw in negative_keywords)

            if is_positive and not is_negative:
                positive_count += 1
            elif is_negative and not is_positive:
                negative_count += 1
            else:
                neutral_count += 1

        total = len(news_items)
        if total == 0:
            score = 0
        else:
            # -100 ~ +100 스케일
            score = ((positive_count - negative_count) / total) * 100

        return {
            "score": score,
            "positive_count": positive_count,
            "negative_count": negative_count,
            "neutral_count": neutral_count,
            "total_count": total,
            "sentiment": (
                "positive" if score > 20
                else "negative" if score < -20
                else "neutral"
            ),
        }
