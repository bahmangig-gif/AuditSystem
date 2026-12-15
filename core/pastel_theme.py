"""Single authoritative theme module for fonts, colors, palettes, and UI styling."""

PALETTE = {
    # Fusion-inspired enterprise palette: neutral surfaces, deep navigation,
    # restrained teal actions, and clear semantic status colors.
    "ivory": "#F4F6F8",
    "surface": "#FFFFFF",
    "pastel_mint": "#E8F3EF",
    "pastel_sky": "#EAF2F5",
    "pastel_peach": "#F9EEE9",
    "pastel_lavender": "#F0EDF6",
    "pastel_rose": "#F9E9E9",
    "text": "#202B38",
    "muted": "#667482",
    "border": "#D9E0E6",
    "gray": "#E9EEF2",
    "navy": "#24364A",
    "navy_deep": "#1B2A3A",
    "navy_hover": "#31485F",
    "navy_selected": "#DCEDEF",
    "blue_primary": "#0F6B78",
    "blue_hover": "#0B5964",
    "blue_light": "#E8F2F3",
    "green": "#28745C",
    "green_light": "#E7F2EC",
    "success_bg": "#E7F2EC",
    "success_fg": "#21684F",
    "warning_bg": "#FFF4E5",
    "warning_fg": "#9A5B13",
    "danger_bg": "#FBEAEA",
    "danger_fg": "#A33B3B",
    "white": "#FFFFFF",
    "sidebar_text": "#F3F6F8",
    "sidebar_muted": "#B7C3CD",
    "sidebar_border": "#34495D",
}

LEGACY_PALETTE = dict(PALETTE)

FONT_FAMILY = "Vazirmatn"

FONTS = {
    "body": (FONT_FAMILY, 10),
    "small": (FONT_FAMILY, 9),
    "section": (FONT_FAMILY, 10, "bold"),
    "heading": (FONT_FAMILY, 13, "bold"),
    "title": (FONT_FAMILY, 15, "bold"),
    "mono": (FONT_FAMILY, 9),
}


def get_font(role="body"):
    """Return a unified font tuple from the central theme registry."""
    return FONTS.get(role, FONTS["body"])


def get_color(token, fallback=None):
    """Return a color token from the central palette."""
    if fallback is None:
        fallback = PALETTE["surface"]
    return PALETTE.get(token, fallback)


def style_text_widget(widget, height=None, wrap="word", role="body"):
    """Apply unified font, pastel/surface colors, and clean border to a tk.Text widget."""
    kwargs = {
        "font": get_font(role),
        "bg": get_color("surface"),
        "fg": get_color("text"),
        "relief": "solid",
        "bd": 1,
        "wrap": wrap,
    }
    if height is not None:
        kwargs["height"] = height
    try:
        widget.configure(**kwargs)
    except Exception:
        pass
    return widget


def style_window(window, min_width=None, min_height=None):
    """Apply unified theme, fonts, and optional minimum dimensions to a root or Toplevel window."""
    import tkinter as tk

    try:
        window.configure(background=get_color("ivory"))
    except tk.TclError:
        pass
    try:
        if min_width and min_height:
            window.minsize(min_width, min_height)
    except Exception:
        pass
    try:
        font_spec = f"{{{FONT_FAMILY}}} {FONTS['body'][1]}"
        window.option_add("*Font", font_spec)
        window.option_add("*Label*Font", font_spec)
        window.option_add("*Button*Font", font_spec)
        window.option_add("*Entry*Font", font_spec)
        window.option_add("*Combobox*Font", font_spec)
        window.option_add("*Text*Font", font_spec)
        window.option_add("*Text*Background", get_color("surface"))
        window.option_add("*Text*Foreground", get_color("text"))
        window.option_add("*Listbox*Font", font_spec)
        window.option_add("*Listbox*Background", get_color("surface"))
        window.option_add("*Listbox*Foreground", get_color("text"))
        window.option_add("*Listbox*SelectBackground", get_color("pastel_sky"))
        window.option_add("*Listbox*SelectForeground", get_color("navy"))
    except Exception:
        pass
    return window




def style_listbox_widget(widget, height=None, role="body"):
    """Apply unified font, pastel/surface colors, selection palette, and clean border to a tk.Listbox widget."""
    kwargs = {
        "font": get_font(role),
        "bg": get_color("surface"),
        "fg": get_color("text"),
        "selectbackground": get_color("pastel_sky"),
        "selectforeground": get_color("navy"),
        "relief": "solid",
        "bd": 1,
        "highlightthickness": 0,
    }
    if height is not None:
        kwargs["height"] = height
    try:
        widget.configure(**kwargs)
    except Exception:
        pass
    return widget



def get_button_style(variant="default"):
    """Return the standardized ttk button style name for primary, secondary, danger, or default actions."""
    mapping = {
        "primary": "Primary.TButton",
        "secondary": "Secondary.TButton",
        "danger": "Danger.TButton",
        "tab": "WorkspaceTab.TButton",
        "tab_active": "WorkspaceTabActive.TButton",
        "default": "TButton",
    }
    return mapping.get((variant or "default").lower(), "TButton")


def make_scrollable_container(parent, bg_token="ivory", pad=6):
    """Create a vertically scrollable frame container with unified pastel styling and mousewheel support."""
    import tkinter as tk
    from tkinter import ttk

    outer = ttk.Frame(parent)
    canvas = tk.Canvas(
        outer,
        bg=get_color(bg_token),
        highlightthickness=0,
        bd=0,
    )
    scrollbar = ttk.Scrollbar(outer, orient="vertical", command=canvas.yview)
    inner = ttk.Frame(canvas, padding=pad)

    inner_id = canvas.create_window((0, 0), window=inner, anchor="nw")

    def _on_inner_configure(_event=None):
        canvas.configure(scrollregion=canvas.bbox("all"))

    def _on_canvas_configure(event):
        if event.width > 0:
            canvas.itemconfigure(inner_id, width=event.width)

    def _on_mousewheel(event):
        if canvas.winfo_exists():
            delta = int(-1 * (event.delta / 120)) if getattr(event, "delta", 0) else 0
            if delta:
                canvas.yview_scroll(delta, "units")

    inner.bind("<Configure>", _on_inner_configure)
    canvas.bind("<Configure>", _on_canvas_configure)
    canvas.configure(yscrollcommand=scrollbar.set)
    canvas.bind("<Enter>", lambda _e: canvas.bind_all("<MouseWheel>", _on_mousewheel))
    canvas.bind("<Leave>", lambda _e: canvas.unbind_all("<MouseWheel>"))

    canvas.pack(side="left", fill="both", expand=True)
    scrollbar.pack(side="right", fill="y")

    return outer, canvas, inner

def apply_unified_theme(root, ttk_style=None):
    """Apply consistent pastel styling, fonts, tab sizes, and button dimensions."""
    import tkinter as tk
    from tkinter import ttk

    style = ttk_style or ttk.Style(root)
    try:
        if "clam" in style.theme_names():
            style.theme_use("clam")
    except tk.TclError:
        pass

    p = PALETTE
    style_window(root)

    style.configure(".", font=FONTS["body"], background=p["ivory"], foreground=p["text"])
    style.configure("TFrame", background=p["ivory"])
    style.configure("Card.TFrame", background=p["surface"], relief="solid", borderwidth=1)
    style.configure("PastelMint.TFrame", background=p["pastel_mint"])
    style.configure("PastelSky.TFrame", background=p["pastel_sky"])
    style.configure("Sidebar.TFrame", background=p["navy_deep"])

    style.configure("TLabel", background=p["ivory"], foreground=p["text"], font=FONTS["body"])
    style.configure("Title.TLabel", background=p["ivory"], foreground=p["navy"], font=FONTS["title"])
    style.configure("Header.TLabel", background=p["surface"], foreground=p["navy"], font=FONTS["heading"])
    style.configure("WorkspaceBreadcrumb.TLabel", background=p["surface"], foreground=p["muted"], font=FONTS["small"])
    style.configure("WorkspaceContext.TLabel", background=p["surface"], foreground=p["blue_primary"], font=FONTS["small"])
    style.configure("Muted.TLabel", background=p["surface"], foreground=p["muted"], font=FONTS["small"])
    style.configure("FormHint.TLabel", background=p["surface"], foreground=p["muted"], font=FONTS["small"])
    style.configure("FormRequired.TLabel", background=p["surface"], foreground=p["danger_fg"], font=FONTS["body"])

    style.configure(
        "TButton",
        font=FONTS["body"],
        padding=(10, 6),
        background=p["surface"],
        foreground=p["text"],
        bordercolor=p["border"],
    )
    style.map(
        "TButton",
        background=[("active", p["pastel_sky"]), ("pressed", p["navy_selected"])],
        foreground=[("active", p["navy"])],
    )

    style.configure(
        "Primary.TButton",
        font=FONTS["section"],
        padding=(12, 7),
        background=p["blue_primary"],
        foreground=p["white"],
        bordercolor=p["blue_primary"],
    )
    style.map(
        "Primary.TButton",
        background=[("active", p["blue_hover"]), ("pressed", p["navy_deep"])],
        foreground=[("active", p["white"])],
    )

    style.configure(
        "Secondary.TButton",
        font=FONTS["body"],
        padding=(9, 6),
        background=p["pastel_sky"],
        foreground=p["navy"],
        bordercolor=p["border"],
    )
    style.map(
        "Secondary.TButton",
        background=[("active", p["navy_hover"]), ("pressed", p["navy_selected"])],
        foreground=[("active", p["navy_deep"])],
    )

    style.configure(
        "Danger.TButton",
        font=FONTS["body"],
        padding=(9, 6),
        background=p["danger_bg"],
        foreground=p["danger_fg"],
        bordercolor=p["border"],
    )
    style.map(
        "Danger.TButton",
        background=[("active", "#F5D4DE")],
        foreground=[("active", p["danger_fg"])],
    )

    style.configure(
        "WorkspaceTab.TButton",
        font=FONTS["small"],
        padding=(10, 6),
        background=p["pastel_sky"],
        foreground=p["text"],
        bordercolor=p["border"],
    )
    style.map(
        "WorkspaceTab.TButton",
        background=[("active", p["navy_hover"])],
        foreground=[("active", p["navy"])],
    )

    style.configure(
        "WorkspaceTabActive.TButton",
        font=FONTS["section"],
        padding=(11, 6),
        background=p["blue_primary"],
        foreground=p["white"],
        bordercolor=p["blue_primary"],
    )
    style.map(
        "WorkspaceTabActive.TButton",
        background=[("active", p["blue_hover"])],
        foreground=[("active", p["white"])],
    )

    style.configure(
        "TNotebook",
        background=p["ivory"],
        bordercolor=p["border"],
        tabmargins=[2, 4, 2, 0],
    )
    style.configure(
        "TNotebook.Tab",
        font=FONTS["body"],
        padding=(12, 6),
        background=p["pastel_sky"],
        foreground=p["text"],
        bordercolor=p["border"],
    )
    style.map(
        "TNotebook.Tab",
        background=[("selected", p["surface"]), ("active", p["navy_hover"])],
        foreground=[("selected", p["navy"]), ("active", p["navy"])],
    )

    style.configure(
        "TEntry",
        padding=6,
        fieldbackground=p["surface"],
        foreground=p["text"],
        bordercolor=p["border"],
    )
    style.configure(
        "TCombobox",
        padding=5,
        font=FONTS["body"],
        fieldbackground=p["surface"],
        foreground=p["text"],
        bordercolor=p["border"],
    )

    style.configure(
        "TLabelframe",
        background=p["surface"],
        bordercolor=p["border"],
        relief="solid",
        padding=8,
    )
    style.configure(
        "TLabelframe.Label",
        background=p["surface"],
        foreground=p["navy"],
        font=FONTS["section"],
    )

    style.configure(
        "Treeview",
        background=p["surface"],
        fieldbackground=p["surface"],
        foreground=p["text"],
        rowheight=32,
        font=FONTS["body"],
        bordercolor=p["border"],
    )
    style.configure(
        "Treeview.Heading",
        background=p["pastel_sky"],
        foreground=p["navy"],
        font=FONTS["section"],
        padding=(8, 7),
        relief="flat",
    )
    style.map(
        "Treeview",
        background=[("selected", p["pastel_sky"])],
        foreground=[("selected", p["navy"])],
    )

    style.configure(
        "TScrollbar",
        background=p["gray"],
        troughcolor=p["ivory"],
        bordercolor=p["ivory"],
        arrowsize=13,
    )
    style.configure("TCheckbutton", background=p["surface"], foreground=p["text"], font=FONTS["body"])
    style.configure("TRadiobutton", background=p["surface"], foreground=p["text"], font=FONTS["body"])

    return style


def apply_oracle_fusion_component_styles(ttk_style, palette=None):
    """Apply the shared Oracle Fusion component language to common ttk controls.

    This function intentionally styles widgets only; it does not create, remove,
    re-parent, or otherwise alter application controls or their event bindings.
    """
    p = dict(PALETTE)
    if palette:
        p.update(palette)

    style = ttk_style
    body = FONTS["body"]
    small = FONTS["small"]
    section = FONTS["section"]

    # Form controls: calm white surfaces, subtle borders, clear focus states.
    style.configure(
        "TEntry", font=body, padding=(8, 7),
        fieldbackground=p["surface"], foreground=p["text"],
        bordercolor=p["border"], lightcolor=p["border"], darkcolor=p["border"],
    )
    style.map(
        "TEntry",
        bordercolor=[("focus", p["blue_primary"])],
        lightcolor=[("focus", p["blue_primary"])],
        darkcolor=[("focus", p["blue_primary"])],
    )
    style.configure(
        "TCombobox", font=body, padding=(8, 6),
        fieldbackground=p["surface"], background=p["surface"],
        foreground=p["text"], bordercolor=p["border"], arrowsize=14,
    )
    style.map(
        "TCombobox",
        fieldbackground=[("readonly", p["surface"]), ("disabled", p["gray"])],
        foreground=[("disabled", p["muted"])],
        selectbackground=[("readonly", p["blue_light"])],
        selectforeground=[("readonly", p["text"])],
    )
    style.configure(
        "TSpinbox", font=body, padding=(8, 6),
        fieldbackground=p["surface"], foreground=p["text"],
        bordercolor=p["border"], arrowsize=13,
    )
    style.configure("TCheckbutton", font=body, background=p["surface"], foreground=p["text"], padding=3)
    style.configure("TRadiobutton", font=body, background=p["surface"], foreground=p["text"], padding=3)
    style.map(
        "TCheckbutton", foreground=[("disabled", p["muted"])],
        background=[("active", p["surface"])],
    )
    style.map(
        "TRadiobutton", foreground=[("disabled", p["muted"])],
        background=[("active", p["surface"])],
    )

    # Data grids: readable row height, quiet separators, obvious selection.
    style.configure(
        "Treeview", font=body, rowheight=34,
        background=p["surface"], fieldbackground=p["surface"],
        foreground=p["text"], bordercolor=p["border"],
    )
    style.configure(
        "Treeview.Heading", font=section, padding=(10, 8),
        background=p["blue_light"], foreground=p["navy"], relief="flat",
    )
    style.map(
        "Treeview",
        background=[("selected", p["navy_selected"])],
        foreground=[("selected", p["navy"])],
    )
    style.map(
        "Treeview.Heading",
        background=[("active", p["pastel_sky"])],
        foreground=[("active", p["navy"])],
    )

    # Navigation and feedback components.
    style.configure("TProgressbar", troughcolor=p["gray"], background=p["blue_primary"], bordercolor=p["border"], thickness=9)
    style.configure("Horizontal.TProgressbar", troughcolor=p["gray"], background=p["blue_primary"], thickness=9)
    style.configure("Vertical.TProgressbar", troughcolor=p["gray"], background=p["blue_primary"], thickness=9)
    style.configure("TScale", background=p["ivory"], troughcolor=p["gray"], sliderthickness=16)
    style.configure("TSeparator", background=p["border"])
    style.configure("TPanedwindow", background=p["ivory"])
    style.configure("TLabelframe", background=p["surface"], bordercolor=p["border"], relief="solid", padding=9)
    style.configure("TLabelframe.Label", background=p["surface"], foreground=p["navy"], font=section)
    style.configure("TScrollbar", background=p["gray"], troughcolor=p["ivory"], bordercolor=p["ivory"], arrowsize=13)

    # Status labels used consistently by forms and workflow screens.
    style.configure("Muted.TLabel", background=p["surface"], foreground=p["muted"], font=small)
    style.configure("Success.TLabel", background=p["surface"], foreground=p["success_fg"], font=body)
    style.configure("Warning.TLabel", background=p["surface"], foreground=p["warning_fg"], font=body)
    style.configure("Danger.TLabel", background=p["surface"], foreground=p["danger_fg"], font=body)
    style.configure("Section.TLabel", background=p["surface"], foreground=p["navy"], font=section)
    return style


# ---------------- Theme mode & personalization ----------------

DARK_PALETTE = {
    "ivory": "#151A21",
    "surface": "#1E252E",
    "pastel_mint": "#22303A",
    "pastel_sky": "#22303A",
    "pastel_peach": "#33261F",
    "pastel_lavender": "#2A2438",
    "pastel_rose": "#332226",
    "text": "#E6EDF3",
    "muted": "#9AA7B4",
    "border": "#33414F",
    "gray": "#2A333D",
    "navy": "#DCE7F0",
    "navy_deep": "#10151B",
    "navy_hover": "#243040",
    "navy_selected": "#2C4256",
    "blue_primary": "#1F8A9C",
    "blue_hover": "#166E7D",
    "blue_light": "#1C3A44",
    "green": "#3AA37E",
    "green_light": "#1E3A31",
    "success_bg": "#1E3A31",
    "success_fg": "#7BD3A8",
    "warning_bg": "#3A2C16",
    "warning_fg": "#E8B45A",
    "danger_bg": "#3A2024",
    "danger_fg": "#F08A8A",
    "white": "#E6EDF3",
    "sidebar_text": "#DCE7F0",
    "sidebar_muted": "#8FA3B3",
    "sidebar_border": "#2C3A47",
}

THEME_MODE = "light"
FONT_FAMILY_OVERRIDE = None
FONT_SIZE_OVERRIDE = None


def get_theme_mode():
    return THEME_MODE


def set_theme_mode(mode):
    global THEME_MODE
    THEME_MODE = "dark" if str(mode).lower() in ("dark", "تاریک") else "light"
    palette = DARK_PALETTE if THEME_MODE == "dark" else {
        "ivory": "#F4F6F8", "surface": "#FFFFFF", "pastel_mint": "#E8F3EF",
        "pastel_sky": "#EAF2F5", "pastel_peach": "#F9EEE9", "pastel_lavender": "#F0EDF6",
        "pastel_rose": "#F9E9E9", "text": "#202B38", "muted": "#667482",
        "border": "#D9E0E6", "gray": "#E9EEF2", "navy": "#24364A",
        "navy_deep": "#1B2A3A", "navy_hover": "#31485F", "navy_selected": "#DCEDEF",
        "blue_primary": "#0F6B78", "blue_hover": "#0B5964", "blue_light": "#E8F2F3",
        "green": "#28745C", "green_light": "#E7F2EC", "success_bg": "#E7F2EC",
        "success_fg": "#21684F", "warning_bg": "#FFF4E5", "warning_fg": "#9A5B13",
        "danger_bg": "#FBEAEA", "danger_fg": "#A33B3B", "white": "#FFFFFF",
        "sidebar_text": "#F3F6F8", "sidebar_muted": "#B7C3CD", "sidebar_border": "#34495D",
    }
    PALETTE.clear()
    PALETTE.update(palette)
    LEGACY_PALETTE.clear()
    LEGACY_PALETTE.update(PALETTE)
    return THEME_MODE


def set_font_settings(family=None, size=None):
    global FONT_FAMILY_OVERRIDE, FONT_SIZE_OVERRIDE
    if family:
        FONT_FAMILY_OVERRIDE = family
    if size:
        try:
            FONT_SIZE_OVERRIDE = int(size)
        except Exception:
            pass
    family = FONT_FAMILY_OVERRIDE or FONT_FAMILY
    size = FONT_SIZE_OVERRIDE or 10
    FONTS.clear()
    FONTS.update({
        "body": (family, size),
        "small": (family, max(8, size - 1)),
        "section": (family, size, "bold"),
        "heading": (family, size + 3, "bold"),
        "title": (family, size + 5, "bold"),
        "mono": (family, max(8, size - 1)),
    })
    return FONTS["body"]


def apply_theme_mode(root, ttk_style=None, mode=None):
    """Apply light/dark theme and refresh the centralized ttk styles."""
    if mode:
        set_theme_mode(mode)
    apply_unified_theme(root, ttk_style)
    try:
        apply_oracle_fusion_component_styles(ttk_style)
    except Exception:
        pass
    return THEME_MODE
