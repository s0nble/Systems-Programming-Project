"""diagnostics.py - one record type for lexical, syntax and semantic messages."""

from dataclasses import dataclass


@dataclass
class Diagnostic:
    phase: str          # LEXICAL / SYNTAX / SEMANTIC
    code: str           # e.g. LEX-01, SYN-03, SEM-01
    category: str       # short title, e.g. "Undeclared variable"
    message: str
    line: int
    col: int
    subject: str = ""   # offending lexeme / identifier / expression
    severity: str = "error"   # "error" or "warning"

    def __str__(self):
        subj = f"  [{self.subject}]" if self.subject else ""
        return (f"{self.phase} {self.severity.upper()} {self.code} ({self.category}) "
                f"at line {self.line}, col {self.col}: {self.message}{subj}")
