from __future__ import annotations

import hashlib

from app.providers.base import ChatMessage, EmbeddingProvider, LLMProvider


class StubLLMProvider(LLMProvider):
    async def chat(self, messages: list[ChatMessage]) -> str:
        user_text = "\n".join([m.content for m in messages if m.role in ("user", "system")]).strip()
        if not user_text:
            return "stub: empty"
        return f"stub: received {len(user_text)} chars"


class StubEmbeddingProvider(EmbeddingProvider):
    @property
    def model_name(self) -> str:
        return "stub-embedding-8d"

    async def embed(self, texts: list[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        for t in texts:
            h = hashlib.sha256(t.encode("utf-8")).digest()
            vec = [(b / 255.0) for b in h[:8]]
            vectors.append(vec)
        return vectors

