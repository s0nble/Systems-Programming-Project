"""
ast_nodes.py - Abstract Syntax Tree node classes and the parse-tree -> AST builder.

Parse tree vs AST
  The concrete parse tree (parser.py) contains every grammar symbol, including
  helper non-terminals such as ExprTail/TermTail and ε leaves.  The AST keeps
  only the meaning: declarations, assignments, loops, and operator nodes.
  Because the grammar removed left recursion with "Tail" rules, the builder
  folds  a - b - c  back into the left-associative tree  ((a - b) - c).

The semantic analyser, the static analyser and the TAC generator all work
on this AST.  The semantic analyser decorates it: every expression gets a
.type ('int' / 'float' / 'bool') and every variable reference gets a .symbol
(the Symbol object it resolves to).
"""


# ----------------------------------------------------------------- expressions
class Expr:
    type = None          # filled in by the semantic analyser


class Num(Expr):
    def __init__(self, text, kind, line, col):
        self.text_value = text
        self.kind = kind                     # 'int' or 'float'
        self.value = int(text) if kind == "int" else float(text)
        self.line, self.col = line, col

    def text(self):
        return self.text_value


class Var(Expr):
    def __init__(self, name, line, col):
        self.name = name
        self.line, self.col = line, col
        self.symbol = None                   # resolved by the semantic analyser

    def text(self):
        return self.name


class Unary(Expr):
    def __init__(self, op, operand, line, col):
        self.op, self.operand = op, operand
        self.line, self.col = line, col

    def text(self):
        return f"-{self.operand.text()}"


class Binary(Expr):
    """Arithmetic (+ - * / %) or relational (< > <= >= == !=) operation."""

    def __init__(self, op, left, right, line, col):
        self.op, self.left, self.right = op, left, right
        self.line, self.col = line, col

    def text(self):
        return f"({self.left.text()} {self.op} {self.right.text()})"


# ----------------------------------------------------------------- statements
class VarDecl:
    def __init__(self, name, init, line, col):
        self.name, self.init = name, init
        self.line, self.col = line, col
        self.symbol = None


class Decl:
    def __init__(self, type_name, variables, line):
        self.type_name = type_name
        self.vars = variables                # list[VarDecl]
        self.line = line


class Assign:
    """x = e, x op= e, x++, x--, ++x, --x"""

    def __init__(self, target, op, expr, line, col, prefix=False):
        self.target, self.op, self.expr = target, op, expr
        self.line, self.col = line, col
        self.prefix = prefix
        self.symbol = None

    def text(self):
        if self.op in ("++", "--"):
            return f"{self.op}{self.target}" if self.prefix else f"{self.target}{self.op}"
        return f"{self.target} {self.op} {self.expr.text()}"


class Block:
    def __init__(self, stmts, line):
        self.stmts, self.line = stmts, line


class For:
    def __init__(self, init, cond, update, body, line, col):
        self.init, self.cond, self.update, self.body = init, cond, update, body
        self.line, self.col = line, col


class If:
    def __init__(self, cond, then, other, line, col):
        self.cond, self.then, self.other = cond, then, other
        self.line, self.col = line, col


class Empty:
    def __init__(self, line):
        self.line = line


class Program:
    def __init__(self, stmts):
        self.stmts = stmts


# ----------------------------------------------------------------- AST printing
def ast_text(program):
    out = ["Program"]

    def stmt(s, ind):
        p = "  " * ind
        if isinstance(s, Decl):
            for v in s.vars:
                out.append(f"{p}Declare {s.type_name} {v.name}" + (f" = {v.init.text()}" if v.init else ""))
        elif isinstance(s, Assign):
            out.append(f"{p}Assign {s.text()}")
        elif isinstance(s, Block):
            out.append(f"{p}Block")
            for x in s.stmts:
                stmt(x, ind + 1)
        elif isinstance(s, For):
            out.append(f"{p}For")
            out.append(f"{p}  init:   " + (_init_text(s.init) if s.init else "(none)"))
            out.append(f"{p}  cond:   {s.cond.text()}")
            out.append(f"{p}  update: " + (s.update.text() if s.update else "(none)"))
            out.append(f"{p}  body:")
            stmt(s.body, ind + 2)
        elif isinstance(s, If):
            out.append(f"{p}If {s.cond.text()}")
            out.append(f"{p}  then:")
            stmt(s.then, ind + 2)
            if s.other is not None:
                out.append(f"{p}  else:")
                stmt(s.other, ind + 2)
        elif isinstance(s, Empty):
            out.append(f"{p}Empty statement")

    for s in program.stmts:
        stmt(s, 1)
    return "\n".join(out)


def _init_text(init):
    if isinstance(init, Decl):
        return f"{init.type_name} " + ", ".join(v.name + (f" = {v.init.text()}" if v.init else "") for v in init.vars)
    return init.text()


# ----------------------------------------------------------------- builder
def _kids(node):
    return [c for c in node.children if c.symbol != "ε"]


def build_ast(tree):
    return Program(_stmt_list(_kids(tree)[0]))


def _stmt_list(node):
    out = []
    while True:
        k = _kids(node)
        if not k:
            return out
        out.append(_stmt(k[0]))
        node = k[1]


def _stmt(node):
    inner = _kids(node)[0]
    s = inner.symbol
    k = _kids(inner)
    if s == ";":
        return Empty(inner.token.line)
    if s == "DeclStmt":
        return _decl(k[0], k[1])
    if s == "AssignStmt":
        return _assignment(k[0])
    if s == "Block":
        return Block(_stmt_list(k[1]), k[0].token.line)
    if s == "ForStmt":         # for ( ForInit ; Cond ; ForUpdate ) Stmt
        init = _for_init(k[2])
        upd_k = _kids(k[6])
        update = _assignment(upd_k[0]) if upd_k else None
        t = k[0].token
        return For(init, _cond(k[4]), update, _stmt(k[8]), t.line, t.col)
    if s == "IfStmt":          # if ( Cond ) Stmt ElsePart
        ek = _kids(k[5])
        t = k[0].token
        return If(_cond(k[2]), _stmt(k[4]), _stmt(ek[1]) if ek else None, t.line, t.col)
    raise ValueError(f"unexpected statement node {s}")


def _decl(type_node, varlist):
    ttok = _kids(type_node)[0].token
    variables = []
    k = _kids(varlist)
    variables.append(_var_decl(k[0]))
    tail = k[1]
    while _kids(tail):
        tk = _kids(tail)
        variables.append(_var_decl(tk[1]))
        tail = tk[2]
    return Decl(ttok.lexeme, variables, ttok.line)


def _var_decl(node):
    k = _kids(node)
    t = k[0].token
    ik = _kids(k[1])
    return VarDecl(t.lexeme, _expr(ik[1]) if ik else None, t.line, t.col)


def _assignment(node):     # Assignment → id AssignTail | IncDecOp id
    k = _kids(node)
    if k[0].symbol == "id":
        t = k[0].token
        tk = _kids(k[1])
        op = _kids(tk[0])[0].token.lexeme
        if tk[0].symbol == "AssignOp":
            return Assign(t.lexeme, op, _expr(tk[1]), t.line, t.col)
        return Assign(t.lexeme, op, None, t.line, t.col)
    op = _kids(k[0])[0].token.lexeme
    t = k[1].token
    return Assign(t.lexeme, op, None, t.line, t.col, prefix=True)


def _for_init(node):
    k = _kids(node)
    if not k:
        return None
    if k[0].symbol == "Type":
        return _decl(k[0], k[1])
    return _assignment(k[0])


def _cond(node):           # Cond → Expr RelTail
    k = _kids(node)
    left = _expr(k[0])
    rk = _kids(k[1])
    if not rk:
        return left
    t = _kids(rk[0])[0].token
    return Binary(t.lexeme, left, _expr(rk[1]), t.line, t.col)


def _fold(first, tail, operand):
    """X Tail  with  Tail → op X Tail | ε   ==>  left-associative Binary chain."""
    left = first
    while _kids(tail):
        k = _kids(tail)
        t = k[0].token
        left = Binary(t.lexeme, left, operand(k[1]), t.line, t.col)
        tail = k[2]
    return left


def _expr(node):
    k = _kids(node)
    return _fold(_term(k[0]), k[1], _term)


def _term(node):
    k = _kids(node)
    return _fold(_factor(k[0]), k[1], _factor)


def _factor(node):
    k = _kids(node)
    t = k[0].token
    s = k[0].symbol
    if s == "(":
        return _expr(k[1])
    if s == "-":
        return Unary("-", _factor(k[1]), t.line, t.col)
    if s == "id":
        return Var(t.lexeme, t.line, t.col)
    if s == "int_num":
        return Num(t.lexeme, "int", t.line, t.col)
    return Num(t.lexeme, "float", t.line, t.col)
