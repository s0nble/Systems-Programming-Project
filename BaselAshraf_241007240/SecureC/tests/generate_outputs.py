"""
Runs every documented test case, saves the full simulator report of each to
outputs/, and writes docs/Test_Results.md (input, purpose, expected, actual,
pass/fail).  Nothing in that file is typed by hand: it is produced from real runs.

    python tests/generate_outputs.py
"""

import datetime
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from compiler import pipeline, report          # noqa: E402
from test_cases import CASES, check, codes_of  # noqa: E402

EXPECT_TEXT = {
    "accepted": "Accepted by all compiler phases; no static analysis findings",
    "unsafe": "Accepted by the compiler, with static analysis findings",
    "lexical": "Rejected in Phase 1 (lexical)",
    "syntax": "Rejected in Phase 2 (syntax)",
    "semantic": "Rejected in Phase 3 (semantic)",
}


def actual_lines(r):
    out = [r.verdict]
    for d in r.lex_errors:
        out.append(str(d))
    if r.parse is not None:
        out += [str(d) for d in r.parse.errors]
    if r.semantic is not None:
        out += [str(d) for d in r.semantic.errors + r.semantic.warnings]
    if r.analysis is not None:
        out += [f"[{f.rule}] {f.title} (severity {f.severity}, confidence {f.confidence}) "
                f"line {f.line}, col {f.col}: {f.explanation}" for f in r.analysis.findings]
    if r.optimization is not None:
        o = r.optimization
        out.append(f"TAC: {len(o.original)} instructions; optimized: {len(o.optimized)} "
                   f"({len(o.transformations)} transformations)")
    return out


def main():
    out_dir = os.path.join(ROOT, "outputs")
    os.makedirs(out_dir, exist_ok=True)
    md = ["# SecureC - Test Results", "",
          f"Generated automatically by `python tests/generate_outputs.py` on "
          f"{datetime.datetime.now().strftime('%Y-%m-%d %H:%M')}.", ""]
    rows = []
    passed = 0
    for tid, rel, purpose, verdict, codes in CASES:
        path = os.path.join(ROOT, "examples", rel)
        r = pipeline.run_file(path)
        r.filename = "examples/" + rel
        ok, why = check(r, verdict, codes)
        passed += ok
        name = f"{tid}_{os.path.splitext(os.path.basename(rel))[0]}.txt"
        with open(os.path.join(out_dir, name), "w", encoding="utf-8") as f:
            f.write(report.full_report(r, show_tree=True, show_lmd=False))
        rows.append((tid, rel, purpose, verdict, codes, r, ok, why, name))

    md.append(f"**{passed} of {len(CASES)} documented test cases passed.**  "
              f"Full reports for each case are in `outputs/`.")
    md += ["", "| ID | Input file | Purpose | Expected | Required codes | Result |",
           "|---|---|---|---|---|---|"]
    for tid, rel, purpose, verdict, codes, r, ok, why, name in rows:
        md.append(f"| {tid} | `{rel}` | {purpose} | {EXPECT_TEXT[verdict]} | "
                  f"{', '.join(sorted(codes)) or '-'} | {'PASS' if ok else 'FAIL: ' + why} |")
    md.append("")
    for tid, rel, purpose, verdict, codes, r, ok, why, name in rows:
        md += [f"## {tid} - {purpose}", "",
               f"**Input:** `examples/{rel}`", "", "```c", r.source.rstrip(), "```", "",
               f"**Expected:** {EXPECT_TEXT[verdict]}" + (f"; must report {', '.join(sorted(codes))}" if codes else ""), "",
               "**Actual simulator output (summary):**", "", "```"] + actual_lines(r) + ["```", "",
               f"**Status:** {'PASS' if ok else 'FAIL - ' + why}  |  full report: `outputs/{name}`", ""]
    with open(os.path.join(ROOT, "docs", "Test_Results.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(md) + "\n")
    print(f"{passed}/{len(CASES)} documented test cases passed; reports written to outputs/")
    return 0 if passed == len(CASES) else 1


if __name__ == "__main__":
    sys.exit(main())
