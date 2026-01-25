"""
LLM 프로바이더 추상 클래스

모든 LLM 프로바이더가 구현해야 하는 인터페이스를 정의합니다.
"""

from abc import ABC, abstractmethod
from typing import Any

from pydantic import BaseModel


class Message(BaseModel):
    """채팅 메시지"""

    role: str  # "system", "user", "assistant"
    content: str


class LLMResponse(BaseModel):
    """LLM 응답"""

    content: str
    model: str
    usage: dict[str, int] | None = None


class BaseLLMProvider(ABC):
    """
    LLM 프로바이더 추상 클래스

    새로운 LLM 프로바이더를 추가하려면 이 클래스를 상속받아
    아래 메서드들을 구현해야 합니다.
    """

    def __init__(self, model: str, **kwargs: Any) -> None:
        """
        Args:
            model: 사용할 모델 이름
            **kwargs: 프로바이더별 추가 설정
        """
        self.model = model
        self.kwargs = kwargs

    @abstractmethod
    async def generate(self, prompt: str, **kwargs: Any) -> LLMResponse:
        """
        단일 프롬프트에 대한 텍스트 생성

        Args:
            prompt: 입력 프롬프트
            **kwargs: 추가 생성 파라미터 (temperature, max_tokens 등)

        Returns:
            LLMResponse: 생성된 응답
        """
        pass

    @abstractmethod
    async def chat(
        self, messages: list[Message], **kwargs: Any
    ) -> LLMResponse:
        """
        채팅 형식의 대화 생성

        Args:
            messages: 대화 메시지 목록
            **kwargs: 추가 생성 파라미터

        Returns:
            LLMResponse: 생성된 응답
        """
        pass

    @abstractmethod
    def get_langchain_llm(self) -> Any:
        """
        LangChain 호환 LLM 객체 반환

        LangGraph와 통합을 위해 LangChain의 BaseChatModel을
        반환합니다.

        Returns:
            BaseChatModel: LangChain 호환 LLM 객체
        """
        pass

    def __repr__(self) -> str:
        return f"{self.__class__.__name__}(model={self.model!r})"
