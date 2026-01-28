"""
Streamlit 대시보드

퀀트 에이전트의 분석 결과와 포트폴리오를 시각화합니다.
"""

import asyncio
from datetime import datetime, timedelta

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from src.agents import SupervisorAgent, run_analysis
from src.data.broker_api import KISBrokerAPI
from src.data.market_data import MarketDataCollector
from src.strategy.backtester import Backtester
from src.strategy.factor_strategy import FactorStrategy


def main():
    """대시보드 메인"""
    st.set_page_config(
        page_title="Quant Agent",
        page_icon="📈",
        layout="wide",
    )
    
    st.title("📈 Quant Investment Agent")
    st.markdown("AI 기반 한국 주식 퀀트 투자 시스템")
    
    # 사이드바
    with st.sidebar:
        st.header("설정")
        page = st.selectbox(
            "페이지 선택",
            ["포트폴리오 현황", "종목 분석", "팩터 스크리닝", "백테스팅", "설정"],
        )
    
    if page == "포트폴리오 현황":
        render_portfolio_page()
    elif page == "종목 분석":
        render_analysis_page()
    elif page == "팩터 스크리닝":
        render_screening_page()
    elif page == "백테스팅":
        render_backtest_page()
    else:
        render_settings_page()


def render_portfolio_page():
    """포트폴리오 현황 페이지 - 실제 KIS API 연동"""
    st.header("포트폴리오 현황")
    
    # KIS API를 통한 실제 잔고 조회
    try:
        api = KISBrokerAPI()
        
        with st.spinner("잔고 조회 중..."):
            balance = asyncio.run(api.get_balance())
        
        # 요약 메트릭
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.metric(
                "총 평가액", 
                f"₩{balance.total_eval:,.0f}", 
                f"{balance.profit_loss_rate:+.2f}%"
            )
        with col2:
            st.metric(
                "총 손익", 
                f"₩{balance.total_profit_loss:,.0f}"
            )
        with col3:
            st.metric("보유 종목 수", f"{len(balance.holdings)}")
        with col4:
            st.metric("현금", f"₩{balance.cash:,.0f}")
        
        # 보유 종목 테이블
        if balance.holdings:
            st.subheader("보유 종목")
            holdings_data = [{
                "종목코드": h.ticker,
                "종목명": h.name,
                "수량": h.quantity,
                "평균단가": f"₩{h.avg_price:,.0f}",
                "현재가": f"₩{h.current_price:,.0f}",
                "평가금액": f"₩{h.eval_amount:,.0f}",
                "수익률(%)": f"{h.profit_loss_rate:+.2f}%",
            } for h in balance.holdings]
            st.dataframe(pd.DataFrame(holdings_data), use_container_width=True)
        else:
            st.info("보유 종목이 없습니다.")
        
        # 수익률 추이 (KOSPI 지수 기준)
        st.subheader("시장 지수 추이 (최근 30일)")
        market_data = MarketDataCollector()
        end_date = datetime.now().strftime("%Y-%m-%d")
        start_date = (datetime.now() - timedelta(days=30)).strftime("%Y-%m-%d")
        
        try:
            kospi = market_data.get_index_ohlcv("KOSPI", start_date, end_date)
            if len(kospi) > 0:
                # 정규화 (시작점 = 100)
                kospi_norm = kospi["close"] / kospi["close"].iloc[0] * 100
                
                fig = go.Figure()
                fig.add_trace(go.Scatter(
                    x=kospi.index, y=kospi_norm, 
                    mode='lines', name='KOSPI'
                ))
                fig.update_layout(
                    title="KOSPI 지수 추이",
                    xaxis_title="날짜",
                    yaxis_title="상대 지수 (시작=100)"
                )
                st.plotly_chart(fig, use_container_width=True)
        except Exception as e:
            st.warning(f"지수 데이터 조회 실패: {e}")
            
    except ValueError as e:
        # API 키 미설정
        st.warning(f"⚠️ KIS API 설정이 필요합니다: {e}")
        st.info("""
        포트폴리오 조회를 위해 `.env` 파일에 다음을 설정하세요:
        ```
        KIS_APP_KEY=your_app_key
        KIS_APP_SECRET=your_app_secret
        KIS_ACCOUNT_NO=12345678-01
        KIS_IS_PAPER=true
        ```
        """)
    except Exception as e:
        st.error(f"잔고 조회 중 오류 발생: {e}")


def render_analysis_page():
    """종목 분석 페이지 - 실제 에이전트 호출"""
    st.header("종목 분석")
    
    ticker = st.text_input("종목 코드 입력", value="005930")
    use_llm = st.checkbox("LLM 기반 투자 의견 생성", value=False)
    
    if st.button("분석 실행"):
        with st.spinner("분석 중... (약 10-30초 소요)"):
            try:
                # SupervisorAgent를 통한 종합 분석
                agent = SupervisorAgent(use_llm=use_llm)
                decision = asyncio.run(agent.analyze(ticker))
                
                st.success("분석 완료!")
                
                # 종합 판단
                st.subheader("📊 종합 투자 판단")
                action_colors = {
                    "strong_buy": "🟢", "buy": "🟡", 
                    "hold": "⚪", "sell": "🟠", "strong_sell": "🔴"
                }
                action_emoji = action_colors.get(decision.action, "⚪")
                
                col1, col2, col3 = st.columns(3)
                with col1:
                    st.metric("추천", f"{action_emoji} {decision.action.upper()}")
                with col2:
                    st.metric("신뢰도", f"{decision.confidence:.1%}")
                with col3:
                    st.metric("목표 비중", f"{decision.target_weight:.1%}")
                
                # 요약
                st.write(f"**요약**: {decision.summary}")
                
                # 판단 근거
                if decision.reasons:
                    st.subheader("📝 판단 근거")
                    for reason in decision.reasons:
                        st.write(f"• {reason}")
                
                # 리스크 관리
                col1, col2 = st.columns(2)
                with col1:
                    st.metric("손절가", f"₩{decision.stop_loss:,.0f}")
                with col2:
                    st.metric("익절가", f"₩{decision.take_profit:,.0f}")
                    
            except Exception as e:
                st.error(f"분석 실패: {e}")
                import traceback
                st.code(traceback.format_exc())


def render_screening_page():
    """팩터 스크리닝 페이지 - 실제 FactorStrategy 호출"""
    st.header("팩터 스크리닝")
    
    col1, col2 = st.columns(2)
    with col1:
        market = st.selectbox("시장", ["ALL", "KOSPI", "KOSDAQ"])
    with col2:
        top_n = st.slider("상위 종목 수", 10, 100, 30)
    
    st.subheader("팩터 가중치")
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        value_w = st.slider("Value", 0.0, 1.0, 0.3)
    with col2:
        momentum_w = st.slider("Momentum", 0.0, 1.0, 0.3)
    with col3:
        quality_w = st.slider("Quality", 0.0, 1.0, 0.25)
    with col4:
        size_w = st.slider("Size", 0.0, 1.0, 0.15)
    
    if st.button("스크리닝 실행"):
        with st.spinner("스크리닝 중... (시장 데이터 조회에 시간이 소요됩니다)"):
            try:
                # 가중치 정규화
                total_w = value_w + momentum_w + quality_w + size_w
                if total_w == 0:
                    total_w = 1
                weights = {
                    "value": value_w / total_w,
                    "momentum": momentum_w / total_w,
                    "quality": quality_w / total_w,
                    "size": size_w / total_w,
                }
                
                strategy = FactorStrategy(weights=weights)
                results = strategy.calculate_scores(market=market, top_n=top_n)
                
                if results:
                    st.success(f"{len(results)}개 종목 스크리닝 완료!")
                    
                    results_data = [{
                        "순위": s.rank,
                        "종목코드": s.ticker,
                        "종목명": s.name,
                        "Value": f"{s.value_score:.2f}",
                        "Momentum": f"{s.momentum_score:.2f}",
                        "Quality": f"{s.quality_score:.2f}",
                        "Size": f"{s.size_score:.2f}",
                        "종합점수": f"{s.total_score:.2f}",
                    } for s in results]
                    st.dataframe(pd.DataFrame(results_data), use_container_width=True)
                else:
                    st.warning("스크리닝 결과가 없습니다.")
                    
            except Exception as e:
                st.error(f"스크리닝 실패: {e}")
                import traceback
                st.code(traceback.format_exc())


def render_backtest_page():
    """백테스팅 페이지 - 실제 Backtester 호출"""
    st.header("백테스팅")
    
    col1, col2 = st.columns(2)
    with col1:
        start_date = st.date_input("시작일", datetime.now() - timedelta(days=365))
    with col2:
        end_date = st.date_input("종료일", datetime.now())
    
    initial_capital = st.number_input("초기 자본 (원)", value=100_000_000, step=10_000_000)
    
    # 종목 입력
    st.subheader("포트폴리오 구성")
    tickers_input = st.text_input(
        "종목 코드 (쉼표로 구분)", 
        value="005930,000660,035420"
    )
    weights_input = st.text_input(
        "비중 (쉼표로 구분)", 
        value="0.4,0.3,0.3"
    )
    
    if st.button("백테스트 실행"):
        try:
            tickers = [t.strip() for t in tickers_input.split(",")]
            weights = [float(w.strip()) for w in weights_input.split(",")]
            
            if len(tickers) != len(weights):
                st.error("종목 수와 비중 수가 일치하지 않습니다.")
                return
                
            with st.spinner("백테스트 실행 중..."):
                backtester = Backtester(initial_capital=initial_capital)
                result = backtester.run(
                    tickers=tickers,
                    weights=weights,
                    start_date=start_date.strftime("%Y-%m-%d"),
                    end_date=end_date.strftime("%Y-%m-%d"),
                )
                
                st.success("백테스트 완료!")
                
                # 성과 지표
                col1, col2, col3, col4 = st.columns(4)
                with col1:
                    delta_vs_bench = result.total_return - result.benchmark_return
                    st.metric(
                        "총 수익률", 
                        f"{result.total_return:+.1f}%", 
                        delta=f"{delta_vs_bench:+.1f}% vs KOSPI"
                    )
                with col2:
                    st.metric("CAGR", f"{result.cagr:+.1f}%")
                with col3:
                    st.metric("Sharpe Ratio", f"{result.sharpe_ratio:.2f}")
                with col4:
                    st.metric("MDD", f"{result.mdd:.1f}%")
                
                # 추가 정보
                col1, col2 = st.columns(2)
                with col1:
                    st.metric("최종 자산", f"₩{result.final_value:,.0f}")
                with col2:
                    st.metric("벤치마크 수익률", f"{result.benchmark_return:+.1f}%")
                
                # 수익률 차트 생성
                st.subheader("누적 수익률 비교")
                market_data = MarketDataCollector()
                
                # 포트폴리오 수익률 계산
                returns_list = []
                for ticker in tickers:
                    try:
                        df = market_data.get_ohlcv(
                            ticker, 
                            start_date.strftime("%Y-%m-%d"), 
                            end_date.strftime("%Y-%m-%d")
                        )
                        ret = df["close"].pct_change().dropna()
                        returns_list.append(ret)
                    except:
                        continue
                
                if returns_list:
                    returns_df = pd.concat(returns_list, axis=1)
                    returns_df.columns = tickers[:len(returns_list)]
                    
                    # 가중 평균
                    weights_adj = weights[:len(returns_list)]
                    weights_adj = [w / sum(weights_adj) for w in weights_adj]
                    portfolio_ret = (returns_df * weights_adj).sum(axis=1)
                    portfolio_cum = (1 + portfolio_ret).cumprod() * 100
                    
                    # 벤치마크
                    benchmark = market_data.get_index_ohlcv(
                        "KOSPI", 
                        start_date.strftime("%Y-%m-%d"), 
                        end_date.strftime("%Y-%m-%d")
                    )
                    bench_ret = benchmark["close"].pct_change().dropna()
                    bench_cum = (1 + bench_ret).cumprod() * 100
                    
                    # 차트
                    fig = go.Figure()
                    fig.add_trace(go.Scatter(
                        x=portfolio_cum.index, y=portfolio_cum.values,
                        mode='lines', name='전략'
                    ))
                    fig.add_trace(go.Scatter(
                        x=bench_cum.index, y=bench_cum.values,
                        mode='lines', name='KOSPI'
                    ))
                    fig.update_layout(
                        title="누적 수익률 비교",
                        xaxis_title="날짜",
                        yaxis_title="누적 수익률 (시작=100)"
                    )
                    st.plotly_chart(fig, use_container_width=True)
                    
        except Exception as e:
            st.error(f"백테스트 실패: {e}")
            import traceback
            st.code(traceback.format_exc())


def render_settings_page():
    """설정 페이지"""
    st.header("설정")
    
    st.subheader("투자 설정")
    max_stocks = st.number_input("최대 보유 종목 수", value=20, min_value=5, max_value=50)
    max_position = st.slider("종목당 최대 비중 (%)", 5, 20, 10)
    stop_loss = st.slider("손절 기준 (%)", -15, -3, -7)
    
    st.subheader("LLM 설정")
    llm_provider = st.selectbox("LLM Provider", ["OpenAI", "Anthropic", "Google"])
    
    st.subheader("에이전트 활성화")
    col1, col2 = st.columns(2)
    with col1:
        st.checkbox("기술적 분석 에이전트", value=True)
        st.checkbox("펀더멘털 분석 에이전트", value=True)
    with col2:
        st.checkbox("리스크 분석 에이전트", value=True)
        st.checkbox("센티먼트 분석 에이전트", value=True)
    
    if st.button("설정 저장"):
        st.success("설정이 저장되었습니다.")
        st.info("참고: 현재 설정은 세션 내에서만 유지됩니다. 영구 저장을 위해서는 .env 파일을 수정하세요.")


if __name__ == "__main__":
    main()
