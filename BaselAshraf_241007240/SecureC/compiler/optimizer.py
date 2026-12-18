"""
optimizer.py - Bonus Phase 5: intermediate-code optimisation

Works on the structured TAC from tac_generator.py and never modifies the
original list (the GUI shows both side by side).  Passes are repeated until
nothing changes.

1. Constant folding
     t1 = 3 * 4             ->  t1 = 12
     t2 = (float) 5         ->  t2 = 5.0
     ifFalse 3 < 5 goto L   ->  (removed: the jump can never be taken)
     ifFalse 5 < 3 goto L   ->  goto L
   Safety: NOT folded when the result would be undefined or unsafe -
   integer division/modulo by 0, float division by 0, or an int result
   outside the signed 32-bit range (overflow is undefined behaviour in C).
   Int division/modulo follow C99 (truncate toward zero).

2. Constant propagation (of temporaries)
     t1 = 12 ; x = t1 + 1   ->  x = 12 + 1   (then folded to 13)
   Only compiler temporaries are propagated.  Each temporary is assigned
   exactly once by the generator, so replacing its uses by the constant is
   always safe, even across labels and jumps.

3. Dead-temporary elimination (dead-code elimination for temporaries)
   A temporary assignment whose temporary is never used afterwards is removed.
   User variables are never removed, even if unused.

No claim is made about run-time speed: fewer instructions usually means less
work, but this is not measured.
"""

import re

from .tokens import INT_MIN, INT_MAX
from .static_analysis import c_int_div, c_int_mod

_INT = re.compile(r"^-?\d+$")
_FLOAT = re.compile(r"^-?(\d+\.\d*|\d*\.\d+)([eE][-+]?\d+)?$|^-?\d+[eE][-+]?\d+$")


def is_const(x):
    return isinstance(x, str) and (_INT.match(x) is not None or _FLOAT.match(x) is not None)


def const_value(x):
    return int(x) if _INT.match(x) else float(x)


def fmt(v, type_name):
    if type_name == "int":
        return str(int(v))
    s = repr(float(v))
    return s


class Transformation:
    def __init__(self, technique, before, after, why):
        self.technique = technique
        self.before = before
        self.after = after
        self.why = why

    def __str__(self):
        return f"[{self.technique}] {self.before.strip()}  =>  {self.after.strip() or '(removed)'}   ({self.why})"


class OptimizationResult:
    def __init__(self, original, optimized, transformations, skipped):
        self.original = original
        self.optimized = optimized
        self.transformations = transformations
        self.skipped = skipped        # unsafe folds that were deliberately NOT done

    def counts(self):
        out = {}
        for t in self.transformations:
            out[t.technique] = out.get(t.technique, 0) + 1
        return out


class Optimizer:
    def __init__(self, temps):
        self.temps = set(temps)
        self.log = []
        self.skipped = []
        self._skipped_keys = set()

    def note_skip(self, ins, why):
        key = (str(ins), why)
        if key not in self._skipped_keys:
            self._skipped_keys.add(key)
            self.skipped.append(f"{str(ins).strip()}  - not folded: {why}")

    def run(self, code):
        code = [i.copy() for i in code]
        for _ in range(50):
            changed = False
            code, c1 = self.fold(code)
            code, c3 = self.propagate(code)
            code, c4 = self.remove_dead(code)
            changed = c1 or c3 or c4
            if not changed:
                break
        return code

    # ------------------------------------------------------------ 1. folding
    def compute(self, ins, x, y):
        """Return (value, None) or (None, reason-not-folded)."""
        op = ins.op
        if ins.type == "int":
            if op in ("/", "%") and y == 0:
                return None, "integer division by zero is undefined behaviour"
            r = {"+": lambda: x + y, "-": lambda: x - y, "*": lambda: x * y,
                 "/": lambda: c_int_div(x, y), "%": lambda: c_int_mod(x, y)}[op]()
            if not (INT_MIN <= r <= INT_MAX):
                return None, f"result {r} overflows signed 32-bit int (undefined behaviour)"
            return r, None
        x, y = float(x), float(y)
        if op == "/" and y == 0.0:
            return None, "float division by zero"
        r = {"+": x + y, "-": x - y, "*": x * y}.get(op) if op != "/" else x / y
        if r != r or r in (float("inf"), float("-inf")):
            return None, "result is not a finite float"
        return r, None

    def fold(self, code):
        out, changed = [], False
        for ins in code:
            if ins.op in ("+", "-", "*", "/", "%") and is_const(ins.a) and is_const(ins.b):
                v, why = self.compute(ins, const_value(ins.a), const_value(ins.b))
                if why:
                    self.note_skip(ins, why)
                    out.append(ins)
                    continue
                new = ins.copy()
                new.op, new.a, new.b = "copy", fmt(v, ins.type), None
                self.log.append(Transformation("Constant folding", str(ins), str(new),
                                               f"both operands are constants: {ins.a} {ins.op} {ins.b} = {new.a}"))
                out.append(new)
                changed = True
            elif ins.op == "minus" and is_const(ins.a):
                v = -const_value(ins.a)
                if ins.type == "int" and not (INT_MIN <= v <= INT_MAX):
                    self.note_skip(ins, "negation overflows signed 32-bit int")
                    out.append(ins)
                    continue
                new = ins.copy()
                new.op, new.a = "copy", fmt(v, ins.type)
                self.log.append(Transformation("Constant folding", str(ins), str(new), "negation of a constant"))
                out.append(new)
                changed = True
            elif ins.op == "itof" and is_const(ins.a):
                new = ins.copy()
                new.op, new.a = "copy", fmt(const_value(ins.a), "float")
                self.log.append(Transformation("Constant folding", str(ins), str(new),
                                               "int constant converted to float at compile time"))
                out.append(new)
                changed = True
            elif ins.op == "iffalse" and is_const(ins.a) and is_const(ins.b):
                x, y = const_value(ins.a), const_value(ins.b)
                holds = {"<": x < y, ">": x > y, "<=": x <= y, ">=": x >= y, "==": x == y, "!=": x != y}[ins.relop]
                if holds:
                    self.log.append(Transformation("Constant folding", str(ins), "",
                                                   f"{ins.a} {ins.relop} {ins.b} is always true, so the jump is never taken"))
                else:
                    new = Instr_goto(ins)
                    self.log.append(Transformation("Constant folding", str(ins), str(new),
                                                   f"{ins.a} {ins.relop} {ins.b} is always false, so the jump is always taken"))
                    out.append(new)
                changed = True
            else:
                out.append(ins)
        return out, changed

    # ------------------------------------------------------------ 2. propagation
    def propagate(self, code):
        consts = {ins.dest: ins.a for ins in code
                  if ins.op == "copy" and ins.dest in self.temps and is_const(ins.a)}
        if not consts:
            return code, False
        out, changed = [], False
        for ins in code:
            new = ins
            for field in ("a", "b"):
                v = getattr(new, field)
                if v in consts:
                    if new is ins:
                        new = ins.copy()
                    setattr(new, field, consts[v])
            if new is not ins:
                self.log.append(Transformation("Constant propagation (temporaries)", str(ins), str(new),
                                               "temporary replaced by the constant it holds"))
                changed = True
            out.append(new)
        return out, changed

    # ------------------------------------------------------------ 3. dead temps
    def remove_dead(self, code):
        used = set()
        for ins in code:
            used.add(ins.a)
            used.add(ins.b)
        out, changed = [], False
        for ins in code:
            if ins.dest in self.temps and ins.dest not in used and ins.op not in ("label", "goto", "iffalse"):
                self.log.append(Transformation("Dead temporary elimination", str(ins), "",
                                               f"{ins.dest} is never used"))
                changed = True
                continue
            out.append(ins)
        return out, changed


def Instr_goto(ins):
    new = ins.copy()
    new.op, new.a, new.b, new.relop = "goto", None, None, None
    return new


def optimize(code, temps):
    opt = Optimizer(temps)
    optimized = opt.run(code)
    return OptimizationResult(code, optimized, opt.log, opt.skipped)
