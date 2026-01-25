"""
OpenAI LLM 프로바이더

OpenAI GPT 모델을 사용하여 텍스트를 생성합니다.
"""

from typing import Any

from src.llm.base import BaseLLMProvider, LLMResponse, Message


class OpenAIProvider(BaseLLMProvider):
    """
    OpenAI GPT 모델 프로바이더

    사용 예시:
        provider = OpenAIProvider(
            api_key="sk-...",
            model="gpt-4o"
        )
        response = await provider.generate("Hello, world!")
    """

    def __init__(
        self,
        api_key: str,
        model: str = "gpt-4o",
        temperature: float = 0.7,
        **kwargs: Any,
    ) -> None:
        """
        Args:
            api_key: OpenAI API 키
            model: 사용할 모델 (기본값: gpt-4o)
            temperature: 생성 온도 (기본값: 0.7)
            **kwargs: 추가 설정
        """
        super().__init__(model, **kwargs)
        self.api_key = api_key
        self.temperature = temperature
        self._client: Any = None
        self._langchain_llm: Any = None

    def _get_client(self) -> Any:
        """OpenAI 클라이언트 인스턴스 반환 (lazy loading)"""
        if self._client is None:
            try:
                from openai import AsyncOpenAI
            except ImportError as e:
                raise ImportError(
                    "OpenAI 패키지가 설치되지 않았습니다. "
                    "`pip install openai` 또는 "
                    "`pip install quant-agent[openai]`로 설치하세요."
                ) from e
            self._client = AsyncOpenAI(api_key=self.api_key)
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

        # Message 객체를 dict로 변환
        message_dicts = [{"role": m.role, "content": m.content} for m in messages]

        response = await client.chat.completions.create(
            model=self.model,
            messages=message_dicts,
            temperature=kwargs.get("temperature", self.temperature),
            max_tokens=kwargs.get("max_tokens"),
        )

        choice = response.choices[0]
        usage = None
        if response.usage:
            usage = {
                "prompt_tokens": response.usage.prompt_tokens,
                "completion_tokens": response.usage.completion_tokens,
                "total_tokens": response.usage.total_tokens,
            }

        return LLMResponse(
            content=choice.message.content or "",
            model=response.model,
            usage=usage,
        )

    def get_langchain_llm(self) -> Any:
        """LangChain 호환 LLM 객체 반환"""
        if self._langchain_llm is None:
            try:
                from langchain_openai import ChatOpenAI
            except ImportError as e:
                raise ImportError(
                    "langchain-openai 패키지가 설치되지 않았습니다. "
                    "`pip install langchain-openai` 또는 "
                    "`pip install quant-agent[openai]`로 설치하세요."
                ) from e
            self._langchain_llm = ChatOpenAI(
                api_key=self.api_key,
                model=self.model,
                temperature=self.temperature,
            )
        return self._langchain_llm
