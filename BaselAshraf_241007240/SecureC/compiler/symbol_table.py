"""
symbol_table.py - scoped symbol table.

A Scope is a dictionary name -> Symbol plus a link to its parent scope.
Looking a name up walks outwards (current scope, then parent, ... global),
which gives C's block-scope rule.  Every scope ever created is kept so the
final table can list all symbols, including those of closed blocks.

Scopes in SecureC
  global                      the whole program
  block#N (line L)            every { ... }
  for (line L)                a for-loop header (a variable declared in the
                              header is visible only inside the loop)
"""


class Symbol:
    def __init__(self, name, type_name, scope, level, line, col):
        self.name = name
        self.type = type_name          # 'int' or 'float'
        self.scope = scope             # scope name
        self.level = level             # nesting depth (global = 0)
        self.line = line               # declaration line
        self.col = col                 # declaration column
        self.initialized_at_declaration = False
        self.reads = 0                 # how many times its value is read
        self.writes = 0                # how many times it is assigned

    def key(self):
        return f"{self.name}@{self.line}:{self.col}"


class Scope:
    def __init__(self, name, level, parent):
        self.name = name
        self.level = level
        self.parent = parent
        self.symbols = {}

    def lookup_local(self, name):
        return self.symbols.get(name)

    def lookup(self, name):
        scope = self
        while scope is not None:
            if name in scope.symbols:
                return scope.symbols[name]
            scope = scope.parent
        return None


class SymbolTable:
    def __init__(self):
        self.current = None
        self.all_symbols = []          # in declaration order
        self.all_scopes = []           # (name, level, parent name)
        self.block_counter = 0

    def open_scope(self, name):
        level = 0 if self.current is None else self.current.level + 1
        self.current = Scope(name, level, self.current)
        parent = self.current.parent.name if self.current.parent else "-"
        self.all_scopes.append((name, level, parent))
        return self.current

    def close_scope(self):
        closed = self.current
        self.current = closed.parent
        return closed

    def declare(self, name, type_name, line, col):
        sym = Symbol(name, type_name, self.current.name, self.current.level, line, col)
        self.current.symbols[name] = sym
        self.all_symbols.append(sym)
        return sym

    def rows(self):
        """(name, type, scope, level, line, col, initialised-at-declaration, reads, writes)"""
        return [(s.name, s.type, s.scope, s.level, s.line, s.col,
                 "yes" if s.initialized_at_declaration else "no", s.reads, s.writes)
                for s in self.all_symbols]
