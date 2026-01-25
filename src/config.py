"""
설정 관리 모듈

Pydantic Settings를 사용하여 환경변수와 설정을 관리합니다.
"""

from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class KISSettings(BaseSettings):
    """한국투자증권 API 설정"""

    app_key: str = Field(..., alias="KIS_APP_KEY")
    app_secret: SecretStr = Field(..., alias="KIS_APP_SECRET")
    account_no: str = Field(..., alias="KIS_ACCOUNT_NO")
    is_paper: bool = Field(default=True, alias="KIS_IS_PAPER")

    @property
    def base_url(self) -> str:
        """API 기본 URL (모의투자/실투자 구분)"""
        if self.is_paper:
            return "https://openapivts.koreainvestment.com:29443"
        return "https://openapi.koreainvestment.com:9443"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


class LLMSettings(BaseSettings):
    """LLM 프로바이더 설정"""

    provider: Literal["openai", "anthropic", "google"] = Field(
        default="openai", alias="LLM_PROVIDER"
    )

    # OpenAI
    openai_api_key: SecretStr | None = Field(default=None, alias="OPENAI_API_KEY")
    openai_model: str = Field(default="gpt-4o", alias="OPENAI_MODEL")

    # Anthropic
    anthropic_api_key: SecretStr | None = Field(default=None, alias="ANTHROPIC_API_KEY")
    anthropic_model: str = Field(
        default="claude-3-5-sonnet-20241022", alias="ANTHROPIC_MODEL"
    )

    # Google
    google_api_key: SecretStr | None = Field(default=None, alias="GOOGLE_API_KEY")
    google_model: str = Field(default="gemini-1.5-pro", alias="GOOGLE_MODEL")

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


class InvestmentSettings(BaseSettings):
    """투자 관련 설정"""

    max_stock_count: int = Field(default=20, alias="MAX_STOCK_COUNT")
    max_position_ratio: float = Field(default=0.1, alias="MAX_POSITION_RATIO")
    max_portfolio_ratio: float = Field(default=0.8, alias="MAX_PORTFOLIO_RATIO")
    stop_loss_stock: float = Field(default=-0.07, alias="STOP_LOSS_STOCK")
    stop_loss_portfolio: float = Field(default=-0.05, alias="STOP_LOSS_PORTFOLIO")

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


class DatabaseSettings(BaseSettings):
    """데이터베이스 설정"""

    url: str = Field(
        default="sqlite:///./data/quant_agent.db", alias="DATABASE_URL"
    )

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


class Settings(BaseSettings):
    """통합 설정 클래스"""

    kis: KISSettings = Field(default_factory=KISSettings)
    llm: LLMSettings = Field(default_factory=LLMSettings)
    investment: InvestmentSettings = Field(default_factory=InvestmentSettings)
    database: DatabaseSettings = Field(default_factory=DatabaseSettings)

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    """
    설정 싱글톤 인스턴스를 반환합니다.

    Returns:
        Settings: 애플리케이션 설정
    """
    return Settings()
