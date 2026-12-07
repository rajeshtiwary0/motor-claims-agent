"""The one way this project calls a model.

Every call goes through `complete()`, which calls LiteLLM. LiteLLM speaks one OpenAI-shaped interface to
many providers, so moving from Ollama on the Mac to a cloud model later is a change of `CLAIMS_MODEL`,
not of code. Market equivalents: LiteLLM itself (SDK and proxy), Portkey, OpenRouter.

Two Argus lessons are built in:
- `think: false` on every call, so the token budget is not spent on hidden reasoning.
- The same Ollama options on every call, so Ollama never reloads the model between calls.

Each call appends one record to `data/runs/llm_calls.jsonl`: feature, model, prompt version, tokens in and
out, seconds. Never the prompt or the answer.
"""

from __future__ import annotations

import json
import os
import time
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import litellm

DEFAULT_MODEL = "ollama_chat/gemma4:12b"
DEFAULT_OLLAMA_URL = "http://localhost:11434"

litellm.suppress_debug_info = True


@dataclass(frozen=True)
class Settings:
    model: str
    api_base: str
    options: dict[str, Any]
    timeout: float
    runs_dir: Path


def settings() -> Settings:
    """Read configuration from the environment. The options are built the same way on every call."""
    options: dict[str, Any] = {
        "num_ctx": int(os.getenv("CLAIMS_NUM_CTX") or 8192),
        "num_predict": int(os.getenv("CLAIMS_NUM_PREDICT") or 1024),
        "temperature": 0.0,
        "seed": 7,
    }
    if os.getenv("CLAIMS_NUM_THREAD"):
        options["num_thread"] = int(os.environ["CLAIMS_NUM_THREAD"])
    return Settings(
        model=os.getenv("CLAIMS_MODEL") or DEFAULT_MODEL,
        api_base=os.getenv("OLLAMA_URL") or DEFAULT_OLLAMA_URL,
        options=options,
        timeout=float(os.getenv("CLAIMS_LLM_TIMEOUT") or 300),
        runs_dir=Path(os.getenv("CLAIMS_RUNS_DIR") or "data/runs"),
    )


@dataclass
class CallRecord:
    feature: str
    model: str
    prompt_version: str
    tokens_in: int | None = None
    tokens_out: int | None = None
    seconds: float = 0.0
    ok: bool = True
    error: str | None = None
    attempt: int = 1
    ref: str | None = None
    ts: str = field(default_factory=lambda: datetime.now(UTC).isoformat(timespec="seconds"))

    def to_json(self) -> str:
        return json.dumps(asdict(self), ensure_ascii=False)


@dataclass
class LLMResult:
    content: str
    record: CallRecord
    raw: Any  # LiteLLM's ModelResponse, for callers (DSPy) that need the full response


class LLMError(RuntimeError):
    """The model could not be reached or returned an error."""


def complete(
    messages: list[dict[str, Any]],
    *,
    feature: str,
    prompt_version: str,
    response_format: dict[str, Any] | None = None,
    attempt: int = 1,
    ref: str | None = None,
) -> LLMResult:
    """Send one chat request through LiteLLM and record it."""
    cfg = settings()
    record = CallRecord(
        feature=feature, model=cfg.model, prompt_version=prompt_version, attempt=attempt, ref=ref
    )
    kwargs: dict[str, Any] = {
        "model": cfg.model,
        "api_base": cfg.api_base,
        "messages": messages,
        "think": False,
        "timeout": cfg.timeout,
        "num_retries": 0,
        **cfg.options,
    }
    if response_format is not None:
        kwargs["response_format"] = response_format

    started = time.perf_counter()
    try:
        raw = litellm.completion(**kwargs)
    except Exception as exc:
        record.seconds = round(time.perf_counter() - started, 2)
        record.ok = False
        record.error = type(exc).__name__  # the class only: messages can echo the prompt
        _write(record, cfg.runs_dir)
        raise LLMError(
            f"{type(exc).__name__} calling {cfg.model} at {cfg.api_base}. "
            "Is the Mac awake, with OLLAMA_HOST=0.0.0.0 and the model pulled?"
        ) from exc

    record.seconds = round(time.perf_counter() - started, 2)
    usage = getattr(raw, "usage", None)
    if usage is not None:
        record.tokens_in = usage.prompt_tokens
        record.tokens_out = usage.completion_tokens
    _write(record, cfg.runs_dir)
    content = raw.choices[0].message.content or ""
    return LLMResult(content=content, record=record, raw=raw)


def _write(record: CallRecord, runs_dir: Path) -> None:
    runs_dir.mkdir(parents=True, exist_ok=True)
    with (runs_dir / "llm_calls.jsonl").open("a", encoding="utf-8") as fh:
        fh.write(record.to_json() + "\n")
