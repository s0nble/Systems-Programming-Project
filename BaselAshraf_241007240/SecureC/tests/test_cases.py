"""
Documented test cases: one entry per example program.

expected = (verdict_kind, set of codes that MUST appear)
verdict_kind: "lexical" | "syntax" | "semantic" | "accepted" | "unsafe"
For "accepted" the program must have NO static analysis findings; for "unsafe" it
must be accepted by the compiler AND have exactly the listed rule IDs.
"""

CASES = [
    # id, file, purpose, verdict, codes
    ("T01", "valid/v1_savings_plan.c", "Declarations, initialisation, arithmetic and a for loop", "accepted", set()),
    ("T02", "valid/v2_exam_grading.c", "if / else-if / else chain, nested blocks, %, compound assignment", "accepted", set()),
    ("T03", "valid/v3_multiplication_checksum.c", "Nested for loops, loop-scoped declarations, unary minus", "accepted", set()),
    ("T04", "valid/v4_precedence_associativity.c", "Operator precedence and left associativity", "accepted", set()),
    ("T05", "valid/v5_dangling_else.c", "Dangling else binds to the nearest if", "accepted", set()),
    ("T06", "lexical_errors/l1_invalid_characters.c", "Invalid characters @ and $", "lexical", {"LEX-01"}),
    ("T07", "lexical_errors/l2_malformed_numbers.c", "Malformed numeric constants and an out-of-range integer", "lexical", {"LEX-02", "LEX-05"}),
    ("T08", "lexical_errors/l3_unsupported_constructs.c", "#include, &&, string literal, unterminated comment", "lexical", {"LEX-03", "LEX-04"}),
    ("T09", "syntax_errors/x1_missing_semicolon.c", "Missing semicolon at end of a declaration", "syntax", {"SYN-01"}),
    ("T10", "syntax_errors/x2_unmatched_parenthesis.c", "Unmatched parenthesis in an expression", "syntax", {"SYN-02"}),
    ("T11", "syntax_errors/x3_malformed_for_header.c", "Malformed for header (commas instead of semicolons)", "syntax", {"SYN-08"}),
    ("T12", "syntax_errors/x4_missing_brace.c", "Block that is never closed", "syntax", {"SYN-03"}),
    ("T13", "syntax_errors/x5_multiple_errors.c", "Error recovery: else without if, invalid expression, invalid declaration, unsupported keyword", "syntax", {"SYN-05", "SYN-09", "SYN-04", "SYN-07"}),
    ("T14", "semantic_errors/s1_undeclared.c", "Undeclared variables, including use outside the for-loop scope", "semantic", {"SEM-01"}),
    ("T15", "semantic_errors/s2_duplicate_declaration.c", "Duplicate declaration in one scope; shadowing only warns", "semantic", {"SEM-02", "SEM-W1"}),
    ("T16", "semantic_errors/s3_type_mismatch.c", "float -> int narrowing rejected; int -> float accepted", "semantic", {"SEM-03"}),
    ("T17", "semantic_errors/s4_invalid_operands_conditions.c", "Invalid % operands and non-relational conditions", "semantic", {"SEM-04", "SEM-06"}),
    ("T18", "static_analysis/sa001_division_by_zero.c", "Literal and constant-tracked division by zero; safe divisor not flagged", "unsafe", {"SA001"}),
    ("T19", "static_analysis/sa002_uninitialized.c", "Definite and path-dependent uninitialised reads", "unsafe", {"SA002"}),
    ("T20", "static_analysis/sa003_nonterminating.c", "Counter moving away from bound; condition never changed", "unsafe", {"SA003"}),
    ("T21", "static_analysis/unsafe_payroll_demo.c", "Valid program with three different findings", "unsafe", {"SA001", "SA002", "SA003"}),
    ("T22", "static_analysis/fixed_payroll_demo.c", "Same program after the suggested fixes: no findings", "accepted", set()),
    ("T23", "static_analysis/false_positive_prevention.c", "Dead branch, count-down loop, zero-trip loop: no findings", "accepted", set()),
    ("T24", "optimization/o1_constant_folding.c", "Constant folding; unsafe folds refused", "unsafe", {"SA001"}),
    ("T25", "optimization/o2_constant_propagation.c", "Constant propagation of folded temporaries; dead temporaries removed", "accepted", set()),
    ("T26", "optimization/o3_loop_and_branch.c", "TAC labels/jumps for for + if/else, then optimisation", "accepted", set()),
]


def codes_of(r):
    """All diagnostic / finding codes produced by a pipeline result."""
    codes = {d.code for d in r.lex_errors}
    if r.parse is not None:
        codes |= {d.code for d in r.parse.errors}
    if r.semantic is not None:
        codes |= {d.code for d in r.semantic.errors + r.semantic.warnings}
    if r.analysis is not None:
        codes |= {f.rule for f in r.analysis.findings}
    return codes


def verdict_kind(r):
    if r.status["Lexical"] == "failed":
        return "lexical"
    if r.status["Syntax"] == "failed":
        return "syntax"
    if r.status["Semantic"] == "failed":
        return "semantic"
    return "unsafe" if r.analysis.findings else "accepted"


def check(r, verdict, codes):
    """Returns (passed, reason)."""
    got_kind = verdict_kind(r)
    if got_kind != verdict:
        return False, f"expected {verdict}, got {got_kind}"
    got = codes_of(r)
    missing = codes - got
    if missing:
        return False, f"missing {sorted(missing)}"
    if verdict == "unsafe":
        extra = {c for c in got if c.startswith("SEC")} - codes
        if extra:
            return False, f"unexpected static analysis findings {sorted(extra)}"
    return True, "ok"
