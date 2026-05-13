from app.core.config import settings
from app.providers.base import EmbeddingProvider, LLMProvider
from app.providers.deepseek import DeepSeekEmbeddingProvider, DeepSeekLLMProvider
from app.providers.stub import StubEmbeddingProvider, StubLLMProvider


def get_llm_provider() -> LLMProvider:
    if settings.llm_provider == "stub":
        return StubLLMProvider()
    if settings.llm_provider == "deepseek":
        return DeepSeekLLMProvider()
    raise ValueError(f"Unknown LLM provider: {settings.llm_provider}")


def get_embedding_provider() -> EmbeddingProvider:
    if settings.embedding_provider == "stub":
        return StubEmbeddingProvider()
    if settings.embedding_provider == "deepseek":
        return DeepSeekEmbeddingProvider()
    raise ValueError(f"Unknown Embedding provider: {settings.embedding_provider}")
