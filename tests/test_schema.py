import json
import re

import pytest
from pydantic import ValidationError

from claims.extract import system_prompt
from claims.schema import ClaimForm
from tests.conftest import CLAIMS_DIR


def _expected(n: int) -> dict:
    return json.loads((CLAIMS_DIR / "expected" / f"claim_{n:03d}.json").read_text())


@pytest.mark.parametrize("n", range(1, 6))
def test_expected_answers_are_valid(n):
    ClaimForm.model_validate(_expected(n))


def test_prompt_examples_are_valid_claim_forms():
    examples = re.findall(r"^\{.*\}$", system_prompt(), flags=re.MULTILINE)
    assert len(examples) == 3  # the schema line plus two examples
    for line in examples[1:]:
        ClaimForm.model_validate_json(line)


def test_registration_is_normalised():
    data = _expected(1) | {"vehicle": _expected(1)["vehicle"] | {"registration_number": "ka-99-xx-1"}}
    assert ClaimForm.model_validate(data).vehicle.registration_number == "KA 99 XX 0001"


def test_null_field_is_added_to_missing_fields():
    data = _expected(1) | {"estimate_amount_inr": None}
    assert ClaimForm.model_validate(data).missing_fields == ["estimate_amount_inr"]


def test_field_with_a_value_is_dropped_from_missing_fields():
    # Gemma listed unticked documents as missing; a field that has a value is never missing.
    data = _expected(1) | {"missing_fields": ["documents_attached", "policy_number"]}
    assert ClaimForm.model_validate(data).missing_fields == []


@pytest.mark.parametrize(
    "change",
    [
        {"policy_number": "POL-123"},
        {"estimate_amount_inr": "48,500"},
        {"cause": "accident"},
        {"missing_fields": ["garage"]},
        {"missing_fields": ["registration_certificate", "fir"]},  # what Gemma did on the Pi run
        {"decision": "approved"},  # no field for a decision: the model cannot "approve"
    ],
)
def test_invalid_answers_are_rejected(change):
    with pytest.raises(ValidationError):
        ClaimForm.model_validate(_expected(1) | change)
