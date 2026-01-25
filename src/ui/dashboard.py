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
    """포트폴리오 현황 페이지"""
    st.header("포트폴리오 현황")
    
    # 샘플 데이터 (실제로는 API에서 가져옴)
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("총 평가액", "₩125,430,000", "+5.43%")
    with col2:
        st.metric("총 수익", "₩6,430,000", "+₩430,000")
    with col3:
        st.metric("보유 종목 수", "15")
    with col4:
        st.metric("현금", "₩24,570,000")
    
    st.subheader("보유 종목")
    holdings = pd.DataFrame({
        "종목코드": ["005930", "000660", "035420"],
        "종목명": ["삼성전자", "SK하이닉스", "NAVER"],
        "수량": [100, 50, 30],
        "평균단가": [70000, 120000, 200000],
        "현재가": [75000, 135000, 210000],
        "평가금액": [7500000, 6750000, 6300000],
        "수익률(%)": [7.14, 12.5, 5.0],
    })
    st.dataframe(holdings, use_container_width=True)
    
    st.subheader("수익률 추이")
    dates = pd.date_range(end=datetime.now(), periods=30, freq="D")
    returns = pd.DataFrame({
        "날짜": dates,
        "포트폴리오": [100 + i * 0.2 + (i % 5) * 0.1 for i in range(30)],
        "KOSPI": [100 + i * 0.15 for i in range(30)],
    })
    fig = px.line(returns, x="날짜", y=["포트폴리오", "KOSPI"], title="누적 수익률 (%)")
    st.plotly_chart(fig, use_container_width=True)


def render_analysis_page():
    """종목 분석 페이지"""
    st.header("종목 분석")
    
    ticker = st.text_input("종목 코드 입력", value="005930")
    
    if st.button("분석 실행"):
        with st.spinner("분석 중..."):
            # 실제로는 에이전트 호출
            st.success("분석 완료!")
            
            col1, col2 = st.columns(2)
            
            with col1:
                st.subheader("기술적 분석")
                st.metric("시그널", "BUY", delta="+35점")
                st.write("📈 20일 이동평균선 상회")
                st.write("📊 RSI: 45 (적정)")
                st.write("📉 MACD 골든크로스")
            
            with col2:
                st.subheader("펀더멘털 분석")
                st.metric("시그널", "STRONG BUY", delta="+52점")
                st.write("💰 PER: 12.5 (업종 평균 대비 저평가)")
                st.write("📊 ROE: 15.3%")
                st.write("💵 배당수익률: 2.5%")
            
            col3, col4 = st.columns(2)
            
            with col3:
                st.subheader("리스크 분석")
                st.metric("리스크 레벨", "MEDIUM", delta="35점")
                st.write("📊 연간 변동성: 28%")
                st.write("📉 MDD: -18%")
                st.write("💡 권장 비중: 8%")
            
            with col4:
                st.subheader("센티먼트 분석")
                st.metric("시그널", "NEUTRAL", delta="+5점")
                st.write("📰 뉴스 심리: 중립")
                st.write("🏦 외국인/기관: 순매수")


def render_screening_page():
    """팩터 스크리닝 페이지"""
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
        with st.spinner("스크리닝 중..."):
            # 샘플 결과
            results = pd.DataFrame({
                "순위": range(1, 11),
                "종목코드": ["005930", "000660", "035420", "051910", "006400", 
                          "035720", "068270", "105560", "055550", "207940"],
                "종목명": ["삼성전자", "SK하이닉스", "NAVER", "LG화학", "삼성SDI",
                         "카카오", "셀트리온", "KB금융", "신한지주", "삼성바이오로직스"],
                "Value": [0.8, 0.7, 0.5, 0.6, 0.7, 0.4, 0.5, 0.9, 0.85, 0.3],
                "Momentum": [0.6, 0.8, 0.7, 0.5, 0.6, 0.4, 0.6, 0.7, 0.65, 0.8],
                "Quality": [0.9, 0.8, 0.9, 0.8, 0.85, 0.7, 0.75, 0.8, 0.8, 0.9],
                "종합점수": [0.78, 0.76, 0.72, 0.65, 0.72, 0.52, 0.62, 0.81, 0.78, 0.68],
            })
            st.dataframe(results, use_container_width=True)


def render_backtest_page():
    """백테스팅 페이지"""
    st.header("백테스팅")
    
    col1, col2 = st.columns(2)
    with col1:
        start_date = st.date_input("시작일", datetime.now() - timedelta(days=365))
    with col2:
        end_date = st.date_input("종료일", datetime.now())
    
    initial_capital = st.number_input("초기 자본 (원)", value=100_000_000, step=10_000_000)
    
    if st.button("백테스트 실행"):
        with st.spinner("백테스트 실행 중..."):
            st.success("백테스트 완료!")
            
            col1, col2, col3, col4 = st.columns(4)
            with col1:
                st.metric("총 수익률", "+32.5%", delta="+12.3% vs KOSPI")
            with col2:
                st.metric("CAGR", "+28.4%")
            with col3:
                st.metric("Sharpe Ratio", "1.45")
            with col4:
                st.metric("MDD", "-15.2%")
            
            # 수익률 차트
            dates = pd.date_range(start=start_date, end=end_date, freq="D")
            n = len(dates)
            cumulative = pd.DataFrame({
                "날짜": dates,
                "전략": [100 * (1 + 0.0012) ** i for i in range(n)],
                "벤치마크": [100 * (1 + 0.0008) ** i for i in range(n)],
            })
            fig = px.line(cumulative, x="날짜", y=["전략", "벤치마크"], 
                         title="누적 수익률 비교")
            st.plotly_chart(fig, use_container_width=True)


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


if __name__ == "__main__":
    main()
