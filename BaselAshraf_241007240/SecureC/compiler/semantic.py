"""
semantic.py - Phase 3: Semantic Analysis

Walks the AST with a scoped symbol table, type-checks every expression,
and decorates the AST (expr.type, var.symbol) for the later phases.

SecureC semantic rules (errors)
  SEM-01 Undeclared variable      a name is used/assigned with no visible declaration
  SEM-02 Duplicate declaration    a name is declared twice in the same scope
  SEM-03 Type mismatch            a float value is assigned to an int variable
                                  (DELIBERATE RESTRICTION: standard C converts
                                  implicitly; SecureC rejects narrowing)
  SEM-04 Invalid modulo operand   '%' or '%=' with a float operand
                                  (same as standard C: % needs integer operands)
  SEM-05 Invalid arithmetic operand  an operand of + - * / % or unary - is not
                                  numeric (e.g. an operand whose type is
                                  unknown because of an earlier error is
                                  skipped; a relational result is not numeric)
  SEM-06 Invalid condition        an if / for condition is not a relational
                                  expression (DELIBERATE RESTRICTION: C accepts
                                  any scalar such as  if (x) ; SecureC requires
                                  a comparison so that conditions are boolean)
  SEM-07 Invalid relational operand  a comparison whose operand is itself a
                                  comparison, e.g. (a < b) < c

Warnings (do not reject the program)
  SEM-W1 Shadowed declaration     an inner declaration hides an outer one
  SEM-W2 Unused variable          a variable's value is never read

Type rules
  int op int -> int ; int op float / float op int / float op float -> float
  (op in + - * /; int is widened to float).  % : int % int -> int only.
  arith relop arith -> bool.
  Assignment / initialisation: int <- int, float <- int (widening), float <- float.
"""

from .ast_nodes import Num, Var, Unary, Binary, Decl, Assign, Block, For, If, Empty
from .diagnostics import Diagnostic
from .symbol_table import SymbolTable

ARITH_OPS = {"+", "-", "*", "/", "%"}
REL_OPS = {"<", ">", "<=", ">=", "==", "!="}

SEMANTIC_RULES = [
    ("SEM-01", "Undeclared variable", "Every variable must be declared in the current or an enclosing scope before use."),
    ("SEM-02", "Duplicate declaration", "A name can be declared only once in the same scope (shadowing in an inner scope is allowed)."),
    ("SEM-03", "Type mismatch", "A float value cannot be stored in an int variable (SecureC forbids implicit narrowing; C would convert)."),
    ("SEM-04", "Invalid modulo operand", "Both operands of % and %= must be int."),
    ("SEM-05", "Invalid arithmetic operand", "Operands of + - * / % and unary - must be numeric (int or float)."),
    ("SEM-06", "Invalid condition", "if/for conditions must be relational expressions (SecureC restriction; C accepts any scalar)."),
    ("SEM-07", "Invalid relational operand", "The operands of a comparison must be arithmetic expressions."),
    ("SEM-W1", "Shadowed declaration", "Warning: an inner declaration hides a variable of an outer scope."),
    ("SEM-W2", "Unused variable", "Warning: a declared variable's value is never read."),
]


class SemanticResult:
    def __init__(self, table, errors, warnings, typed):
        self.table = table
        self.errors = errors
        self.warnings = warnings
        self.typed_expressions = typed      # (line, text, type)

    @property
    def ok(self):
        return not self.errors


class SemanticAnalyzer:
    def __init__(self):
        self.table = SymbolTable()
        self.errors = []
        self.warnings = []
        self.typed = []

    # ------------------------------------------------------------ reporting
    def error(self, code, category, message, line, col, subject):
        self.errors.append(Diagnostic("SEMANTIC", code, category, message, line, col, subject))

    def warn(self, code, category, message, line, col, subject):
        self.warnings.append(Diagnostic("SEMANTIC", code, category, message, line, col, subject, "warning"))

    # ------------------------------------------------------------ scopes
    def open(self, name):
        self.table.open_scope(name)

    def close(self):
        scope = self.table.close_scope()
        for sym in scope.symbols.values():
            if sym.reads == 0:
                self.warn("SEM-W2", "Unused variable", f"The value of '{sym.name}' is never read",
                          sym.line, sym.col, sym.name)

    def declare(self, var_decl, type_name):
        name = var_decl.name
        cur = self.table.current
        existing = cur.lookup_local(name)
        if existing is not None:
            self.error("SEM-02", "Duplicate declaration",
                       f"'{name}' is already declared in scope '{cur.name}' at line {existing.line}, col {existing.col}",
                       var_decl.line, var_decl.col, name)
            var_decl.symbol = existing
            return existing
        outer = cur.parent.lookup(name) if cur.parent else None
        if outer is not None:
            self.warn("SEM-W1", "Shadowed declaration",
                      f"'{name}' hides the {outer.type} '{name}' declared at line {outer.line} (scope {outer.scope})",
                      var_decl.line, var_decl.col, name)
        sym = self.table.declare(name, type_name, var_decl.line, var_decl.col)
        var_decl.symbol = sym
        return sym

    # ------------------------------------------------------------ statements
    def analyze(self, program):
        self.open("global")
        for s in program.stmts:
            self.stmt(s)
        self.close()
        return SemanticResult(self.table, self.errors, self.warnings, self.typed)

    def stmt(self, s):
        if isinstance(s, Decl):
            for v in s.vars:
                if v.init is not None:
                    t = self.expr(v.init)
                    self.typed.append((v.line, f"{v.name} = {v.init.text()}", t or "?"))
                    self.check_store(s.type_name, t, v.name, v.init, v.line, v.col)
                sym = self.declare(v, s.type_name)      # declared after its initialiser (C rule)
                if v.init is not None:
                    sym.initialized_at_declaration = True
                    sym.writes += 1
        elif isinstance(s, Assign):
            self.assign(s)
        elif isinstance(s, Block):
            self.table.block_counter += 1
            self.open(f"block#{self.table.block_counter} (line {s.line})")
            for x in s.stmts:
                self.stmt(x)
            self.close()
        elif isinstance(s, For):
            self.open(f"for (line {s.line})")
            if s.init is not None:
                self.stmt(s.init)
            self.condition(s.cond, "for")
            if s.update is not None:
                self.assign(s.update)
            self.stmt(s.body)
            self.close()
        elif isinstance(s, If):
            self.condition(s.cond, "if")
            self.stmt(s.then)
            if s.other is not None:
                self.stmt(s.other)
        elif isinstance(s, Empty):
            pass

    def assign(self, a):
        sym = self.table.current.lookup(a.target)
        if sym is None:
            self.error("SEM-01", "Undeclared variable",
                       f"Assignment to '{a.target}', which has not been declared", a.line, a.col, a.target)
            if a.expr is not None:
                self.expr(a.expr)
            return
        a.symbol = sym
        if a.op != "=":
            sym.reads += 1                       # x += e, x++ read x first
        sym.writes += 1
        if a.op in ("++", "--"):
            self.typed.append((a.line, a.text(), sym.type))
            return
        t = self.expr(a.expr)
        self.typed.append((a.line, a.text(), t or "?"))
        if a.op == "%=":
            if sym.type == "float" or t == "float":
                self.error("SEM-04", "Invalid modulo operand",
                           f"'%=' needs int operands, but '{a.target}' is {sym.type} and the right side is {t}",
                           a.line, a.col, a.text())
            return
        self.check_store(sym.type, t, a.target, a.expr, a.line, a.col)

    def check_store(self, var_type, value_type, name, expr, line, col):
        if var_type == "int" and value_type == "float":
            self.error("SEM-03", "Type mismatch",
                       f"Cannot store a float value in int variable '{name}' "
                       f"(SecureC forbids implicit float-to-int narrowing)",
                       line, col, f"{name} <- {expr.text()}")

    def condition(self, cond, kw):
        t = self.expr(cond)
        self.typed.append((cond.line, f"{kw} condition {cond.text()}", t or "?"))
        if t in ("int", "float"):
            self.error("SEM-06", "Invalid condition",
                       f"The {kw} condition '{cond.text()}' is a plain {t} expression; "
                       f"SecureC requires a relational condition such as x < 10",
                       cond.line, cond.col, cond.text())

    # ------------------------------------------------------------ expressions
    def expr(self, e):
        """Type-check e, store e.type, and return 'int' / 'float' / 'bool' / None (unknown after an error)."""
        e.type = self._expr(e)
        return e.type

    def _expr(self, e):
        if isinstance(e, Num):
            return e.kind
        if isinstance(e, Var):
            sym = self.table.current.lookup(e.name)
            if sym is None:
                self.error("SEM-01", "Undeclared variable", f"'{e.name}' is used but has not been declared",
                           e.line, e.col, e.name)
                return None
            e.symbol = sym
            sym.reads += 1
            return sym.type
        if isinstance(e, Unary):
            t = self.expr(e.operand)
            if t == "bool":
                self.error("SEM-05", "Invalid arithmetic operand", "Unary '-' needs a numeric operand",
                           e.line, e.col, e.text())
                return None
            return t
        if isinstance(e, Binary):
            lt, rt = self.expr(e.left), self.expr(e.right)
            if e.op in ARITH_OPS:
                for side, t in (("left", lt), ("right", rt)):
                    if t == "bool":
                        self.error("SEM-05", "Invalid arithmetic operand",
                                   f"The {side} operand of '{e.op}' is a comparison, not a number", e.line, e.col, e.text())
                        return None
                if e.op == "%" and "float" in (lt, rt):
                    self.error("SEM-04", "Invalid modulo operand",
                               f"Operator '%' needs int operands, but got {lt} % {rt}", e.line, e.col, e.text())
                    return None
                if lt is None or rt is None:
                    return None
                return "float" if "float" in (lt, rt) else "int"
            if e.op in REL_OPS:
                if "bool" in (lt, rt):
                    self.error("SEM-07", "Invalid relational operand",
                               f"An operand of '{e.op}' is itself a comparison", e.line, e.col, e.text())
                return "bool"
        return None


def analyze(program):
    return SemanticAnalyzer().analyze(program)
