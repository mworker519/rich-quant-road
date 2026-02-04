# 재무 데이터 수집 및 저장 구현 계획

**작성일**: 2026-02-04

## 목표 설명
일별 재무 데이터(PER, PBR, **시가총액** 등)를 수집하여 로컬 SQLite 데이터베이스에 저장하는 메커니즘을 구현합니다.
- **데이터베이스**: `config.py`에 정의된 `sqlite:///./data/quant_agent.db`를 사용합니다.
- **테이블**: `daily_fundamentals` (PK: `ticker` + `date` 복합 키)

## 데이터 수집 전략 (Data Collection Strategy)
다음 전략을 통해 데이터 수집의 **효율성**과 **안정성**을 확보합니다.

### 1. 기간 설정 및 자동 업데이트 (Auto Update)
- **Gap Filling**: 매 실행 시, DB의 **마지막 수집일**을 확인하고, 그 **다음 날**부터 **오늘**까지의 데이터를 자동으로 채웁니다.
- **최초 실행**: DB가 비어있다면 설정된 시작일(기본값: 2024-01-01)부터 수집합니다.

### 2. 휴장일 최적화 (Trading Day Optimization)
- **개장일 조회**: 무조건 모든 날짜를 순회하는 것이 아니라, `pykrx.get_market_trading_days(start, end)`를 사용하여 **실제 시장이 열린 날짜** 리스트를 먼저 확보합니다.
- **불필요한 호출 제거**: 주말 및 공휴일에는 API 호출을 하지 않아 속도를 높입니다.

### 3. 안정성 및 로깅 (Stability & Logging)
- **재시도 로직 (Retry)**: 네트워크 불안정 등으로 데이터 수집 실패 시, 최대 3회까지 재시도를 수행합니다.
- **속도 조절 (Rate Limiting)**: 과거 데이터(수개월 치)를 한 번에 수집할 때, 차단 방지를 위해 각 일자 수집 사이에 **1초의 지연(Delay)**을 둡니다.
- **로깅 (Logging)**: `logging.info`를 통해 수집 진행률("Collecting 20240102... 15/100")과 이슈를 기록합니다.

## 데이터 흐름도
```mermaid
sequenceDiagram
    participant Scheduler as Scheduler/User
    participant Collector as FundamentalDataCollector
    participant Pykrx as pykrx API
    participant DB as SQLite DB

    Note over Scheduler, DB: 자동 업데이트 (Gap Filling) 시나리오

    Scheduler->>Collector: update_fundamental_data()
    Collector->>DB: get_last_updated_date()
    DB-->>Collector: 마지막 수집일 (예: 2024-01-01)
    
    Collector->>Pykrx: get_trading_days(2024-01-02, Today)
    Pykrx-->>Collector: [2024-01-02, 2024-01-03, ...] (개장일 리스트)

    loop Every TRADING Date
        Note right of Collector: 1초 지연 (Rate Limit)
        Collector->>Pykrx: try: get_market_fundamental(date)
        alt Success
            Collector->>Pykrx: get_market_cap(date)
            Collector->>DB: Upsert
            Collector->>Scheduler: Log Success
        else Failure
            Collector->>Collector: Retry (Max 3)
            Collector->>Scheduler: Log Error
        end
    end
    
    Collector-->>Scheduler: 업데이트 완료
```

## 데이터 소스 및 라이브러리
### 사용 라이브러리
- **`pykrx`**: NAVER Finance 등에서 KRX(한국거래소) 데이터를 스크래핑하여 제공하는 파이썬 라이브러리입니다.
    - 함수: `stock.get_market_fundamental_by_ticker(date, market)`
    - 함수: `stock.get_market_cap_by_ticker(date, market)`
    - 함수: `stock.get_market_trading_days(start, end)`

### 수집 대상 데이터 (컬럼 상세)
`ticker`와 `date`를 복합 키로 사용하여 다음 데이터를 저장합니다.
1. **BPS**: 주당순자산가치 (원)
2. **PER**: 주가수익비율 (배)
3. **PBR**: 주가순자산비율 (배)
4. **EPS**: 주당순이익 (원)
5. **DIV**: 배당수익률 (%)
6. **DPS**: 주당배당금 (원)
7. **Market Cap**: 시가총액 (원)

## 구현 명세

### 1. 데이터베이스 인프라
**파일**: `src/database.py` (신규), `src/data/models.py` (신규)
- **`DailyFundamental` 모델**:
    - 테이블명: `daily_fundamentals`
    - 컬럼: `ticker` (PK), `date` (PK), `market`, `bps`, `per`, `pbr`, `eps`, `div`, `dps`, `market_cap`

### 2. 데이터 수집 로직
**파일**: `src/data/fundamental_data.py` (수정)
- **`save_daily_fundamental(date, market)`**: 특정 하루의 데이터를 수집 및 저장.
- **`update_fundamental_data()`**:
    - DB에서 `max(date)` 조회.
    - `pykrx`로 **개장일 리스트** 조회.
    - 개장일에 대해서만 루프 실행, `time.sleep(1)` 적용, `try-except`로 재시도 로직 구현.

## 클래스 구조도 (Class Diagram)
```mermaid
classDiagram
    class DailyFundamental {
        +String ticker
        +String date
        +String market
        +Float bps
        +Float per
        +Float pbr
        +Float eps
        +Float div
        +Float dps
        +Float market_cap
    }

    class FundamentalDataCollector {
        +get_fundamental(ticker, start_date, end_date)
        +save_daily_fundamental(date, market)
        +update_fundamental_data()
        -get_trading_days(start, end)
    }

    class Database {
        +Engine engine
        +SessionLocal session
    }

    FundamentalDataCollector ..> DailyFundamental : Creates & Saves
    FundamentalDataCollector ..> Database : Uses Session
```

### 3. 검증 계획
**파일**: `tests/test_data_collection.py` (신규)
- `FundamentalDataCollector`의 업데이트 로직이 누락된 **개장일**을 정상적으로 채우는지 확인.
- 주말/휴장일이 리스트에 포함되지 않는지 확인.
- 데이터베이스에 데이터가 정상적으로 저장되는지 조회.
