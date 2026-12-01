from __future__ import annotations

import time

from .config import settings
from .llm import gemini_client, gemini_embed_model, with_retry

BATCH = 50


def embed_texts(texts: list[str], task: str = "RETRIEVAL_DOCUMENT") -> list[list[float]]:
    from google.genai import types
    model = gemini_embed_model()
    cfg = types.EmbedContentConfig(task_type=task, output_dimensionality=settings.embed_dims)
    out: list[list[float]] = []
    for i in range(0, len(texts), BATCH):
        batch = texts[i:i + BATCH]
        resp = with_retry(lambda: gemini_client().models.embed_content(
            model=model, contents=batch, config=cfg), attempts=6)
        out.extend(list(e.values) for e in resp.embeddings)
        if i + BATCH < len(texts):
            time.sleep(0.5)
    return out


def embed_query(text: str) -> list[float]:
    return embed_texts([text], task="RETRIEVAL_QUERY")[0]
