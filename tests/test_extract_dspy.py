import pytest

from claims import extract_dspy
from claims.extract import ExtractionError
from claims.schema import ClaimForm
from tests.conftest import CLAIMS_DIR


@pytest.mark.parametrize("n", range(1, 6))
def test_dspy_extracts_each_claim(fake_ollama, n):
    text = (CLAIMS_DIR / f"claim_{n:03d}.md").read_text()
    want = ClaimForm.model_validate_json((CLAIMS_DIR / "expected" / f"claim_{n:03d}.json").read_text())
    result = extract_dspy.extract(text, ref=f"claim_{n:03d}")
    assert result.claim == want
    # DSPy's calls go through claims.llm too: recorded, think: false, same options.
    assert [c.feature for c in result.calls] == ["extract_dspy"]
    assert fake_ollama.requests[-1]["think"] is False


def test_dspy_failure_is_reported_with_its_calls(fake_ollama):
    fake_ollama.replies.extend(["no markers here"] * 3)
    with pytest.raises(ExtractionError) as info:
        extract_dspy.extract((CLAIMS_DIR / "claim_001.md").read_text())
    assert info.value.calls
