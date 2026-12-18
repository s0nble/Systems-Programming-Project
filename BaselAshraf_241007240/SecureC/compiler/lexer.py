"""
lexer.py - Phase 1: Lexical Analysis (scanner)

Reads the source text character by character and groups characters into
tokens (a hand-written, direct-coded finite automaton - no regex library).

Outputs
  tokens            list[Token]   (type, lexeme, line, column), ending with EOF
  identifier table  IdentifierTable (preliminary: name + where it appears).
                    Declared type and scope are resolved later by the parser
                    and the semantic analyser (see symbol_table.py).
  errors            list[Diagnostic] (phase LEXICAL)

The scanner does not stop at the first error: it reports the problem, skips
the bad characters and continues, so one run lists every lexical error.

Lexical error codes
  LEX-01 invalid character
  LEX-02 malformed numeric constant
  LEX-03 unsupported lexical construct (strings, &&, ||, !, #include, ...)
  LEX-04 unterminated multi-line comment
  LEX-05 integer constant out of the 32-bit range
  LEX-06 identifier too long (> 31 characters)
"""

from .tokens import (Token, KEYWORD, IDENTIFIER, INT_CONST, FLOAT_CONST, EOF,
                     ALL_KEYWORDS, TWO_CHAR_OPERATORS, ONE_CHAR_OPERATORS,
                     INT_MAX, MAX_IDENTIFIER_LENGTH)
from .diagnostics import Diagnostic


class IdentifierEntry:
    def __init__(self, index, name, line, col):
        self.index = index
        self.name = name
        self.first_line = line
        self.first_col = col
        self.lines = [line]
        self.count = 1


class IdentifierTable:
    """Preliminary identifier table built by the scanner (no types yet)."""

    def __init__(self):
        self.entries = {}

    def add(self, name, line, col):
        e = self.entries.get(name)
        if e is None:
            self.entries[name] = IdentifierEntry(len(self.entries) + 1, name, line, col)
        else:
            e.count += 1
            if line not in e.lines:
                e.lines.append(line)

    def rows(self):
        return list(self.entries.values())


class Lexer:
    def __init__(self, source):
        self.src = source
        self.pos = 0
        self.line = 1
        self.col = 1
        self.tokens = []
        self.errors = []
        self.identifiers = IdentifierTable()

    # ------------------------------------------------------------- helpers
    def peek(self, k=0):
        p = self.pos + k
        return self.src[p] if p < len(self.src) else ""

    def advance(self):
        ch = self.src[self.pos]
        self.pos += 1
        if ch == "\n":
            self.line += 1
            self.col = 1
        else:
            self.col += 1
        return ch

    def error(self, code, category, message, line, col, lexeme):
        self.errors.append(Diagnostic("LEXICAL", code, category, message, line, col, lexeme))

    def emit(self, ttype, lexeme, line, col):
        self.tokens.append(Token(ttype, lexeme, line, col))
        if ttype == IDENTIFIER:
            self.identifiers.add(lexeme, line, col)

    # ------------------------------------------------------------- main loop
    def tokenize(self):
        while self.pos < len(self.src):
            ch = self.peek()
            if ch in " \t\r\n\f\v":
                self.advance()                         # whitespace is discarded
            elif ch == "/" and self.peek(1) == "/":
                self.skip_line_comment()
            elif ch == "/" and self.peek(1) == "*":
                self.skip_block_comment()
            elif ch.isalpha() or ch == "_":
                self.scan_word()
            elif ch.isdigit() or (ch == "." and self.peek(1).isdigit()):
                self.scan_number()
            else:
                self.scan_operator()
        self.tokens.append(Token(EOF, "$", self.line, self.col))
        return self.tokens

    def skip_line_comment(self):
        while self.pos < len(self.src) and self.peek() != "\n":
            self.advance()

    def skip_block_comment(self):
        line, col = self.line, self.col
        self.advance(); self.advance()                 # consume "/*"
        while self.pos < len(self.src):
            if self.peek() == "*" and self.peek(1) == "/":
                self.advance(); self.advance()
                return
            self.advance()
        self.error("LEX-04", "Unterminated comment",
                   "Multi-line comment opened with '/*' is never closed with '*/'", line, col, "/*")

    def scan_word(self):
        """Identifier or keyword: letter_ (letter_ | digit)*  then a keyword-table lookup."""
        line, col, start = self.line, self.col, self.pos
        while self.peek().isalnum() or self.peek() == "_":
            self.advance()
        text = self.src[start:self.pos]
        if text in ALL_KEYWORDS:
            self.emit(KEYWORD, text, line, col)
            return
        if len(text) > MAX_IDENTIFIER_LENGTH:
            self.error("LEX-06", "Identifier too long",
                       f"Identifiers are limited to {MAX_IDENTIFIER_LENGTH} characters", line, col, text)
        self.emit(IDENTIFIER, text, line, col)

    def scan_number(self):
        """Numeric-constant automaton.

            S0 --digit--> INT --digit--> INT
            INT --'.'--> DOT --digit--> FRAC --digit--> FRAC
            accepting states: INT (int constant), FRAC (float constant)

        Letters, '_' or a second '.' glued to the number make it malformed
        (12ab, 3.14.15); '7.' and '.5' are rejected by this subset.
        """
        line, col, start = self.line, self.col, self.pos
        state = "S0"
        problem = None
        if self.peek() == ".":
            self.advance()
            state = "DOT"
            problem = "A floating constant must start with a digit (write 0.5, not .5)"
        while True:
            c = self.peek()
            if c.isdigit():
                self.advance()
                state = {"S0": "INT", "INT": "INT", "DOT": "FRAC", "FRAC": "FRAC"}[state]
            elif c == ".":
                self.advance()
                if state == "INT":
                    state = "DOT"
                else:
                    problem = problem or "Too many decimal points in a numeric constant"
            elif c.isalpha() or c == "_":
                self.advance()
                problem = problem or "Letters cannot appear inside a numeric constant"
            else:
                break
        text = self.src[start:self.pos]
        if state == "DOT" and problem is None:
            problem = "A floating constant needs at least one digit after the decimal point"
        if problem:
            self.error("LEX-02", "Malformed numeric constant", problem, line, col, text)
            return
        if state == "INT":
            if len(text) > 1 and text[0] == "0":
                self.error("LEX-02", "Malformed numeric constant",
                           "Leading zeros are not allowed (octal constants are not supported)", line, col, text)
                return
            if int(text) > INT_MAX:
                self.error("LEX-05", "Integer constant out of range",
                           f"Integer constants must not exceed {INT_MAX} (signed 32-bit)", line, col, text)
                return
            self.emit(INT_CONST, text, line, col)
        else:
            self.emit(FLOAT_CONST, text, line, col)

    def scan_operator(self):
        line, col = self.line, self.col
        two = self.peek() + self.peek(1)
        if two in TWO_CHAR_OPERATORS:
            self.advance(); self.advance()
            self.emit(TWO_CHAR_OPERATORS[two], two, line, col)
            return
        ch = self.peek()
        if ch in ONE_CHAR_OPERATORS:
            self.advance()
            self.emit(ONE_CHAR_OPERATORS[ch], ch, line, col)
            return

        # ---------------- everything below is a lexical error ----------------
        if two in ("&&", "||"):
            self.advance(); self.advance()
            self.error("LEX-03", "Unsupported lexical construct",
                       f"Logical operator '{two}' is not part of the SecureC subset", line, col, two)
        elif ch == "#":
            start = self.pos
            self.skip_line_comment()
            self.error("LEX-03", "Unsupported lexical construct",
                       "Preprocessor directives are not supported", line, col, self.src[start:self.pos].strip())
        elif ch in "\"'":
            start = self.pos
            self.advance()
            while self.pos < len(self.src) and self.peek() not in (ch, "\n"):
                self.advance()
            if self.peek() == ch:
                self.advance()
            self.error("LEX-03", "Unsupported lexical construct",
                       "String and character literals are not supported", line, col, self.src[start:self.pos])
        elif ch in "&|!^~[].?:":
            self.advance()
            self.error("LEX-03", "Unsupported lexical construct",
                       f"Operator '{ch}' is not part of the SecureC subset", line, col, ch)
        else:
            self.advance()
            shown = ch if ch.isprintable() else repr(ch)
            self.error("LEX-01", "Invalid character", f"Character '{shown}' is not allowed in SecureC source",
                       line, col, shown)


def tokenize(source):
    """Convenience wrapper: returns (tokens, identifier_table, errors)."""
    lx = Lexer(source)
    tokens = lx.tokenize()
    return tokens, lx.identifiers, lx.errors
