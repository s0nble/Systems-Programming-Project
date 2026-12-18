"""
parser.py - Phase 2: Syntax Analysis (recursive-descent parser)

Selected parsing method: parse-tree construction by recursive descent.

* One Python method per non-terminal of the CFG below (parse_Program,
  parse_StmtList, ...).  Each method looks at the current token (one token of
  look-ahead), chooses the production whose FIRST set contains that token,
  and then, from left to right over the production's right-hand side:
      - for a terminal:     checks that the current token matches and consumes it
      - for a non-terminal: calls that non-terminal's method
  The method returns a ParseNode labelled with the non-terminal whose children
  are the nodes for the right-hand-side symbols, so the call tree of the
  parser *is* the concrete parse tree.  An ε-production gets a single child 'ε'.

* The grammar has no left recursion (left-recursive rules such as
  Expr -> Expr + Term were rewritten as Expr -> Term ExprTail) and is left-
  factored, so a single token of look-ahead is always enough.

* Because the tree is built top-down and left-to-right, reading its
  non-terminals in pre-order gives the Left-Most Derivation (see
  ParseResult.leftmost_derivation()).

Error handling: the first error inside a statement raises SyntaxErrorSignal;
parse_StmtList catches it, records it, skips tokens to the next ';' or '}' or
statement keyword (panic-mode recovery) and continues, so several independent
syntax errors can be reported in one run.  No parse tree is shown for an
illegal program.
"""

from .diagnostics import Diagnostic
from .tokens import EOF, KEYWORD, SUPPORTED_KEYWORDS

EPS = "ε"

# The CFG implemented below - this exact text is shown in the GUI and docs.
GRAMMAR = """\
Program     → StmtList
StmtList    → Stmt StmtList | ε
Stmt        → DeclStmt | AssignStmt | ForStmt | IfStmt | Block | ;
DeclStmt    → Type VarList ;
Type        → int | float
VarList     → VarDecl VarListTail
VarListTail → , VarDecl VarListTail | ε
VarDecl     → id InitOpt
InitOpt     → = Expr | ε
AssignStmt  → Assignment ;
Assignment  → id AssignTail | IncDecOp id
AssignTail  → AssignOp Expr | IncDecOp
AssignOp    → = | += | -= | *= | /= | %=
IncDecOp    → ++ | --
ForStmt     → for ( ForInit ; Cond ; ForUpdate ) Stmt
ForInit     → Type VarList | Assignment | ε
ForUpdate   → Assignment | ε
IfStmt      → if ( Cond ) Stmt ElsePart
ElsePart    → else Stmt | ε
Block       → { StmtList }
Cond        → Expr RelTail
RelTail     → RelOp Expr | ε
RelOp       → < | > | <= | >= | == | !=
Expr        → Term ExprTail
ExprTail    → + Term ExprTail | - Term ExprTail | ε
Term        → Factor TermTail
TermTail    → * Factor TermTail | / Factor TermTail | % Factor TermTail | ε
Factor      → ( Expr ) | - Factor | id | int_num | float_num"""


def grammar_productions():
    """Set of (lhs, (rhs symbols...)) parsed from GRAMMAR - used by the tests
    to prove that every production the parser applies is in the documented CFG."""
    prods = set()
    for line in GRAMMAR.splitlines():
        lhs, rhs = line.split("→")
        for alt in rhs.split(" | "):
            syms = tuple(alt.split())
            prods.add((lhs.strip(), syms))
    return prods


STMT_START = {"int", "float", "id", "++", "--", "for", "if", "{", ";"}
EXPR_START = {"(", "-", "id", "int_num", "float_num"}
REL_OPS = {"<", ">", "<=", ">=", "==", "!="}
ASSIGN_OPS = {"=", "+=", "-=", "*=", "/=", "%="}

NICE = {"id": "an identifier", "int_num": "an integer constant",
        "float_num": "a float constant", "$": "end of file"}


def nice(t):
    return NICE.get(t, f"'{t}'")


class ParseNode:
    def __init__(self, symbol, token=None):
        self.symbol = symbol         # grammar symbol (non-terminal or terminal)
        self.token = token           # the Token, for terminal leaves
        self.children = []

    def is_terminal(self):
        return self.token is not None or self.symbol == EPS

    def production(self):
        return (self.symbol, tuple(c.symbol for c in self.children))

    def label(self):
        if self.token is not None and self.token.lexeme != self.symbol:
            return f"{self.symbol}: {self.token.lexeme}"
        return self.symbol


class SyntaxErrorSignal(Exception):
    def __init__(self, diag):
        super().__init__(diag.message)
        self.diag = diag


class ParseResult:
    def __init__(self, tree, errors):
        self.tree = tree
        self.errors = errors

    @property
    def ok(self):
        return not self.errors

    def tree_text(self):
        if self.tree is None:
            return ""
        lines = [self.tree.label()]

        def walk(node, prefix):
            for i, ch in enumerate(node.children):
                last = i == len(node.children) - 1
                lines.append(prefix + ("└── " if last else "├── ") + ch.label())
                walk(ch, prefix + ("    " if last else "│   "))

        walk(self.tree, "")
        return "\n".join(lines)

    def node_count(self):
        def count(n):
            return 1 + sum(count(c) for c in n.children)
        return count(self.tree) if self.tree else 0

    def leftmost_derivation(self, max_steps=None):
        """Re-play the tree in pre-order: each non-terminal expansion is one
        step of the left-most derivation.  Returns a list of sentential forms."""
        if self.tree is None:
            return []
        forms = []
        sentential = [self.tree]
        forms.append(self.tree.symbol)
        while True:
            idx = next((i for i, n in enumerate(sentential) if not n.is_terminal() and n.children), None)
            if idx is None:
                break
            node = sentential[idx]
            kids = [c for c in node.children if c.symbol != EPS]
            sentential = sentential[:idx] + kids + sentential[idx + 1:]
            forms.append(" ".join(n.symbol for n in sentential) or EPS)
            if max_steps and len(forms) > max_steps:
                forms.append("... (truncated)")
                break
        return forms


class Parser:
    def __init__(self, tokens):
        self.tokens = tokens
        self.pos = 0
        self.errors = []

    # ------------------------------------------------------------ utilities
    @property
    def tok(self):
        return self.tokens[self.pos]

    @property
    def la(self):
        """look-ahead terminal"""
        return self.tok.terminal

    def prev(self):
        return self.tokens[self.pos - 1] if self.pos > 0 else None

    def fail(self, code, category, message, token=None):
        t = token or self.tok
        raise SyntaxErrorSignal(Diagnostic("SYNTAX", code, category, message, t.line, t.col, t.lexeme))

    def match(self, terminal, construct):
        """Consume the expected terminal and return its leaf node, or raise."""
        if self.la == terminal:
            node = ParseNode(terminal, self.tok)
            self.pos += 1
            return node
        p = self.prev()
        found = nice(self.la)
        if self.la in ("id", "int_num", "float_num"):
            found += f" '{self.tok.lexeme}'"
        if terminal == ";" and p is not None and p.line < self.tok.line:
            raise SyntaxErrorSignal(Diagnostic(
                "SYNTAX", "SYN-01", "Missing semicolon",
                f"Missing ';' at the end of {construct} (line {p.line}); next token is {found} on line {self.tok.line}",
                p.line, p.col + len(p.lexeme), p.lexeme))
        if terminal == ";":
            self.fail("SYN-01", "Missing semicolon", f"Expected ';' to end {construct}, but found {found}")
        if terminal == ")":
            self.fail("SYN-02", "Missing parenthesis", f"Expected ')' to close {construct}, but found {found}")
        if terminal == "(":
            self.fail("SYN-02", "Missing parenthesis", f"Expected '(' after {construct}, but found {found}")
        if terminal == "}":
            self.fail("SYN-03", "Missing brace", f"Expected '}}' to close {construct}, but found {found}")
        self.fail("SYN-06", "Unexpected token", f"Expected {nice(terminal)} in {construct}, but found {found}")

    @staticmethod
    def eps():
        return ParseNode(EPS)

    # ------------------------------------------------------------ program
    def parse_Program(self):
        node = ParseNode("Program")
        node.children.append(self.parse_StmtList(top_level=True))
        return node

    def parse_StmtList(self, top_level=False):
        """StmtList → Stmt StmtList | ε      (written as a loop, tree kept right-recursive)"""
        stmts = []
        while True:
            if self.la in STMT_START:
                start = self.pos
                try:
                    stmts.append(self.parse_Stmt())
                except SyntaxErrorSignal as e:
                    self.errors.append(e.diag)
                    self.synchronize(start)
                continue
            if self.la == "}" and top_level:
                self.errors.append(Diagnostic("SYNTAX", "SYN-03", "Unmatched brace",
                                              "'}' has no matching '{'", self.tok.line, self.tok.col, "}"))
                self.pos += 1
                continue
            if self.la in ("}", "$"):
                break
            # a token that cannot start a statement
            start = self.pos
            self.errors.append(self.bad_statement_start())
            self.synchronize(start)
        # build the right-recursive StmtList tree from the list
        tail = ParseNode("StmtList")
        tail.children.append(self.eps())
        for s in reversed(stmts):
            n = ParseNode("StmtList")
            n.children = [s, tail]
            tail = n
        return tail

    def bad_statement_start(self):
        t = self.tok
        if t.type == KEYWORD and t.lexeme not in SUPPORTED_KEYWORDS:
            return Diagnostic("SYNTAX", "SYN-07", "Unsupported construct",
                              f"'{t.lexeme}' is a C keyword outside the SecureC subset", t.line, t.col, t.lexeme)
        if t.lexeme == "else":
            return Diagnostic("SYNTAX", "SYN-05", "Invalid control-flow structure",
                              "'else' without a matching 'if'", t.line, t.col, t.lexeme)
        found = nice(t.terminal) if t.terminal not in ("int_num", "float_num") else f"constant '{t.lexeme}'"
        return Diagnostic("SYNTAX", "SYN-06", "Unexpected token",
                          f"A statement cannot start with {found}", t.line, t.col, t.lexeme)

    def synchronize(self, start):
        """Panic mode: skip to just after the next ';', or stop before '}' / a statement keyword."""
        if self.pos == start and self.la != "$":
            self.pos += 1                       # always make progress
        while self.la != "$":
            if self.la == ";":
                self.pos += 1
                return
            if self.la in ("}", "for", "if", "int", "float", "{"):
                return
            self.pos += 1

    # ------------------------------------------------------------ statements
    def parse_Stmt(self):
        node = ParseNode("Stmt")
        la = self.la
        if la in ("int", "float"):
            node.children.append(self.parse_DeclStmt())
        elif la in ("id", "++", "--"):
            node.children.append(self.parse_AssignStmt())
        elif la == "for":
            node.children.append(self.parse_ForStmt())
        elif la == "if":
            node.children.append(self.parse_IfStmt())
        elif la == "{":
            node.children.append(self.parse_Block())
        elif la == ";":
            node.children.append(self.match(";", "an empty statement"))
        else:
            raise SyntaxErrorSignal(self.bad_statement_start())
        return node

    def parse_DeclStmt(self):
        node = ParseNode("DeclStmt")
        node.children.append(self.parse_Type())
        node.children.append(self.parse_VarList())
        node.children.append(self.match(";", "the declaration"))
        return node

    def parse_Type(self):
        node = ParseNode("Type")
        if self.la in ("int", "float"):
            node.children.append(self.match(self.la, "a type"))
            return node
        self.fail("SYN-04", "Invalid declaration", f"Expected a type ('int' or 'float') but found {nice(self.la)}")

    def parse_VarList(self):
        node = ParseNode("VarList")
        node.children.append(self.parse_VarDecl())
        node.children.append(self.parse_VarListTail())
        return node

    def parse_VarListTail(self):
        node = ParseNode("VarListTail")
        if self.la == ",":
            node.children.append(self.match(",", "the declaration list"))
            node.children.append(self.parse_VarDecl())
            node.children.append(self.parse_VarListTail())
        else:
            node.children.append(self.eps())
        return node

    def parse_VarDecl(self):
        node = ParseNode("VarDecl")
        if self.la != "id":
            what = nice(self.la)
            if self.tok.type == KEYWORD:
                what = f"the keyword '{self.tok.lexeme}'"
            elif self.la in ("int_num", "float_num"):
                what = f"the constant '{self.tok.lexeme}'"
            self.fail("SYN-04", "Invalid declaration", f"Expected a variable name in the declaration, but found {what}")
        node.children.append(self.match("id", "the declaration"))
        node.children.append(self.parse_InitOpt())
        return node

    def parse_InitOpt(self):
        node = ParseNode("InitOpt")
        if self.la == "=":
            node.children.append(self.match("=", "the initialiser"))
            node.children.append(self.parse_Expr("the initialiser"))
        elif self.la in ASSIGN_OPS:
            self.fail("SYN-04", "Invalid declaration", f"Only '=' may initialise a declaration, not '{self.la}'")
        else:
            node.children.append(self.eps())
        return node

    def parse_AssignStmt(self):
        node = ParseNode("AssignStmt")
        node.children.append(self.parse_Assignment())
        node.children.append(self.match(";", "the assignment"))
        return node

    def parse_Assignment(self):
        node = ParseNode("Assignment")
        if self.la == "id":
            node.children.append(self.match("id", "the assignment"))
            node.children.append(self.parse_AssignTail())
        elif self.la in ("++", "--"):
            node.children.append(self.parse_IncDecOp())
            if self.la != "id":
                self.fail("SYN-06", "Unexpected token", f"Expected a variable after the prefix operator, but found {nice(self.la)}")
            node.children.append(self.match("id", "the increment/decrement"))
        else:
            self.fail("SYN-06", "Unexpected token", f"Expected an assignment, but found {nice(self.la)}")
        return node

    def parse_AssignTail(self):
        node = ParseNode("AssignTail")
        if self.la in ASSIGN_OPS:
            node.children.append(self.parse_AssignOp())
            node.children.append(self.parse_Expr("the right-hand side of the assignment"))
        elif self.la in ("++", "--"):
            node.children.append(self.parse_IncDecOp())
        else:
            p = self.prev()
            self.fail("SYN-06", "Unexpected token",
                      f"Expected an assignment operator (=, +=, -=, *=, /=, %=) or ++/-- after '{p.lexeme}', "
                      f"but found {nice(self.la)}")
        return node

    def parse_AssignOp(self):
        node = ParseNode("AssignOp")
        node.children.append(self.match(self.la, "the assignment operator"))
        return node

    def parse_IncDecOp(self):
        node = ParseNode("IncDecOp")
        node.children.append(self.match(self.la, "the increment/decrement operator"))
        return node

    def parse_ForStmt(self):
        node = ParseNode("ForStmt")
        node.children.append(self.match("for", "the for statement"))
        node.children.append(self.match("(", "'for'"))
        node.children.append(self.parse_ForInit())
        self.header_sep(node, "the for-loop initialisation")
        node.children.append(self.parse_Cond("the for-loop condition"))
        self.header_sep(node, "the for-loop condition")
        node.children.append(self.parse_ForUpdate())
        if self.la != ")":
            self.fail("SYN-08", "Malformed for-loop header",
                      f"Expected ')' after the for-loop update, but found {nice(self.la)}")
        node.children.append(self.match(")", "the for-loop header"))
        node.children.append(self.parse_body("for"))
        return node

    def header_sep(self, node, after):
        if self.la != ";":
            self.fail("SYN-08", "Malformed for-loop header",
                      f"Expected ';' after {after}, but found {nice(self.la)} "
                      f"(a for header has the form: for (init ; condition ; update))")
        node.children.append(self.match(";", "the for-loop header"))

    def parse_body(self, kw):
        if self.la not in STMT_START:
            self.fail("SYN-05", "Invalid control-flow structure",
                      f"Expected a statement as the body of '{kw}', but found {nice(self.la)}")
        return self.parse_Stmt()

    def parse_ForInit(self):
        node = ParseNode("ForInit")
        if self.la in ("int", "float"):
            node.children.append(self.parse_Type())
            node.children.append(self.parse_VarList())
        elif self.la in ("id", "++", "--"):
            node.children.append(self.parse_Assignment())
        else:
            node.children.append(self.eps())
        return node

    def parse_ForUpdate(self):
        node = ParseNode("ForUpdate")
        if self.la in ("id", "++", "--"):
            node.children.append(self.parse_Assignment())
        else:
            node.children.append(self.eps())
        return node

    def parse_IfStmt(self):
        node = ParseNode("IfStmt")
        node.children.append(self.match("if", "the if statement"))
        node.children.append(self.match("(", "'if'"))
        node.children.append(self.parse_Cond("the if condition"))
        if self.la == "{":
            self.fail("SYN-02", "Missing parenthesis", "Expected ')' to close the if condition before '{'")
        node.children.append(self.match(")", "the if condition"))
        node.children.append(self.parse_body("if"))
        node.children.append(self.parse_ElsePart())
        return node

    def parse_ElsePart(self):
        """ElsePart → else Stmt | ε .  Taking 'else' whenever it is the look-ahead
        binds it to the nearest 'if' (the usual dangling-else resolution)."""
        node = ParseNode("ElsePart")
        if self.la == "else":
            node.children.append(self.match("else", "the if statement"))
            node.children.append(self.parse_body("else"))
        else:
            node.children.append(self.eps())
        return node

    def parse_Block(self):
        node = ParseNode("Block")
        open_tok = self.tok
        node.children.append(self.match("{", "the block"))
        node.children.append(self.parse_StmtList())
        if self.la != "}":
            raise SyntaxErrorSignal(Diagnostic(
                "SYNTAX", "SYN-03", "Missing brace",
                f"The block opened with '{{' at line {open_tok.line} is never closed with '}}'",
                self.tok.line, self.tok.col, self.tok.lexeme))
        node.children.append(self.match("}", "the block"))
        return node

    # ------------------------------------------------------------ expressions
    def parse_Cond(self, construct):
        node = ParseNode("Cond")
        node.children.append(self.parse_Expr(construct))
        rel = ParseNode("RelTail")
        if self.la in REL_OPS:
            op = ParseNode("RelOp")
            op.children.append(self.match(self.la, construct))
            rel.children = [op, self.parse_Expr(construct)]
        else:
            rel.children.append(self.eps())
        node.children.append(rel)
        return node

    def parse_Expr(self, construct="an expression"):
        node = ParseNode("Expr")
        node.children.append(self.parse_Term(construct))
        node.children.append(self.parse_ExprTail(construct))
        return node

    def parse_ExprTail(self, construct):
        node = ParseNode("ExprTail")
        if self.la in ("+", "-"):
            node.children.append(self.match(self.la, construct))
            node.children.append(self.parse_Term(construct))
            node.children.append(self.parse_ExprTail(construct))
        else:
            node.children.append(self.eps())
        return node

    def parse_Term(self, construct):
        node = ParseNode("Term")
        node.children.append(self.parse_Factor(construct))
        node.children.append(self.parse_TermTail(construct))
        return node

    def parse_TermTail(self, construct):
        node = ParseNode("TermTail")
        if self.la in ("*", "/", "%"):
            node.children.append(self.match(self.la, construct))
            node.children.append(self.parse_Factor(construct))
            node.children.append(self.parse_TermTail(construct))
        else:
            node.children.append(self.eps())
        return node

    def parse_Factor(self, construct):
        node = ParseNode("Factor")
        la = self.la
        if la == "(":
            open_tok = self.tok
            node.children.append(self.match("(", construct))
            node.children.append(self.parse_Expr(construct))
            if self.la != ")":
                self.fail("SYN-02", "Missing parenthesis",
                          f"The '(' at line {open_tok.line}, col {open_tok.col} is not closed; found {nice(self.la)} instead of ')'")
            node.children.append(self.match(")", construct))
        elif la == "-":
            node.children.append(self.match("-", construct))
            node.children.append(self.parse_Factor(construct))
        elif la in ("id", "int_num", "float_num"):
            node.children.append(self.match(la, construct))
        else:
            found = nice(la)
            if self.tok.type == KEYWORD:
                found = f"the keyword '{self.tok.lexeme}'"
            self.fail("SYN-09", "Invalid expression",
                      f"Expected an operand (identifier, constant, '(' or unary '-') in {construct}, but found {found}")
        return node


def parse(tokens):
    p = Parser(tokens)
    tree = p.parse_Program()
    return ParseResult(None if p.errors else tree, p.errors)
