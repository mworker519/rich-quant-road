# Quant Investment Agent

한국 주식 시장(KOSPI/KOSDAQ)을 대상으로 퀀트 투자를 자동화하는 AI Agent Application입니다.

## 주요 기능

- **멀티에이전트 분석**: LangGraph 기반 기술적/펀더멘털/리스크/센티먼트 분석
- **팩터 투자**: Value, Momentum, Quality, Size 멀티팩터 스코어링
- **백테스팅**: 전략 성과 테스트 및 성과 지표 계산
- **자동 매매**: KIS API 연동 주문 실행 (모의투자 지원)
- **대시보드**: Streamlit 기반 시각화

## 설치

```bash
# python 버전은 3.11로

# 기본 설치
pip install -e .

# LLM 프로바이더 포함
pip install -e ".[openai]"      # OpenAI
pip install -e ".[anthropic]"   # Anthropic
pip install -e ".[all-llm]"     # 전체

# 개발 도구 포함
pip install -e ".[dev]"
```

## 설정

`.env.example`을 `.env`로 복사하고 필요한 값을 설정하세요:

```bash
cp .env.example .env
```

### 필수 설정

```env
# KIS API
KIS_APP_KEY=your_app_key
KIS_APP_SECRET=your_app_secret
KIS_ACCOUNT_NO=12345678-01
KIS_IS_PAPER=true  # 모의투자

# LLM
LLM_PROVIDER=openai
OPENAI_API_KEY=sk-...
```

## 사용법

### 대시보드 실행

```bash
streamlit run src/ui/dashboard.py
```

### CLI 사용

```python
import asyncio
from src.agents import run_analysis

# 종목 분석
result = asyncio.run(run_analysis("005930"))
print(result.summary)
print(f"추천: {result.action} (신뢰도: {result.confidence:.1%})")
```

### 팩터 스크리닝

```python
from src.strategy import FactorStrategy

strategy = FactorStrategy()
top_stocks = strategy.calculate_scores(market="KOSPI", top_n=20)

for stock in top_stocks[:5]:
    print(f"{stock.rank}. {stock.name} ({stock.ticker}): {stock.total_score:.2f}")
```

### 백테스팅

```python
from src.strategy import Backtester

backtester = Backtester(initial_capital=100_000_000)
result = backtester.run(
    tickers=["005930", "000660", "035420"],
    weights=[0.4, 0.3, 0.3],
    start_date="2024-01-01",
    end_date="2024-12-31",
)

print(f"총 수익률: {result.total_return:.1f}%")
print(f"CAGR: {result.cagr:.1f}%")
print(f"Sharpe: {result.sharpe_ratio:.2f}")
print(f"MDD: {result.mdd:.1f}%")
```

## 아키텍처

```
┌─────────────────────────────────────────────┐
│           Supervisor Agent (LangGraph)       │
│    ┌─────────────────────────────────────┐  │
│    │         StateGraph 상태 관리         │  │
│    └─────────────────────────────────────┘  │
│                      │                       │
│    ┌────────┬────────┼────────┬────────┐    │
│    ▼        ▼        ▼        ▼        ▼    │
│ Technical Fundamental Risk  Sentiment  ...  │
│  Agent     Agent    Agent   Agent           │
└─────────────────────────────────────────────┘
                      │
                      ▼
              Signal Generator
                      │
                      ▼
               Order Executor
                      │
                      ▼
                  KIS API
```

## 리스크 경고

> ⚠️ **주의**: 이 소프트웨어는 투자 조언을 제공하지 않습니다.
> 모든 투자 결정은 본인의 책임입니다.

- 기본 설정은 **모의투자**입니다
- 실투자 전 충분한 테스트를 권장합니다
- 손절 설정을 반드시 확인하세요

## 테스트

```bash
pytest tests/ -v
```

## 라이선스

MIT License
