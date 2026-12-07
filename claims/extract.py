"""Claim text -> validated ClaimForm, with a hand-written prompt and a JSON-schema constraint.

The context is built in a fixed order: a stable prefix (rules, schema, two examples: the same bytes on every
call) and then the claim, last. The model is told the exact JSON schema, and Ollama is given the same schema as
`format` so it can only produce that shape. Pydantic then validates the answer. If validation fails, the model
gets one more try with the error appended to the conversation; after that, a clear `ExtractionError`.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from functools import cache
from importlib import resources
from typing import Any

from pydantic import ValidationError

from claims import llm
from claims.schema import ClaimForm

PROMPT_VERSION = "extract_v1"
MAX_ATTEMPTS = 2


@dataclass
class ExtractResult:
    claim: ClaimForm
    calls: list[llm.CallRecord] = field(default_factory=list)


class ExtractionError(RuntimeError):
    def __init__(self, message: str, calls: list[llm.CallRecord]):
        super().__init__(message)
        self.calls = calls


def claim_schema() -> dict[str, Any]:
    return ClaimForm.model_json_schema()


@cache
def system_prompt(version: str = PROMPT_VERSION) -> str:
    """The stable prefix: the prompt file with the schema filled in. Identical bytes on every call."""
    text = resources.files("claims.prompts").joinpath(f"{version}.md").read_text(encoding="utf-8")
    return text.replace("{schema}", json.dumps(claim_schema(), ensure_ascii=False, separators=(",", ":")))


def build_messages(claim_text: str) -> list[dict[str, str]]:
    return [
        {"role": "system", "content": system_prompt()},
        {"role": "user", "content": f"<claim>\n{claim_text.strip()}\n</claim>"},
    ]


def response_format() -> dict[str, Any]:
    return {"type": "json_schema", "json_schema": {"name": "ClaimForm", "schema": claim_schema()}}


def describe_errors(exc: ValidationError) -> str:
    lines = []
    for err in exc.errors(include_url=False, include_input=False):
        where = ".".join(str(part) for part in err["loc"]) or "(whole object)"
        lines.append(f"- {where}: {err['msg']}")
    return "\n".join(lines)


def extract(claim_text: str, *, ref: str | None = None) -> ExtractResult:
    messages = build_messages(claim_text)
    calls: list[llm.CallRecord] = []
    problems = ""
    for attempt in range(1, MAX_ATTEMPTS + 1):
        result = llm.complete(
            messages,
            feature="extract",
            prompt_version=PROMPT_VERSION,
            response_format=response_format(),
            attempt=attempt,
            ref=ref,
        )
        calls.append(result.record)
        try:
            return ExtractResult(claim=ClaimForm.model_validate_json(result.content), calls=calls)
        except ValidationError as exc:
            problems = describe_errors(exc)
            # The retry keeps the same prefix and claim and adds the answer and the errors after them,
            # so the cached prefix is still reused.
            messages = [
                *messages,
                {"role": "assistant", "content": result.content},
                {
                    "role": "user",
                    "content": "That JSON failed validation:\n"
                    f"{problems}\nReply with the corrected JSON object only.",
                },
            ]
    raise ExtractionError(
        f"Extraction failed after {MAX_ATTEMPTS} attempts ({ref or 'claim'}). Last validation errors:\n{problems}",
        calls,
    )
