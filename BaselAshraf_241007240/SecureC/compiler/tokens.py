"""
tokens.py - token categories, keyword tables and the Token record.

A *token* is the category the parser cares about (e.g. IDENTIFIER);
a *lexeme* is the exact text from the source (e.g. "total").
"""

from dataclasses import dataclass

# ---- token categories -------------------------------------------------------
KEYWORD = "KEYWORD"
IDENTIFIER = "IDENTIFIER"
INT_CONST = "INT_CONST"
FLOAT_CONST = "FLOAT_CONST"
ARITH_OP = "ARITH_OP"          # + - * / %
REL_OP = "REL_OP"              # < > <= >= == !=
ASSIGN_OP = "ASSIGN_OP"        # = += -= *= /= %=
INCDEC_OP = "INCDEC_OP"        # ++ --
DELIMITER = "DELIMITER"        # ( ) { } ; ,
EOF = "EOF"

# Keywords that SecureC's grammar actually uses.
SUPPORTED_KEYWORDS = {"int", "float", "for", "if", "else"}

# Remaining C keywords: recognised (so they are never identifiers) but the
# parser rejects them as "outside the supported C subset".
OTHER_C_KEYWORDS = {
    "auto", "break", "case", "char", "const", "continue", "default", "do",
    "double", "enum", "extern", "goto", "long", "register", "return", "short",
    "signed", "sizeof", "static", "struct", "switch", "typedef", "union",
    "unsigned", "void", "volatile", "while",
}
ALL_KEYWORDS = SUPPORTED_KEYWORDS | OTHER_C_KEYWORDS

# Longest match first: two-character operators are tried before one-character.
TWO_CHAR_OPERATORS = {
    "<=": REL_OP, ">=": REL_OP, "==": REL_OP, "!=": REL_OP,
    "++": INCDEC_OP, "--": INCDEC_OP,
    "+=": ASSIGN_OP, "-=": ASSIGN_OP, "*=": ASSIGN_OP, "/=": ASSIGN_OP, "%=": ASSIGN_OP,
}
ONE_CHAR_OPERATORS = {
    "+": ARITH_OP, "-": ARITH_OP, "*": ARITH_OP, "/": ARITH_OP, "%": ARITH_OP,
    "<": REL_OP, ">": REL_OP, "=": ASSIGN_OP,
    "(": DELIMITER, ")": DELIMITER, "{": DELIMITER, "}": DELIMITER,
    ";": DELIMITER, ",": DELIMITER,
}

INT_MIN = -2_147_483_648       # signed 32-bit model used throughout SecureC
INT_MAX = 2_147_483_647
MAX_IDENTIFIER_LENGTH = 31


@dataclass
class Token:
    type: str       # token category
    lexeme: str     # source text
    line: int
    col: int

    @property
    def terminal(self):
        """Grammar terminal this token stands for (id, int_num, float_num, or the lexeme)."""
        if self.type == IDENTIFIER:
            return "id"
        if self.type == INT_CONST:
            return "int_num"
        if self.type == FLOAT_CONST:
            return "float_num"
        if self.type == EOF:
            return "$"
        return self.lexeme

    def __str__(self):
        return f"<{self.type}, '{self.lexeme}'> at {self.line}:{self.col}"
