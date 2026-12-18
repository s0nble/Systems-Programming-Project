#!/usr/bin/env python3
"""
SecureC - Compiler Simulator & Static Code Analyzer
"Valid code is not necessarily safe code."

    python main.py                      open the graphical interface
    python main.py program.c            analyse a file and print the full report
    python main.py program.c --lmd      also print the left-most derivation
    python main.py program.c -o out.txt also save the report
    python main.py --grammar            print the CFG
"""

import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from compiler import pipeline, report            # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser(description="SecureC compiler simulator and static analyzer")
    ap.add_argument("file", nargs="?", help="C source file to analyse (omit to open the GUI)")
    ap.add_argument("-o", "--output", help="also write the report to this file")
    ap.add_argument("--no-tree", action="store_true", help="do not print the parse tree")
    ap.add_argument("--lmd", action="store_true", help="print the left-most derivation")
    ap.add_argument("--grammar", action="store_true", help="print the context-free grammar")
    a = ap.parse_args(argv)

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    if a.grammar:
        print(report.grammar_text())
        return 0
    if not a.file:
        from gui.app import launch
        launch()
        return 0

    r = pipeline.run_file(a.file)
    text = report.full_report(r, show_tree=not a.no_tree, show_lmd=a.lmd)
    print(text)
    if a.output:
        with open(a.output, "w", encoding="utf-8") as f:
            f.write(text)
    return 0 if r.compiler_accepted else 1


if __name__ == "__main__":
    sys.exit(main())
