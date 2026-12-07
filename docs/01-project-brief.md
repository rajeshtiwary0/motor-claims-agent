# Motor claims agent: project brief

## What it is
A learning capstone and public portfolio piece: one agent that handles a motor insurance claim from first notice to a decision.
It reads the claim form, the repair estimate and the damage photos, checks the policy wording and the claim history,
works out the payable amount, and then settles the claim within a limit, sends it to a surveyor, asks for missing
documents, or hands it to a person.

It follows the roadmap in "AI Engineering Learning Roadmap: 9 Concepts, Tools and a Capstone" (Claude Doc): three layers,
nine concepts, eight weeks, one concept or two per week, each week ending with a working piece of this repo.

## Decisions (7 Dec 2026)
| Topic | Decision |
|---|---|
| Domain | Motor insurance claims for a fictional insurer, **Demo General Insurance**. All data synthetic. Nothing from any employer, no real people, no real policies. |
| Repo | Public on GitHub. Python. |
| Model | gemma4:12b in Ollama on the Mac, always called through LiteLLM so a cloud model (e.g. Claude Haiku 5.5) can be added later as config, not code. Cloud budget for now: none. |
| Where it runs | Pi 5 (8 GB) is the always-on server; the Mac does the heavy work when awake. Argus is paused while the capstone runs on the Pi. |
| Workflow | Same as Argus: Claude Code builds and tests against fakes, opens a pull request; Rajesh merges; the Pi runs `git pull` and tests against the real Mac. |
| Pace | 8 weeks, one deliverable per week (see the roadmap's schedule). |

## What runs where
| Pi (always on) | Mac (when awake) |
|---|---|
| The agent (LangGraph), the web page and API (FastAPI) | Ollama: gemma4:12b for text and photos, an embedding model |
| MCP server over the mock policy system (SQLite) | Docling for parsing claim documents |
| Postgres + pgvector for the policy wording | Eval runs over the golden set |
| LiteLLM proxy, pointing at the Mac's Ollama | |
| A queue: when the Mac is away, claims wait (as Argus does) | |

## The claim flow
1. A claim arrives: form, estimate, 1 to 4 damage photos.
2. Extract the fields into a typed schema; the vision model describes the damage.
3. Check the policy: active on the loss date, the vehicle matches, the cover applies.
4. Retrieve the deciding clauses from the policy wording (exclusions, deductible, depreciation, add-ons).
5. Work out the payable amount, with the clause behind every number.
6. Check fraud signals: a claim soon after the policy started, repeat claims, photos that do not match the estimate.
7. Decide: settle within the limit, refer to a surveyor, request documents, or reject with the clause. Above the limit
   or with a fraud signal, a person approves first.
8. Every step traced; time and tokens per claim recorded.

Stop rules: at most 8 agent steps per claim; no `settle_claim` above the settlement limit without a human approval.

## Data (built in weeks 1 and 2)
- Three policy wordings written for the fictional insurer: comprehensive, third-party only, zero-depreciation add-on.
- 50 synthetic claims: form, estimate, photos, claimant, vehicle, policy number. Each labelled with the expected
  decision, payable amount and deciding clause. This is the golden set.
- Claim history and a garage network in SQLite.
- Damage photos: a public dataset whose licence allows reuse, or photos taken for the project. Chosen in week 2;
  the licence goes in `data/README.md`.

## Not in scope
Real insurers, real policies or real personal data; sign-in; payments; production deployment.

## Success
- A 3-minute demo: a claim goes in, the decision comes out with its clauses, the trace shows every step.
- The golden-set scores in the README, with the CI gate that keeps them from dropping.
- A write-up mapping each part to the market tools and to Argus's homegrown version.
