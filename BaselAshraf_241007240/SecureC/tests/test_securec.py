"""
Automated tests for the SecureC engine (python -m unittest discover -s tests -v).

These are compiler-engine tests. The graphical interface is tested manually
(see docs/Test_Results.md, "GUI checks").
"""

import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from compiler import pipeline, lexer, parser, static_analysis             # noqa: E402
from compiler.tokens import KEYWORD, IDENTIFIER, INT_CONST, FLOAT_CONST, REL_OP, ASSIGN_OP, INCDEC_OP  # noqa: E402
from compiler.tac_generator import tac_text                         # noqa: E402
from test_cases import CASES, check                                 # noqa: E402

EXAMPLES = os.path.join(ROOT, "examples")


def run(src):
    return pipeline.run(src, "<test>")


def rules(r):
    return [f.rule for f in r.analysis.findings]


class TestExamples(unittest.TestCase):
    """Every documented example program gives its expected result."""

    def test_documented_cases(self):
        for tid, rel, purpose, verdict, codes in CASES:
            with self.subTest(tid=tid, file=rel):
                r = pipeline.run_file(os.path.join(EXAMPLES, rel))
                ok, why = check(r, verdict, codes)
                self.assertTrue(ok, f"{tid} {rel}: {why}")


class TestLexer(unittest.TestCase):
    def test_token_types_and_positions(self):
        toks, _, errs = lexer.tokenize("int x = 5;\nx += 2.5 <= y++;")
        self.assertEqual(errs, [])
        self.assertEqual((toks[0].type, toks[0].lexeme, toks[0].line, toks[0].col), (KEYWORD, "int", 1, 1))
        self.assertEqual((toks[1].type, toks[1].col), (IDENTIFIER, 5))
        self.assertEqual(toks[3].type, INT_CONST)
        kinds = [t.type for t in toks[5:11]]
        self.assertEqual(kinds, [IDENTIFIER, ASSIGN_OP, FLOAT_CONST, REL_OP, IDENTIFIER, INCDEC_OP])
        self.assertEqual(toks[5].line, 2)

    def test_keyword_vs_identifier(self):
        toks, _, _ = lexer.tokenize("for fortune if iffy")
        self.assertEqual([t.type for t in toks[:4]], [KEYWORD, IDENTIFIER, KEYWORD, IDENTIFIER])

    def test_comments_are_skipped(self):
        toks, _, errs = lexer.tokenize("// a\n/* b\n c */ int")
        self.assertEqual(errs, [])
        self.assertEqual(toks[0].lexeme, "int")
        self.assertEqual(toks[0].line, 3)

    def test_identifier_table(self):
        _, ids, _ = lexer.tokenize("int a; a = a + b;")
        self.assertEqual(ids.entries["a"].count, 3)
        self.assertIn("b", ids.entries)

    def test_lexical_errors_continue(self):
        _, _, errs = lexer.tokenize("int a = 3 @ 4; int b = 1.2.3; /* open")
        self.assertEqual([e.code for e in errs], ["LEX-01", "LEX-02", "LEX-04"])


class TestParser(unittest.TestCase):
    def test_parse_tree_root_and_shape(self):
        r = run("int x = 1;")
        self.assertTrue(r.parse.ok)
        self.assertEqual(r.parse.tree.symbol, "Program")
        text = r.parse.tree_text()
        for sym in ("DeclStmt", "VarDecl", "InitOpt", "Expr", "Term", "Factor", "int_num: 1"):
            self.assertIn(sym, text)

    def test_every_applied_production_is_in_the_documented_cfg(self):
        cfg = parser.grammar_productions()
        for root, _, files in os.walk(EXAMPLES):
            for f in files:
                r = pipeline.run_file(os.path.join(root, f))
                if r.parse is None or not r.parse.ok:
                    continue
                stack = [r.parse.tree]
                while stack:
                    n = stack.pop()
                    if n.children:
                        self.assertIn(n.production(), cfg, f"{f}: {n.production()} not in GRAMMAR")
                        stack.extend(n.children)

    def test_leftmost_derivation(self):
        r = run("x = a;")
        forms = r.parse.leftmost_derivation()
        self.assertEqual(forms[0], "Program")
        self.assertEqual(forms[1], "StmtList")
        self.assertEqual(forms[-1], "id = id ;")

    def test_parser_consumes_lexer_tokens(self):
        toks, _, _ = lexer.tokenize("int y = 2;")
        res = parser.parse(toks)
        leaves = []
        stack = [res.tree]
        while stack:
            n = stack.pop()
            if n.token is not None:
                leaves.append(n.token)
            stack.extend(reversed(n.children))
        self.assertEqual([id(t) for t in leaves], [id(t) for t in toks[:-1]])

    def test_syntax_errors(self):
        self.assertEqual(run("int a = 1\nint b;").parse.errors[0].code, "SYN-01")
        self.assertEqual(run("a = (1 + 2;").parse.errors[0].code, "SYN-02")
        self.assertEqual(run("for (i = 0, i < 3; i++) ;").parse.errors[0].code, "SYN-08")
        self.assertEqual(run("int a; a = a + ;").parse.errors[0].code, "SYN-09")

    def test_invalid_program_does_not_reach_later_phases(self):
        r = run("int a = ;")
        self.assertIsNone(r.semantic)
        self.assertIsNone(r.analysis)
        self.assertIsNone(r.tac)


class TestSemantic(unittest.TestCase):
    def codes(self, src):
        r = run(src)
        return [d.code for d in r.semantic.errors]

    def test_precedence_in_ast(self):
        r = run("int a = 1, b = 2, c = 3; int d = a - b - c * 2;")
        decl = r.ast.stmts[1].vars[0]
        self.assertEqual(decl.init.text(), "((a - b) - (c * 2))")

    def test_rules(self):
        self.assertEqual(self.codes("x = 1;"), ["SEM-01"])
        self.assertEqual(self.codes("int a; float a;"), ["SEM-02"])
        self.assertEqual(self.codes("int a = 2.5;"), ["SEM-03"])
        self.assertEqual(self.codes("float f = 1.0; int a = 5 % f;"), ["SEM-04"])
        self.assertEqual(self.codes("int a = 1; if (a) a = 2;"), ["SEM-06"])

    def test_widening_is_allowed(self):
        self.assertEqual(self.codes("int a = 1; float f = a;"), [])

    def test_scopes(self):
        r = run("int a = 1; { int a = 2; a = a + 1; } a = a + 1;")
        self.assertTrue(r.semantic.ok)
        scopes = [s.scope for s in r.semantic.table.all_symbols]
        self.assertEqual(scopes[0], "global")
        self.assertTrue(scopes[1].startswith("block#1"))
        self.assertEqual(self.codes("for (int i = 0; i < 2; i++) ; i = 3;"), ["SEM-01"])


class TestStaticAnalysis(unittest.TestCase):
    def test_sa001(self):
        self.assertEqual(rules(run("int a = 10 / 0;")), ["SA001"])
        self.assertEqual(rules(run("int d = 0; int a = 5 % d;")), ["SA001"])
        self.assertEqual(rules(run("int d = 2; int a = 5 / d;")), [])

    def test_sa001_unknown_is_not_claimed(self):
        src = "int d = 0, i; for (i = 0; i < 3; i++) d = d + i; int a = 9 / d;"
        self.assertEqual(rules(run(src)), [])

    def test_sa002_definite_and_maybe(self):
        r = run("int x; int y = x + 1;")
        self.assertEqual([(f.rule, f.confidence) for f in r.analysis.findings], [("SA002", "High")])
        r = run("int c = 0, k, y; for (k = 0; k < 2; k++) c = c + k; if (c > 0) y = 1; c = y;")
        self.assertEqual([(f.rule, f.confidence) for f in r.analysis.findings], [("SA002", "Medium")])

    def test_sa003(self):
        self.assertEqual(rules(run("int i; for (i = 0; i < 10; i--) ;")), ["SA003"])
        self.assertEqual(rules(run("int n = 1, i; for (i = 0; n > 0; i++) ;")), ["SA003"])
        self.assertEqual(rules(run("int i; for (i = 0; i <= 2147483647; i++) ;")), ["SA003"])
        self.assertEqual(rules(run("int i; for (i = 10; i > 0; i--) ;")), [])

    def test_only_three_rules(self):
        self.assertEqual(sorted(static_analysis.RULES), ["SA001", "SA002", "SA003"])

    def test_out_of_range_value_is_not_tracked(self):
        # x + 1 leaves the int range, so x becomes UNKNOWN and x - x is not claimed to be 0
        self.assertEqual(rules(run("int x = 2147483647; x = x + 1; int y = 5 / (x - x);")), [])

    def test_dead_branch_not_reported(self):
        self.assertEqual(rules(run("int a = 1, z = 0; if (a > 5) a = a / z;")), [])

    def test_findings_are_separate_from_compiler_errors(self):
        r = run("int a = 10 / 0;")
        self.assertTrue(r.compiler_accepted)
        self.assertEqual(r.semantic.errors, [])
        self.assertEqual(len(r.analysis.findings), 1)
        self.assertIn("static analysis finding", r.verdict)


class TestTACAndOptimizer(unittest.TestCase):
    def test_tac_example_from_assignment(self):
        r = run("int x = 3 + 4 * 2;")
        self.assertEqual(tac_text(r.tac).split("\n"), ["    t1 = 4 * 2", "    t2 = 3 + t1", "    x = t2"])

    def test_tac_for_and_if_else(self):
        r = run("int s = 0; for (int i = 0; i < 3; i++) { if (i == 1) s = s + 1; else s = s - 1; }")
        text = tac_text(r.tac)
        for piece in ("L1:", "ifFalse i < 3 goto L2", "ifFalse i == 1 goto L3", "goto L4", "goto L1", "L2:"):
            self.assertIn(piece, text)

    def test_temporaries_do_not_collide(self):
        r = run("int t1 = 2; int t2 = t1 * 3 + 1;")
        self.assertNotIn("t1 = t1", tac_text(r.tac))
        self.assertTrue(all(t not in ("t1", "t2") for t in r.temps))

    def test_constant_folding(self):
        r = run("int x = 3 + 4 * 2;")
        self.assertEqual(tac_text(r.optimization.optimized).strip(), "x = 11")
        self.assertIn("Constant folding", r.optimization.counts())

    def test_constant_propagation(self):
        r = run("int rate = 4; int hours = (2 + 6) * rate;")
        self.assertIn("8 * rate", tac_text(r.optimization.optimized))
        self.assertIn("Constant propagation (temporaries)", r.optimization.counts())

    def test_dead_temporaries_removed_but_user_variables_kept(self):
        r = run("int unused = 3 * 4;")
        self.assertEqual(tac_text(r.optimization.optimized).strip(), "unused = 12")
        self.assertIn("Dead temporary elimination", r.optimization.counts())

    def test_unsafe_expressions_not_folded(self):
        r = run("int a = 2147483647 + 1; int b = 7 / 0;")
        text = tac_text(r.optimization.optimized)
        self.assertIn("2147483647 + 1", text)
        self.assertIn("7 / 0", text)
        self.assertEqual(len(r.optimization.skipped), 2)

    def test_c_integer_division_semantics(self):
        r = run("int a = -7 / 2; int b = -7 % 2;")
        text = tac_text(r.optimization.optimized)
        self.assertIn("a = -3", text)
        self.assertIn("b = -1", text)


if __name__ == "__main__":
    unittest.main(verbosity=2)
