# CLAUDE.md: house rules for the motor claims agent

Read `docs/01-project-brief.md` first. The learning plan is the Claude Doc "AI Engineering Learning Roadmap".

## Who and how
- Rajesh Tiwary, Bengaluru (Asia/Kolkata). Senior solutions architect (RPA and intelligent automation background).
  This is a learning project: explain the concept behind each piece in two or three sentences when you add it,
  and name the market tool it corresponds to.
- He wants short summaries, exact commands, plain words, and a clear "what I tested / what only the Pi or Mac can test".
- He pushes back on extras he sees as overkill. Build what the week asks for, nothing more.
- Merge only when he says "merge". One pull request per week's deliverable, smaller ones inside a week are fine.
- Deliver with a one-line "run this on the Pi, send me that" so he can reply with the output.

## Rules
- Public repo: no secrets, keys, IP addresses, hostnames or personal data in git. Configuration comes from
  environment variables (`.env.example` lists them; `.env` is ignored).
- All data is synthetic and belongs to the fictional "Demo General Insurance". Never use a real insurer's name,
  logo or policy text.
- Every model call goes through LiteLLM (`claims/llm.py`). No direct Ollama or provider SDK calls elsewhere.
- Tests run without the Mac: `tests/fakes/` has a fake Ollama/LiteLLM. Real-model checks are marked
  `@pytest.mark.mac` and are skipped unless `CLAIMS_MAC=1`.
- Every model call is recorded (feature, model, tokens in/out, seconds), no prompt text in logs.
- Python 3.11+, `pyproject.toml`, `ruff`, `pytest`. One command runs all tests: `python -m pytest`.
- Keep `docs/runbook/` as the single source of truth: one numbered file per week (`week-01.md` …) with what was
  built, how to run it on the Pi, and what was verified where.

## Lessons carried over from Argus (gemma4:12b on Ollama)
- Send `think: false` for extraction and short answers, or the token budget goes on thinking and the answer is empty.
- Send the same options on every call (context size, threads), or Ollama reloads the model between calls.
- The Mac needs `OLLAMA_HOST=0.0.0.0` to be reachable from the Pi; re-check it every 15 s and queue work while it is away.
- Ask for the real log before theorising; verify versions (`ollama list`, a web check) before blaming them.
- The Pi's microSD is the right medium; keep heavy writes (model files, parsing) on the Mac.
