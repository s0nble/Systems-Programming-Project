"""
tac_generator.py - Bonus Phase 4: Three-Address Code generation

Translates the decorated AST into a list of structured TAC instructions.
Each instruction has at most one operator and at most three addresses.

Instruction forms
  x = y                    copy            (op = "copy")
  x = y op z               binary          (op in + - * / %)
  x = minus y              unary minus     (op = "minus")
  x = (float) y            int -> float conversion (op = "itof")
  ifFalse y relop z goto L conditional jump
  goto L                   unconditional jump
  L:                       label

Temporaries are named t1, t2, ...; any number whose name is already used
by a program variable is skipped, so temporaries can never collide with
user identifiers.  Labels are L1, L2, ...

Translation schemes
  for (init; c; upd) S          if (c) S1 else S2
      init                          ifFalse c goto Lelse
    Lstart:                         S1
      ifFalse c goto Lend           goto Lend
      S                           Lelse:
      upd                           S2
      goto Lstart                 Lend:
    Lend:
"""

from .ast_nodes import Num, Var, Unary, Binary, Decl, Assign, Block, For, If, Empty

NEGATE = {"<": ">=", ">": "<=", "<=": ">", ">=": "<", "==": "!=", "!=": "=="}


class Instr:
    def __init__(self, op, dest=None, a=None, b=None, label=None, relop=None, type_name="int", line=0):
        self.op = op              # copy / + - * / % / minus / itof / iffalse / goto / label
        self.dest = dest
        self.a = a
        self.b = b
        self.label = label
        self.relop = relop
        self.type = type_name     # 'int' or 'float' (type of the computed value)
        self.line = line          # source line it came from

    def copy(self):
        return Instr(self.op, self.dest, self.a, self.b, self.label, self.relop, self.type, self.line)

    def __str__(self):
        if self.op == "label":
            return f"{self.label}:"
        if self.op == "goto":
            return f"    goto {self.label}"
        if self.op == "iffalse":
            return f"    ifFalse {self.a} {self.relop} {self.b} goto {self.label}"
        if self.op == "copy":
            return f"    {self.dest} = {self.a}"
        if self.op == "minus":
            return f"    {self.dest} = minus {self.a}"
        if self.op == "itof":
            return f"    {self.dest} = (float) {self.a}"
        return f"    {self.dest} = {self.a} {self.op} {self.b}"


def tac_text(instrs):
    return "\n".join(str(i) for i in instrs)


class TACGenerator:
    def __init__(self, user_names):
        self.user_names = set(user_names)
        self.code = []
        self.temp_no = 0
        self.label_no = 0
        self.temps = set()

    def new_temp(self):
        while True:
            self.temp_no += 1
            name = f"t{self.temp_no}"
            if name not in self.user_names:
                self.temps.add(name)
                return name

    def new_label(self):
        self.label_no += 1
        return f"L{self.label_no}"

    def emit(self, *args, **kw):
        self.code.append(Instr(*args, **kw))

    # ------------------------------------------------------------ statements
    def generate(self, program):
        for s in program.stmts:
            self.stmt(s)
        return self.code

    def stmt(self, s):
        if isinstance(s, Decl):
            for v in s.vars:
                if v.init is not None:
                    self.store(v.name, s.type_name, v.init, v.line)
        elif isinstance(s, Assign):
            self.assign(s)
        elif isinstance(s, Block):
            for x in s.stmts:
                self.stmt(x)
        elif isinstance(s, For):
            if s.init is not None:
                self.stmt(s.init)
            start, end = self.new_label(), self.new_label()
            self.emit("label", label=start)
            self.cond_jump(s.cond, end)
            self.stmt(s.body)
            if s.update is not None:
                self.assign(s.update)
            self.emit("goto", label=start)
            self.emit("label", label=end)
        elif isinstance(s, If):
            if s.other is None:
                end = self.new_label()
                self.cond_jump(s.cond, end)
                self.stmt(s.then)
                self.emit("label", label=end)
            else:
                other, end = self.new_label(), self.new_label()
                self.cond_jump(s.cond, other)
                self.stmt(s.then)
                self.emit("goto", label=end)
                self.emit("label", label=other)
                self.stmt(s.other)
                self.emit("label", label=end)
        elif isinstance(s, Empty):
            pass

    def store(self, name, var_type, expr, line):
        """name = expr, as one final copy (so x = 3 + 4 * 2 gives t1, t2, x = t2)."""
        addr = self.expr(expr)
        if var_type == "float" and expr.type == "int":
            t = self.new_temp()
            self.emit("itof", t, addr, type_name="float", line=line)
            addr = t
        self.emit("copy", name, addr, type_name=var_type, line=line)

    def assign(self, a):
        var_type = a.symbol.type
        if a.op == "=":
            self.store(a.target, var_type, a.expr, a.line)
            return
        if a.op in ("++", "--"):
            one = "1" if var_type == "int" else "1.0"
            t = self.new_temp()
            self.emit("+" if a.op == "++" else "-", t, a.target, one, type_name=var_type, line=a.line)
            self.emit("copy", a.target, t, type_name=var_type, line=a.line)
            return
        rhs = self.expr(a.expr)
        if var_type == "float" and a.expr.type == "int":
            t = self.new_temp()
            self.emit("itof", t, rhs, type_name="float", line=a.line)
            rhs = t
        t = self.new_temp()
        self.emit(a.op[0], t, a.target, rhs, type_name=var_type, line=a.line)
        self.emit("copy", a.target, t, type_name=var_type, line=a.line)

    def cond_jump(self, cond, false_label):
        """ifFalse cond goto false_label  (cond is a comparison after semantic analysis)."""
        a = self.expr(cond.left)
        b = self.expr(cond.right)
        a, b = self.unify(a, cond.left, b, cond.right, cond.line)
        self.emit("iffalse", a=a, b=b, relop=cond.op, label=false_label, line=cond.line)

    # ------------------------------------------------------------ expressions
    def unify(self, a, left, b, right, line):
        """Insert an explicit (float) conversion when int and float are mixed."""
        if left.type == "int" and right.type == "float":
            t = self.new_temp()
            self.emit("itof", t, a, type_name="float", line=line)
            a = t
        elif left.type == "float" and right.type == "int":
            t = self.new_temp()
            self.emit("itof", t, b, type_name="float", line=line)
            b = t
        return a, b

    def expr(self, e):
        """Returns the address (variable name, temporary or constant) holding e's value."""
        if isinstance(e, Num):
            return e.text()
        if isinstance(e, Var):
            return e.name
        if isinstance(e, Unary):
            a = self.expr(e.operand)
            t = self.new_temp()
            self.emit("minus", t, a, type_name=e.type, line=e.line)
            return t
        if isinstance(e, Binary):
            a = self.expr(e.left)
            b = self.expr(e.right)
            a, b = self.unify(a, e.left, b, e.right, e.line)
            t = self.new_temp()
            self.emit(e.op, t, a, b, type_name=e.type, line=e.line)
            return t
        raise ValueError("unknown expression")


def generate(program, symbol_table):
    names = {s.name for s in symbol_table.all_symbols}
    gen = TACGenerator(names)
    code = gen.generate(program)
    return code, gen.temps
