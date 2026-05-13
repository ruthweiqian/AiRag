from __future__ import annotations

from typing import Any

import httpx

from app.core.config import settings
from app.providers.base import ChatMessage, EmbeddingProvider, LLMProvider


def _normalize_base_url(url: str) -> str:
    u = url.rstrip("/")
    # Allow users to pass either https://api.deepseek.com or https://api.deepseek.com/v1
    if u.endswith("/v1"):
        return u
    return f"{u}/v1"


class DeepSeekLLMProvider(LLMProvider):
    def __init__(self) -> None:
        if not settings.deepseek_api_key:
            raise ValueError("Missing AIRAG_DEEPSEEK_API_KEY")
        self._base_url = _normalize_base_url(settings.deepseek_base_url)
        self._api_key = settings.deepseek_api_key
        self._model = settings.deepseek_chat_model

    async def chat(self, messages: list[ChatMessage]) -> str:
        payload: dict[str, Any] = {
            "model": self._model,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
        }
        headers = {"Authorization": f"Bearer {self._api_key}"}

        async with httpx.AsyncClient(base_url=self._base_url, timeout=60) as client:
            resp = await client.post("/chat/completions", json=payload, headers=headers)
            resp.raise_for_status()
            data = resp.json()

        choice0 = (data.get("choices") or [{}])[0]
        message = choice0.get("message") or {}
        content = message.get("content")
        if isinstance(content, str) and content.strip():
            return content

        # Some DeepSeek models may return reasoning_content in addition to content.
        reasoning = message.get("reasoning_content")
        if isinstance(reasoning, str) and reasoning.strip():
            return reasoning

        return ""


class DeepSeekEmbeddingProvider(EmbeddingProvider):
    def __init__(self) -> None:
        if not settings.deepseek_api_key:
            raise ValueError("Missing AIRAG_DEEPSEEK_API_KEY")
        if not settings.deepseek_embedding_model:
            raise ValueError("Missing AIRAG_DEEPSEEK_EMBEDDING_MODEL")
        self._base_url = _normalize_base_url(settings.deepseek_base_url)
        self._api_key = settings.deepseek_api_key
        self._model = settings.deepseek_embedding_model

    @property
    def model_name(self) -> str:
        return self._model

    async def embed(self, texts: list[str]) -> list[list[float]]:
        payload: dict[str, Any] = {
            "model": self._model,
            "input": texts,
        }
        headers = {"Authorization": f"Bearer {self._api_key}"}

        async with httpx.AsyncClient(base_url=self._base_url, timeout=60) as client:
            resp = await client.post("/embeddings", json=payload, headers=headers)
            resp.raise_for_status()
            data = resp.json()

        items = data.get("data") or []
        vectors: list[list[float]] = []
        for it in items:
            vec = it.get("embedding")
            if isinstance(vec, list):
                vectors.append([float(x) for x in vec])
        return vectors

