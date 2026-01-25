"""
한국투자증권 KIS Developers API 연동 모듈

KIS API를 통한 계좌 조회, 주문 실행 등을 처리합니다.
참고: https://apiportal.koreainvestment.com/
"""

import hashlib
import json
import time
from datetime import datetime, timedelta
from typing import Any, Literal

import httpx
from pydantic import BaseModel

from src.config import get_settings


class OrderResult(BaseModel):
    """주문 결과"""

    success: bool
    order_no: str | None = None
    message: str
    data: dict[str, Any] | None = None


class BalanceItem(BaseModel):
    """보유 종목 정보"""

    ticker: str
    name: str
    quantity: int
    avg_price: float
    current_price: float
    eval_amount: float
    profit_loss: float
    profit_loss_rate: float


class AccountBalance(BaseModel):
    """계좌 잔고 정보"""

    cash: float
    total_eval: float
    total_profit_loss: float
    profit_loss_rate: float
    holdings: list[BalanceItem]


class KISBrokerAPI:
    """
    한국투자증권 KIS Developers API 클라이언트

    모의투자와 실투자를 지원하며, OAuth 토큰 관리, 잔고 조회,
    주문 실행 등의 기능을 제공합니다.

    사용 예시:
        api = KISBrokerAPI()

        # 잔고 조회
        balance = await api.get_balance()

        # 현재가 조회
        price = await api.get_current_price("005930")

        # 매수 주문
        result = await api.place_order("005930", 10, order_type="buy")
    """

    def __init__(
        self,
        app_key: str | None = None,
        app_secret: str | None = None,
        account_no: str | None = None,
        is_paper: bool | None = None,
    ) -> None:
        """
        Args:
            app_key: KIS API App Key (None이면 환경변수에서 읽음)
            app_secret: KIS API App Secret
            account_no: 계좌번호 (예: "12345678-01")
            is_paper: 모의투자 여부 (기본값: True)
        """
        settings = get_settings()

        self.app_key = app_key or settings.kis.app_key
        self.app_secret = app_secret or (
            settings.kis.app_secret.get_secret_value()
            if settings.kis.app_secret else ""
        )
        self.account_no = account_no or settings.kis.account_no
        self.is_paper = is_paper if is_paper is not None else settings.kis.is_paper

        # 계좌번호 분리 (CANO, ACNT_PRDT_CD)
        if "-" in self.account_no:
            self.cano, self.acnt_prdt_cd = self.account_no.split("-")
        else:
            self.cano = self.account_no[:8]
            self.acnt_prdt_cd = self.account_no[8:]

        # API URL
        if self.is_paper:
            self.base_url = "https://openapivts.koreainvestment.com:29443"
        else:
            self.base_url = "https://openapi.koreainvestment.com:9443"

        # 토큰 관리
        self._access_token: str | None = None
        self._token_expires_at: datetime | None = None

        # HTTP 클라이언트
        self._client: httpx.AsyncClient | None = None

    async def _get_client(self) -> httpx.AsyncClient:
        """HTTP 클라이언트 반환 (lazy loading)"""
        if self._client is None:
            self._client = httpx.AsyncClient(
                base_url=self.base_url,
                timeout=30.0,
            )
        return self._client

    async def close(self) -> None:
        """HTTP 클라이언트 종료"""
        if self._client:
            await self._client.aclose()
            self._client = None

    async def get_access_token(self) -> str:
        """
        OAuth Access Token을 발급받습니다.

        토큰이 유효하면 캐시된 토큰을 반환하고,
        만료되었거나 없으면 새로 발급받습니다.

        Returns:
            str: Access Token
        """
        # 토큰이 유효한지 확인
        if self._access_token and self._token_expires_at:
            if datetime.now() < self._token_expires_at - timedelta(minutes=5):
                return self._access_token

        client = await self._get_client()

        response = await client.post(
            "/oauth2/tokenP",
            json={
                "grant_type": "client_credentials",
                "appkey": self.app_key,
                "appsecret": self.app_secret,
            },
        )
        response.raise_for_status()

        data = response.json()
        self._access_token = data["access_token"]
        # 토큰 유효기간 (보통 24시간)
        expires_in = data.get("expires_in", 86400)
        self._token_expires_at = datetime.now() + timedelta(seconds=expires_in)

        return self._access_token

    def _get_hash_key(self, data: dict) -> str:
        """
        POST 요청용 해시키를 생성합니다.

        Args:
            data: 요청 바디

        Returns:
            str: 해시키
        """
        # KIS API는 특정 POST 요청에 해시키 필요
        body = json.dumps(data)
        hash_val = hashlib.sha512(body.encode()).hexdigest()
        return hash_val

    async def _request(
        self,
        method: Literal["GET", "POST"],
        path: str,
        tr_id: str,
        params: dict | None = None,
        data: dict | None = None,
    ) -> dict[str, Any]:
        """
        API 요청을 실행합니다.

        Args:
            method: HTTP 메서드
            path: API 경로
            tr_id: 트랜잭션 ID
            params: 쿼리 파라미터
            data: 요청 바디

        Returns:
            dict: API 응답
        """
        token = await self.get_access_token()
        client = await self._get_client()

        headers = {
            "content-type": "application/json; charset=utf-8",
            "authorization": f"Bearer {token}",
            "appkey": self.app_key,
            "appsecret": self.app_secret,
            "tr_id": tr_id,
        }

        if method == "POST" and data:
            headers["hashkey"] = self._get_hash_key(data)

        if method == "GET":
            response = await client.get(path, headers=headers, params=params)
        else:
            response = await client.post(path, headers=headers, json=data)

        response.raise_for_status()
        return response.json()

    async def get_current_price(self, ticker: str) -> dict[str, Any]:
        """
        현재가를 조회합니다.

        Args:
            ticker: 종목 코드

        Returns:
            dict: 현재가 정보 (현재가, 전일대비, 등락률 등)
        """
        tr_id = "FHKST01010100"  # 주식현재가 시세

        params = {
            "FID_COND_MRKT_DIV_CODE": "J",  # 주식
            "FID_INPUT_ISCD": ticker,
        }

        result = await self._request("GET", "/uapi/domestic-stock/v1/quotations/inquire-price", tr_id, params=params)

        output = result.get("output", {})
        return {
            "ticker": ticker,
            "current_price": int(output.get("stck_prpr", 0)),
            "change": int(output.get("prdy_vrss", 0)),
            "change_rate": float(output.get("prdy_ctrt", 0)),
            "volume": int(output.get("acml_vol", 0)),
            "high": int(output.get("stck_hgpr", 0)),
            "low": int(output.get("stck_lwpr", 0)),
            "open": int(output.get("stck_oprc", 0)),
        }

    async def get_balance(self) -> AccountBalance:
        """
        계좌 잔고를 조회합니다.

        Returns:
            AccountBalance: 계좌 잔고 정보
        """
        # 모의투자/실투자 구분
        if self.is_paper:
            tr_id = "VTTC8434R"  # 모의투자 잔고조회
        else:
            tr_id = "TTTC8434R"  # 실투자 잔고조회

        params = {
            "CANO": self.cano,
            "ACNT_PRDT_CD": self.acnt_prdt_cd,
            "AFHR_FLPR_YN": "N",
            "OFL_YN": "",
            "INQR_DVSN": "02",
            "UNPR_DVSN": "01",
            "FUND_STTL_ICLD_YN": "N",
            "FNCG_AMT_AUTO_RDPT_YN": "N",
            "PRCS_DVSN": "00",
            "CTX_AREA_FK100": "",
            "CTX_AREA_NK100": "",
        }

        result = await self._request(
            "GET",
            "/uapi/domestic-stock/v1/trading/inquire-balance",
            tr_id,
            params=params,
        )

        output1 = result.get("output1", [])  # 보유종목
        output2 = result.get("output2", [{}])[0]  # 계좌 요약

        holdings = []
        for item in output1:
            if int(item.get("hldg_qty", 0)) > 0:
                holdings.append(BalanceItem(
                    ticker=item.get("pdno", ""),
                    name=item.get("prdt_name", ""),
                    quantity=int(item.get("hldg_qty", 0)),
                    avg_price=float(item.get("pchs_avg_pric", 0)),
                    current_price=float(item.get("prpr", 0)),
                    eval_amount=float(item.get("evlu_amt", 0)),
                    profit_loss=float(item.get("evlu_pfls_amt", 0)),
                    profit_loss_rate=float(item.get("evlu_pfls_rt", 0)),
                ))

        return AccountBalance(
            cash=float(output2.get("dnca_tot_amt", 0)),
            total_eval=float(output2.get("tot_evlu_amt", 0)),
            total_profit_loss=float(output2.get("evlu_pfls_smtl_amt", 0)),
            profit_loss_rate=float(output2.get("tot_evlu_pfls_rt", 0)),
            holdings=holdings,
        )

    async def place_order(
        self,
        ticker: str,
        quantity: int,
        price: int | None = None,
        order_type: Literal["buy", "sell"] = "buy",
        order_dvsn: Literal["market", "limit"] = "limit",
    ) -> OrderResult:
        """
        주문을 실행합니다.

        Args:
            ticker: 종목 코드
            quantity: 수량
            price: 가격 (시장가 주문 시 None)
            order_type: 주문 유형 (buy/sell)
            order_dvsn: 주문 구분 (market/limit)

        Returns:
            OrderResult: 주문 결과
        """
        # 시장가 주문이면 가격 0
        if order_dvsn == "market":
            price = 0
            ord_dvsn_cd = "01"  # 시장가
        else:
            if price is None:
                raise ValueError("지정가 주문 시 price를 지정해야 합니다.")
            ord_dvsn_cd = "00"  # 지정가

        # 모의투자/실투자 및 매수/매도 구분
        if self.is_paper:
            if order_type == "buy":
                tr_id = "VTTC0802U"  # 모의투자 매수
            else:
                tr_id = "VTTC0801U"  # 모의투자 매도
        else:
            if order_type == "buy":
                tr_id = "TTTC0802U"  # 실투자 매수
            else:
                tr_id = "TTTC0801U"  # 실투자 매도

        data = {
            "CANO": self.cano,
            "ACNT_PRDT_CD": self.acnt_prdt_cd,
            "PDNO": ticker,
            "ORD_DVSN": ord_dvsn_cd,
            "ORD_QTY": str(quantity),
            "ORD_UNPR": str(price),
        }

        try:
            result = await self._request(
                "POST",
                "/uapi/domestic-stock/v1/trading/order-cash",
                tr_id,
                data=data,
            )

            if result.get("rt_cd") == "0":
                output = result.get("output", {})
                return OrderResult(
                    success=True,
                    order_no=output.get("ODNO"),
                    message=result.get("msg1", "주문이 접수되었습니다."),
                    data=output,
                )
            else:
                return OrderResult(
                    success=False,
                    message=result.get("msg1", "주문 실패"),
                    data=result,
                )

        except Exception as e:
            return OrderResult(
                success=False,
                message=f"주문 실행 중 오류 발생: {str(e)}",
            )

    async def get_order_status(self, order_no: str) -> dict[str, Any]:
        """
        주문 상태를 조회합니다.

        Args:
            order_no: 주문 번호

        Returns:
            dict: 주문 상태 정보
        """
        if self.is_paper:
            tr_id = "VTTC8001R"  # 모의투자
        else:
            tr_id = "TTTC8001R"  # 실투자

        params = {
            "CANO": self.cano,
            "ACNT_PRDT_CD": self.acnt_prdt_cd,
            "INQR_STRT_DT": datetime.now().strftime("%Y%m%d"),
            "INQR_END_DT": datetime.now().strftime("%Y%m%d"),
            "SLL_BUY_DVSN_CD": "00",  # 전체
            "INQR_DVSN": "00",
            "PDNO": "",
            "CCLD_DVSN": "00",
            "ORD_GNO_BRNO": "",
            "ODNO": order_no,
            "INQR_DVSN_3": "00",
            "INQR_DVSN_1": "",
            "CTX_AREA_FK100": "",
            "CTX_AREA_NK100": "",
        }

        result = await self._request(
            "GET",
            "/uapi/domestic-stock/v1/trading/inquire-daily-ccld",
            tr_id,
            params=params,
        )

        return result

    async def get_execution_history(
        self,
        start_date: str | None = None,
        end_date: str | None = None,
    ) -> list[dict[str, Any]]:
        """
        체결 내역을 조회합니다.

        Args:
            start_date: 시작일
            end_date: 종료일

        Returns:
            list: 체결 내역 목록
        """
        if end_date is None:
            end_date = datetime.now().strftime("%Y%m%d")
        if start_date is None:
            start_date = (datetime.now() - timedelta(days=7)).strftime("%Y%m%d")

        start_date = start_date.replace("-", "")
        end_date = end_date.replace("-", "")

        if self.is_paper:
            tr_id = "VTTC8001R"
        else:
            tr_id = "TTTC8001R"

        params = {
            "CANO": self.cano,
            "ACNT_PRDT_CD": self.acnt_prdt_cd,
            "INQR_STRT_DT": start_date,
            "INQR_END_DT": end_date,
            "SLL_BUY_DVSN_CD": "00",
            "INQR_DVSN": "00",
            "PDNO": "",
            "CCLD_DVSN": "01",  # 체결만
            "ORD_GNO_BRNO": "",
            "ODNO": "",
            "INQR_DVSN_3": "00",
            "INQR_DVSN_1": "",
            "CTX_AREA_FK100": "",
            "CTX_AREA_NK100": "",
        }

        result = await self._request(
            "GET",
            "/uapi/domestic-stock/v1/trading/inquire-daily-ccld",
            tr_id,
            params=params,
        )

        return result.get("output1", [])
