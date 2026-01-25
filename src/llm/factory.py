"""
LLM 팩토리

설정에 따라 적절한 LLM 프로바이더를 생성합니다.
"""

from enum import Enum
from typing import Any

from src.config import get_settings
from src.llm.base import BaseLLMProvider


class LLMProvider(Enum):
    """지원하는 LLM 프로바이더"""

    OPENAI = "openai"
    ANTHROPIC = "anthropic"
    GOOGLE = "google"


def create_llm(
    provider: LLMProvider | str | None = None,
    **kwargs: Any,
) -> BaseLLMProvider:
    """
    LLM 프로바이더 인스턴스를 생성합니다.

    프로바이더를 지정하지 않으면 환경설정의 기본값을 사용합니다.

    Args:
        provider: 사용할 LLM 프로바이더 (None이면 설정에서 읽음)
        **kwargs: 프로바이더별 추가 설정

    Returns:
        BaseLLMProvider: LLM 프로바이더 인스턴스

    Raises:
        ValueError: 지원하지 않는 프로바이더인 경우
        ImportError: 필요한 패키지가 설치되지 않은 경우

    사용 예시:
        # 기본 프로바이더 사용
        llm = create_llm()

        # 특정 프로바이더 지정
        llm = create_llm(LLMProvider.ANTHROPIC)

        # 문자열로 지정
        llm = create_llm("openai")

        # 커스텀 설정
        llm = create_llm(
            LLMProvider.OPENAI,
            model="gpt-4o-mini",
            temperature=0.5
        )
    """
    settings = get_settings()

    # 프로바이더 결정
    if provider is None:
        provider_str = settings.llm.provider
    elif isinstance(provider, LLMProvider):
        provider_str = provider.value
    else:
        provider_str = provider.lower()

    # 프로바이더별 인스턴스 생성 (동적 임포트)
    if provider_str == LLMProvider.OPENAI.value:
        from src.llm.openai_provider import OpenAIProvider

        api_key = kwargs.pop("api_key", None)
        if api_key is None and settings.llm.openai_api_key:
            api_key = settings.llm.openai_api_key.get_secret_value()

        if not api_key:
            raise ValueError(
                "OpenAI API 키가 설정되지 않았습니다. "
                "환경변수 OPENAI_API_KEY를 설정하거나 api_key 인자를 전달하세요."
            )

        model = kwargs.pop("model", settings.llm.openai_model)
        return OpenAIProvider(api_key=api_key, model=model, **kwargs)

    elif provider_str == LLMProvider.ANTHROPIC.value:
        from src.llm.anthropic_provider import AnthropicProvider

        api_key = kwargs.pop("api_key", None)
        if api_key is None and settings.llm.anthropic_api_key:
            api_key = settings.llm.anthropic_api_key.get_secret_value()

        if not api_key:
            raise ValueError(
                "Anthropic API 키가 설정되지 않았습니다. "
                "환경변수 ANTHROPIC_API_KEY를 설정하거나 api_key 인자를 전달하세요."
            )

        model = kwargs.pop("model", settings.llm.anthropic_model)
        return AnthropicProvider(api_key=api_key, model=model, **kwargs)

    elif provider_str == LLMProvider.GOOGLE.value:
        from src.llm.google_provider import GoogleProvider

        api_key = kwargs.pop("api_key", None)
        if api_key is None and settings.llm.google_api_key:
            api_key = settings.llm.google_api_key.get_secret_value()

        if not api_key:
            raise ValueError(
                "Google API 키가 설정되지 않았습니다. "
                "환경변수 GOOGLE_API_KEY를 설정하거나 api_key 인자를 전달하세요."
            )

        model = kwargs.pop("model", settings.llm.google_model)
        return GoogleProvider(api_key=api_key, model=model, **kwargs)

    else:
        raise ValueError(
            f"지원하지 않는 LLM 프로바이더입니다: {provider_str}. "
            f"지원 프로바이더: {[p.value for p in LLMProvider]}"
        )


def get_langchain_llm(
    provider: LLMProvider | str | None = None,
    **kwargs: Any,
) -> Any:
    """
    LangChain 호환 LLM 객체를 반환합니다.

    LangGraph와 통합할 때 사용합니다.

    Args:
        provider: 사용할 LLM 프로바이더
        **kwargs: 프로바이더별 추가 설정

    Returns:
        BaseChatModel: LangChain 호환 LLM 객체
    """
    llm_provider = create_llm(provider, **kwargs)
    return llm_provider.get_langchain_llm()
