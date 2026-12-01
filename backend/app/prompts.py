from __future__ import annotations

from functools import lru_cache
from string import Template

import yaml

from .config import settings


@lru_cache(maxsize=1)
def registry() -> dict:
    return yaml.safe_load((settings.prompts_dir / "registry.yaml").read_text()) or {}


def version(name: str, override: str | None = None) -> str:
    return str(override or registry().get(name, "v1"))


@lru_cache(maxsize=64)
def _load(name: str, ver: str) -> str:
    path = settings.prompts_dir / f"{name}_{ver}.txt"
    if not path.exists():
        raise FileNotFoundError(f"Prompt not found: {path.name}")
    return path.read_text()


def render(name: str, override: str | None = None, **values) -> str:
    return Template(_load(name, version(name, override))).safe_substitute(**values)
