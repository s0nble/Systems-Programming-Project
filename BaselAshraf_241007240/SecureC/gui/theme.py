"""theme.py - colours, fonts, ttk styles and small custom widgets for the SecureC interface.

Two palettes (light and dark) share one dark navigation sidebar. set_mode() swaps the
module-level colour names; the app then rebuilds its widgets so every colour updates.
"""

import sys
import tkinter as tk
from tkinter import ttk
from tkinter import font as tkfont

# ------------------------------------------------------------------ palettes
LIGHT = dict(
    BG="#f2f3f8", PANEL="#ffffff", PANEL_2="#f6f7fb", HOVER="#eceef6", BORDER="#e2e5ee",
    TEXT="#1a1f2e", MUTED="#5f6b85", SUBTLE="#9aa3b8",
    ACCENT="#5b4cf0", ACCENT_DARK="#5b4cf0", ACCENT_HOVER="#6e60f7", ACCENT_SOFT="#eeecff",
    CYAN="#0b84a5", GREEN="#11a36a", AMBER="#c7840a", RED="#e0435a", GREY="#a0a8bb",
    SELECT="#e7e4ff", SELECT_FG="#1a1f2e",
    SCROLL="#d3d7e3", SCROLL_ACTIVE="#b5bbcc",
    LINE_CURRENT="#f6f7fc", LINE_ERROR="#fde7eb", LINE_FINDING="#fdf0d8", LINE_WARNING="#fbf5e1",
    LINE_FOCUS="#e6e2ff", TREE_LINE="#c3c8d6", NODE_OUTLINE="#d0d5e2", NODE_FILL="#f6f7fb",
    SYN_KEYWORD="#7c3aed", SYN_TYPE="#2563eb", SYN_NUMBER="#c2410c", SYN_COMMENT="#98a2b3",
    SYN_OPERATOR="#0f766e",
    TINT_GREEN="#e7f7f0", TINT_RED="#fdecef", TINT_AMBER="#fdf3df", TINT_CYAN="#e4f5f9",
)
DARK = dict(
    BG="#0f1219", PANEL="#161a24", PANEL_2="#1c2130", HOVER="#262c3d", BORDER="#272d3d",
    TEXT="#e5e8f0", MUTED="#8b93a7", SUBTLE="#5c6478",
    ACCENT="#8b7bff", ACCENT_DARK="#6d5df5", ACCENT_HOVER="#8b7bff", ACCENT_SOFT="#252046",
    CYAN="#5ccfe6", GREEN="#3ecf8e", AMBER="#f5b84a", RED="#f2697a", GREY="#6b7386",
    SELECT="#2d2a55", SELECT_FG="#ffffff",
    SCROLL="#323a4f", SCROLL_ACTIVE="#4a5370",
    LINE_CURRENT="#1b2030", LINE_ERROR="#3a1f2a", LINE_FINDING="#3a301c", LINE_WARNING="#2c2a1f",
    LINE_FOCUS="#2b2858", TREE_LINE="#3c4560", NODE_OUTLINE="#363e54", NODE_FILL="#1c2130",
    SYN_KEYWORD="#c49bff", SYN_TYPE="#6cb6ff", SYN_NUMBER="#f7a86b", SYN_COMMENT="#6b7590",
    SYN_OPERATOR="#7fdbca",
    TINT_GREEN="#132a25", TINT_RED="#331b24", TINT_AMBER="#2f2717", TINT_CYAN="#142a33",
)

# navigation sidebar: dark in both modes
SB_BG = "#12141f"
SB_HOVER = "#1c1f2e"
SB_SEL = "#262a40"
SB_TEXT = "#c9cede"
SB_MUTED = "#6b7290"
SB_ACCENT = "#9d8fff"
SB_BORDER = "#1f2233"

MODE = "light"
BG = PANEL = PANEL_2 = HOVER = BORDER = TEXT = MUTED = SUBTLE = None
ACCENT = ACCENT_DARK = ACCENT_HOVER = ACCENT_SOFT = CYAN = GREEN = AMBER = RED = GREY = None
SELECT = SELECT_FG = SCROLL = SCROLL_ACTIVE = None
LINE_CURRENT = LINE_ERROR = LINE_FINDING = LINE_WARNING = LINE_FOCUS = None
TREE_LINE = NODE_OUTLINE = NODE_FILL = None
SYN_KEYWORD = SYN_TYPE = SYN_NUMBER = SYN_COMMENT = SYN_OPERATOR = None
TINT_GREEN = TINT_RED = TINT_AMBER = TINT_CYAN = None
STATUS_COLORS = SEVERITY_COLORS = TINT = None


def set_mode(mode):
    """Switch every colour name in this module to the light or dark palette."""
    global MODE, STATUS_COLORS, SEVERITY_COLORS, TINT
    MODE = mode
    globals().update(LIGHT if mode == "light" else DARK)
    STATUS_COLORS = {"passed": GREEN, "failed": RED, "warning": AMBER, "not run": GREY}
    SEVERITY_COLORS = {"High": RED, "Medium": AMBER, "Low": CYAN}
    TINT = {GREEN: TINT_GREEN, RED: TINT_RED, AMBER: TINT_AMBER, CYAN: TINT_CYAN,
            ACCENT: ACCENT_SOFT, GREY: PANEL_2, MUTED: PANEL_2}


set_mode(MODE)

# ------------------------------------------------------------------ fonts
# Defaults; apply() swaps in the best fonts installed on this machine.
if sys.platform.startswith("win"):
    MONO = ("Consolas", 11)
    UI = ("Segoe UI", 10)
    UI_SMALL = ("Segoe UI", 9)
    UI_BOLD = ("Segoe UI Semibold", 10)
    TITLE = ("Segoe UI Semibold", 15)
    NUMBER = ("Segoe UI Semibold", 18)
else:
    MONO = ("DejaVu Sans Mono", 10)
    UI = ("DejaVu Sans", 10)
    UI_SMALL = ("DejaVu Sans", 9)
    UI_BOLD = ("DejaVu Sans", 10, "bold")
    TITLE = ("DejaVu Sans", 15, "bold")
    NUMBER = ("DejaVu Sans", 18, "bold")
UI_TINY = (UI[0], 8)
UI_SMALL_BOLD = (UI_BOLD[0], 9) + UI_BOLD[2:]


def _pick_fonts(root):
    global MONO, UI, UI_SMALL, UI_BOLD, TITLE, NUMBER, UI_TINY, UI_SMALL_BOLD
    try:
        families = set(tkfont.families(root))
    except tk.TclError:
        return
    first = lambda *names: next((n for n in names if n in families), None)

    mono = first("Cascadia Mono", "Cascadia Code", "JetBrains Mono", "Fira Code", "Consolas", "DejaVu Sans Mono")
    if mono:
        MONO = (mono, 11 if sys.platform.startswith("win") else 10)

    if sys.platform.startswith("win") and "Segoe UI" in families:
        semi = "Segoe UI Semibold" if "Segoe UI Semibold" in families else None
        UI, UI_SMALL = ("Segoe UI", 10), ("Segoe UI", 9)
        UI_BOLD = (semi, 10) if semi else ("Segoe UI", 10, "bold")
        TITLE = (semi, 15) if semi else ("Segoe UI", 15, "bold")
        NUMBER = (semi, 18) if semi else ("Segoe UI", 18, "bold")
    else:
        ui = first("Inter", "SF Pro Text", "Helvetica Neue", "Ubuntu", "Cantarell", "DejaVu Sans")
        if ui:
            UI, UI_SMALL = (ui, 10), (ui, 9)
            UI_BOLD, TITLE, NUMBER = (ui, 10, "bold"), (ui, 15, "bold"), (ui, 18, "bold")
    UI_TINY = (UI[0], 8)
    UI_SMALL_BOLD = (UI_BOLD[0], 9) + UI_BOLD[2:]


def apply(root):
    _pick_fonts(root)
    root.configure(bg=BG)
    for name in ("TkDefaultFont", "TkTextFont", "TkMenuFont", "TkHeadingFont"):
        try:
            tkfont.nametofont(name).configure(family=UI[0], size=UI[1])
        except tk.TclError:
            pass
    root.option_add("*Menu.background", PANEL, "interactive")
    root.option_add("*Menu.foreground", TEXT, "interactive")
    root.option_add("*Menu.activeBackground", SELECT, "interactive")
    root.option_add("*Menu.activeForeground", SELECT_FG, "interactive")
    root.option_add("*Menu.relief", "flat", "interactive")
    root.option_add("*Menu.borderWidth", 0, "interactive")

    style = ttk.Style(root)
    style.theme_use("clam")
    style.configure(".", background=PANEL, foreground=TEXT, fieldbackground=PANEL, font=UI,
                    bordercolor=BORDER, lightcolor=PANEL, darkcolor=PANEL, troughcolor=PANEL,
                    focuscolor=PANEL, selectbackground=SELECT, selectforeground=SELECT_FG)
    # content frames and labels sit on cards (PANEL); App.TFrame is the bare window background
    style.configure("TFrame", background=PANEL)
    style.configure("App.TFrame", background=BG)
    style.configure("Panel.TFrame", background=PANEL)
    style.configure("TLabel", background=PANEL, foreground=TEXT)
    style.configure("App.TLabel", background=BG, foreground=TEXT)
    style.configure("AppMuted.TLabel", background=BG, foreground=MUTED, font=UI_SMALL)
    style.configure("Muted.TLabel", background=PANEL, foreground=MUTED, font=UI_SMALL)
    style.configure("Panel.TLabel", background=PANEL, foreground=TEXT)
    style.configure("Title.TLabel", background=BG, foreground=TEXT, font=TITLE)

    def flat(name, bg, hover, pressed, **kw):
        style.configure(name, background=bg, borderwidth=0, relief="flat", focusthickness=0,
                        lightcolor=bg, darkcolor=bg, bordercolor=bg, **kw)
        style.map(name, background=[("pressed", pressed), ("active", hover)],
                  lightcolor=[("pressed", pressed), ("active", hover)],
                  darkcolor=[("pressed", pressed), ("active", hover)],
                  bordercolor=[("pressed", pressed), ("active", hover)])

    flat("TButton", PANEL, HOVER, BORDER, foreground=TEXT, padding=(12, 6))
    flat("Bar.TButton", BG, HOVER, BORDER, foreground=TEXT, padding=(12, 6))
    flat("Panel.TButton", PANEL_2, HOVER, BORDER, foreground=TEXT, padding=(8, 4), font=UI_SMALL)
    flat("Accent.TButton", ACCENT_DARK, ACCENT_HOVER, ACCENT, foreground="#ffffff", padding=(18, 7), font=UI_BOLD)
    flat("TMenubutton", BG, HOVER, BORDER, foreground=TEXT, padding=(12, 6), arrowcolor=MUTED)

    # notebook without its own tabs: the sidebar drives it
    style.configure("Flat.TNotebook", background=PANEL, borderwidth=0, tabmargins=0,
                    lightcolor=PANEL, darkcolor=PANEL, bordercolor=PANEL)
    style.layout("Flat.TNotebook.Tab", [])
    style.layout("Flat.TNotebook", [("Notebook.client", {"sticky": "nswe"})])

    style.configure("Treeview", background=PANEL, fieldbackground=PANEL, foreground=TEXT,
                    rowheight=28, borderwidth=0, relief="flat", font=UI,
                    lightcolor=PANEL, darkcolor=PANEL, bordercolor=PANEL)
    style.layout("Treeview", [("Treeview.treearea", {"sticky": "nswe"})])
    style.configure("Treeview.Heading", background=PANEL_2, foreground=MUTED, relief="flat", font=UI_SMALL,
                    padding=(6, 6), borderwidth=0, lightcolor=PANEL_2, darkcolor=PANEL_2, bordercolor=PANEL_2)
    style.map("Treeview", background=[("selected", SELECT)], foreground=[("selected", SELECT_FG)])
    style.map("Treeview.Heading", background=[("active", HOVER)], foreground=[("active", TEXT)])

    # slim scrollbars without arrow buttons
    for orient, sticky in (("Vertical", "ns"), ("Horizontal", "ew")):
        name = f"{orient}.TScrollbar"
        style.layout(name, [(f"{orient}.Scrollbar.trough", {"sticky": sticky, "children": [
            (f"{orient}.Scrollbar.thumb", {"expand": "1", "sticky": "nswe"})]})])
        style.configure(name, background=SCROLL, troughcolor=PANEL, bordercolor=PANEL,
                        lightcolor=SCROLL, darkcolor=SCROLL, arrowsize=9, gripcount=0, relief="flat")
        style.map(name, background=[("disabled", PANEL), ("active", SCROLL_ACTIVE)],
                  lightcolor=[("disabled", PANEL), ("active", SCROLL_ACTIVE)],
                  darkcolor=[("disabled", PANEL), ("active", SCROLL_ACTIVE)],
                  bordercolor=[("disabled", PANEL)])

    style.configure("TPanedwindow", background=BG)
    style.configure("Sash", sashthickness=12, background=BG, lightcolor=BG, darkcolor=BG, bordercolor=BG,
                    gripcount=0)
    return style


def text_widget(parent, **kw):
    """A read-only-friendly monospace Text widget."""
    opts = dict(bg=PANEL, fg=TEXT, insertbackground=ACCENT, selectbackground=SELECT, selectforeground=SELECT_FG,
                relief="flat", borderwidth=0, highlightthickness=0, font=MONO, wrap="none", padx=12, pady=10,
                spacing1=1, spacing3=1)
    opts.update(kw)
    return tk.Text(parent, **opts)


# ------------------------------------------------------------------ small widgets
def card(parent, bg=None, border=None, **kw):
    """A flat panel with a hairline border."""
    bg, border = bg or PANEL, border or BORDER
    return tk.Frame(parent, bg=bg, highlightthickness=1, highlightbackground=border, highlightcolor=border,
                    borderwidth=0, **kw)


def rounded_rect(canvas, x0, y0, x1, y1, r, **kw):
    pts = [x0 + r, y0, x1 - r, y0, x1, y0, x1, y0 + r, x1, y1 - r, x1, y1, x1 - r, y1, x0 + r, y1,
           x0, y1, x0, y1 - r, x0, y0 + r, x0, y0]
    return canvas.create_polygon(pts, smooth=True, **kw)


def logo(parent, size=36, bg=None):
    """The SecureC mark: a rounded violet tile with a shield and a tick."""
    c = tk.Canvas(parent, width=size, height=size, bg=bg or BG, highlightthickness=0, borderwidth=0)
    s = size - 1
    rounded_rect(c, 0, 0, s, s, 10, fill="#6d5df5", outline="")
    m = s / 2
    shield = [m, s * .2, s * .75, s * .3, s * .72, s * .58, m, s * .82, s * .28, s * .58, s * .25, s * .3]
    c.create_polygon(shield, fill="", outline="#ffffff", width=2, joinstyle="round")
    c.create_line(s * .39, s * .5, s * .47, s * .59, s * .62, s * .42, fill="#ffffff", width=2,
                  capstyle="round", joinstyle="round")
    return c


class NavItem(tk.Frame):
    """One sidebar entry: accent bar, number, title, status dot and a count badge."""

    def __init__(self, parent, number, title, command):
        super().__init__(parent, bg=SB_BG, cursor="hand2")
        self.selected = False
        self.dot_color = None
        self.bar = tk.Frame(self, bg=SB_BG, width=3)
        self.bar.pack(side="left", fill="y")
        self.inner = tk.Frame(self, bg=SB_BG)
        self.inner.pack(side="left", fill="x", expand=True)
        self.num = tk.Label(self.inner, text=f"{number:>2}", bg=SB_BG, fg=SB_MUTED, font=UI_SMALL, width=2)
        self.num.pack(side="left", padx=(12, 6), pady=7)
        self.lbl = tk.Label(self.inner, text=title, bg=SB_BG, fg=SB_TEXT, font=UI, anchor="w")
        self.lbl.pack(side="left", fill="x", expand=True)
        self.badge = tk.Label(self.inner, text="", bg=SB_BG, fg=SB_MUTED, font=UI_TINY, padx=6)
        self.badge.pack(side="right", padx=(0, 10))
        self.dot = tk.Label(self.inner, text="●", bg=SB_BG, fg=SB_BG, font=UI_TINY)
        self.dot.pack(side="right", padx=(0, 4))
        for w in (self, self.inner, self.num, self.lbl, self.badge, self.dot):
            w.bind("<Button-1>", lambda e: command())
            w.bind("<Enter>", lambda e: self._paint(hover=True))
            w.bind("<Leave>", lambda e: self._paint())

    def _paint(self, hover=False):
        bg = SB_SEL if self.selected else (SB_HOVER if hover else SB_BG)
        for w in (self, self.inner, self.num, self.lbl, self.dot):
            w.configure(bg=bg)
        self.dot.configure(fg=self.dot_color or bg)
        has_badge = bool(self.badge.cget("text"))
        self.badge.configure(bg=("#353a5c" if self.selected else "#23263a") if has_badge else bg)
        self.bar.configure(bg=SB_ACCENT if self.selected else bg)
        self.num.configure(fg=SB_ACCENT if self.selected else SB_MUTED)
        self.lbl.configure(fg="#ffffff" if self.selected else SB_TEXT)

    def select(self, flag):
        self.selected = flag
        self._paint()

    def set_state(self, color=None, badge=""):
        self.dot_color = color
        self.badge.configure(text=badge)
        self._paint()


class Stepper(tk.Frame):
    """Horizontal compiler pipeline: numbered circles joined by lines, coloured by phase state."""

    GLYPH = {"passed": "✓", "failed": "✕", "warning": "!", "not run": ""}

    def __init__(self, parent, phases, names):
        super().__init__(parent, bg=PANEL)
        self.nodes = {}
        self.links = []
        col = 0
        for i, phase in enumerate(phases):
            if i:
                link = tk.Frame(self, bg=BORDER, height=2)
                link.grid(row=0, column=col, sticky="ew", padx=4)
                self.columnconfigure(col, weight=1)
                self.links.append(link)
                col += 1
            cell = tk.Frame(self, bg=PANEL)
            cell.grid(row=0, column=col, rowspan=2, sticky="n")
            c = tk.Canvas(cell, width=30, height=30, bg=PANEL, highlightthickness=0)
            c.pack()
            name = tk.Label(cell, text=names[phase], bg=PANEL, fg=TEXT, font=UI_SMALL_BOLD)
            name.pack(pady=(3, 0))
            state = tk.Label(cell, text="Not run", bg=PANEL, fg=SUBTLE, font=UI_TINY)
            state.pack()
            self.nodes[phase] = (c, state, i + 1)
            col += 1
        self.rowconfigure(0, minsize=30)
        for phase in phases:
            self.set(phase, "not run")

    def set(self, phase, state):
        c, lbl, n = self.nodes[phase]
        color = STATUS_COLORS[state]
        c.delete("all")
        if state == "not run":
            c.create_oval(2, 2, 28, 28, outline=BORDER, width=2, fill=PANEL)
            c.create_text(15, 15, text=str(n), fill=SUBTLE, font=UI_SMALL_BOLD)
        else:
            c.create_oval(2, 2, 28, 28, outline=color, width=2, fill=color)
            c.create_text(15, 15, text=self.GLYPH[state], fill="#ffffff", font=UI_BOLD)
        lbl.configure(text=state.capitalize(), fg=color if state != "not run" else SUBTLE)
        phases = list(self.nodes)
        k = phases.index(phase)
        if k:
            self.links[k - 1].configure(bg=color if state != "not run" else BORDER)
