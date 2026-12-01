import os
import sys
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[1] / ".env")
results = {}


def check(name, fn):
    try:
        detail = fn()
        results[name] = True
        print(f"[OK]   {name}: {detail}")
    except Exception as e:
        results[name] = False
        print(f"[FAIL] {name}: {type(e).__name__}: {str(e)[:300]}")


def need(var):
    v = os.getenv(var, "").strip()
    if not v:
        raise RuntimeError(f"{var} is empty in .env")
    return v


def gemini():
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
    need("GEMINI_API_KEY")
    from app import llm
    from app.embed import embed_query
    emb_m = llm.gemini_embed_model()
    dims = len(embed_query("hello"))
    print(f"       embedding model: {emb_m}  ->  put this in .env:  GEMINI_EMBED_MODEL={emb_m}")
    try:
        print(f"       chat model (fallback only): {llm.gemini_chat_model()}")
    except Exception as e:
        print(f"       chat model (fallback only): not available right now ({str(e)[:80]}). Fine: Groq handles text.")
    return f"embeddings OK ({dims} dims)"


def groq():
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
    need("GROQ_API_KEY")
    from app import llm
    picks = {role: llm.groq_candidates(role)[0] for role in ("answer", "sql", "judge", "fast")}
    for role, m in picks.items():
        print(f"       {role:6} step model: {m}")
    r = llm._groq_call(picks["fast"], "", "Reply with the word ok.", False, 0, 20)
    if not r.text.strip():
        raise RuntimeError(f"{picks['fast']} returned an empty reply")
    return f"{picks['fast']} said {r.text.strip()[:20]!r}"


def cohere_rerank():
    key = need("COHERE_API_KEY")
    if key.startswith("your-") or " " in key or key != key.strip("'\""):
        raise RuntimeError("COHERE_API_KEY looks like a placeholder or has spaces/quotes")
    import cohere
    co = cohere.ClientV2(api_key=need("COHERE_API_KEY"))
    model = os.getenv("COHERE_RERANK_MODEL", "rerank-v3.5")
    r = co.rerank(model=model, query="uptime SLA",
                  documents=["Enterprise uptime is 99.95%.", "Our office is in Pune."], top_n=1)
    return f"{model} top doc index {r.results[0].index}"


def qdrant():
    from qdrant_client import QdrantClient
    url = need("QDRANT_URL")
    if "your-cluster" in url or not url.startswith("https://"):
        raise RuntimeError(f"QDRANT_URL looks wrong: {url!r}. Copy the cluster Endpoint from cloud.qdrant.io")
    c = QdrantClient(url=url, api_key=need("QDRANT_API_KEY"), timeout=20, check_compatibility=False)
    cols = [x.name for x in c.get_collections().collections]
    return f"connected; collections: {cols or 'none yet'}"


def langfuse():
    need("LANGFUSE_PUBLIC_KEY"); need("LANGFUSE_SECRET_KEY")
    from langfuse import Langfuse
    ok = Langfuse().auth_check()
    if not ok:
        raise RuntimeError("auth_check returned False")
    return "auth ok"


for name, fn in [("Gemini", gemini), ("Groq", groq), ("Cohere rerank", cohere_rerank),
                 ("Qdrant Cloud", qdrant), ("Langfuse", langfuse)]:
    check(name, fn)

passed = sum(results.values())
print(f"\n{passed}/{len(results)} services OK")
sys.exit(0 if passed == len(results) else 1)
