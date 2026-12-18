"""editor.py - source-code editor with line numbers, syntax highlighting and line marking."""

import re
import tkinter as tk
from tkinter import ttk

from . import theme

KEYWORDS = r"\b(for|if|else)\b"
TYPES = r"\b(int|float)\b"
NUMBERS = r"\b\d+(\.\d+)?\b"
OPERATORS = r"[+\-*/%=<>!]=?|\+\+|--"


class CodeEditor(ttk.Frame):
    def __init__(self, master, on_change=None):
        super().__init__(master, style="Panel.TFrame")
        self.on_change = on_change
        self.numbers = tk.Canvas(self, width=48, bg=theme.PANEL, highlightthickness=0, borderwidth=0)
        self.gutter_line = tk.Frame(self, bg=theme.BORDER, width=1)
        self.text = theme.text_widget(self, undo=True, wrap="none", padx=10)
        self.vbar = ttk.Scrollbar(self, orient="vertical", command=self._yview)
        self.hbar = ttk.Scrollbar(self, orient="horizontal", command=self.text.xview)
        self.text.configure(yscrollcommand=self._on_scroll, xscrollcommand=self.hbar.set, tabs=("1c",))

        self.numbers.grid(row=0, column=0, sticky="ns")
        self.gutter_line.grid(row=0, column=1, sticky="ns")
        self.text.grid(row=0, column=2, sticky="nsew")
        self.vbar.grid(row=0, column=3, sticky="ns")
        self.hbar.grid(row=1, column=2, sticky="ew")
        self.rowconfigure(0, weight=1)
        self.columnconfigure(2, weight=1)

        self.text.tag_configure("keyword", foreground=theme.SYN_KEYWORD)
        self.text.tag_configure("type", foreground=theme.SYN_TYPE)
        self.text.tag_configure("number", foreground=theme.SYN_NUMBER)
        self.text.tag_configure("operator", foreground=theme.SYN_OPERATOR)
        self.text.tag_configure("comment", foreground=theme.SYN_COMMENT)
        self.text.tag_configure("current_line", background=theme.LINE_CURRENT)
        self.text.tag_configure("error_line", background=theme.LINE_ERROR)
        self.text.tag_configure("finding_line", background=theme.LINE_FINDING)
        self.text.tag_configure("warning_line", background=theme.LINE_WARNING)
        self.text.tag_configure("focus_line", background=theme.LINE_FOCUS)
        self.text.tag_lower("current_line")
        self.text.tag_raise("finding_line", "warning_line")
        self.text.tag_raise("sel")

        self.text.bind("<<Modified>>", self._modified)
        self.text.bind("<Configure>", lambda e: self.redraw_numbers())
        for seq in ("<KeyRelease>", "<ButtonRelease-1>", "<FocusIn>"):
            self.text.bind(seq, lambda e: self._track_cursor(), add="+")
        self._pending = None

    # ------------------------------------------------------------ content
    def get(self):
        return self.text.get("1.0", "end-1c")

    def set(self, content):
        self.text.delete("1.0", "end")
        self.text.insert("1.0", content)
        self.text.edit_reset()
        self.highlight()
        self.redraw_numbers()

    # ------------------------------------------------------------ scrolling / numbers
    def _yview(self, *args):
        self.text.yview(*args)
        self.redraw_numbers()

    def _on_scroll(self, first, last):
        self.vbar.set(first, last)
        self.redraw_numbers()

    def _track_cursor(self):
        self.text.tag_remove("current_line", "1.0", "end")
        self.text.tag_add("current_line", "insert linestart", "insert lineend+1c")
        self.redraw_numbers()

    def redraw_numbers(self):
        self.numbers.delete("all")
        current = self.text.index("insert").split(".")[0]
        index = self.text.index("@0,0")
        while True:
            info = self.text.dlineinfo(index)
            if info is None:
                break
            y = info[1]
            line = index.split(".")[0]
            self.numbers.create_text(38, y + 1, anchor="ne", text=line, font=theme.MONO,
                                     fill=theme.TEXT if line == current else theme.SUBTLE)
            nxt = self.text.index(f"{index}+1line")
            if nxt == index:
                break
            index = nxt

    def _modified(self, _event=None):
        if self.text.edit_modified():
            self.text.edit_modified(False)
            if self._pending is not None:
                self.after_cancel(self._pending)
            self._pending = self.after(150, self._after_edit)

    def _after_edit(self):
        self._pending = None
        self.highlight()
        self.redraw_numbers()
        if self.on_change:
            self.on_change()

    # ------------------------------------------------------------ highlighting
    def highlight(self):
        src = self.get()
        for tag in ("keyword", "type", "number", "operator", "comment"):
            self.text.tag_remove(tag, "1.0", "end")
        for tag, pattern in (("operator", OPERATORS), ("number", NUMBERS),
                             ("type", TYPES), ("keyword", KEYWORDS)):
            for m in re.finditer(pattern, src):
                self.text.tag_add(tag, f"1.0+{m.start()}c", f"1.0+{m.end()}c")
        for m in re.finditer(r"//[^\n]*|/\*.*?(\*/|$)", src, re.S):
            for tag in ("keyword", "type", "number", "operator"):
                self.text.tag_remove(tag, f"1.0+{m.start()}c", f"1.0+{m.end()}c")
            self.text.tag_add("comment", f"1.0+{m.start()}c", f"1.0+{m.end()}c")

    # ------------------------------------------------------------ line marking
    def clear_marks(self):
        for tag in ("error_line", "warning_line", "finding_line", "focus_line"):
            self.text.tag_remove(tag, "1.0", "end")

    def mark_line(self, line, tag):
        self.text.tag_add(tag, f"{line}.0", f"{line}.0 lineend+1c")

    def goto(self, line, col=1):
        self.text.tag_remove("focus_line", "1.0", "end")
        self.mark_line(line, "focus_line")
        pos = f"{line}.{max(col - 1, 0)}"
        self.text.mark_set("insert", pos)
        self.text.see(pos)
        self.text.focus_set()
        self.redraw_numbers()
