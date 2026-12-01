from __future__ import annotations

import contextlib
import logging

from .config import settings

log = logging.getLogger("finalrag.tracing")
_client = None
_disabled = not (settings.langfuse_public_key and settings.langfuse_secret_key)


class _Noop:
    def update(self, **_):
        pass

    def update_trace(self, **_):
        pass


def _get():
    global _client, _disabled
    if _disabled:
        return None
    if _client is None:
        try:
            from langfuse import Langfuse
            _client = Langfuse(public_key=settings.langfuse_public_key,
                               secret_key=settings.langfuse_secret_key,
                               host=settings.langfuse_host)
        except Exception as e:
            log.warning("Langfuse disabled: %s", e)
            _disabled = True
            return None
    return _client


def _disable(e: Exception) -> None:
    global _disabled
    log.warning("Langfuse call failed, tracing disabled for this process: %s", e)
    _disabled = True


def _start(lf, name: str, as_type: str = "span", **kw):
    if hasattr(lf, "start_as_current_observation"):
        return lf.start_as_current_observation(name=name, as_type=as_type, **kw)
    if as_type == "generation":
        return lf.start_as_current_generation(name=name, **kw)
    return lf.start_as_current_span(name=name, **kw)


def _attrs_cm(session_id: str | None):
    if not session_id:
        return contextlib.nullcontext()
    try:
        from langfuse import propagate_attributes
        return propagate_attributes(session_id=str(session_id)[:200])
    except Exception:
        return contextlib.nullcontext()


@contextlib.contextmanager
def span(name: str, input=None, metadata=None, session_id: str | None = None):
    lf = _get()
    if lf is None:
        yield _Noop()
        return
    stack = contextlib.ExitStack()
    try:
        obj = stack.enter_context(_start(lf, name, input=input, metadata=metadata))
        stack.enter_context(_attrs_cm(session_id))
    except Exception as e:
        stack.close()
        _disable(e)
        yield _Noop()
        return
    exc_info = (None, None, None)
    try:
        yield obj
    except BaseException as exc:
        exc_info = (type(exc), exc, exc.__traceback__)
        raise
    finally:
        try:
            stack.__exit__(*exc_info)
        except Exception as e:
            _disable(e)


def generation(name: str, model: str, input, output, tokens_in: int, tokens_out: int) -> None:
    lf = _get()
    if lf is None:
        return
    try:
        with _start(lf, name, "generation", model=model, input=input) as g:
            g.update(output=output, usage_details={"input": int(tokens_in or 0),
                                                   "output": int(tokens_out or 0)})
    except Exception as e:
        _disable(e)


def event(name: str, metadata: dict) -> None:
    with span(name, metadata=metadata):
        pass


def trace_url() -> str:
    lf = _get()
    if lf is None:
        return ""
    try:
        return lf.get_trace_url() or ""
    except Exception:
        return ""


def flush() -> None:
    lf = _get()
    if lf is not None:
        try:
            lf.flush()
        except Exception:
            pass
