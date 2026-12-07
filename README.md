# motor-claims-agent

A learning capstone: one agent that handles a motor insurance claim for the fictional **Demo General Insurance**,
from first notice to a decision. All data is synthetic. See `docs/01-project-brief.md`.

- Weekly runbooks: `docs/runbook/` (what was built, how to run it on the Pi, what was verified where).
- Run the tests (no model needed): `python -m pytest`
- Extract one claim: `python -m claims extract data/claims/claim_001.md`

Configuration comes from environment variables; copy `.env.example` to `.env`.
