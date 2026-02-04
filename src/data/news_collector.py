"""
뉴스 및 공시 수집 모듈

뉴스 헤드라인과 공시 정보를 수집합니다.
"""
from __future__ import annotations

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

        # 네이버 금융 뉴스 페이지 (iframe 소스 URL 직접 접근)
        url = f"https://finance.naver.com/item/news_news.naver?code={ticker}"
        # Referer 헤더가 필요함 - 없으면 빈 결과 반환됨
        referer = f"https://finance.naver.com/item/news.naver?code={ticker}"

        try:
            response = await client.get(url, headers={"Referer": referer})
            response.raise_for_status()
            html = response.text

            # 간단한 파싱 (실제로는 BeautifulSoup 사용 권장)
            news_items = []

            # 뉴스 제목 패턴 (table.type5 내의 a.tit 링크)
            # 패턴: <a href="..." class="tit" ...>제목</a>
            pattern = r'<a[^>]*href="([^"]*)"[^>]*class="tit"[^>]*>([^<]+)</a>'
            matches = re.findall(pattern, html)
            
            # 대체 패턴: title 속성 사용하는 경우
            if not matches:
                pattern = r'<a href="(/item/news_read\.naver\?[^"]+)"[^>]*title="([^"]+)"'
                matches = re.findall(pattern, html)

            for match in matches[:limit]:
                news_url, title = match
                title = title.strip()
                if not title or len(title) < 3:
                    continue
                    
                # URL이 상대 경로인 경우 절대 경로로 변환
                if news_url.startswith('/'):
                    full_url = f"https://finance.naver.com{news_url}"
                elif news_url.startswith('http'):
                    full_url = news_url
                else:
                    full_url = f"https://finance.naver.com/{news_url}"
                    
                news_items.append(NewsItem(
                    title=title,
                    source="네이버금융",
                    url=full_url,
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
            현재는 네이버 금융 공시를 통해 기본 정보를 제공합니다.

        Args:
            date: 기준일 (기본값: 오늘, 현재 사용 안함)
            ticker: 종목 코드 (필수, None이면 빈 리스트 반환)

        Returns:
            list[DisclosureItem]: 공시 목록
        """
        if ticker is None:
            return []
            
        client = await self._get_client()

        # 네이버 금융 공시 정보 (iframe 소스 URL)
        url = f"https://finance.naver.com/item/news_notice.naver?code={ticker}"
        referer = f"https://finance.naver.com/item/news.naver?code={ticker}"

        try:
            response = await client.get(url, headers={"Referer": referer})
            response.raise_for_status()
            html = response.text

            disclosures = []

            # table.type5에서 공시 정보 추출
            # 패턴: <a href="...">공시제목</a>
            # 구조: td.tit > a (제목/링크), td (정보제공), td (날짜)
            pattern = r'<td[^>]*class="tit"[^>]*>\s*<a[^>]*href="([^"]*)"[^>]*>([^<]+)</a>'
            matches = re.findall(pattern, html)
            
            # 대체 패턴
            if not matches:
                pattern = r'<a[^>]*href="(/item/news_notice_read\.naver\?[^"]*)"[^>]*>([^<]+)</a>'
                matches = re.findall(pattern, html)

            for match in matches[:20]:  # 최대 20개
                notice_url, title = match
                title = title.strip()
                if not title or len(title) < 3:
                    continue
                    
                # URL 정규화
                if notice_url.startswith('/'):
                    full_url = f"https://finance.naver.com{notice_url}"
                else:
                    full_url = notice_url
                    
                disclosures.append(DisclosureItem(
                    ticker=ticker,
                    company_name=ticker,  # 종목명은 ticker로 대체
                    title=title,
                    disclosed_at=datetime.now(),
                    report_type="공시",
                    url=full_url,
                ))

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
        # Referer 헤더 필요 - 없으면 빈 페이지 반환
        referer = f"https://finance.naver.com/item/main.naver?code={ticker}"

        try:
            response = await client.get(url, headers={"Referer": referer})
            response.raise_for_status()
            html = response.text

            # table.type2에서 데이터 추출 (두 번째 테이블)
            # 컬럼: 날짜(0), 종가(1), 전일비(2), 등락률(3), 거래량(4), 기관(5), 외국인(6), 보유주(7), 보유율(8)
            foreign_total = 0
            institution_total = 0
            days_parsed = 0
            
            # 날짜가 포함된 행에서 숫자 추출
            # 패턴: YYYY.MM.DD 날짜 뒤에 여러 숫자들
            date_row_pattern = r'<tr[^>]*>.*?(\d{4}\.\d{2}\.\d{2}).*?</tr>'
            date_rows = re.findall(date_row_pattern, html, re.DOTALL)
            
            # 각 행의 td 내 숫자들 추출 (span 태그 내 숫자)
            # span 내 숫자들: 종가, 전일비, 거래량, 기관, 외국인 등
            num_pattern = r'<span[^>]*>([+-]?[\d,]+)</span>'
            
            # 전체 테이블 데이터를 행별로 파싱
            # type2 테이블 내의 tr 찾기
            table_match = re.search(r'<table[^>]*class="[^"]*type2[^"]*"[^>]*>(.*?)</table>', html, re.DOTALL)
            if table_match:
                table_html = table_match.group(1)
                # 두 번째 type2 테이블 찾기 (첫 번째는 증권사 테이블)
                tables = re.findall(r'<table[^>]*class="[^"]*type2[^"]*"[^>]*>(.*?)</table>', html, re.DOTALL)
                if len(tables) >= 2:
                    table_html = tables[1]
                
                # 각 행 처리
                rows = re.findall(r'<tr[^>]*>(.*?)</tr>', table_html, re.DOTALL)
                for row in rows:
                    # 날짜가 있는 행만 처리
                    if not re.search(r'\d{4}\.\d{2}\.\d{2}', row):
                        continue
                    
                    if days_parsed >= days:
                        break
                    
                    # span 태그 내 모든 숫자 추출
                    numbers = re.findall(num_pattern, row)
                    if len(numbers) >= 4:
                        try:
                            # 인덱스 2: 기관 순매매량, 인덱스 3: 외국인 순매매량
                            inst_val = numbers[2].replace(',', '').replace('+', '')
                            frgn_val = numbers[3].replace(',', '').replace('+', '')
                            
                            if inst_val and inst_val != '-':
                                institution_total += int(inst_val)
                            if frgn_val and frgn_val != '-':
                                foreign_total += int(frgn_val)
                            
                            days_parsed += 1
                        except (ValueError, IndexError):
                            continue

            return {
                "ticker": ticker,
                "foreign_net_buy": foreign_total,
                "institution_net_buy": institution_total,
                "days_analyzed": days_parsed if days_parsed > 0 else days,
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
