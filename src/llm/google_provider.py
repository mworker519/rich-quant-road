"""
Google LLM 프로바이더

Google Gemini 모델을 사용하여 텍스트를 생성합니다.
"""

from typing import Any

from src.llm.base import BaseLLMProvider, LLMResponse, Message


class GoogleProvider(BaseLLMProvider):
    """
    Google Gemini 모델 프로바이더

    사용 예시:
        provider = GoogleProvider(
            api_key="...",
            model="gemini-1.5-pro"
        )
        response = await provider.generate("Hello, world!")
    """

    def __init__(
        self,
        api_key: str,
        model: str = "gemini-1.5-pro",
        temperature: float = 0.7,
        **kwargs: Any,
    ) -> None:
        """
        Args:
            api_key: Google API 키
            model: 사용할 모델 (기본값: gemini-1.5-pro)
            temperature: 생성 온도 (기본값: 0.7)
            **kwargs: 추가 설정
        """
        super().__init__(model, **kwargs)
        self.api_key = api_key
        self.temperature = temperature
        self._client: Any = None
        self._langchain_llm: Any = None

    def _get_client(self) -> Any:
        """Google Generative AI 클라이언트 인스턴스 반환 (lazy loading)"""
        if self._client is None:
            try:
                import google.generativeai as genai
            except ImportError as e:
                raise ImportError(
                    "google-generativeai 패키지가 설치되지 않았습니다. "
                    "`pip install google-generativeai` 또는 "
                    "`pip install quant-agent[google]`로 설치하세요."
                ) from e
            genai.configure(api_key=self.api_key)
            self._client = genai.GenerativeModel(self.model)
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

        # 메시지를 Gemini 형식으로 변환
        gemini_messages = []
        for m in messages:
            role = "user" if m.role in ("user", "system") else "model"
            gemini_messages.append({"role": role, "parts": [m.content]})

        # 동기 API를 사용 (google-generativeai는 현재 async를 완전히 지원하지 않음)
        import asyncio

        loop = asyncio.get_event_loop()
        response = await loop.run_in_executor(
            None,
            lambda: client.generate_content(
                gemini_messages,
                generation_config={
                    "temperature": kwargs.get("temperature", self.temperature),
                    "max_output_tokens": kwargs.get("max_tokens"),
                },
            ),
        )

        content = ""
        if response.text:
            content = response.text

        usage = None
        if hasattr(response, "usage_metadata") and response.usage_metadata:
            usage = {
                "prompt_tokens": response.usage_metadata.prompt_token_count,
                "completion_tokens": response.usage_metadata.candidates_token_count,
                "total_tokens": response.usage_metadata.total_token_count,
            }

        return LLMResponse(
            content=content,
            model=self.model,
            usage=usage,
        )

    def get_langchain_llm(self) -> Any:
        """LangChain 호환 LLM 객체 반환"""
        if self._langchain_llm is None:
            try:
                from langchain_google_genai import ChatGoogleGenerativeAI
            except ImportError as e:
                raise ImportError(
                    "langchain-google-genai 패키지가 설치되지 않았습니다. "
                    "`pip install langchain-google-genai` 또는 "
                    "`pip install quant-agent[google]`로 설치하세요."
                ) from e
            self._langchain_llm = ChatGoogleGenerativeAI(
                google_api_key=self.api_key,
                model=self.model,
                temperature=self.temperature,
            )
        return self._langchain_llm
