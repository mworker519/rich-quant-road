# NewsCollector 모듈 아키텍처

## 개요

`NewsCollector`는 뉴스 및 공시 데이터를 수집하고 감성 분석을 수행하는 모듈입니다.
이 문서는 `NewsCollector`가 다른 모듈들과 어떻게 상호작용하는지 설명합니다.

---

## Class Diagram

### 1. NewsCollector 및 데이터 모델

### 1. NewsCollector 및 데이터 모델

```
+----------------+       +-------------------+
|    NewsItem    |       |  DisclosureItem   |
+----------------+       +-------------------+
| +title         |       | +ticker           |
| +source        |<------+ +company_name     |
| +published_at  |       | +title            |
| +url           |       | +disclosed_at     |
| +summary       |       | +report_type      |
+----------------+       | +url              |
                         +-------------------+
                                  ^
                                  | creates
+---------------------------------+-------+
|          NewsCollector                  |
+-----------------------------------------+
| -_client                                |
| +get_stock_news(ticker, limit)          |
| +get_market_news(limit)                 |
| +get_disclosures(date, ticker)          |
| +get_foreign_institution_flow(ticker..) |
| +analyze_sentiment(news_items)          |
| +close()                                |
+-----------------------------------------+
```

### 2. SentimentAgent 의존성

```
+-------------------------------------------------+
|                 SentimentAgent                  |
+-------------------------------------------------+
| -news_collector                                 |
| -fundamental_data                               |
| -use_llm                                        |
| -_llm                                           |
| +analyze(ticker)                                |
| +batch_analyze(tickers)                         |
+------------------------+------------------------+
                         |
        uses             |            uses
+--------------------|---+---|--------------------+
|                    |       |                    |
v                    v       v                    v
+----------------+  +-----------------+  +-----------------+
| NewsCollector  |  | FundamentalData |  | BaseLLMProvider |
+----------------+  |    Collector    |  +-----------------+
| +get_stock..   |  +-----------------+  | +chat()         |
| +analyze_sen.. |  | +get_trading..  |  +-----------------+
+----------------+  +-----------------+           ^
                                                  | (optional)
Produces:                                         |
+--------------------+                            |
|  SentimentSignal   |                            |
+--------------------+                            |
| +ticker, signal... |                            |
+--------------------+                            |
```

### 3. SupervisorAgent 전체 구조

```
                         +-----------------------+
                         |    SupervisorAgent    |
                         +-----------------------+
                         | +analyze(ticker)      |
                         | +batch_analyze()      |
                         +-----------+-----------+
                                     |
          +--------------+-----------+-----------+--------------+
          |              |           |           |              |
          v              v           v           v              v
  +--------------+ +------------+ +---------+ +--------------+ +-------------+
  |TechnicalAgent| |Fundamental | |RiskAgent| |SentimentAgent| |Inv.Decision |
  +--------------+ |   Agent    | +---------+ +--------------+ +-------------+
  | +analyze()   | +------------+ |+analyze | | +analyze()   | | +action...  |
  +--------------+ | +analyze() | +---------+ +--------------+ +-------------+
                   +------------+
```

---

## Sequence Diagram

### 1. 종목 분석 전체 흐름

```
Client      Supervisor     Sentiment       News         Fund         LLM
  |             |              |            |            |            |
  |---analyze-->|              |            |            |            |
  |             |---analyze--->|            |            |            |
  |             |              |--get_news->|            |            |
  |             |              |            |---HTTP---->| (Naver)    |
  |             |              |            |<--HTML-----|            |
  |             |              |<-NewsItems-|            |            |
  |             |              |            |            |            |
  |             |              | (if LLM)   |            |            |
  |             |              |---chat----------------->|            |
  |             |              |<--Response--------------|            |
  |             |              |            |            |            |
  |             |              | (else)     |            |            |
  |             |              |--analyze-->|            |            |
  |             |              |<-sentiment-|            |            |
  |             |              |            |            |            |
  |             |              |--get_flow-------------->|            |
  |             |              |            |            |--API------>| (KRX)
  |             |              |            |            |<-Data------|
  |             |              |<-flow data--------------|            |
  |             |              |            |            |            |
  |             |<-SentSignal--|            |            |            |
  |<--Decision--|              |            |            |            |
  |             |              |            |            |            |
```

### 2. NewsCollector 내부 동작

```
Agent         NewsCollector      AsyncClient       Naver Finance
  |                 |                 |                 |
  |---get_news----->|                 |                 |
  |                 |--_get_client--->|                 |
  |                 |                 |                 |
  |                 |----get(url)---->|                 |
  |                 |                 |------GET------->|
  |                 |                 |<----HTML--------|
  |                 |<---Response-----|                 |
  |                 |                 |                 |
  |                 |--parse HTML---->|                 |
  |<--NewsItems-----|                 |                 |
  |                 |                 |                 |
  |--analyze_sent-->|                 |                 |
  |                 |--calc score---->|                 |
  |<--sentiment-----|                 |                 |
  |                 |                 |                 |
```

### 3. 공시 수집 흐름

```
Caller        NewsCollector      AsyncClient       KRX KIND
  |                 |                 |                 |
  |--get_disclos--->|                 |                 |
  |                 |----get(url)---->|                 |
  |                 |                 |------GET------->|
  |                 |                 |<----Resp--------|
  |                 |<---Response-----|                 |
  |                 |                 |                 |
  |                 |--parse resp---->|                 |
  |<--DisclosItems--|                 |                 |
  |                 |                 |                 |
```

---

## 모듈 의존성 요약

```
┌─────────────────────────────────────────────────────────────────┐
│                        SupervisorAgent                          │
│                (LangGraph StateGraph 기반 조율)                  │
└─────────────────────────────────────────────────────────────────┘
                              │
          ┌───────────────────┼───────────────────┐
          │                   │                   │
          ▼                   ▼                   ▼
  ┌───────────────┐  ┌───────────────┐  ┌───────────────┐
  │TechnicalAgent │  │FundamentalAgent│  │  RiskAgent    │
  └───────────────┘  └───────────────┘  └───────────────┘
                              │
                              ▼
                    ┌─────────────────┐
                    │ SentimentAgent  │
                    └─────────────────┘
                              │
          ┌───────────────────┼───────────────────┐
          │                   │                   │
          ▼                   ▼                   ▼
  ┌───────────────┐  ┌───────────────────┐  ┌──────────────┐
  │ NewsCollector │  │FundamentalData    │  │BaseLLMProvider│
  │               │  │    Collector      │  │  (optional)  │
  └───────────────┘  └───────────────────┘  └──────────────┘
          │                   │
          ▼                   ▼
  ┌───────────────┐  ┌───────────────┐
  │ Naver Finance │  │    pykrx      │
  │   KRX KIND    │  │              │
  └───────────────┘  └───────────────┘
```

---

## 데이터 흐름

| 단계 | 소스 | 대상 | 데이터 |
|------|------|------|--------|
| 1 | SupervisorAgent | SentimentAgent | ticker |
| 2 | SentimentAgent | NewsCollector | ticker, limit |
| 3 | NewsCollector | Naver Finance | HTTP Request |
| 4 | Naver Finance | NewsCollector | HTML |
| 5 | NewsCollector | SentimentAgent | NewsItem list |
| 6 | SentimentAgent | NewsCollector | NewsItem list |
| 7 | NewsCollector | SentimentAgent | sentiment dict |
| 8 | SentimentAgent | FundamentalDataCollector | ticker, date range |
| 9 | FundamentalDataCollector | pykrx | API call |
| 10 | pykrx | FundamentalDataCollector | DataFrame |
| 11 | SentimentAgent | SupervisorAgent | SentimentSignal |
| 12 | SupervisorAgent | Client | InvestmentDecision |

---

## 주요 클래스 설명

### NewsCollector

| 메서드 | 설명 | 반환 타입 |
|--------|------|-----------|
| `get_stock_news(ticker, limit)` | 종목별 뉴스 수집 | `list[NewsItem]` |
| `get_market_news(limit)` | 시장 전체 뉴스 수집 | `list[NewsItem]` |
| `get_disclosures(date, ticker)` | 공시 정보 수집 | `list[DisclosureItem]` |
| `get_foreign_institution_flow(ticker, days)` | 외국인/기관 수급 동향 | `dict` |
| `analyze_sentiment(news_items)` | 키워드 기반 감성 분석 | `dict` |

### SentimentAgent

| 메서드 | 설명 | 반환 타입 |
|--------|------|-----------|
| `analyze(ticker)` | 종목 센티먼트 종합 분석 | `SentimentSignal` |
| `_analyze_news(ticker)` | 뉴스 감성 분석 | `dict` |
| `_analyze_flow(ticker)` | 외국인/기관 수급 분석 | `dict` |
| `_calc_score(news, flow)` | 종합 점수 계산 | `tuple` |

---

## 파일 위치

| 모듈 | 경로 |
|------|------|
| NewsCollector | `src/data/news_collector.py` |
| FundamentalDataCollector | `src/data/fundamental_data.py` |
| SentimentAgent | `src/agents/sentiment_agent.py` |
| SupervisorAgent | `src/agents/supervisor.py` |
| BaseLLMProvider | `src/llm/base.py` |
