from __future__ import annotations

import contextvars
import threading
from dataclasses import dataclass, field


@dataclass
class Usage:
    input: int = 0
    output: int = 0
    calls: list = field(default_factory=list)
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    def add(self, name: str, model: str, tokens_in: int, tokens_out: int) -> None:
        with self._lock:
            self.input += int(tokens_in or 0)
            self.output += int(tokens_out or 0)
            self.calls.append({"step": name, "model": model, "in": tokens_in, "out": tokens_out})


_current: contextvars.ContextVar[Usage | None] = contextvars.ContextVar("usage", default=None)


def start() -> Usage:
    u = Usage()
    _current.set(u)
    return u


def record(name: str, model: str, tokens_in: int, tokens_out: int) -> None:
    u = _current.get()
    if u is not None:
        u.add(name, model, tokens_in, tokens_out)
