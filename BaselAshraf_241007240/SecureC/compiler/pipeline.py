"""
pipeline.py - runs the phases in order and records each phase's status.

    source -> lexer -> parser -> (AST) -> semantic -> static analysis -> TAC -> optimizer

* A phase runs only if every earlier *compiler* phase passed, so an invalid
  program can never reach later phases.
* Static analysis, TAC and optimisation need a semantically valid program.
* Static analysis findings never block TAC generation (they are not compiler errors),
  but the static analysis status stays "warning" so the program is not shown as safe.

Phase status values: passed / failed / warning / not run
"""

from . import lexer, parser, semantic, static_analysis, tac_generator, optimizer
from .ast_nodes import build_ast

PASSED, FAILED, WARNING, NOT_RUN = "passed", "failed", "warning", "not run"
PHASES = ["Lexical", "Syntax", "Semantic", "Static Analysis", "TAC", "Optimization"]


class AnalysisResult:
    def __init__(self, source, filename):
        self.source = source
        self.filename = filename
        self.status = {p: NOT_RUN for p in PHASES}
        self.tokens = []
        self.identifiers = None
        self.lex_errors = []
        self.parse = None
        self.ast = None
        self.semantic = None
        self.analysis = None
        self.tac = None
        self.temps = set()
        self.optimization = None

    @property
    def compiler_accepted(self):
        return self.status["Semantic"] in (PASSED, WARNING)

    @property
    def verdict(self):
        if self.status["Lexical"] == FAILED:
            return "REJECTED - lexical errors"
        if self.status["Syntax"] == FAILED:
            return "REJECTED - syntax errors (the token stream is syntactically illegal)"
        if self.status["Semantic"] == FAILED:
            return "REJECTED - semantic errors"
        n = len(self.analysis.findings) if self.analysis else 0
        if n:
            return f"ACCEPTED by the compiler, but with {n} static analysis finding(s)"
        return "ACCEPTED by the compiler - no static analysis findings"


def run(source, filename="<editor>"):
    r = AnalysisResult(source, filename)

    # Phase 1
    r.tokens, r.identifiers, r.lex_errors = lexer.tokenize(source)
    if r.lex_errors:
        r.status["Lexical"] = FAILED
        return r
    r.status["Lexical"] = PASSED

    # Phase 2 - the parser consumes the lexer's tokens
    r.parse = parser.parse(r.tokens)
    if not r.parse.ok:
        r.status["Syntax"] = FAILED
        return r
    r.status["Syntax"] = PASSED

    # Phase 3
    r.ast = build_ast(r.parse.tree)
    r.semantic = semantic.analyze(r.ast)
    if not r.semantic.ok:
        r.status["Semantic"] = FAILED
        return r
    r.status["Semantic"] = WARNING if r.semantic.warnings else PASSED

    # Extension: static analysis
    r.analysis = static_analysis.analyze(r.ast)
    r.status["Static Analysis"] = WARNING if r.analysis.findings else PASSED

    # Bonus phases 4 and 5
    r.tac, r.temps = tac_generator.generate(r.ast, r.semantic.table)
    r.status["TAC"] = PASSED
    r.optimization = optimizer.optimize(r.tac, r.temps)
    r.status["Optimization"] = PASSED
    return r


def run_file(path, **kw):
    with open(path, encoding="utf-8") as f:
        return run(f.read(), path, **kw)
