"""
ZAI LLM 초기화 헬퍼
ZAI API는 OpenAI 호환 포맷을 사용하므로 ChatOpenAI에 base_url을 지정합니다.
"""
from langchain_openai import ChatOpenAI
from config import get_settings


def get_llm(temperature: float = 0.3) -> ChatOpenAI:
    """ZAI API를 사용하는 ChatOpenAI 인스턴스 반환"""
    settings = get_settings()
    return ChatOpenAI(
        model=settings.zai_model,
        temperature=temperature,
        api_key=settings.zai_api_key,
        base_url=settings.zai_base_url,
    )
