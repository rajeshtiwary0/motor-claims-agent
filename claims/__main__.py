"""Command line.

    python -m claims extract data/claims/claim_001.md            # hand-written prompt + JSON schema
    python -m claims extract data/claims/claim_001.md --dspy     # the DSPy version
    python -m claims compare                                     # both versions on all claims, as a table
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from dotenv import load_dotenv

from claims.extract import ExtractionError, ExtractResult
from claims.llm import LLMError
from claims.schema import ClaimForm
from claims.score import SCORED_FIELDS, _get, score

CLAIMS_DIR = Path("data/claims")


def _extractor(use_dspy: bool):
    if use_dspy:
        from claims import extract_dspy  # DSPy is slow to import: only when asked

        return extract_dspy.extract
    from claims import extract

    return extract.extract


def cmd_extract(args: argparse.Namespace) -> int:
    path = Path(args.claim_file)
    try:
        result: ExtractResult = _extractor(args.dspy)(path.read_text(encoding="utf-8"), ref=path.stem)
    except ExtractionError as exc:
        print(exc, file=sys.stderr)
        for record in exc.calls:
            print(record.to_json(), file=sys.stderr)
        return 1
    except LLMError as exc:
        print(exc, file=sys.stderr)
        return 2
    print(result.claim.model_dump_json(indent=2))
    print("--- call record ---")
    for record in result.calls:
        print(record.to_json())
    return 0


def cmd_compare(args: argparse.Namespace) -> int:
    claims_dir = Path(args.claims_dir)
    rows = [
        "| Claim | Version | Fields right | Wrong | Tokens in | Tokens out | Seconds | Calls |",
        "|---|---|---|---|---|---|---|---|",
    ]
    details: list[str] = []  # what the model actually returned for each wrong field
    for version, use_dspy in (("extract", False), ("dspy", True)):
        extract = _extractor(use_dspy)
        for path in sorted(claims_dir.glob("claim_*.md")):
            want = ClaimForm.model_validate_json(
                (claims_dir / "expected" / f"{path.stem}.json").read_text(encoding="utf-8")
            )
            try:
                result = extract(path.read_text(encoding="utf-8"), ref=path.stem)
                marks = score(result.claim, want)
                right = f"{sum(marks.values())}/{len(SCORED_FIELDS)}"
                wrong = ", ".join(k for k, ok in marks.items() if not ok) or "-"
                calls = result.calls
                for k, ok in marks.items():
                    if not ok:
                        details.append(f"- {path.stem} {version} {k}: got {_get(result.claim, k)!r}, "
                                       f"want {_get(want, k)!r}")
            except ExtractionError as exc:
                right, wrong, calls = f"0/{len(SCORED_FIELDS)}", "failed validation", exc.calls
                details.append(f"- {path.stem} {version} failed: {' '.join(str(exc).split())[:600]}")
            except LLMError as exc:
                print(exc, file=sys.stderr)
                return 2
            tokens_in = sum(c.tokens_in or 0 for c in calls)
            tokens_out = sum(c.tokens_out or 0 for c in calls)
            seconds = round(sum(c.seconds for c in calls), 1)
            rows.append(
                f"| {path.stem} | {version} | {right} | {wrong} | {tokens_in} | {tokens_out} | {seconds} "
                f"| {len(calls)} |"
            )
    print("\n".join(rows))
    if details:
        print("\nWrong fields and failures:\n" + "\n".join(details))
    return 0


def main(argv: list[str] | None = None) -> int:
    load_dotenv()
    parser = argparse.ArgumentParser(prog="python -m claims")
    sub = parser.add_subparsers(dest="command", required=True)
    p_extract = sub.add_parser("extract", help="extract one claim form and print the JSON and the call record")
    p_extract.add_argument("claim_file")
    p_extract.add_argument("--dspy", action="store_true", help="use the DSPy version")
    p_extract.set_defaults(func=cmd_extract)
    p_compare = sub.add_parser("compare", help="run both versions on every claim and print a table")
    p_compare.add_argument("claims_dir", nargs="?", default=str(CLAIMS_DIR))
    p_compare.set_defaults(func=cmd_compare)
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
