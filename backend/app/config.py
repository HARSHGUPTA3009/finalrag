from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")


def _env(name: str, default: str = "") -> str:
    return os.getenv(name, default).strip()


def _float(name: str, default: float) -> float:
    try:
        return float(_env(name, str(default)))
    except ValueError:
        return default


@dataclass(frozen=True)
class Settings:
    gemini_api_key: str = _env("GEMINI_API_KEY")
    groq_api_key: str = _env("GROQ_API_KEY")
    cohere_api_key: str = _env("COHERE_API_KEY")
    qdrant_url: str = _env("QDRANT_URL")
    qdrant_api_key: str = _env("QDRANT_API_KEY")
    langfuse_public_key: str = _env("LANGFUSE_PUBLIC_KEY")
    langfuse_secret_key: str = _env("LANGFUSE_SECRET_KEY")
    langfuse_host: str = _env("LANGFUSE_HOST", "https://cloud.langfuse.com")

    llm_provider: str = (_env("LLM_PROVIDER", "groq") or "groq").lower()
    groq_model_answer: str = _env("GROQ_MODEL_ANSWER")
    groq_model_sql: str = _env("GROQ_MODEL_SQL")
    groq_model_judge: str = _env("GROQ_MODEL_JUDGE")
    groq_model_fast: str = _env("GROQ_MODEL_FAST")
    gemini_chat_model: str = _env("GEMINI_CHAT_MODEL")
    gemini_embed_model: str = _env("GEMINI_EMBED_MODEL")
    max_source_chars: int = int(_env("MAX_SOURCE_CHARS", "3600") or 3600)
    cohere_rerank_model: str = _env("COHERE_RERANK_MODEL", "rerank-v3.5")
    embed_dims: int = int(_env("EMBED_DIMS", "768") or 768)

    qdrant_collection: str = _env("QDRANT_COLLECTION", "sales_docs")
    top_k: int = 15
    top_n: int = 5
    parent_tokens: int = 1500
    child_tokens: int = 300
    overlap_tokens: int = 60

    grounding_threshold: float = _float("GROUNDING_THRESHOLD", 0.75)
    relevance_threshold: float = _float("RELEVANCE_THRESHOLD", 0.70)

    demo_passcode: str = _env("DEMO_PASSCODE", "change-me")
    allowed_origins: tuple[str, ...] = field(default_factory=lambda: tuple(
        o.strip() for o in _env("ALLOWED_ORIGIN", "http://localhost:5173").split(",") if o.strip()))
    rate_limit_per_min: int = int(_env("RATE_LIMIT_PER_MIN", "20") or 20)
    max_upload_mb: int = 10

    docs_dir: Path = ROOT / "data" / "docs"
    uploads_dir: Path = ROOT / "data" / "docs" / "uploads"
    tables_dir: Path = ROOT / "data" / "out"
    prompts_dir: Path = ROOT / "prompts"
    sessions_db: Path = ROOT / "data" / "sessions.sqlite"


settings = Settings()

DOC_TYPES = ("product_spec", "security_whitepaper", "rfp_response", "compliance_baseline")
TABLES = ("saas_sales", "product_pricing", "discount_tiers")
PII_COLUMNS = ("contact_name", "customer_id")
