"""Score an extracted ClaimForm against the expected one, field by field.

Twelve fields are scored. Not scored: the free-text description, and missing_fields, which code derives from
the null fields (so scoring it would count the same thing twice).
"""

from __future__ import annotations

import re
from typing import Any

from claims.schema import ClaimForm

SCORED_FIELDS = (
    "policy_number",
    "claimant.name",
    "claimant.phone",
    "vehicle.registration_number",
    "vehicle.make",
    "vehicle.model",
    "vehicle.year",
    "loss_date",
    "loss_place",
    "cause",
    "estimate_amount_inr",
    "documents_attached",
)


def _get(form: ClaimForm, path: str) -> Any:
    value: Any = form
    for part in path.split("."):
        value = getattr(value, part)
    return value


def _text(value: Any) -> str:
    return re.sub(r"[^a-z0-9]+", " ", str(value).lower()).strip()


def field_matches(path: str, got: Any, want: Any) -> bool:
    if want is None or got is None:
        return got is want
    if path == "claimant.phone":
        return re.sub(r"\D", "", got)[-10:] == re.sub(r"\D", "", want)[-10:]
    if path == "documents_attached":
        return set(got) == set(want)
    if path == "loss_place":  # free text: the same words, or one contained in the other
        a, b = _text(got), _text(want)
        return a == b or a in b or b in a
    if isinstance(want, str):
        return _text(got) == _text(want)
    return got == want


def score(got: ClaimForm, want: ClaimForm) -> dict[str, bool]:
    return {path: field_matches(path, _get(got, path), _get(want, path)) for path in SCORED_FIELDS}
