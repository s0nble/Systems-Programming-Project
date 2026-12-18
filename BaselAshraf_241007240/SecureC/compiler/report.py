"""report.py - plain-text rendering of every phase (used by the CLI, the GUI and saved outputs)."""

from .parser import GRAMMAR
from .tac_generator import tac_text

BAR = "=" * 78


def section(title):
    return f"\n{BAR}\n  {title}\n{BAR}"


def source_listing(r):
    return "\n".join(f"{i:>3} | {ln}" for i, ln in enumerate(r.source.splitlines() or [""], 1))


def tokens_text(r):
    hdr = f"{'#':>4}  {'Line':>4} {'Col':>4}  {'Token type':<12} Lexeme"
    rows = [hdr, "-" * 50]
    for i, t in enumerate(r.tokens, 1):
        rows.append(f"{i:>4}  {t.line:>4} {t.col:>4}  {t.type:<12} {t.lexeme}")
    return "\n".join(rows)


def identifiers_text(r):
    hdr = f"{'#':>3}  {'Identifier':<16} {'First seen':<11} {'Count':>5}  Lines"
    rows = [hdr, "-" * 60]
    for e in r.identifiers.rows():
        rows.append(f"{e.index:>3}  {e.name:<16} {f'{e.first_line}:{e.first_col}':<11} {e.count:>5}  "
                    + ", ".join(map(str, e.lines)))
    return "\n".join(rows)


def symbol_table_text(r):
    hdr = (f"{'#':>3}  {'Name':<12} {'Type':<6} {'Scope':<20} {'Lvl':>3} {'Line':>4} {'Col':>4} "
           f"{'Init@decl':<9} {'Reads':>5} {'Writes':>6}")
    rows = [hdr, "-" * len(hdr)]
    for i, row in enumerate(r.semantic.table.rows(), 1):
        name, typ, scope, lvl, line, col, init, reads, writes = row
        rows.append(f"{i:>3}  {name:<12} {typ:<6} {scope:<20} {lvl:>3} {line:>4} {col:>4} "
                    f"{init:<9} {reads:>5} {writes:>6}")
    return "\n".join(rows)


def diags_text(lst, none="none"):
    return "\n".join(str(d) for d in lst) if lst else none


def analysis_text(r):
    s = r.analysis
    if s is None:
        return "Not run (the program was rejected by the compiler)."
    if not s.findings:
        return "No static analysis findings. (This means none of the three SecureC rules fired; it is not a proof of safety.)"
    c = s.count_by_severity()
    head = f"{len(s.findings)} finding(s): High={c['High']}  Medium={c['Medium']}"
    return head + "\n\n" + "\n\n".join(str(f) for f in s.findings)


def optimization_text(r):
    o = r.optimization
    if o is None:
        return "Not run."
    out = [f"Instructions: {len(o.original)} before, {len(o.optimized)} after", ""]
    counts = o.counts()
    out.append("Transformations applied: " + (", ".join(f"{k}={v}" for k, v in counts.items()) or "none")
               + f"  (total {len(o.transformations)})")
    out += [str(t) for t in o.transformations]
    if o.skipped:
        out += ["", "Deliberately NOT optimised (unsafe):"] + o.skipped
    out += ["", "--- Optimized TAC ---", tac_text(o.optimized)]
    return "\n".join(out)


def full_report(r, show_tree=True, show_lmd=False):
    out = [section(f"SecureC analysis of {r.filename}"), source_listing(r)]
    out.append("\nPhase status: " + "  |  ".join(f"{k}: {v}" for k, v in r.status.items()))

    out.append(section("PHASE 1 - LEXICAL ANALYSIS"))
    out.append(tokens_text(r))
    out.append("\nPreliminary identifier table (types and scopes are resolved in Phase 3):")
    out.append(identifiers_text(r))
    out.append("\nLexical errors:\n" + diags_text(r.lex_errors))

    out.append(section("PHASE 2 - SYNTAX ANALYSIS (recursive descent, parse-tree construction)"))
    if r.parse is None:
        out.append("Not run because of lexical errors.")
    else:
        if r.parse.ok:
            out.append(f"Result: the token stream is SYNTACTICALLY LEGAL ({r.parse.node_count()} parse-tree nodes)")
            if show_tree:
                out.append("\nConcrete parse tree:\n" + r.parse.tree_text())
            if show_lmd:
                out.append("\nLeft-most derivation read from the parse tree:\n" +
                           "\n".join(("   " if i == 0 else "=> ") + f for i, f in enumerate(r.parse.leftmost_derivation())))
        else:
            out.append("Result: the token stream is SYNTACTICALLY ILLEGAL")
        out.append("\nSyntax errors:\n" + diags_text(r.parse.errors))

    out.append(section("PHASE 3 - SEMANTIC ANALYSIS"))
    if r.semantic is None:
        out.append("Not run because the program is not syntactically legal.")
    else:
        out.append("Symbol table:\n" + symbol_table_text(r))
        out.append("\nScopes: " + ", ".join(f"{n} (level {l}, parent {p})" for n, l, p in r.semantic.table.all_scopes))
        out.append("\nSemantic errors:\n" + diags_text(r.semantic.errors))
        out.append("\nSemantic warnings:\n" + diags_text(r.semantic.warnings))

    out.append(section("STATIC ANALYSIS (SecureC extension, static - the program is never executed)"))
    out.append(analysis_text(r))

    out.append(section("BONUS PHASE 4 - THREE-ADDRESS CODE"))
    out.append(tac_text(r.tac) if r.tac is not None else "Not generated (TAC is produced only for programs the compiler accepts).")

    out.append(section("BONUS PHASE 5 - OPTIMIZATION"))
    out.append(optimization_text(r) if r.optimization is not None else "Not run.")

    out.append(section("VERDICT"))
    out.append(r.verdict)
    return "\n".join(out) + "\n"


def grammar_text():
    return "Start symbol: Program\n\n" + GRAMMAR
