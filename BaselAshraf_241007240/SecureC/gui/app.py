"""
app.py - SecureC desktop interface (Tkinter, standard library only).

Layout
  header      title + tagline
  toolbar     Open, Save, Examples, Run Analysis (F5), Clear, Grammar
  left        source editor (line numbers, highlighting, error/finding marks)
  right       phase dashboard + verdict banner + 7 analysis tabs
  status bar  last action

The GUI only displays results: all analysis is done by compiler/pipeline.py,
the same engine the command line and the automated tests use.
"""

import os
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from compiler import pipeline
from compiler.ast_nodes import ast_text
from compiler.parser import GRAMMAR, EPS
from compiler.static_analysis import SEVERITY_ORDER
from compiler.semantic import SEMANTIC_RULES
from compiler.tac_generator import tac_text

from . import theme
from .editor import CodeEditor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXAMPLES = os.path.join(ROOT, "examples")
CATEGORY_TITLES = [
    ("valid", "Valid programs"),
    ("static_analysis", "Valid but unsafe (static analysis)"),
    ("optimization", "Optimization"),
    ("lexical_errors", "Lexical errors"),
    ("syntax_errors", "Syntax errors"),
    ("semantic_errors", "Semantic errors"),
]

WELCOME = """// Welcome to SecureC - valid code is not necessarily safe code.
// Load a program from Examples, or type your own, then press Run Analysis (F5).
int total = 0;
int divisor = 0;
for (int i = 0; i < 10; i++) {
    total = total + i * 2;
}
int average = total / divisor;
"""


NAV = [  # (tab index, title, phase whose state colours the dot)
    (0, "Tokens", "Lexical"),
    (1, "Symbol Table", "Semantic"),
    (2, "Parse Tree", "Syntax"),
    (3, "Diagnostics", None),
    (4, "Static Analysis", "Static Analysis"),
    (5, "Three-Address Code", "TAC"),
    (6, "Optimization", "Optimization"),
]


class SecureCApp:
    def __init__(self, root):
        self.root = root
        self.path = None
        self.result = None
        root.title("SecureC - Compiler Simulator & Static Analyzer")
        root.geometry("1360x740")
        root.minsize(1100, 620)
        self._build_ui()

        root.bind("<F5>", lambda e: self.run())
        root.bind("<Control-r>", lambda e: self.run())
        root.bind("<Control-o>", lambda e: self.open_file())
        root.bind("<Control-s>", lambda e: self.save_file())

        self.editor.set(WELCOME)
        self.reset_results()
        self.status("Ready. Press F5 or Run Analysis.")

    def _build_ui(self):
        theme.apply(self.root)
        self._build_sidebar()
        main = ttk.Frame(self.root, style="App.TFrame")
        main.pack(side="left", fill="both", expand=True)
        self._build_header(main)
        self._build_statusbar(main)      # packed before the body so it always keeps its space
        self._build_dashboard(main)
        self._build_body(main)

    def toggle_theme(self):
        """Rebuild the whole interface in the other palette, keeping the code and the results."""
        src, path, result = self.editor.get(), self.path, self.result
        tab = self.tabs.index("current")
        theme.set_mode("dark" if theme.MODE == "light" else "light")
        for w in self.root.winfo_children():
            w.destroy()
        self._build_ui()
        self.editor.set(src)
        self.path = path
        self.file_label.configure(text=os.path.basename(path) if path else "(unsaved)")
        self.reset_results()
        if result is not None:
            self.show(result)
        self.select_tab(tab)
        self.status(f"Switched to {theme.MODE} mode.")

    # ================================================================== layout
    def _build_sidebar(self):
        side = tk.Frame(self.root, bg=theme.SB_BG, width=230)
        side.pack(side="left", fill="y")
        side.pack_propagate(False)
        brand = tk.Frame(side, bg=theme.SB_BG)
        brand.pack(fill="x", padx=16, pady=(18, 22))
        theme.logo(brand, bg=theme.SB_BG).pack(side="left")
        names = tk.Frame(brand, bg=theme.SB_BG)
        names.pack(side="left", padx=(10, 0))
        tk.Label(names, text="SecureC", bg=theme.SB_BG, fg="#ffffff", font=theme.TITLE).pack(anchor="w")
        tk.Label(names, text="Compiler · Analysis", bg=theme.SB_BG, fg=theme.SB_MUTED,
                 font=theme.UI_SMALL).pack(anchor="w")

        tk.Label(side, text="ANALYSIS", bg=theme.SB_BG, fg=theme.SB_MUTED, font=theme.UI_TINY
                 ).pack(anchor="w", padx=18, pady=(0, 6))
        self.nav = []
        for idx, title, _phase in NAV:
            item = theme.NavItem(side, idx + 1, title, command=lambda k=idx: self.select_tab(k))
            item.pack(fill="x", padx=8, pady=1)
            self.nav.append(item)

        bottom = tk.Frame(side, bg=theme.SB_BG)
        bottom.pack(side="bottom", fill="x", padx=16, pady=16)
        for text, cmd in (("☾  Dark mode" if theme.MODE == "light" else "☀  Light mode", self.toggle_theme),
                          ("§  Grammar & rules", self.show_grammar)):
            b = tk.Label(bottom, text=text, bg=theme.SB_BG, fg=theme.SB_TEXT, font=theme.UI, anchor="w",
                         padx=8, pady=6, cursor="hand2")
            b.pack(fill="x", side="top")
            b.bind("<Button-1>", lambda e, c=cmd: c())
            b.bind("<Enter>", lambda e, w=b: w.configure(bg=theme.SB_HOVER))
            b.bind("<Leave>", lambda e, w=b: w.configure(bg=theme.SB_BG))
        tk.Label(bottom, text="Valid code is not necessarily\nsafe code.", bg=theme.SB_BG, fg=theme.SB_ACCENT,
                 font=theme.UI_SMALL, justify="left", wraplength=180).pack(anchor="w", padx=8, pady=(12, 0))
        tk.Frame(side, bg=theme.SB_BORDER, height=1).pack(side="bottom", fill="x", padx=16)

    def _build_header(self, parent):
        bar = ttk.Frame(parent, style="App.TFrame", padding=(20, 14, 20, 10))
        bar.pack(fill="x")
        crumbs = ttk.Frame(bar, style="App.TFrame")
        crumbs.pack(side="left")
        ttk.Label(crumbs, text="Workspace", style="AppMuted.TLabel").pack(anchor="w")
        self.file_label = tk.Label(crumbs, text="(unsaved)", bg=theme.BG, fg=theme.TEXT, font=theme.TITLE)
        self.file_label.pack(anchor="w")
        self._build_toolbar(bar)

    def _build_toolbar(self, bar):
        ttk.Button(bar, text="▶  Run Analysis", style="Accent.TButton", command=self.run).pack(side="right")
        tk.Label(bar, text="F5", bg=theme.BG, fg=theme.SUBTLE, font=theme.UI_SMALL).pack(side="right", padx=(0, 8))
        tk.Frame(bar, bg=theme.BORDER, width=1, height=26).pack(side="right", padx=(12, 10))
        ttk.Button(bar, text="Clear", style="Bar.TButton", command=self.clear).pack(side="right")

        examples = ttk.Menubutton(bar, text="Examples")
        menu = tk.Menu(examples, tearoff=False, bg=theme.PANEL, fg=theme.TEXT, font=theme.UI,
                       activebackground=theme.SELECT, activeforeground=theme.SELECT_FG, borderwidth=0)
        for folder, title in CATEGORY_TITLES:
            sub = tk.Menu(menu, tearoff=False, bg=theme.PANEL, fg=theme.TEXT, font=theme.UI,
                          activebackground=theme.SELECT, activeforeground=theme.SELECT_FG, borderwidth=0)
            d = os.path.join(EXAMPLES, folder)
            files = sorted(f for f in os.listdir(d) if f.endswith(".c")) if os.path.isdir(d) else []
            for f in files:
                sub.add_command(label=f, command=lambda p=os.path.join(d, f): self.load(p))
            menu.add_cascade(label=title, menu=sub)
        examples["menu"] = menu
        examples.pack(side="right", padx=(0, 2))
        ttk.Button(bar, text="Save", style="Bar.TButton", command=self.save_file).pack(side="right", padx=(0, 2))
        ttk.Button(bar, text="Open", style="Bar.TButton", command=self.open_file).pack(side="right", padx=(0, 2))

    def _build_dashboard(self, parent):
        wrap = ttk.Frame(parent, style="App.TFrame", padding=(20, 0, 20, 0))
        wrap.pack(fill="x")
        box = theme.card(wrap)
        box.pack(fill="x")
        names = {"Lexical": "Lexical", "Syntax": "Syntax", "Semantic": "Semantic",
                 "Static Analysis": "Static Analysis", "TAC": "TAC", "Optimization": "Optimize"}
        inner = tk.Frame(box, bg=theme.PANEL)
        inner.pack(fill="x", padx=18, pady=(12, 10))
        tk.Label(inner, text="PIPELINE", bg=theme.PANEL, fg=theme.SUBTLE, font=theme.UI_TINY
                 ).pack(side="left", anchor="n", padx=(0, 18), pady=(8, 0))
        self.stepper = theme.Stepper(inner, pipeline.PHASES, names)
        self.stepper.pack(side="left", fill="x", expand=True)

        self.verdict_box = tk.Frame(box, bg=theme.PANEL_2)
        self.verdict_box.pack(fill="x")
        self.verdict_stripe = tk.Frame(self.verdict_box, bg=theme.GREY, width=4)
        self.verdict_stripe.pack(side="left", fill="y")
        self.verdict = tk.Label(self.verdict_box, text="", bg=theme.PANEL_2, fg=theme.TEXT, font=theme.UI_BOLD,
                                anchor="w", padx=14, pady=8)
        self.verdict.pack(side="left", fill="x", expand=True)

    def _set_verdict(self, text, color):
        icon = {theme.GREEN: "✓", theme.RED: "✕", theme.AMBER: "!"}.get(color, "•")
        bg = theme.TINT.get(color, theme.PANEL_2)
        self.verdict.configure(text=f"{icon}   {text}", fg=color, bg=bg)
        self.verdict_box.configure(bg=bg)
        self.verdict_stripe.configure(bg=color)

    def _build_body(self, parent):
        paned = ttk.PanedWindow(parent, orient="horizontal")
        paned.pack(fill="both", expand=True, padx=20, pady=(12, 12))

        left = theme.card(paned)
        head = tk.Frame(left, bg=theme.PANEL)
        head.pack(fill="x", padx=14, pady=(9, 8))
        for color in ("#ff5f57", "#febc2e", "#28c840"):
            tk.Label(head, text="●", bg=theme.PANEL, fg=color, font=theme.UI_SMALL).pack(side="left", padx=(0, 2))
        tk.Label(head, text="source.c", bg=theme.PANEL, fg=theme.MUTED, font=theme.UI_SMALL
                 ).pack(side="left", padx=(10, 0))
        tk.Label(head, text=" C subset ", bg=theme.ACCENT_SOFT, fg=theme.ACCENT, font=theme.UI_TINY).pack(side="right")
        tk.Frame(left, bg=theme.BORDER, height=1).pack(fill="x")
        self.editor = CodeEditor(left)
        self.editor.pack(fill="both", expand=True)
        paned.add(left, weight=2)

        right = theme.card(paned)
        paned.add(right, weight=3)
        rhead = tk.Frame(right, bg=theme.PANEL)
        rhead.pack(fill="x", padx=16, pady=(10, 8))
        self.view_title = tk.Label(rhead, text="", bg=theme.PANEL, fg=theme.TEXT, font=theme.UI_BOLD)
        self.view_title.pack(side="left")
        self.view_hint = tk.Label(rhead, text="", bg=theme.PANEL, fg=theme.SUBTLE, font=theme.UI_SMALL)
        self.view_hint.pack(side="right")
        tk.Frame(right, bg=theme.BORDER, height=1).pack(fill="x")
        self.tabs = ttk.Notebook(right, style="Flat.TNotebook")
        self.tabs.pack(fill="both", expand=True)
        self.tabs.bind("<<NotebookTabChanged>>", lambda e: self._sync_nav(), add="+")
        self._tab_tokens()
        self._tab_symbols()
        self._tab_tree()
        self._tab_diagnostics()
        self._tab_analysis()
        self._tab_tac()
        self._tab_optimization()
        self._sync_nav()
        # info lines wrap to whatever width the results card has
        for lbl in (self.token_summary, self.tree_info, self.diag_summary, self.tac_info, self.opt_info,
                    self.opt_skipped):
            lbl.pack_configure(fill="x")
            lbl.bind("<Configure>", lambda e: e.widget.configure(wraplength=max(200, e.width - 8)))
        def split():
            paned.sashpos(0, int(paned.winfo_width() * 0.38))
            self.root.after(60, self.fit_tree)
        self.root.after(80, split)

    def select_tab(self, index):
        self.tabs.select(index)
        self._sync_nav()

    def _sync_nav(self):
        try:
            cur = self.tabs.index("current")
        except tk.TclError:
            return
        hints = ["Phase 1 · scanner", "Phase 1 + 3 · scopes", "Phase 2 · parser", "Phases 1-3 · errors",
                 "Static analysis · SA001-003", "Bonus · intermediate code", "Bonus · optimizer"]
        for k, item in enumerate(self.nav):
            item.select(k == cur)
        self.view_title.configure(text=NAV[cur][1])
        self.view_hint.configure(text=hints[cur])

    def _update_nav(self, r):
        diag_errs = len([d for d in r.lex_errors if d.severity == "error"]) \
            + (len(r.parse.errors) if r.parse else 0) \
            + (len([d for d in r.semantic.errors]) if r.semantic else 0)
        badges = [str(len(r.tokens)),
                  str(len(r.semantic.table.rows())) if r.semantic else "",
                  str(r.parse.node_count()) if r.parse and r.parse.ok else "",
                  str(diag_errs) if diag_errs else "",
                  str(len(r.analysis.findings)) if r.analysis else "",
                  str(len(r.tac)) if r.tac is not None else "",
                  str(len(r.optimization.optimized)) if r.tac is not None else ""]
        for (idx, _t, phase), item, badge in zip(NAV, self.nav, badges):
            if phase is None:
                states = [r.status[p] for p in ("Lexical", "Syntax", "Semantic")]
                state = "failed" if "failed" in states else ("warning" if "warning" in states else "passed")
            else:
                state = r.status[phase]
            item.set_state(None if state == "not run" else theme.STATUS_COLORS[state], badge)

    def _build_statusbar(self, parent):
        self.status_var = tk.StringVar()
        bar = tk.Frame(parent, bg=theme.BG)
        bar.pack(fill="x", side="bottom")
        tk.Frame(bar, bg=theme.BORDER, height=1).pack(fill="x", side="top")
        tk.Label(bar, text="●", bg=theme.BG, fg=theme.GREEN, font=theme.UI_TINY).pack(side="left", padx=(20, 6))
        tk.Label(bar, textvariable=self.status_var, bg=theme.BG, fg=theme.MUTED,
                 anchor="w", pady=5, font=theme.UI_SMALL).pack(side="left", fill="x", expand=True)
        tk.Label(bar, text=f"{theme.MODE.capitalize()} mode   ·   F5 run   ·   Ctrl+O open   ·   Ctrl+S save",
                 bg=theme.BG, fg=theme.SUBTLE, font=theme.UI_SMALL).pack(side="right", padx=20)

    # ------------------------------------------------------------------ helpers
    def _tree(self, parent, columns, widths, show="headings", height=None):
        frame = theme.card(parent)
        tree = ttk.Treeview(frame, columns=columns, show=show)
        if height:
            tree.configure(height=height)
        for c, w in zip(columns, widths):
            tree.heading(c, text=c, anchor="w")
            tree.column(c, width=w, minwidth=40, anchor="w", stretch=(w >= 200))
        vs = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
        hs = ttk.Scrollbar(frame, orient="horizontal", command=tree.xview)
        tree.configure(yscrollcommand=vs.set, xscrollcommand=hs.set)
        tree.grid(row=0, column=0, sticky="nsew")
        vs.grid(row=0, column=1, sticky="ns")
        hs.grid(row=1, column=0, sticky="ew")
        frame.rowconfigure(0, weight=1)
        frame.columnconfigure(0, weight=1)
        return frame, tree

    def _text_tab(self, parent):
        frame = theme.card(parent)
        txt = theme.text_widget(frame, state="disabled")
        vs = ttk.Scrollbar(frame, orient="vertical", command=txt.yview)
        hs = ttk.Scrollbar(frame, orient="horizontal", command=txt.xview)
        txt.configure(yscrollcommand=vs.set, xscrollcommand=hs.set)
        txt.grid(row=0, column=0, sticky="nsew")
        vs.grid(row=0, column=1, sticky="ns")
        hs.grid(row=1, column=0, sticky="ew")
        frame.rowconfigure(0, weight=1)
        frame.columnconfigure(0, weight=1)
        return frame, txt

    @staticmethod
    def _set_text(widget, content):
        widget.configure(state="normal")
        widget.delete("1.0", "end")
        widget.insert("1.0", content)
        widget.configure(state="disabled")

    @staticmethod
    def _clear_tree(tree):
        tree.delete(*tree.get_children())

    @staticmethod
    def _short(path):
        path = os.path.normpath(path)
        return os.path.relpath(path, ROOT) if path.startswith(ROOT + os.sep) else os.path.basename(path)

    def status(self, msg):
        self.status_var.set(msg)

    # ================================================================== tabs
    def _tab_tokens(self):
        tab = ttk.Frame(self.tabs, padding=(14, 12, 14, 12))
        self.tabs.add(tab, text="1  Tokens")
        self.token_summary = ttk.Label(tab, text="", style="Muted.TLabel", wraplength=820, justify="left")
        self.token_summary.pack(anchor="w", pady=(0, 4))
        frame, self.token_tree = self._tree(tab, ("#", "Line", "Col", "Token type", "Lexeme"), (50, 60, 60, 160, 260))
        frame.pack(fill="both", expand=True)
        self.token_tree.bind("<Double-1>", lambda e: self._goto_from(self.token_tree, 1, 2))

    def _tab_symbols(self):
        tab = ttk.Frame(self.tabs, padding=(14, 12, 14, 12))
        self.tabs.add(tab, text="2  Symbol Table")
        ttk.Label(tab, text="Symbol table - types and scopes resolved by semantic analysis",
                  style="Muted.TLabel").pack(anchor="w")
        cols = ("Name", "Type", "Scope", "Level", "Line", "Col", "Init at decl", "Reads", "Writes")
        frame, self.sym_tree = self._tree(tab, cols, (110, 60, 200, 50, 50, 50, 90, 55, 55), height=5)
        frame.pack(fill="both", expand=True, pady=(2, 8))
        self.sym_tree.bind("<Double-1>", lambda e: self._goto_from(self.sym_tree, 4, 5))
        ttk.Label(tab, text="Preliminary identifier table - built by the lexer (no types yet)",
                  style="Muted.TLabel").pack(anchor="w")
        frame2, self.id_tree = self._tree(tab, ("Identifier", "First seen", "Occurrences", "Lines"),
                                          (140, 90, 90, 300), height=6)
        frame2.pack(fill="both", expand=False, pady=(2, 0))

    def _tab_tree(self):
        tab = ttk.Frame(self.tabs, padding=(14, 12, 14, 12))
        self.tabs.add(tab, text="3  Parse Tree")
        bar = ttk.Frame(tab)
        bar.pack(fill="x", pady=(0, 8))
        self.view_btn = ttk.Button(bar, style="Panel.TButton", text="Show as list", command=self.toggle_tree_view)
        self.view_btn.pack(side="left")
        ttk.Button(bar, style="Panel.TButton", text="Whole program", command=lambda: self.show_statement(None)).pack(side="left", padx=(6, 0))
        ttk.Button(bar, style="Panel.TButton", text="Zoom −", width=7, command=lambda: self.zoom_tree(1 / 1.2)).pack(side="left", padx=(6, 0))
        ttk.Button(bar, style="Panel.TButton", text="Zoom +", width=7, command=lambda: self.zoom_tree(1.2)).pack(side="left", padx=(6, 0))
        ttk.Button(bar, style="Panel.TButton", text="Open in window", command=self.draw_parse_tree).pack(side="left", padx=(6, 0))
        ttk.Button(bar, style="Panel.TButton", text="AST", command=self.show_ast).pack(side="right")
        ttk.Button(bar, style="Panel.TButton", text="Left-most derivation", command=self.show_lmd).pack(side="right", padx=(0, 6))
        self.tree_info = ttk.Label(tab, text="", style="Muted.TLabel", wraplength=820, justify="left")
        self.tree_info.pack(anchor="w", pady=(0, 4))

        body = ttk.Frame(tab)
        body.pack(fill="both", expand=True)
        # left: one entry per top-level statement
        side = ttk.Frame(body)
        side.pack(side="left", fill="y", padx=(0, 10))
        ttk.Label(side, text="Statements", style="Muted.TLabel").pack(anchor="w")
        self.stmt_list = tk.Listbox(side, width=30, bg=theme.PANEL_2, fg=theme.TEXT, selectbackground=theme.SELECT,
                                    selectforeground=theme.SELECT_FG, highlightthickness=1,
                                    highlightbackground=theme.BORDER, highlightcolor=theme.ACCENT_DARK,
                                    borderwidth=0, relief="flat", activestyle="none", font=theme.MONO,
                                    exportselection=False)
        self.stmt_list.pack(fill="y", expand=True, pady=(4, 0))
        self.stmt_list.bind("<<ListboxSelect>>", self._stmt_selected)
        self._stmt_nodes = []

        # right: the diagram (default) or the indented list
        self.tree_area = ttk.Frame(body)
        self.tree_area.pack(side="left", fill="both", expand=True)
        self.diagram_frame = theme.card(self.tree_area)
        self.diagram = tk.Canvas(self.diagram_frame, bg=theme.PANEL, highlightthickness=0)
        dvs = ttk.Scrollbar(self.diagram_frame, orient="vertical", command=self.diagram.yview)
        dhs = ttk.Scrollbar(self.diagram_frame, orient="horizontal", command=self.diagram.xview)
        self.diagram.configure(yscrollcommand=dvs.set, xscrollcommand=dhs.set)
        self.diagram.grid(row=0, column=0, sticky="nsew")
        dvs.grid(row=0, column=1, sticky="ns")
        dhs.grid(row=1, column=0, sticky="ew")
        self.diagram_frame.rowconfigure(0, weight=1)
        self.diagram_frame.columnconfigure(0, weight=1)
        self.diagram.bind("<ButtonPress-1>", lambda e: self.diagram.scan_mark(e.x, e.y))
        self.diagram.bind("<B1-Motion>", lambda e: self.diagram.scan_dragto(e.x, e.y, gain=1))
        self.diagram.bind("<MouseWheel>", lambda e: self.diagram.yview_scroll(-1 if e.delta > 0 else 1, "units"))
        self.diagram.bind("<Shift-MouseWheel>", lambda e: self.diagram.xview_scroll(-1 if e.delta > 0 else 1, "units"))
        self.diagram.bind("<Configure>", lambda e: self.fit_tree())
        self._diagram_node = None
        self._zoom = 1.0

        self.list_frame, self.parse_tree = self._tree(self.tree_area, ("Source text it matches", "Line"), (330, 50),
                                                      show="tree headings")
        self.parse_tree.heading("#0", text="Grammar symbol (concrete parse tree)", anchor="w")
        self.parse_tree.column("#0", width=380, stretch=True)
        self.parse_tree.bind("<Double-1>", lambda e: self.draw_parse_tree())
        self._pt_nodes = {}
        self.parse_tree.tag_configure("terminal", foreground=theme.CYAN)
        self.parse_tree.tag_configure("epsilon", foreground=theme.GREY)
        self._list_view = False
        self.diagram_frame.pack(fill="both", expand=True)

    def toggle_tree_view(self):
        self._list_view = not self._list_view
        if self._list_view:
            self.diagram_frame.pack_forget()
            self.list_frame.pack(fill="both", expand=True)
            self.view_btn.configure(text="Show as diagram")
        else:
            self.list_frame.pack_forget()
            self.diagram_frame.pack(fill="both", expand=True)
            self.view_btn.configure(text="Show as list")

    def _stmt_selected(self, _event=None):
        sel = self.stmt_list.curselection()
        if sel and sel[0] < len(self._stmt_nodes):
            self.show_statement(self._stmt_nodes[sel[0]])

    def show_statement(self, node):
        r = self.result
        if not r or not r.parse or not r.parse.ok:
            return
        if node is None:
            node = r.parse.tree
            self.stmt_list.selection_clear(0, "end")
        self._diagram_node = node
        if self._list_view:
            self.toggle_tree_view()
        self.fit_tree()

    def fit_tree(self):
        """Choose the zoom that shows as much of the subtree as stays readable (65% to 100%)."""
        try:
            if self._diagram_node is None or self.diagram.winfo_width() <= 1:
                return                                  # tab not shown yet: <Configure> calls this again
            self.render_tree(self.diagram, self._diagram_node, 1.0)
            x0, y0, x1, y1 = self.diagram.bbox("all")
            fit = min(self.diagram.winfo_width() / (x1 - x0 + 60), self.diagram.winfo_height() / (y1 - y0 + 40))
        except (TypeError, ValueError):
            return
        self._zoom = min(1.0, max(0.65, fit))
        self.render_tree(self.diagram, self._diagram_node, self._zoom)

    def zoom_tree(self, factor):
        self._zoom = min(2.0, max(0.5, self._zoom * factor))
        if self._diagram_node is not None:
            self.render_tree(self.diagram, self._diagram_node, self._zoom)

    def _tab_diagnostics(self):
        tab = ttk.Frame(self.tabs, padding=(14, 12, 14, 12))
        self.tabs.add(tab, text="4  Compiler Diagnostics")
        self.diag_summary = ttk.Label(tab, text="", style="Muted.TLabel", wraplength=820, justify="left")
        self.diag_summary.pack(anchor="w", pady=(0, 4))
        cols = ("Code", "Category", "Line", "Col", "Message", "Subject")
        frame, self.diag_tree = self._tree(tab, cols, (65, 175, 45, 40, 370, 85), show="tree headings")
        self.diag_tree.heading("#0", text="Phase", anchor="w")
        self.diag_tree.column("#0", width=95, stretch=False)
        self.diag_tree.tag_configure("error", foreground=theme.RED)
        self.diag_tree.tag_configure("warning", foreground=theme.AMBER)
        self.diag_tree.tag_configure("ok", foreground=theme.GREEN)
        self.diag_tree.tag_configure("muted", foreground=theme.GREY)
        frame.pack(fill="both", expand=True)
        self.diag_tree.bind("<Double-1>", lambda e: self._goto_from(self.diag_tree, 2, 3))
        self.diag_tree.bind("<<TreeviewSelect>>", self._show_diag_message)
        ttk.Label(tab, text="Double-click a message to jump to its source line.", style="Muted.TLabel").pack(anchor="w", pady=(4, 0))

    def _show_diag_message(self, _event=None):
        """Long messages do not fit the column, so the selected one is also shown in the status bar."""
        for item in self.diag_tree.selection():
            values = self.diag_tree.item(item, "values")
            if len(values) >= 5 and values[4]:
                self.status(f"{values[0]}: {values[4]}")

    def _tab_analysis(self):
        tab = ttk.Frame(self.tabs, padding=(14, 12, 14, 12))
        self.tabs.add(tab, text="5  Static Analysis")
        counters = ttk.Frame(tab)
        counters.pack(fill="x", pady=(0, 10))
        self.sec_counts = {}
        for i, (key, color) in enumerate((("Total", theme.TEXT), ("High", theme.RED),
                                          ("Medium", theme.AMBER))):
            box = theme.card(counters, bg=theme.PANEL_2)
            box.grid(row=0, column=i, sticky="ew", padx=(0 if i == 0 else 8, 0))
            counters.columnconfigure(i, weight=1)
            tk.Frame(box, bg=color, width=3).pack(side="left", fill="y")
            lbl = tk.Label(box, text="-", bg=theme.PANEL_2, fg=color, font=theme.NUMBER)
            lbl.pack(side="left", padx=(12, 8), pady=6)
            tk.Label(box, text=key.upper() if key != "Total" else "TOTAL FINDINGS", bg=theme.PANEL_2,
                     fg=theme.MUTED, font=theme.UI_SMALL).pack(side="left")
            self.sec_counts[key] = lbl
        cols = ("Rule", "Title", "Severity", "Confidence", "Line", "Col", "Code")
        frame, self.sec_tree = self._tree(tab, cols, (70, 230, 70, 85, 50, 45, 260), height=5)
        for sev, color in theme.SEVERITY_COLORS.items():
            self.sec_tree.tag_configure(sev, foreground=color)
        frame.pack(fill="both", expand=False)
        self.sec_tree.bind("<<TreeviewSelect>>", self._show_finding)
        self.sec_tree.bind("<Double-1>", lambda e: self._goto_from(self.sec_tree, 4, 5))
        dframe, self.sec_detail = self._text_tab(tab)
        self.sec_detail.configure(wrap="word", font=theme.UI)
        self.sec_detail.tag_configure("h", foreground=theme.ACCENT, font=theme.UI_BOLD)
        dframe.pack(fill="both", expand=True, pady=(10, 0))

    def _tab_tac(self):
        tab = ttk.Frame(self.tabs, padding=(14, 12, 14, 12))
        self.tabs.add(tab, text="6  Three-Address Code")
        self.tac_info = ttk.Label(tab, text="", style="Muted.TLabel", wraplength=820, justify="left")
        self.tac_info.pack(anchor="w", pady=(0, 4))
        frame, self.tac_text = self._text_tab(tab)
        frame.pack(fill="both", expand=True)

    def _tab_optimization(self):
        tab = ttk.Frame(self.tabs, padding=(14, 12, 14, 12))
        self.tabs.add(tab, text="7  Optimization")
        self.opt_info = ttk.Label(tab, text="", style="Muted.TLabel", wraplength=820, justify="left")
        self.opt_info.pack(anchor="w", pady=(0, 4))
        # bottom widgets are packed first so they keep their space when the window is small
        self.opt_skipped = ttk.Label(tab, text="", style="Muted.TLabel", wraplength=820, justify="left")
        self.opt_skipped.pack(side="bottom", anchor="w", pady=(4, 0))
        cols = ("Technique", "Before", "After", "Why")
        frame, self.opt_tree = self._tree(tab, cols, (240, 150, 150, 330), height=5)
        frame.pack(side="bottom", fill="x", pady=(6, 0))
        ttk.Label(tab, text="Transformations applied (in order)", style="Muted.TLabel").pack(side="bottom", anchor="w", pady=(6, 0))
        pair = ttk.Frame(tab)
        pair.pack(fill="both", expand=True)
        pair.columnconfigure(0, weight=1)
        pair.columnconfigure(1, weight=1)
        pair.rowconfigure(1, weight=1)
        ttk.Label(pair, text="Original TAC", style="Muted.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(pair, text="Optimized TAC", style="Muted.TLabel").grid(row=0, column=1, sticky="w", padx=(6, 0))
        f1, self.opt_before = self._text_tab(pair)
        f2, self.opt_after = self._text_tab(pair)
        self.opt_before.configure(height=8)
        self.opt_after.configure(height=8)
        f1.grid(row=1, column=0, sticky="nsew")
        f2.grid(row=1, column=1, sticky="nsew", padx=(6, 0))

    # ================================================================== actions
    def open_file(self):
        path = filedialog.askopenfilename(title="Open C source", initialdir=EXAMPLES,
                                          filetypes=[("C source", "*.c"), ("All files", "*.*")])
        if path:
            self.load(path)

    def load(self, path):
        try:
            with open(path, encoding="utf-8") as f:
                content = f.read()
        except OSError as e:
            messagebox.showerror("SecureC", f"Could not open file:\n{e}")
            return
        self.path = path
        self.editor.set(content)
        self.file_label.configure(text=os.path.basename(path))
        self.reset_results()
        self.status(f"Loaded {os.path.basename(path)}. Press F5 to analyse.")

    def save_file(self):
        path = self.path or filedialog.asksaveasfilename(defaultextension=".c", initialdir=EXAMPLES,
                                                         filetypes=[("C source", "*.c")])
        if not path:
            return
        with open(path, "w", encoding="utf-8") as f:
            f.write(self.editor.get())
        self.path = path
        self.file_label.configure(text=os.path.basename(path))
        self.status(f"Saved {path}")

    def clear(self):
        self.editor.set("")
        self.path = None
        self.file_label.configure(text="(unsaved)")
        self.reset_results()
        self.status("Editor cleared.")

    def run(self):
        src = self.editor.get()
        name = os.path.basename(self.path) if self.path else "<editor>"
        self.result = r = pipeline.run(src, name)
        self.show(r)
        self.status(f"Analysed {name}: {r.verdict}")

    # ================================================================== display
    def reset_results(self):
        self.result = None
        self.editor.clear_marks()
        for phase in pipeline.PHASES:
            self._pill(phase, pipeline.NOT_RUN)
        self._set_verdict("No analysis yet - press Run Analysis (F5).", theme.GREY)
        for item in self.nav:
            item.set_state(None, "")
        for tree in (self.token_tree, self.sym_tree, self.id_tree, self.parse_tree,
                     self.diag_tree, self.sec_tree, self.opt_tree):
            self._clear_tree(tree)
        for w in (self.tac_text, self.opt_before, self.opt_after, self.sec_detail):
            self._set_text(w, "")
        for lbl in (self.token_summary, self.tree_info, self.diag_summary, self.tac_info, self.opt_info, self.opt_skipped):
            lbl.configure(text="")
        for lbl in self.sec_counts.values():
            lbl.configure(text="-")
        self.stmt_list.delete(0, "end")
        self._stmt_nodes = []
        self._diagram_node = None
        self.diagram.delete("all")
        self.diagram.configure(scrollregion=(0, 0, 1, 1))

    def _pill(self, phase, state):
        self.stepper.set(phase, state)

    def show(self, r):
        self.reset_results()
        self.result = r
        for phase in pipeline.PHASES:
            self._pill(phase, r.status[phase])
        if not r.compiler_accepted:
            color = theme.RED
        elif r.analysis and r.analysis.findings:
            color = theme.AMBER
        else:
            color = theme.GREEN
        self._set_verdict(r.verdict, color)
        self._update_nav(r)
        self.show_tokens(r)
        self.show_symbols(r)
        self.show_parse_tree(r)
        self.show_diagnostics(r)
        self.show_analysis(r)
        self.show_tac(r)
        # jump to the most relevant tab
        if not r.compiler_accepted:
            self.select_tab(3)
        elif r.analysis and r.analysis.findings:
            self.select_tab(4)

    def show_tokens(self, r):
        for i, t in enumerate(r.tokens, 1):
            self.token_tree.insert("", "end", values=(i, t.line, t.col, t.type, t.lexeme))
        counts = {}
        for t in r.tokens:
            counts[t.type] = counts.get(t.type, 0) + 1
        self.token_summary.configure(text=f"{len(r.tokens)} tokens   " +
                                     "   ".join(f"{k}: {v}" for k, v in counts.items()))
        for e in r.identifiers.rows():
            self.id_tree.insert("", "end", values=(e.name, f"{e.first_line}:{e.first_col}", e.count,
                                                   ", ".join(map(str, e.lines))))

    def show_symbols(self, r):
        if r.semantic is None:
            self.sym_tree.insert("", "end", values=("-", "-", "not built - semantic analysis did not run",
                                                    "", "", "", "", "", ""))
            return
        for row in r.semantic.table.rows():
            self.sym_tree.insert("", "end", values=row)

    def show_parse_tree(self, r):
        self._pt_nodes = {}
        if r.parse is None or not r.parse.ok:
            self.tree_info.configure(text="No parse tree: the program is not syntactically legal (see Compiler Diagnostics).")
            return
        self.tree_info.configure(text=f"Syntactically LEGAL - {r.parse.node_count()} nodes in the concrete parse tree. "
                                      f"Pick a statement on the left to draw its subtree: non-terminals are internal nodes, "
                                      f"tokens (cyan) are leaves, ε (grey) means a rule matched nothing. "
                                      f"Drag to pan, mouse wheel to scroll.")

        def span(node):
            if node.token is not None:
                return [node.token]
            out = []
            for c in node.children:
                out += span(c)
            return out

        def add(parent, node):
            toks = span(node)
            text = " ".join(t.lexeme for t in toks if t.lexeme != "$")
            line = toks[0].line if toks else ""
            if node.symbol == EPS:
                iid = self.parse_tree.insert(parent, "end", text="ε", values=("(matches nothing)", ""), tags=("epsilon",))
            elif node.token is not None:
                iid = self.parse_tree.insert(parent, "end", text=node.symbol,
                                             values=(node.token.lexeme, node.token.line), tags=("terminal",))
            else:
                # open the StmtList spine so every statement is listed; statements start collapsed
                is_spine = node.symbol in ("Program", "StmtList")
                iid = self.parse_tree.insert(parent, "end", text=node.symbol, values=(text, line), open=is_spine)
            self._pt_nodes[iid] = node
            for c in node.children:
                add(iid, c)

        add("", r.parse.tree)

        # statement list: follow the StmtList spine
        self._stmt_nodes = []
        spine = r.parse.tree.children[0] if r.parse.tree.children else None
        while spine is not None and spine.symbol == "StmtList" and spine.children and spine.children[0].symbol == "Stmt":
            self._stmt_nodes.append(spine.children[0])
            spine = spine.children[1] if len(spine.children) > 1 else None
        self.stmt_list.delete(0, "end")
        for k, st in enumerate(self._stmt_nodes, 1):
            toks = span(st)
            text = " ".join(t.lexeme for t in toks)
            self.stmt_list.insert("end", f"{k}. L{toks[0].line}  {text}" if toks else f"{k}. ;")
        if self._stmt_nodes:
            self.stmt_list.selection_set(0)
            self.show_statement(self._stmt_nodes[0])
        else:
            self.show_statement(None)

    def draw_parse_tree(self):
        """Open the current subtree (or the node selected in the list view) in its own large window."""
        r = self.result
        if not r or not r.parse or not r.parse.ok:
            messagebox.showinfo("SecureC", "Run a syntactically legal program first.")
            return
        node = None
        if self._list_view:
            sel = self.parse_tree.selection()
            node = self._pt_nodes.get(sel[0]) if sel else None
        node = node or self._diagram_node or r.parse.tree
        win = tk.Toplevel(self.root)
        win.title(f"Parse tree diagram - {node.symbol}")
        win.geometry("1200x700")
        win.configure(bg=theme.BG)
        frame = theme.card(win)
        frame.pack(fill="both", expand=True, padx=14, pady=14)
        canvas = tk.Canvas(frame, bg=theme.PANEL, highlightthickness=0)
        vs = ttk.Scrollbar(frame, orient="vertical", command=canvas.yview)
        hs = ttk.Scrollbar(frame, orient="horizontal", command=canvas.xview)
        canvas.configure(yscrollcommand=vs.set, xscrollcommand=hs.set)
        canvas.grid(row=0, column=0, sticky="nsew")
        vs.grid(row=0, column=1, sticky="ns")
        hs.grid(row=1, column=0, sticky="ew")
        frame.rowconfigure(0, weight=1)
        frame.columnconfigure(0, weight=1)
        canvas.bind("<ButtonPress-1>", lambda e: canvas.scan_mark(e.x, e.y))
        canvas.bind("<B1-Motion>", lambda e: canvas.scan_dragto(e.x, e.y, gain=1))
        win.after(60, lambda: self.render_tree(canvas, node, self._zoom))

    def render_tree(self, canvas, node, scale=1.0):
        """Draw the concrete parse (sub)tree rooted at node as a top-down diagram on canvas."""
        canvas.delete("all")
        size = max(7, int(round(theme.MONO[1] * scale)))
        font = (theme.MONO[0], size)
        gap_x, gap_y, margin = 16 * scale, 64 * scale, 30
        half_h = 12 * scale
        try:
            from tkinter import font as tkfont
            measure_font = tkfont.Font(root=self.root, font=font)
            measure = lambda t: int(measure_font.measure(t))
        except Exception:                               # no display (tests)
            measure = lambda t: int(0.75 * size * len(t))
        box_w = lambda t: measure(t) + 16 * scale

        def label(n):
            if n.symbol == EPS:
                return "ε"
            if n.token is not None and n.token.lexeme != n.symbol:
                return f"{n.symbol}: {n.token.lexeme}"
            return n.symbol

        # Tidy layout: every subtree gets a horizontal band at least as wide as its own box
        # and as all of its children's bands together, so no two boxes can overlap.
        band = {}

        def measure_band(n):
            own = box_w(label(n))
            kids = sum(measure_band(c) for c in n.children) + gap_x * max(len(n.children) - 1, 0)
            band[id(n)] = max(own, kids)
            return band[id(n)]

        pos = {}

        def place(n, left, depth):
            pos[id(n)] = (left + band[id(n)] / 2, margin + half_h + depth * gap_y)
            kids = sum(band[id(c)] for c in n.children) + gap_x * max(len(n.children) - 1, 0)
            x = left + (band[id(n)] - kids) / 2
            for c in n.children:
                place(c, x, depth + 1)
                x += band[id(c)] + gap_x

        measure_band(node)
        place(node, margin, 0)

        def draw(n, is_root=False):
            x, y = pos[id(n)]
            for c in n.children:
                cx, cy = pos[id(c)]
                # elbow connector: down, across, down - clearer than long diagonal lines
                mid = y + half_h + (gap_y - 2 * half_h) / 2
                canvas.create_line(x, y + half_h, x, mid, cx, mid, cx, cy - half_h,
                                   fill=theme.TREE_LINE, width=1.2)
                draw(c)
            text = label(n)
            w = box_w(text)
            if n.symbol == EPS:
                fill, fg, outline = theme.PANEL, theme.GREY, theme.BORDER
            elif n.token is not None:
                fill, fg, outline = theme.TINT_CYAN, theme.CYAN, theme.CYAN
            else:
                fill, fg, outline = theme.NODE_FILL, theme.TEXT, (theme.ACCENT if is_root else theme.NODE_OUTLINE)
            canvas.create_rectangle(x - w / 2, y - half_h, x + w / 2, y + half_h, fill=fill, outline=outline,
                                    width=2 if is_root else 1)
            canvas.create_text(x, y, text=text, fill=fg, font=font)

        draw(node, True)
        bbox = canvas.bbox("all")
        if not bbox or len(bbox) != 4:
            return
        x0, y0, x1, y1 = bbox
        try:
            pad = max(margin, (canvas.winfo_width() - (x1 - x0)) / 2 - 2)   # centre a small tree
        except TypeError:
            pad = margin
        canvas.configure(scrollregion=(x0 - pad, y0 - 10, x1 + pad, y1 + margin))
        canvas.yview_moveto(0)
        try:
            visible = canvas.winfo_width()
            total = (x1 + pad) - (x0 - pad)
            root_x = pos[id(node)][0]
            if total > visible > 1:      # wider than the view: open centred on the top node
                canvas.xview_moveto(max(0.0, (root_x - visible / 2 - (x0 - pad)) / total))
            else:
                canvas.xview_moveto(0)
        except (TypeError, ValueError):
            pass

    def _expand(self, flag):
        def walk(item):
            self.parse_tree.item(item, open=flag)
            for c in self.parse_tree.get_children(item):
                walk(c)
        for item in self.parse_tree.get_children(""):
            walk(item)

    def show_diagnostics(self, r):
        groups = [("Lexical", r.lex_errors, r.status["Lexical"]),
                  ("Syntax", r.parse.errors if r.parse else None, r.status["Syntax"]),
                  ("Semantic", (r.semantic.errors + r.semantic.warnings) if r.semantic else None, r.status["Semantic"])]
        total_err = 0
        for name, diags, state in groups:
            if diags is None:
                self.diag_tree.insert("", "end", text=f"{name}", values=("", "not run", "", "", "", ""), tags=("muted",))
                continue
            errs = [d for d in diags if d.severity == "error"]
            warns = [d for d in diags if d.severity == "warning"]
            total_err += len(errs)
            tag = "error" if errs else ("warning" if warns else "ok")
            label = f"{len(errs)} error(s), {len(warns)} warning(s)" if diags else "no problems"
            parent = self.diag_tree.insert("", "end", text=name, values=("", label, "", "", "", ""), tags=(tag,), open=True)
            for d in diags:
                self.diag_tree.insert(parent, "end", text=d.severity, tags=(d.severity,),
                                      values=(d.code, d.category, d.line, d.col, d.message, d.subject))
                self.editor.mark_line(d.line, "error_line" if d.severity == "error" else "warning_line")
        self.diag_summary.configure(text="Compiler diagnostics only. Static analysis findings are reported separately (tab 5)."
                                         + (f"   {total_err} error(s)." if total_err else ""))

    def show_analysis(self, r):
        s = r.analysis
        if s is None:
            self._set_text(self.sec_detail, "Static analysis did not run: it needs a program that the compiler accepts.\n"
                                            "Fix the compiler errors first (tab 4).")
            return
        c = s.count_by_severity()
        self.sec_counts["Total"].configure(text=str(len(s.findings)))
        for k in ("High", "Medium"):
            self.sec_counts[k].configure(text=str(c[k]))
        ordered = sorted(s.findings, key=lambda f: (SEVERITY_ORDER[f.severity], f.line))
        self._findings = {}
        for f in ordered:
            iid = self.sec_tree.insert("", "end", values=(f.rule, f.title, f.severity, f.confidence,
                                                          f.line, f.col, f.code), tags=(f.severity,))
            self._findings[iid] = f
            self.editor.mark_line(f.line, "finding_line")
        if ordered:
            first = self.sec_tree.get_children("")[0]
            self.sec_tree.selection_set(first)
        else:
            self._set_text(self.sec_detail,
                           "No findings from the three SecureC rules (SA001-SA003).\n\n"
                           "This is not a proof that the program is safe: static analysis is limited to the "
                           "patterns it understands (see docs/static_analysis_rules.md).")

    def _show_finding(self, _event=None):
        sel = self.sec_tree.selection()
        if not sel or sel[0] not in getattr(self, "_findings", {}):
            return
        f = self._findings[sel[0]]
        w = self.sec_detail
        w.configure(state="normal")
        w.delete("1.0", "end")
        w.insert("end", f"{f.rule} - {f.title}\n", "h")
        w.insert("end", f"Severity: {f.severity}    Confidence: {f.confidence}    Location: line {f.line}, col {f.col}\n")
        w.insert("end", f"{f.cwe}\n\n")
        for head, body in (("Relevant code", f.code), ("Technical explanation", f.explanation),
                           ("Potential impact", f.impact), ("Suggested remediation", f.fix)):
            w.insert("end", head + "\n", "h")
            w.insert("end", body + "\n\n")
        w.configure(state="disabled")

    def show_tac(self, r):
        if r.tac is None:
            msg = "TAC is generated only for programs accepted by the lexical, syntax and semantic phases."
            self.tac_info.configure(text=msg)
            self.opt_info.configure(text=msg)
            return
        warn = "  (Note: the program has static analysis findings - generating code does not mean it is safe.)" \
            if r.analysis.findings else ""
        self.tac_info.configure(text=f"{len(r.tac)} instructions, temporaries: {len(r.temps)}.{warn}")
        self._set_text(self.tac_text, tac_text(r.tac))
        o = r.optimization
        self._set_text(self.opt_before, tac_text(o.original))
        self._set_text(self.opt_after, tac_text(o.optimized))
        counts = ", ".join(f"{k}: {v}" for k, v in o.counts().items()) or "none"
        self.opt_info.configure(text=f"{len(o.original)} -> {len(o.optimized)} instructions.  "
                                     f"{len(o.transformations)} transformation(s) - {counts}")
        for t in o.transformations:
            self.opt_tree.insert("", "end", values=(t.technique, t.before.strip(), t.after.strip() or "(removed)", t.why))
        if not o.transformations:
            self.opt_tree.insert("", "end", values=("(none applicable)", "", "", "No optimization rule matched this code"))
        if o.skipped:
            self.opt_skipped.configure(text="Deliberately NOT optimised (unsafe): " + "   |   ".join(o.skipped))

    # ------------------------------------------------------------------ popups
    def _goto_from(self, tree, line_idx, col_idx):
        sel = tree.selection()
        if not sel:
            return
        vals = tree.item(sel[0], "values")
        try:
            line = int(vals[line_idx])
            col = int(vals[col_idx]) if vals[col_idx] != "" else 1
        except (ValueError, IndexError):
            return
        self.editor.goto(line, col)

    def _popup(self, title, content):
        win = tk.Toplevel(self.root)
        win.title(title)
        win.geometry("900x600")
        win.configure(bg=theme.BG)
        frame, txt = self._text_tab(win)
        frame.pack(fill="both", expand=True, padx=14, pady=14)
        self._set_text(txt, content)

    def show_grammar(self):
        rules = "\n".join(f"{c:<7} {n:<28} {d}" for c, n, d in SEMANTIC_RULES)
        self._popup("SecureC grammar and rules",
                    "Context-free grammar implemented by the recursive-descent parser\n"
                    "Start symbol: Program\n\n" + GRAMMAR + "\n\nSemantic rules\n\n" + rules)

    def show_lmd(self):
        r = self.result
        if not r or not r.parse or not r.parse.ok:
            messagebox.showinfo("SecureC", "Run a syntactically legal program first.")
            return
        forms = r.parse.leftmost_derivation(max_steps=3000)
        body = "\n".join(("    " if i == 0 else "=>  ") + f for i, f in enumerate(forms))
        self._popup("Left-most derivation (read from the parse tree)",
                    f"{len(forms) - 1} derivation steps. Each step replaces the left-most non-terminal.\n\n" + body)

    def show_ast(self):
        r = self.result
        if not r or r.ast is None:
            messagebox.showinfo("SecureC", "Run a syntactically legal program first.")
            return
        self._popup("Abstract Syntax Tree",
                    "The AST keeps only the meaning of the program (no helper non-terminals or ε).\n"
                    "Expressions are shown fully parenthesised to make precedence visible.\n\n" + ast_text(r.ast))


def launch():
    root = tk.Tk()
    SecureCApp(root)
    if os.name == "nt":
        root.state("zoomed")
    root.mainloop()
