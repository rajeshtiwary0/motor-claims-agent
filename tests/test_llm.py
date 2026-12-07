import json

import pytest

from claims import llm

MESSAGES = [{"role": "system", "content": "SECRET-PROMPT-TEXT"}, {"role": "user", "content": "hello"}]


def test_every_call_sends_think_false_and_identical_options(fake_ollama):
    llm.complete(MESSAGES, feature="t", prompt_version="v")
    llm.complete(MESSAGES, feature="t", prompt_version="v", response_format={"type": "json_object"})
    first, second = fake_ollama.requests
    assert first["think"] is False and second["think"] is False
    assert first["options"] == second["options"]
    assert first["options"]["num_ctx"] == 8192
    assert first["model"] == "gemma4:12b"


def test_thread_count_comes_from_environment(fake_ollama, monkeypatch):
    monkeypatch.setenv("CLAIMS_NUM_THREAD", "8")
    llm.complete(MESSAGES, feature="t", prompt_version="v")
    assert fake_ollama.requests[0]["options"]["num_thread"] == 8


def test_call_is_recorded_without_prompt_text(fake_ollama, runs_dir):
    fake_ollama.replies.append("ANSWER-TEXT")
    result = llm.complete(MESSAGES, feature="extract", prompt_version="extract_v1", ref="claim_001")
    assert result.content == "ANSWER-TEXT"
    log = (runs_dir / "llm_calls.jsonl").read_text()
    assert "SECRET-PROMPT-TEXT" not in log and "ANSWER-TEXT" not in log
    record = json.loads(log)
    assert record["feature"] == "extract"
    assert record["model"] == "ollama_chat/gemma4:12b"
    assert record["prompt_version"] == "extract_v1"
    assert record["tokens_in"] > 0 and record["tokens_out"] == 1
    assert record["seconds"] >= 0 and record["ok"] is True


def test_unreachable_model_is_recorded_and_explained(runs_dir, monkeypatch):
    monkeypatch.setenv("OLLAMA_URL", "http://127.0.0.1:9")  # nothing listens on port 9
    monkeypatch.setenv("NO_PROXY", "127.0.0.1")
    monkeypatch.setenv("CLAIMS_LLM_TIMEOUT", "3")
    with pytest.raises(llm.LLMError, match="Is the Mac awake"):
        llm.complete(MESSAGES, feature="t", prompt_version="v")
    record = json.loads((runs_dir / "llm_calls.jsonl").read_text())
    assert record["ok"] is False and record["error"]
