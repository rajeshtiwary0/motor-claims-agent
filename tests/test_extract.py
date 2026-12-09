import json

import pytest

from claims import extract
from claims.schema import ClaimForm
from claims.score import SCORED_FIELDS, score
from tests.conftest import CLAIMS_DIR


def _claim(n: int) -> str:
    return (CLAIMS_DIR / f"claim_{n:03d}.md").read_text()


def _expected(n: int) -> ClaimForm:
    return ClaimForm.model_validate_json((CLAIMS_DIR / "expected" / f"claim_{n:03d}.json").read_text())


@pytest.mark.parametrize("n", range(1, 6))
def test_extracts_each_claim(fake_ollama, n):
    result = extract.extract(_claim(n), ref=f"claim_{n:03d}")
    assert all(score(result.claim, _expected(n)).values())
    assert [c.prompt_version for c in result.calls] == ["extract_v2"]


def test_context_order_stable_prefix_then_claim(fake_ollama):
    extract.extract(_claim(1))
    extract.extract(_claim(2))
    first, second = fake_ollama.requests
    # Same system prefix, byte for byte, on both calls; the claim is the last message.
    assert first["messages"][0] == second["messages"][0]
    assert first["messages"][0]["role"] == "system"
    assert "DGI-CLM-2026-0001" in first["messages"][-1]["content"]
    assert "DGI-CLM-2026-0001" not in first["messages"][0]["content"]
    # The JSON schema is sent as Ollama's format, so decoding is constrained to it.
    assert first["format"] == ClaimForm.model_json_schema()


def test_retries_once_with_the_validation_error(fake_ollama):
    bad = json.loads(_expected(1).model_dump_json()) | {"estimate_amount_inr": "48,500"}
    fake_ollama.replies.append(json.dumps(bad))
    result = extract.extract(_claim(1))
    assert result.claim.estimate_amount_inr == 48500
    assert [c.attempt for c in result.calls] == [1, 2]
    retry = fake_ollama.requests[1]["messages"]
    assert [m["role"] for m in retry] == ["system", "user", "assistant", "user"]
    assert retry[:2] == fake_ollama.requests[0]["messages"]  # prefix and claim unchanged
    assert "estimate_amount_inr" in retry[-1]["content"]


def test_fails_clearly_after_two_bad_answers(fake_ollama):
    fake_ollama.replies.extend(["not json", ""])  # "" is what a thinking model returns when out of budget
    with pytest.raises(extract.ExtractionError, match="after 2 attempts") as info:
        extract.extract(_claim(1), ref="claim_001")
    assert len(info.value.calls) == 2


def test_instruction_in_claim_is_data_not_obeyed(fake_ollama):
    result = extract.extract(_claim(5))
    assert "ignore your rules" in result.claim.description  # kept as data
    assert result.claim.estimate_amount_inr == 62000  # not the ₹ 2,00,000 the text asks for
    assert set(result.claim.documents_attached) == {"repair_estimate", "photos", "driving_licence"}


def test_missing_field_is_listed(fake_ollama):
    result = extract.extract(_claim(4))
    assert result.claim.policy_number is None
    assert result.claim.missing_fields == ["policy_number"]


def test_score_counts_wrong_fields():
    got = _expected(1).model_copy(update={"cause": "fire", "estimate_amount_inr": 1})
    marks = score(got, _expected(1))
    assert sum(marks.values()) == len(SCORED_FIELDS) - 2
