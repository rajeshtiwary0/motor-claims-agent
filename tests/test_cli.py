import json

from claims.__main__ import main
from tests.conftest import CLAIMS_DIR


def test_extract_prints_json_and_call_record(fake_ollama, capsys):
    assert main(["extract", str(CLAIMS_DIR / "claim_001.md")]) == 0
    out = capsys.readouterr().out
    claim_json, record_lines = out.split("--- call record ---\n")
    assert json.loads(claim_json)["policy_number"] == "DGI-MC-2026-000101"
    record = json.loads(record_lines.strip())
    assert record["feature"] == "extract" and record["prompt_version"] == "extract_v2"
    assert record["ref"] == "claim_001"


def test_compare_prints_a_row_per_claim_and_version(fake_ollama, capsys):
    assert main(["compare", str(CLAIMS_DIR)]) == 0
    rows = [line for line in capsys.readouterr().out.splitlines() if line.startswith("| claim_")]
    assert len(rows) == 10
    assert all("| 12/12 |" in row for row in rows)
