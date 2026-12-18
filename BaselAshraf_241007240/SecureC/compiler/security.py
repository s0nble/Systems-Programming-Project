"""
security.py - Static Application Security Testing (SAST) for SecureC programs

Runs only on programs that passed lexical, syntax and semantic analysis.
It never executes the program.  It walks the decorated AST in source order
while keeping an *abstract state* for every variable (keyed by its Symbol,
so shadowed variables are kept apart):

  value  : a known constant (int/float)  or  UNKNOWN
  init   : 'yes'  definitely initialised on every path
           'no'   definitely not initialised on any path
           'maybe' initialised on some paths only

Conservative rules for the abstract state
  * assignment x = e     -> value(x) = value(e) (UNKNOWN if e is not constant)
  * if / else            -> both branches are analysed from the same state and
                            merged:  equal constants stay, different -> UNKNOWN;
                            init yes+yes=yes, no+no=no, otherwise maybe.
                            If the condition is a known constant, only the
                            branch that can run is analysed (no false alarms
                            from dead code).
  * for loop             -> every variable written in the body/update becomes
                            UNKNOWN inside and after the loop (the loop may run
                            many times); init states are merged with "loop did
                            not run" unless the loop provably runs at least once.
  * signed int model     -> 32-bit two's complement range [-2^31, 2^31-1];
                            int division truncates toward zero (C99).  A result
                            outside that range is not tracked (becomes UNKNOWN).

Rules (see docs/security_rules.md)
  SEC001 Division or modulo by zero            CWE-369
  SEC002 Use of uninitialised variable         CWE-457
  SEC003 Potentially non-terminating loop      CWE-835
"""

from .ast_nodes import Num, Var, Unary, Binary, Decl, Assign, Block, For, If, Empty
from .tokens import INT_MIN, INT_MAX


class _Unknown:
    def __repr__(self):
        return "UNKNOWN"


UNKNOWN = _Unknown()

RULES = {
    "SEC001": {
        "title": "Division or modulo by zero",
        "severity": "High",
        "cwe": "CWE-369: Divide By Zero",
        "impact": "Integer division by zero is undefined behaviour in C and normally crashes the "
                  "program (e.g. SIGFPE), which can be abused for denial of service. Float division "
                  "by zero silently produces inf/NaN that corrupts later results.",
        "fix": "Check the divisor before dividing (if (d != 0) ...), or use a non-zero constant.",
    },
    "SEC002": {
        "title": "Use of uninitialized variable",
        "severity": "Medium",
        "cwe": "CWE-457: Use of Uninitialized Variable",
        "impact": "The variable holds whatever was left in memory, so results are unpredictable and "
                  "can leak or depend on stale data.",
        "fix": "Initialise the variable in its declaration (e.g. int x = 0;) or assign it on every path before reading it.",
    },
    "SEC003": {
        "title": "Potentially non-terminating loop",
        "severity": "Medium",
        "cwe": "CWE-835: Loop with Unreachable Exit Condition ('Infinite Loop')",
        "impact": "The program may hang and consume CPU forever (availability / denial of service).",
        "fix": "Make the update move the counter toward the bound (e.g. i++ for i < n), "
               "and make sure the loop changes a variable used in its condition.",
    },
}

SEVERITY_ORDER = {"High": 0, "Medium": 1}


class Finding:
    def __init__(self, rule, confidence, line, col, code, explanation):
        info = RULES[rule]
        self.rule = rule
        self.title = info["title"]
        self.severity = info["severity"]
        self.cwe = info["cwe"]
        self.impact = info["impact"]
        self.fix = info["fix"]
        self.confidence = confidence          # Certain / High / Medium
        self.line, self.col = line, col
        self.code = code                      # relevant source fragment
        self.explanation = explanation

    def __str__(self):
        return (f"[{self.rule}] {self.title} | severity {self.severity} | confidence {self.confidence} | "
                f"line {self.line}, col {self.col}\n"
                f"    code:        {self.code}\n"
                f"    explanation: {self.explanation}\n"
                f"    impact:      {self.impact}\n"
                f"    fix:         {self.fix}\n"
                f"    {self.cwe}")


class SecurityResult:
    def __init__(self, findings):
        self.findings = findings

    def count_by_severity(self):
        out = {"High": 0, "Medium": 0}
        for f in self.findings:
            out[f.severity] += 1
        return out


# ------------------------------------------------------------------ helpers
def c_int_div(a, b):
    """C99 integer division: truncate toward zero."""
    q = abs(a) // abs(b)
    return q if (a >= 0) == (b >= 0) else -q


def c_int_mod(a, b):
    return a - b * c_int_div(a, b)


def in_int_range(v):
    return INT_MIN <= v <= INT_MAX


class State:
    """Abstract state: symbol -> value, symbol -> init."""

    def __init__(self, values=None, init=None):
        self.values = dict(values or {})
        self.init = dict(init or {})

    def copy(self):
        return State(self.values, self.init)

    @staticmethod
    def merge(a, b):
        out = State()
        for sym in set(a.values) | set(b.values):
            va, vb = a.values.get(sym, UNKNOWN), b.values.get(sym, UNKNOWN)
            out.values[sym] = va if (va is not UNKNOWN and vb is not UNKNOWN and va == vb) else UNKNOWN
        for sym in set(a.init) | set(b.init):
            ia, ib = a.init.get(sym, "maybe"), b.init.get(sym, "maybe")
            out.init[sym] = ia if ia == ib else "maybe"
        return out


class SecurityAnalyzer:
    def __init__(self):
        self.findings = []
        self._seen = set()

    def report(self, rule, confidence, line, col, code, explanation):
        key = (rule, line, col)
        if key in self._seen:           # loops can visit the same code twice
            return
        self._seen.add(key)
        self.findings.append(Finding(rule, confidence, line, col, code, explanation))

    # ------------------------------------------------------------ driver
    def analyze(self, program):
        st = State()
        for s in program.stmts:
            st = self.stmt(s, st)
        self.findings.sort(key=lambda f: (f.line, f.col, f.rule))
        return SecurityResult(self.findings)

    # ------------------------------------------------------------ statements
    def stmt(self, s, st):
        if isinstance(s, Decl):
            for v in s.vars:
                sym = v.symbol
                if v.init is not None:
                    val = self.eval(v.init, st)
                    st.values[sym] = self.coerce(val, sym.type)
                    st.init[sym] = "yes"
                else:
                    st.values[sym] = UNKNOWN
                    st.init[sym] = "no"
            return st
        if isinstance(s, Assign):
            return self.assign(s, st)
        if isinstance(s, Block):
            for x in s.stmts:
                st = self.stmt(x, st)
            return st
        if isinstance(s, If):
            return self.if_stmt(s, st)
        if isinstance(s, For):
            return self.for_stmt(s, st)
        return st                                  # Empty

    def assign(self, a, st):
        sym = a.symbol
        if a.op == "=":
            val = self.eval(a.expr, st)
        else:
            old = self.read(sym, a.target, a.line, a.col, st)
            if a.op in ("++", "--"):
                rhs, op = 1, ("+" if a.op == "++" else "-")
                rhs_node = None
            else:
                rhs = self.eval(a.expr, st)
                op = a.op[0]
                rhs_node = a.expr
            val = self.arith(op, old, rhs, sym.type == "int" and self.is_int(rhs, a.expr),
                             a.line, a.col, a.text(), rhs_node)
        st.values[sym] = self.coerce(val, sym.type)
        st.init[sym] = "yes"
        return st

    def if_stmt(self, s, st):
        cond = self.eval(s.cond, st)
        if cond is True:
            return self.stmt(s.then, st.copy())
        if cond is False:
            return self.stmt(s.other, st.copy()) if s.other is not None else st
        then_state = self.stmt(s.then, st.copy())
        else_state = self.stmt(s.other, st.copy()) if s.other is not None else st.copy()
        return State.merge(then_state, else_state)

    def for_stmt(self, s, st):
        if s.init is not None:
            st = self.stmt(s.init, st)
        written = set()
        self.collect_writes(s.body, written)
        if s.update is not None:
            written.add(s.update.symbol)
        iterations = self.loop_checks(s, st, written)

        # state at the top of an arbitrary iteration: loop-written values unknown
        loop_state = st.copy()
        for sym in written:
            loop_state.values[sym] = UNKNOWN
        self.eval(s.cond, loop_state)               # check the condition's own expressions
        body_end = self.stmt(s.body, loop_state.copy())
        if s.update is not None:
            body_end = self.assign(s.update, body_end)

        if iterations is not None and iterations >= 1:
            after = body_end                         # body certainly ran at least once
        else:
            after = State.merge(loop_state, body_end)
        for sym in written:
            after.values[sym] = UNKNOWN
        return after

    # ------------------------------------------------------------ loop rules
    def loop_checks(self, s, st, written):
        """SEC003.  Returns the number of iterations when it is known, otherwise None."""
        cond = s.cond
        cond_vars = self.vars_of(cond)
        initially = self.eval_silent(cond, st)
        header = f"for (...; {cond.text()}; {s.update.text() if s.update else ''})"

        if initially is False:
            return 0                                 # loop body never executes
        if not cond_vars:
            if initially is True:
                self.report("SEC003", "High", s.line, s.col, header,
                            f"The condition {cond.text()} is always true and has no variables, so it can never become false.")
            return None
        changed = {sym for sym in cond_vars if sym in written}
        if not changed:
            names = ", ".join(sorted(sym.name for sym in cond_vars))
            conf = "High" if initially is True else "Medium"
            self.report("SEC003", conf, s.line, s.col, header,
                        f"No variable of the condition ({names}) is modified by the loop body or update, "
                        f"so if the condition is true once it stays true.")
            return None

        pattern = self.counter_pattern(s, st, written)
        if pattern is None:
            return None
        counter, start, op, bound, step = pattern
        name = counter.name
        if step == 0:
            self.report("SEC003", "High", s.line, s.col, header,
                        f"The update leaves '{name}' unchanged (step 0), so the condition never changes.")
            return None
        toward = {"<": step > 0, "<=": step > 0, ">": step < 0, ">=": step < 0}.get(op)
        if op in ("<", "<=", ">", ">=") and not toward:
            moving = "increases" if step > 0 else "decreases"
            needed = "increase" if op in ("<", "<=") else "decrease"
            conf = "High" if start is not UNKNOWN else "Medium"
            self.report("SEC003", conf, s.line, s.col, header,
                        f"'{name}' {moving} by {abs(step)} each iteration but must {needed} to make "
                        f"'{cond.text()}' false. The exit is reachable only through signed overflow, which is "
                        f"undefined behaviour, so the loop is potentially non-terminating.")
            return None
        if op in ("<=", ">=") and bound is not UNKNOWN and counter.type == "int" and \
                ((op == "<=" and bound == INT_MAX) or (op == ">=" and bound == INT_MIN)):
            self.report("SEC003", "High", s.line, s.col, header,
                        f"'{name} {op} {bound}' is true for every int value, so the loop cannot exit normally.")
            return None
        if start is UNKNOWN or bound is UNKNOWN:
            return None
        count = self.iteration_count(start, op, bound, step)
        if count is None:
            if op == "!=":
                self.report("SEC003", "High", s.line, s.col, header,
                            f"Starting at {start} with step {step}, '{name}' never equals {bound}, so '{cond.text()}' stays true.")
            return None
        return count

    def counter_pattern(self, s, st, written):
        """Recognise  for (...; v OP bound; v++ / v-- / v += c / v -= c / v = v ± c)
        where the body does not write v and the bound is loop-invariant."""
        cond = s.cond
        if not (isinstance(cond, Binary) and cond.op in ("<", "<=", ">", ">=", "!=")):
            return None
        flip = {"<": ">", "<=": ">=", ">": "<", ">=": "<=", "!=": "!="}
        if isinstance(cond.left, Var):
            counter, bound_expr, op = cond.left.symbol, cond.right, cond.op
        elif isinstance(cond.right, Var):
            counter, bound_expr, op = cond.right.symbol, cond.left, flip[cond.op]
        else:
            return None
        if any(sym in written for sym in self.vars_of(bound_expr)):
            return None                              # bound changes inside the loop
        upd = s.update
        if upd is None or upd.symbol is not counter:
            return None
        body_writes = set()
        self.collect_writes(s.body, body_writes)
        if counter in body_writes:
            return None                              # body also changes the counter: too complex
        step = self.step_of(upd, counter, st)
        if step is None:
            return None
        return counter, st.values.get(counter, UNKNOWN), op, self.eval_silent(bound_expr, st), step

    def step_of(self, upd, counter, st):
        if upd.op == "++":
            return 1
        if upd.op == "--":
            return -1
        if upd.op in ("+=", "-="):
            c = self.eval_silent(upd.expr, st)
            if c is UNKNOWN or any(sym is counter for sym in self.vars_of(upd.expr)):
                return None
            return c if upd.op == "+=" else -c
        if upd.op == "=" and isinstance(upd.expr, Binary) and upd.expr.op in ("+", "-"):
            e = upd.expr
            if isinstance(e.left, Var) and e.left.symbol is counter:
                c = self.eval_silent(e.right, st)
                if c is UNKNOWN or counter in self.vars_of(e.right):
                    return None
                return c if e.op == "+" else -c
            if e.op == "+" and isinstance(e.right, Var) and e.right.symbol is counter:
                c = self.eval_silent(e.left, st)
                return None if c is UNKNOWN or counter in self.vars_of(e.left) else c
        return None

    @staticmethod
    def iteration_count(start, op, bound, step):
        """Number of times the body runs, or None if the loop never reaches its exit."""
        import math
        if op == "<":
            return 0 if start >= bound else math.ceil((bound - start) / step)
        if op == "<=":
            return 0 if start > bound else math.floor((bound - start) / step) + 1
        if op == ">":
            return 0 if start <= bound else math.ceil((start - bound) / -step)
        if op == ">=":
            return 0 if start < bound else math.floor((start - bound) / -step) + 1
        if op == "!=":
            if start == bound:
                return 0
            diff = bound - start
            if (diff > 0) != (step > 0) or diff % step != 0:
                return None
            return diff // step
        return None

    # ------------------------------------------------------------ expressions
    def read(self, sym, name, line, col, st):
        state = st.init.get(sym, "yes")
        if state == "no":
            self.report("SEC002", "High", line, col, name,
                        f"'{name}' is read here but no value has been assigned to it on any path "
                        f"since its declaration at line {sym.line}.")
        elif state == "maybe":
            self.report("SEC002", "Medium", line, col, name,
                        f"'{name}' is assigned only on some paths (inside an if or a loop that may not run) "
                        f"before this read.")
        return st.values.get(sym, UNKNOWN)

    def eval(self, e, st):
        """Abstract evaluation: returns a constant, True/False for comparisons, or UNKNOWN.
        Reports SEC001 and SEC002 along the way."""
        if isinstance(e, Num):
            return e.value
        if isinstance(e, Var):
            return self.read(e.symbol, e.name, e.line, e.col, st)
        if isinstance(e, Unary):
            v = self.eval(e.operand, st)
            if v is UNKNOWN:
                return UNKNOWN
            r = -v
            if e.type == "int" and not in_int_range(r):
                return UNKNOWN                      # out of int range: value not tracked
            return r
        if isinstance(e, Binary):
            lv, rv = self.eval(e.left, st), self.eval(e.right, st)
            if e.op in ("<", ">", "<=", ">=", "==", "!="):
                if lv is UNKNOWN or rv is UNKNOWN:
                    return UNKNOWN
                return {"<": lv < rv, ">": lv > rv, "<=": lv <= rv, ">=": lv >= rv,
                        "==": lv == rv, "!=": lv != rv}[e.op]
            return self.arith(e.op, lv, rv, e.type == "int", e.line, e.col, e.text(), e.right)
        return UNKNOWN

    def arith(self, op, lv, rv, int_arith, line, col, code, rhs_node):
        if op in ("/", "%") and rv is not UNKNOWN and rv == 0:
            literal = isinstance(rhs_node, Num) or rhs_node is None
            how = "is the literal 0" if literal else "is provably 0 at this point (constant tracking)"
            self.report("SEC001", "Certain" if literal else "High", line, col, code,
                        f"The divisor of '{op}' {how}.")
            return UNKNOWN
        if lv is UNKNOWN or rv is UNKNOWN:
            return UNKNOWN
        if op == "+":
            r = lv + rv
        elif op == "-":
            r = lv - rv
        elif op == "*":
            r = lv * rv
        elif op == "/":
            r = c_int_div(lv, rv) if int_arith else lv / rv
        else:
            r = c_int_mod(lv, rv)
        if int_arith:
            r = int(r)
            if not in_int_range(r):
                return UNKNOWN                      # out of int range: value not tracked
        return r

    def eval_silent(self, e, st):
        """Evaluate without reporting (used for loop-shape reasoning)."""
        saved_findings, saved_seen = list(self.findings), set(self._seen)
        v = self.eval(e, st)
        self.findings, self._seen = saved_findings, saved_seen
        return v

    @staticmethod
    def coerce(val, type_name):
        if val is UNKNOWN or isinstance(val, bool):
            return UNKNOWN if isinstance(val, bool) else val
        return float(val) if type_name == "float" else val

    @staticmethod
    def is_int(val, node):
        return node is None or getattr(node, "type", "int") == "int"

    def vars_of(self, e, out=None):
        out = set() if out is None else out
        if isinstance(e, Var):
            out.add(e.symbol)
        elif isinstance(e, Unary):
            self.vars_of(e.operand, out)
        elif isinstance(e, Binary):
            self.vars_of(e.left, out)
            self.vars_of(e.right, out)
        return out

    def collect_writes(self, s, out):
        if s is None:
            return
        if isinstance(s, Assign):
            out.add(s.symbol)
        elif isinstance(s, Decl):
            for v in s.vars:
                out.add(v.symbol)
        elif isinstance(s, Block):
            for x in s.stmts:
                self.collect_writes(x, out)
        elif isinstance(s, For):
            self.collect_writes(s.init, out)
            self.collect_writes(s.body, out)
            self.collect_writes(s.update, out)
        elif isinstance(s, If):
            self.collect_writes(s.then, out)
            self.collect_writes(s.other, out)


def analyze(program):
    return SecurityAnalyzer().analyze(program)
