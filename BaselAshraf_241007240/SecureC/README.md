# SecureC: Compiler Simulator & Static Code Analyzer

> *Valid code is not necessarily safe code.*

SecureC is a CCS3202 Systems Programming project. It is a compiler simulator for a small,
clearly defined subset of C, extended with a static analyzer that finds likely run-time errors.
It answers two separate questions about a program:

1. **Is it valid?** This is decided by lexical analysis, syntax analysis (recursive descent with a concrete parse tree) and semantic analysis.
2. **Is it safe?** Three static static analysis rules (SA001 to SA003) look for division by zero, uninitialised variables and non-terminating loops.

It also implements both bonus phases: three-address code generation and optimisation
(constant folding and constant propagation, plus removal of dead temporaries).

SecureC is an educational simulator, not a complete or standards-compliant C compiler.

## Requirements

* Python 3.8 or newer (tested with Python 3.14 on Windows). Only the standard library is used, and the GUI uses **Tkinter**, which ships with the python.org installer for Windows.
* No internet connection is needed.

## How to run (Windows, VS Code)

Open the `SecureC` folder in VS Code, open a terminal (`Ctrl+``), then run:

```bat
:: graphical interface
python main.py

:: analyse one file on the command line (full report)
python main.py examples\static_analysis\unsafe_payroll_demo.c

:: options
python main.py examples\valid\v1_savings_plan.c --lmd          also print the left-most derivation
python main.py examples\valid\v1_savings_plan.c -o report.txt  save the report
python main.py --grammar                                       print the CFG

:: automated tests
python -m unittest discover -s tests -v

:: re-run every documented test case and regenerate outputs/ and docs/Test_Results.md
python tests\generate_outputs.py
```

If `python` is not found on Windows, use `py` instead (for example `py main.py`).

### Using the GUI

1. Choose **Examples ▸ ...** or **Open .c**, or type in the editor.
2. Press **Run Analysis** (or F5).
3. The dashboard shows each phase as passed, failed, warning or not run. The banner gives the verdict.
4. The tabs are Tokens, Symbol Table, Parse Tree (plus **Left-most derivation** and **AST** buttons), Compiler Diagnostics, Static Analysis, Three-Address Code, and Optimization.
5. Double-click a diagnostic, a finding, a token or a symbol to jump to that source line. Error lines are red and finding lines are amber in the editor.

## Supported C subset

| Feature | Supported |
|---|---|
| Types | `int`, `float` |
| Declarations | `int a;` `int a = 1, b;` and declarations inside a for header: `for (int i = 0; ...)` |
| Assignment | `=`, `+=`, `-=`, `*=`, `/=`, `%=`, `x++`, `x--`, `++x`, `--x` |
| Expressions | `+ - * / %`, parentheses, unary minus, correct precedence and left associativity |
| Conditions | one relational operator: `< > <= >= == !=` |
| Control flow | `for` (mandatory), `if`, `if/else` (and `else if` chains), blocks `{ }`, empty statement `;` |
| Comments | `// ...` and `/* ... */` |
| **Not supported** | functions (including `main`), arrays, pointers, strings and chars, `while`, `do`, `switch`, `break`, `return`, `&&`, `\|\|`, `!`, preprocessor directives, other types |

**Deliberate SecureC restrictions (differences from standard C):**

* A `float` value cannot be stored in an `int` variable (SEM-03). C would silently convert it.
* `if` and `for` conditions must be relational, such as `if (x != 0)` instead of `if (x)` (SEM-06).
* Integer constants must fit in 32 bits, octal is not supported, and floats need digits on both sides of the point.

## Project structure

```
SecureC/
├── main.py                  entry point: GUI (no arguments) or command line
├── compiler/
│   ├── tokens.py            token categories, keyword tables, Token
│   ├── lexer.py             Phase 1: scanner + preliminary identifier table
│   ├── parser.py            Phase 2: CFG + recursive-descent parser -> concrete parse tree
│   ├── ast_nodes.py         AST classes + parse-tree -> AST builder
│   ├── symbol_table.py      scoped symbol table
│   ├── semantic.py          Phase 3: scopes, type checking, semantic errors
│   ├── static_analysis.py          SecureC extension: static analysis (SA001-SA003)
│   ├── tac_generator.py     Bonus Phase 4: three-address code
│   ├── optimizer.py         Bonus Phase 5: constant folding, constant propagation
│   ├── pipeline.py          runs the phases in order and records each phase's status
│   ├── diagnostics.py       diagnostic record
│   └── report.py            plain-text report used by the CLI and saved outputs
├── gui/                     Tkinter interface (app.py, editor.py, theme.py)
├── examples/                valid, lexical_errors, syntax_errors, semantic_errors, static_analysis, optimization
├── tests/                   unittest suite, documented test cases, output generator
├── outputs/                 full simulator report for every documented test case
└── docs/                    grammar, static analysis rules, test results, report, slides, guides
```

## Pipeline

```
source → Lexer → tokens → Parser → parse tree → AST builder → Semantic analyser → decorated AST + symbol table
                                                                       │
                          ┌────────────────────────────────────────────┤ (only if the program is valid)
                          ▼                                            ▼
                Static analyser (findings)              TAC generator → Optimizer
```

A phase runs only if every earlier compiler phase passed. Static analysis findings never block
TAC generation, but the verdict then says **"ACCEPTED by the compiler, but with N static analysis finding(s)"**.

## Acknowledgements

* Course lectures CS321/CCS3202 (Lectures 1 to 6 on language representation, compilers, LL parsing, left recursion and left factoring).
* CWE definitions from MITRE (cwe.mitre.org): CWE-369, CWE-457, CWE-835.
* No external compiler or parsing libraries are used. The document build scripts in `docs/build/` (not needed to run SecureC) use pandoc, LibreOffice, python-docx, python-pptx and matplotlib.
