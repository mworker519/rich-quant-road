"""
Anthropic LLM 프로바이더

Anthropic Claude 모델을 사용하여 텍스트를 생성합니다.
"""

from typing import Any

from src.llm.base import BaseLLMProvider, LLMResponse, Message


class AnthropicProvider(BaseLLMProvider):
    """
    Anthropic Claude 모델 프로바이더

    사용 예시:
        provider = AnthropicProvider(
            api_key="sk-ant-...",
            model="claude-3-5-sonnet-20241022"
        )
        response = await provider.generate("Hello, world!")
    """

    def __init__(
        self,
        api_key: str,
        model: str = "claude-3-5-sonnet-20241022",
        temperature: float = 0.7,
        max_tokens: int = 4096,
        **kwargs: Any,
    ) -> None:
        """
        Args:
            api_key: Anthropic API 키
            model: 사용할 모델 (기본값: claude-3-5-sonnet-20241022)
            temperature: 생성 온도 (기본값: 0.7)
            max_tokens: 최대 생성 토큰 수 (기본값: 4096)
            **kwargs: 추가 설정
        """
        super().__init__(model, **kwargs)
        self.api_key = api_key
        self.temperature = temperature
        self.max_tokens = max_tokens
        self._client: Any = None
        self._langchain_llm: Any = None

    def _get_client(self) -> Any:
        """Anthropic 클라이언트 인스턴스 반환 (lazy loading)"""
        if self._client is None:
            try:
                from anthropic import AsyncAnthropic
            except ImportError as e:
                raise ImportError(
                    "Anthropic 패키지가 설치되지 않았습니다. "
                    "`pip install anthropic` 또는 "
                    "`pip install quant-agent[anthropic]`로 설치하세요."
                ) from e
            self._client = AsyncAnthropic(api_key=self.api_key)
        return self._client

    async def generate(self, prompt: str, **kwargs: Any) -> LLMResponse:
        """단일 프롬프트에 대한 텍스트 생성"""
        messages = [Message(role="user", content=prompt)]
        return await self.chat(messages, **kwargs)

    async def chat(
        self, messages: list[Message], **kwargs: Any
    ) -> LLMResponse:
        """채팅 형식의 대화 생성"""
        client = self._get_client()

        # system 메시지 분리
        system_message = ""
        chat_messages = []
        for m in messages:
            if m.role == "system":
                system_message = m.content
            else:
                chat_messages.append({"role": m.role, "content": m.content})

        response = await client.messages.create(
            model=self.model,
            max_tokens=kwargs.get("max_tokens", self.max_tokens),
            temperature=kwargs.get("temperature", self.temperature),
            system=system_message if system_message else None,
            messages=chat_messages,
        )

        content = ""
        if response.content:
            content = response.content[0].text

        usage = {
            "prompt_tokens": response.usage.input_tokens,
            "completion_tokens": response.usage.output_tokens,
            "total_tokens": response.usage.input_tokens + response.usage.output_tokens,
        }

        return LLMResponse(
            content=content,
            model=response.model,
            usage=usage,
        )

    def get_langchain_llm(self) -> Any:
        """LangChain 호환 LLM 객체 반환"""
        if self._langchain_llm is None:
            try:
                from langchain_anthropic import ChatAnthropic
            except ImportError as e:
                raise ImportError(
                    "langchain-anthropic 패키지가 설치되지 않았습니다. "
                    "`pip install langchain-anthropic` 또는 "
                    "`pip install quant-agent[anthropic]`로 설치하세요."
                ) from e
            self._langchain_llm = ChatAnthropic(
                api_key=self.api_key,
                model=self.model,
                temperature=self.temperature,
                max_tokens=self.max_tokens,
            )
        return self._langchain_llm
