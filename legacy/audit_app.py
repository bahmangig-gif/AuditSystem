
"""Compatibility facade: UI tabs are separated into focused mixins."""

import json
import tkinter as tk
from tkinter import ttk, messagebox

from database.connection import connect as db_connect
from database.migrations import ensure_schema
from config.settings import DATABASE_PATH

from ui.views.record_navigation import RecordNavigationMixin
from ui.views.project_view import ProjectViewMixin
from ui.views.dashboard_view import DashboardViewMixin
from ui.views.risk_view import RiskViewMixin
from ui.views.workpaper_view import WorkpaperViewMixin
from ui.views.finding_view import FindingViewMixin
from ui.views.benford_view import BenfordViewMixin
from ui.views.analysis_view import AnalysisViewMixin
from ui.views.sampling_view import SamplingViewMixin
from ui.views.trial_balance_view import TrialBalanceViewMixin
from ui.views.report_view import ReportViewMixin
from ui.views.report_center_view import ReportCenterViewMixin
from ui.views.team_view import TeamViewMixin
from ui.views.team_workspace_view import TeamWorkspaceViewMixin
from ui.views.audit_test_view import AuditTestViewMixin
from ui.views.audit_file_view import AuditFileViewMixin
from ui.views.audit_traceability_view import AuditTraceabilityViewMixin
from ui.views.document_center_view import DocumentCenterViewMixin
from ui.views.misstatement_view import MisstatementViewMixin
from ui.views.engagement_assessment_view import EngagementAssessmentViewMixin
from ui.views.approval_center_view import ApprovalCenterViewMixin
from ui.views.unified_audit_execution_view import UnifiedAuditExecutionViewMixin
from ui.views.internal_control_view import InternalControlViewMixin
from ui.views.control_deficiency_view import ControlDeficiencyViewMixin
from ui.views.risk_center_view import RiskCenterViewMixin
from ui.views.coso_framework_view import CosoFrameworkViewMixin
from ui.views.checklist_center_view import ChecklistCenterViewMixin
from ui.views.template_center_view import TemplateCenterViewMixin
from ui.views.workbench_view import WorkbenchViewMixin
from ui.table_interactions import attach_table_interactions
from ui.ui_resizing import attach_treeview_resizing
from ui.form_layouts import FormLayoutEditor
from ui.form_template_library import FormTemplateLibrary
from core.operational_forms import OperationalFormService, FIELD_TYPES
from ui.navigation_registry import NAVIGATION_GROUP_BY_TITLE, NAVIGATION_GROUP_ORDER, validate_navigation_titles
from ui.keyboard_shortcuts import install_keyboard_shortcuts

from services.application_services import ApplicationServices
from ui.views.planning_center_view import PlanningCenterView
from ui.revenue_sales_library_view import RevenueSalesLibraryView
from core.visual_profiles import BUILTIN_VISUAL_PROFILES, THEME_PALETTES, merge_visual_profiles, user_visual_profiles
from core.workspace_docking import WorkspaceDockingManager
from core.pastel_theme import (
    PALETTE, FONTS, LEGACY_PALETTE, apply_unified_theme,
    apply_oracle_fusion_component_styles, style_window, style_text_widget,
    get_font, get_color, get_theme_mode, set_theme_mode, set_font_settings,
)


class AuditApp(
    RecordNavigationMixin,
    ProjectViewMixin,
    DashboardViewMixin,
    RiskViewMixin,
    WorkpaperViewMixin,
    FindingViewMixin,
    BenfordViewMixin,
    AnalysisViewMixin,
    SamplingViewMixin,
    TrialBalanceViewMixin,
    ReportViewMixin,
    ReportCenterViewMixin,
    TeamViewMixin,
    TeamWorkspaceViewMixin,
    AuditTestViewMixin,
    AuditFileViewMixin,
    AuditTraceabilityViewMixin,
    DocumentCenterViewMixin,
    MisstatementViewMixin,
    EngagementAssessmentViewMixin,
    ApprovalCenterViewMixin,
    UnifiedAuditExecutionViewMixin,
    InternalControlViewMixin,
    ControlDeficiencyViewMixin,
    RiskCenterViewMixin,
    CosoFrameworkViewMixin,
    ChecklistCenterViewMixin,
    TemplateCenterViewMixin,
    WorkbenchViewMixin
):

    def __init__(self, root):
        self.root = root
        self.root.title("سامانه آفلاین مدیریت و تحلیل حسابرسی")
        self.root.geometry("1220x810")
        self.root.minsize(1000, 650)

        self.db_path = str(DATABASE_PATH)
        self.services = ApplicationServices()

        self.benford_service = self.services.benford
        self.beneish_service = self.services.beneish
        self.sampling_service = self.services.sampling
        self.trial_balance_service = self.services.trial_balance_tools

        self.projects = []
        self.selected_samples = []
        self.sample_seed = None

        self.active_member_id = None
        self.active_member = None
        self.project_members = []

        self.init_db()
        self.create_widgets()
        # All table column separators are draggable; persist user widths globally.
        self.ui_layout_settings_path = str(__import__("pathlib").Path(self.db_path).with_name("ui_layout_settings.json"))
        self._attached_resizable_tables = attach_treeview_resizing(self.root, self.ui_layout_settings_path)
        self.load_projects()

    def setup_audit_planning_tab(self):
        """Build the current, independent planning center (replacement for A/C)."""
        self.audit_planning_view = PlanningCenterView(
            self.tab_audit_planning,
            db_path=self.db_path,
            project_id_provider=self.get_current_project_id,
            on_status=self._planning_status,
        )

    def setup_revenue_sales_library_tab(self):
        """Mount the versioned revenue library inside the existing workspace shell."""
        self.revenue_sales_library_view = RevenueSalesLibraryView(
            self.tab_revenue_sales_library,
            db_path=self.db_path,
            project_id_provider=self.get_current_project_id,
            on_status=self._revenue_sales_library_status,
        )
        self.revenue_sales_library_view.pack(fill="both", expand=True)

    def _revenue_sales_library_status(self, message):
        messagebox.showinfo("کتابخانه فروش و درآمد", message, parent=self.root)

    def _planning_status(self, message):
        messagebox.showinfo("کاربرگ برنامه‌ریزی", message, parent=self.root)

    def refresh_linked_records(self):
        """Refresh modules affected by planning, risk, and execution changes."""
        for marker, refresh in (
            ("tree_risks", "refresh_risks"),
            ("internal_control_tree", "refresh_internal_controls"),
            ("risk_center_canvas", "refresh_risk_center"),
            ("integrated_risk_tree", "refresh_integrated_risks"),
        ):
            if hasattr(self, marker):
                getattr(self, refresh)()
        self.refresh_dashboard()
        self.refresh_audit_traceability()
        self.refresh_workbench()

    def open_audit_planning_section(self, ref=None, title=None, mode="planning"):
        """Open a section in the current planning center; legacy A/C modes are ignored."""
        self.show_workspace(self.tab_audit_planning, "مرکز برنامه‌ریزی حسابرسی")
        view = getattr(self, "audit_planning_view", None)
        if view is not None:
            view.select_section(ref=ref, title=title)

    def get_conn(self):
        return db_connect(self.db_path)

    def init_db(self):
        ensure_schema()

    def clear_tree(self, tree):
        for item in tree.get_children():
            tree.delete(item)

    def make_tree(self, parent, columns):
        """columns: [(key, Persian heading, width), ...]."""

        frame = ttk.Frame(parent)
        frame.pack(fill="both", expand=True, padx=10, pady=6)

        keys = [item[0] for item in columns]

        tree = ttk.Treeview(
            frame,
            columns=keys,
            show="headings"
        )

        for key, heading, width in columns:
            tree.heading(key, text=heading)
            tree.column(
                key,
                width=width,
                anchor="center",
                stretch=True
            )

        scroll_y = ttk.Scrollbar(
            frame,
            orient="vertical",
            command=tree.yview
        )

        scroll_x = ttk.Scrollbar(
            frame,
            orient="horizontal",
            command=tree.xview
        )

        tree.configure(
            yscrollcommand=scroll_y.set,
            xscrollcommand=scroll_x.set
        )

        frame.rowconfigure(0, weight=1)
        frame.columnconfigure(0, weight=1)

        tree.grid(row=0, column=0, sticky="nsew")
        attach_table_interactions(tree, self.root)
        scroll_y.grid(row=0, column=1, sticky="ns")
        scroll_x.grid(row=1, column=0, sticky="ew")

        return tree

    def create_widgets(self):
        """Phase 30: modern RTL workspace with a right-side module navigator.

        The existing tab frames remain intact as internal workspaces. Hiding the
        notebook tabs avoids rewriting the mature view mixins and preserves all
        existing callbacks, services, and database interactions.
        """
        style = ttk.Style(self.root)
        self.style = style
        apply_unified_theme(self.root, style)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        # Enterprise Professional design system (Phase 35 visual refresh).
        # Keep compatibility aliases for older view mixins.
        # Classic Financial Office: familiar Microsoft Office + accounting desktop visual language.
        # Oracle Fusion Cloud-inspired visual language. Keep the legacy token
        # names so existing view mixins remain compatible with the new palette.
        self.palette = dict(PALETTE)
        self.palette.update({
            "ivory": "#F4F6F8", "surface": "#FFFFFF", "text": "#202B38",
            "muted": "#667482", "border": "#D9E0E6", "gray": "#E9EEF2",
            "navy": "#24364A", "navy_deep": "#1B2A3A", "navy_hover": "#31485F",
            "navy_selected": "#DCEDEF", "blue_primary": "#0F6B78",
            "blue_hover": "#0B5964", "blue_light": "#E8F2F3",
            "white": "#FFFFFF", "sidebar_text": "#F3F6F8",
            "sidebar_muted": "#B7C3CD", "sidebar_border": "#34495D",
        })
        self.classic_palette = LEGACY_PALETTE
        c = self.palette
        style.configure(".", font=FONTS["body"])
        self.root.configure(bg=c["ivory"])
        style.configure("TFrame", background=c["ivory"])
        style.configure("Card.TFrame", background=c["surface"])
        style.configure("Sidebar.TFrame", background=c["navy_deep"])
        style.configure("TLabel", background=c["ivory"], foreground=c["text"], font=FONTS["body"])
        style.configure("Header.TLabel", background=c["surface"], foreground=c["navy"], font=FONTS["heading"])
        style.configure("WorkspaceBreadcrumb.TLabel", background=c["surface"], foreground=c["muted"], font=FONTS["small"])
        style.configure("WorkspaceContext.TLabel", background=c["surface"], foreground=c["blue_primary"], font=FONTS["small"])
        style.configure("Muted.TLabel", background=c["surface"], foreground=c["muted"], font=FONTS["small"])
        style.configure("SidebarHeader.TLabel", background=c["navy_deep"], foreground=c["white"], font=get_font("heading"))
        style.configure("SidebarGroup.TLabel", background=c["navy_deep"], foreground="#91A6B8", font=get_font("section"))
        style.configure("SidebarMuted.TLabel", background=c["navy_deep"], foreground=c["sidebar_muted"], font=FONTS["small"])
        style.configure("Nav.TButton", font=FONTS["body"], padding=(10, 9), anchor="e", background=c["navy_deep"], foreground=c["sidebar_text"], bordercolor=c["navy_deep"], focusthickness=0)
        style.configure("NavCollapsed.TButton", font=get_font("heading"), padding=(8, 9), anchor="center", background=c["navy_deep"], foreground=c["sidebar_text"], bordercolor=c["navy_deep"], focusthickness=0)
        style.map("NavCollapsed.TButton", background=[("active", c["navy_hover"])], foreground=[("active", c["white"])])
        style.configure("NavCollapsedActive.TButton", font=get_font("heading"), padding=(8, 9), anchor="center", background=c["blue_primary"], foreground=c["white"], bordercolor=c["blue_primary"], focusthickness=0)
        style.map("NavCollapsedActive.TButton", background=[("active", c["blue_hover"])], foreground=[("active", c["white"])])
        style.map("Nav.TButton", background=[("active", c["navy_hover"])], foreground=[("active", c["white"])])
        style.configure("NavActive.TButton", font=get_font("section"), padding=(10, 9), anchor="e", background=c["blue_primary"], foreground=c["white"], bordercolor=c["blue_primary"], focusthickness=0)
        style.map("NavActive.TButton", background=[("active", c["blue_hover"])], foreground=[("active", c["white"])])
        style.configure("Primary.TButton", font=get_font("section"), padding=(11, 7), background=c["blue_primary"], foreground=c["white"], bordercolor=c["blue_primary"])
        style.map("Primary.TButton", background=[("active", c["blue_hover"])], foreground=[("active", c["white"])])
        style.configure("TCombobox", padding=5, font=FONTS["body"], fieldbackground=c["surface"], foreground=c["text"])
        style.configure("WorkspaceTab.TButton", font=FONTS["small"], padding=(10, 7), background=c["gray"], foreground=c["text"], bordercolor=c["border"])
        style.map("WorkspaceTab.TButton", background=[("active", c["blue_light"])])
        style.configure("WorkspaceTabActive.TButton", font=get_font("section"), padding=(10, 7), background=c["blue_primary"], foreground=c["white"], bordercolor=c["blue_primary"])
        style.map("WorkspaceTabActive.TButton", background=[("active", c["blue_hover"])], foreground=[("active", c["white"])])
        style.configure("Treeview", background=c["surface"], fieldbackground=c["surface"], foreground=c["text"], rowheight=30, font=FONTS["body"])
        style.configure("Treeview.Heading", background=c["blue_light"], foreground=c["navy"], font=FONTS["section"], padding=7, relief="flat")
        style.map("Treeview", background=[("selected", c["blue_light"])], foreground=[("selected", c["navy"])])
        style.configure("TEntry", padding=7, fieldbackground=c["surface"], foreground=c["text"])
        style.configure("TCombobox", padding=7, fieldbackground=c["surface"], foreground=c["text"])
        style.configure("TButton", font=FONTS["body"], padding=(10, 7))
        style.configure("Secondary.TButton", font=FONTS["body"], padding=(10, 7),
                        background=c["gray"], foreground=c["text"], bordercolor=c["border"])
        style.map("Secondary.TButton", background=[("active", c["blue_light"])])
        style.configure("Danger.TButton", font=FONTS["body"], padding=(10, 7),
                        background="#A83B45", foreground=c["white"], bordercolor="#A83B45")
        style.map("Danger.TButton", background=[("active", "#8F2F38")])
        style.configure("TLabelframe", background=c["surface"], bordercolor=c["border"], relief="solid")
        style.configure("TLabelframe.Label", background=c["surface"], foreground=c["navy"],
                        font=FONTS["section"])
        style.configure("TCheckbutton", background=c["surface"], foreground=c["text"], font=FONTS["body"])
        style.configure("TRadiobutton", background=c["surface"], foreground=c["text"], font=FONTS["body"])
        style.configure("Treeview", background=c["surface"], fieldbackground=c["surface"],
                        foreground=c["text"], rowheight=34, font=FONTS["body"], bordercolor=c["border"])
        style.configure("Treeview.Heading", background=c["blue_light"], foreground=c["navy"],
                        font=FONTS["section"], padding=(9, 9), relief="flat")
        style.map("Treeview", background=[("selected", c["blue_light"])],
                  foreground=[("selected", c["navy"])])
        style.configure("TScrollbar", background=c["gray"], troughcolor=c["ivory"],
                        bordercolor=c["ivory"], arrowsize=13)
        # Make native splitter handles visibly discoverable and comfortable to drag.
        style.configure("TPanedwindow", sashthickness=9, sashrelief="raised", sashpad=2)
        style.configure("FormHint.TLabel", background=c["surface"], foreground=c["muted"], font=FONTS["small"])
        style.configure("FormRequired.TLabel", background=c["surface"], foreground="#A83B45", font=FONTS["body"])
        # Phase 2: normalize common controls after legacy-compatible styles are
        # registered, so every existing module inherits the same Fusion rules.
        apply_oracle_fusion_component_styles(style, c)
        # The active workspace uses a plain frame host, not ttk.Notebook.
        # This removes the global tab strip structurally and is theme-independent.
        self.root.title("AuditSystem | محیط یکپارچه مدیریت حسابرسی")
        self.root.geometry("1360x850")
        self.root.minsize(1050, 680)

        shell = ttk.Frame(self.root, padding=10)
        shell.pack(fill="both", expand=True)
        self.main_shell = shell

        # A custom right-to-left menu strip is used instead of the native
        # Windows/Tk menu bar, whose cascade ordering is platform-dependent.
        self.classic_menu_bar = ttk.Frame(shell, style="Card.TFrame", padding=(6, 4))
        self.classic_menu_bar.pack(fill="x", pady=(0, 8))

        header = ttk.Frame(shell, style="Card.TFrame", padding=(16, 10))
        header.pack(fill="x", pady=(0, 10))
        header.columnconfigure(0, weight=1)
        brand = ttk.Frame(header, style="Card.TFrame")
        brand.grid(row=0, column=0, sticky="w")
        ttk.Label(brand, text="AuditSystem", style="Header.TLabel").pack(anchor="w")
        ttk.Label(brand, text="سامانه یکپارچه مدیریت و اجرای حسابرسی", style="Muted.TLabel").pack(anchor="w", pady=(2, 0))

        controls = ttk.Frame(header, style="Card.TFrame")
        controls.grid(row=0, column=1, sticky="e")
        ttk.Label(controls, text="پرونده فعال:", style="Muted.TLabel").pack(side="right", padx=(8, 4))
        self.combo_project = ttk.Combobox(controls, state="readonly", width=30)
        self.combo_project.pack(side="right", padx=4, pady=5)
        self.combo_project.bind("<<ComboboxSelected>>", self.on_project_selected)
        ttk.Button(controls, text="＋ پرونده جدید", style="Primary.TButton", command=self.popup_new_project).pack(side="right", padx=4)
        ttk.Label(controls, text="عضو فعال:", style="Muted.TLabel").pack(side="right", padx=(12, 4))
        self.combo_active_member = ttk.Combobox(controls, state="readonly", width=24)
        self.combo_active_member.pack(side="right", padx=4, pady=5)
        self.combo_active_member.bind("<<ComboboxSelected>>", self.on_active_member_selected)
        ttk.Button(controls, text="گزارش یکپارچه", style="Primary.TButton", command=self.export_project_data).pack(side="right", padx=(8, 0))
        self.lbl_active_member = ttk.Label(header, text="عضو فعالی انتخاب نشده است", style="Muted.TLabel")
        self.lbl_active_member.grid(row=1, column=0, columnspan=2, sticky="e", pady=(7, 0))

        body = ttk.Frame(shell)
        body.pack(fill="both", expand=True)
        body.rowconfigure(0, weight=1)
        body.columnconfigure(0, weight=1)

        # The application shell itself is a native, directly resizable splitter.
        # Users can drag the sash between navigation and workspace with the mouse.
        self.main_panes = ttk.Panedwindow(body, orient="horizontal")
        self.main_panes.grid(row=0, column=0, sticky="nsew")
        workspace_area = ttk.Frame(self.main_panes)
        workspace_area.columnconfigure(0, weight=1)
        # Classic horizontal module tabs, with a native Office-style menu above.
        self.workspace_tabs_bar = ttk.Frame(workspace_area, style="Card.TFrame", padding=(5, 4))
        self.workspace_tabs_bar.grid(row=0, column=0, sticky="ew", pady=(0, 7))
        self.workspace_tabs_canvas = tk.Canvas(self.workspace_tabs_bar, height=34, bg="#E7EBF0", highlightthickness=0, bd=0)
        self.workspace_tabs_scroll = ttk.Scrollbar(self.workspace_tabs_bar, orient="horizontal", command=self.workspace_tabs_canvas.xview)
        self.workspace_tabs_canvas.configure(xscrollcommand=self.workspace_tabs_scroll.set)
        # RTL tab strip: the right edge is the logical start of the Persian tab order.
        self.workspace_tabs_canvas.pack(side="top", fill="x", expand=True)
        self.workspace_tabs_scroll.pack(side="bottom", fill="x")
        self.workspace_tabs_inner = ttk.Frame(self.workspace_tabs_canvas, style="Card.TFrame")
        self.workspace_tabs_window = self.workspace_tabs_canvas.create_window(
            (0, 0), window=self.workspace_tabs_inner, anchor="ne", height=34
        )
        self.workspace_tabs_inner.bind("<Configure>", self._position_workspace_tabs)
        self.workspace_tabs_canvas.bind("<Configure>", self._position_workspace_tabs)
        self._opened_workspace_titles = []
        self._workspace_tab_buttons = {}
        self.workspace_header = ttk.Frame(workspace_area, style="Card.TFrame", padding=(14, 9))
        self.workspace_header.grid(row=1, column=0, sticky="ew", pady=(0, 8))
        self.workspace_header.columnconfigure(0, weight=1)
        self.workspace_title = ttk.Label(
            self.workspace_header, text="▣ داشبورد", style="Header.TLabel", anchor="e"
        )
        self.workspace_title.grid(row=0, column=0, sticky="e")
        self.workspace_breadcrumb = ttk.Label(
            self.workspace_header, text="سامانه  ‹  نمای کلی  ‹  داشبورد",
            style="WorkspaceBreadcrumb.TLabel", anchor="e"
        )
        self.workspace_breadcrumb.grid(row=1, column=0, sticky="e", pady=(3, 0))
        self.workspace_context = ttk.Label(
            self.workspace_header, text="پرونده‌ای انتخاب نشده است",
            style="WorkspaceContext.TLabel", anchor="w"
        )

        # Context-aware Office-style ribbon: common commands stay in a stable
        # location while related workflow shortcuts adapt to the active module.
        self.workspace_ribbon = ttk.Frame(workspace_area, style="Card.TFrame", padding=(6, 5))
        self.workspace_ribbon.grid(row=2, column=0, sticky="ew", pady=(0, 7))

        self.workspace_host = ttk.Frame(workspace_area)
        self.workspace_host.grid(row=3, column=0, sticky="nsew")
        self.workspace_host.rowconfigure(0, weight=1)
        self.workspace_host.columnconfigure(0, weight=1)
        workspace_area.rowconfigure(3, weight=1)

        self.tab_projects = ttk.Frame(self.workspace_host)
        self.tab_archive = ttk.Frame(self.workspace_host)
        self.tab_dashboard = ttk.Frame(self.workspace_host)
        self.tab_report_center = ttk.Frame(self.workspace_host)
        self.tab_risks = ttk.Frame(self.workspace_host)
        self.tab_workpapers = ttk.Frame(self.workspace_host)
        self.tab_findings = ttk.Frame(self.workspace_host)
        self.tab_benford = ttk.Frame(self.workspace_host)
        self.tab_ratios = ttk.Frame(self.workspace_host)
        self.tab_sampling = ttk.Frame(self.workspace_host)
        self.tab_tb = ttk.Frame(self.workspace_host)
        self.tab_team = ttk.Frame(self.workspace_host)
        self.tab_team_workspace = ttk.Frame(self.workspace_host)
        self.tab_audit_planning = ttk.Frame(self.workspace_host)
        self.tab_audit_tests = ttk.Frame(self.workspace_host)
        self.tab_audit_file = ttk.Frame(self.workspace_host)
        self.tab_audit_traceability = ttk.Frame(self.workspace_host)
        self.tab_documents = ttk.Frame(self.workspace_host)
        self.tab_misstatements = ttk.Frame(self.workspace_host)
        self.tab_engagement_assessment = ttk.Frame(self.workspace_host)
        self.tab_approval_center = ttk.Frame(self.workspace_host)
        self.tab_unified_execution = ttk.Frame(self.workspace_host)
        self.tab_internal_controls = ttk.Frame(self.workspace_host)
        self.tab_control_deficiencies = ttk.Frame(self.workspace_host)
        self.tab_coso_framework = ttk.Frame(self.workspace_host)
        self.tab_checklists = ttk.Frame(self.workspace_host)
        self.tab_risk_center = ttk.Frame(self.workspace_host)
        self.tab_template_center = ttk.Frame(self.workspace_host)
        self.tab_revenue_sales_library = ttk.Frame(self.workspace_host)
        self.tab_workbench = ttk.Frame(self.workspace_host)

        # Backward-compatible module identity: (self.tab_approval_center, "۱۵. مرکز تأییدها")
        tabs = [
            (self.tab_dashboard, "داشبورد"),
            (self.tab_workbench, "میز کار پرونده"),
            (self.tab_template_center, "مرکز قالب‌ها"),
            (self.tab_revenue_sales_library, "کتابخانه ریسک و کنترل فروش و درآمد"),
            (self.tab_report_center, "مرکز جامع گزارشات"),
            (self.tab_projects, "مدیریت پرونده‌ها"),
            (self.tab_archive, "بایگانی پرونده‌ها"),
            (self.tab_risks, "ریسک‌ها"),
            (self.tab_workpapers, "کاربرگ‌ها"),
            (self.tab_audit_planning, "مرکز برنامه‌ریزی حسابرسی"),
            (self.tab_audit_tests, "برنامه‌ها و آزمون‌های حسابرسی"),
            (self.tab_sampling, "نمونه‌گیری"),
            (self.tab_tb, "تراز آزمایشی"),
            (self.tab_unified_execution, "اجرای یکپارچه حسابرسی"),
            (self.tab_internal_controls, "کنترل‌های داخلی"),
            (self.tab_control_deficiencies, "مرکز نارسایی‌های کنترل"),
            (self.tab_risk_center, "مرکز ریسک"),
            (self.tab_coso_framework, "چارچوب و چک‌لیست COSO"),
            (self.tab_checklists, "چک‌لیست‌های حسابرسی"),
            (self.tab_findings, "یافته‌ها و اقدامات اصلاحی"),
            (self.tab_misstatements, "تحریفات و اهمیت"),
            (self.tab_engagement_assessment, "ارزیابی نهایی پرونده"),
            (self.tab_approval_center, "مرکز تأییدها"),
            (self.tab_documents, "اسناد و درخواست مدارک"),
            (self.tab_audit_file, "کنترل کیفیت پرونده"),
            (self.tab_audit_traceability, "ردیابی حسابرسی"),
            (self.tab_team, "اعضای تیم"),
            (self.tab_team_workspace, "مرکز ارتباطات تیم"),
            (self.tab_benford, "تحلیل بنفورد"),
            (self.tab_ratios, "تحلیل M-Score"),
        ]
        for frame, title in tabs:
            frame.grid(row=0, column=0, sticky="nsew")
        self._tabs = tabs
        self.workspace_pages = {title: frame for frame, title in tabs}
        self._build_workspace_ribbon()
        self.workspace_docking = WorkspaceDockingManager(
            self.workspace_host, self.workspace_pages, on_change=self._on_docking_changed
        )


        sidebar = ttk.Frame(self.main_panes, style="Sidebar.TFrame", padding=9, width=272)
        sidebar.grid_propagate(False)
        self.sidebar_frame = sidebar
        self.workspace_area = workspace_area
        self.sidebar_side = "right"
        self.main_panes.add(workspace_area, weight=1)
        self.main_panes.add(sidebar, weight=0)
        self.main_panes.bind("<ButtonRelease-1>", self._on_shell_sash_release, add="+")
        self.main_panes.bind("<KeyRelease>", self._on_shell_sash_release, add="+")
        self.root.after_idle(self._restore_shell_sash)
        self.sidebar_collapsed = False
        self.sidebar_expanded_width = 272
        self.sidebar_collapsed_width = 76
        sidebar_canvas = tk.Canvas(
            sidebar, bg=c["navy_deep"], highlightthickness=0, width=244,
            xscrollincrement=24, yscrollincrement=36
        )
        self.sidebar_canvas = sidebar_canvas
        sidebar_scrollbar = ttk.Scrollbar(sidebar, orient="vertical", command=sidebar_canvas.yview)
        sidebar_hscrollbar = ttk.Scrollbar(sidebar, orient="horizontal", command=sidebar_canvas.xview)
        sidebar_canvas.pack(side="left", fill="both", expand=True)
        sidebar_scrollbar.pack(side="right", fill="y")
        sidebar_hscrollbar.pack(side="bottom", fill="x")
        sidebar_canvas.configure(
            yscrollcommand=sidebar_scrollbar.set,
            xscrollcommand=sidebar_hscrollbar.set
        )
        sidebar_content = ttk.Frame(sidebar_canvas, style="Sidebar.TFrame")
        sidebar_window = sidebar_canvas.create_window((0, 0), window=sidebar_content, anchor="nw")

        def sync_sidebar_scrollregion(_event=None):
            sidebar_canvas.update_idletasks()
            required_width = sidebar_content.winfo_reqwidth()
            visible_width = sidebar_canvas.winfo_width()
            # Keep a minimum viewport width, but allow long module labels to
            # extend beyond it and become reachable via the horizontal bar.
            sidebar_canvas.itemconfigure(sidebar_window, width=max(required_width, visible_width))
            sidebar_canvas.configure(scrollregion=sidebar_canvas.bbox("all"))

        sidebar_content.bind("<Configure>", sync_sidebar_scrollregion)
        sidebar_canvas.bind("<Configure>", sync_sidebar_scrollregion)

        def sidebar_mousewheel(event):
            if getattr(event, "state", 0) & 0x0001:  # Shift + wheel => horizontal
                sidebar_canvas.xview_scroll(-1 if event.delta > 0 else 1, "units")
            else:
                sidebar_canvas.yview_scroll(-1 if event.delta > 0 else 1, "units")
            return "break"

        sidebar_canvas.bind("<MouseWheel>", sidebar_mousewheel)
        sidebar_content.bind("<MouseWheel>", sidebar_mousewheel)
        sidebar_canvas.bind("<Shift-MouseWheel>", sidebar_mousewheel)
        sidebar_content.bind("<Shift-MouseWheel>", sidebar_mousewheel)
        self.sidebar_toggle = ttk.Button(
            sidebar_content, text="◀ جمع‌کردن منو", style="Nav.TButton",
            command=self.toggle_sidebar
        )
        self.sidebar_toggle.pack(fill="x", pady=(2, 8))
        self.sidebar_header_label = ttk.Label(sidebar_content, text="ناوبری سامانه", style="SidebarHeader.TLabel")
        self.sidebar_header_label.pack(anchor="e", pady=(4, 10))
        self.nav_search_var = tk.StringVar()
        self.sidebar_search_label = ttk.Label(sidebar_content, text="جستجوی ماژول", style="SidebarMuted.TLabel")
        self.sidebar_search_label.pack(anchor="e")
        self.sidebar_search_entry = ttk.Entry(sidebar_content, textvariable=self.nav_search_var, justify="right")
        self.sidebar_search_entry.pack(fill="x", pady=(3, 10), ipady=5)
        self.nav_buttons = []
        self._nav_items = []
        self._nav_group_labels = []
        self._nav_group_label_by_name = {}
        self._nav_group_items = {group: [] for group in NAVIGATION_GROUP_ORDER}
        self._expanded_nav_group = "میزکار من"
        group_titles = NAVIGATION_GROUP_BY_TITLE
        missing_groups = validate_navigation_titles(title for _frame, title in tabs)
        if missing_groups:
            raise ValueError(f"Navigation titles missing group definitions: {missing_groups}")
        for group in NAVIGATION_GROUP_ORDER:
            group_label = ttk.Label(sidebar_content, text=f"{self._navigation_group_icon(group)}  {group}", style="SidebarGroup.TLabel", cursor="hand2")
            group_label.bind("<Button-1>", lambda _event, g=group: self.toggle_navigation_group(g))
            group_label.pack(anchor="e", pady=(9, 3))
            self._nav_group_labels.append(group_label)
            self._nav_group_label_by_name[group] = group_label
        for frame, title in tabs:
            group = group_titles[title]
            icon = self._module_icon(title)
            btn = ttk.Button(sidebar_content, text=f"{icon}  {title}", style="Nav.TButton", command=lambda f=frame, t=title: self.show_workspace(f, t))
            btn.bind("<MouseWheel>", sidebar_mousewheel)
            btn.bind("<Shift-MouseWheel>", sidebar_mousewheel)
            self.nav_buttons.append(btn)
            self._nav_items.append((btn, title, frame, icon))
            self._nav_group_items[group].append((btn, title, frame, icon))
            btn.bind("<Enter>", lambda event, t=title: self._show_nav_tooltip(event, t))
            btn.bind("<Leave>", self._hide_nav_tooltip)
        self._render_navigation_groups()
        # Contextual commands live beside the single navigation source.
        # The top strip is reserved for application-wide utilities only.
        self._build_sidebar_special_actions(sidebar_content)
        self._render_navigation_groups()
        self._build_classic_application_menu(self._tabs, group_titles)
        self._setup_keyboard_navigation()
        install_keyboard_shortcuts(self)
        self._load_ui_preferences()
        self.nav_search_var.trace_add("write", self.filter_navigation)
        # Fusion shell uses one persistent right-side navigator. The older
        # dropdown menu and global module-tab strip are intentionally hidden;
        # module-specific tabs inside each workspace remain untouched.
        # Phase 5 Management: keep the application menu visible.
        # self.classic_menu_bar.pack_forget()
        self.workspace_tabs_bar.grid_remove()
        self.show_workspace(self.tab_dashboard, "داشبورد")

        # All original view setup routines are retained without modification.
        self.setup_project_tab()
        self.setup_archive_tab()
        self.setup_dashboard_tab()
        self.setup_report_center_tab()
        self.setup_risk_tab()
        self.setup_workpaper_tab()
        self.setup_finding_tab()
        self.setup_benford_tab()
        self.setup_ratio_tab()
        self.setup_sampling_tab()
        self.setup_trial_balance_tab()
        self.setup_team_tab()
        self.setup_team_workspace_tab()
        self.setup_audit_planning_tab()
        self.setup_audit_test_tab()
        self.setup_audit_file_tab()
        self.setup_audit_traceability_tab()
        self.setup_workbench_tab()
        self.setup_document_center_tab()
        self.setup_misstatement_tab()
        self.setup_engagement_assessment_tab()
        self.setup_approval_center_tab()
        self.setup_unified_audit_execution_tab()
        self.setup_internal_control_tab()
        self.setup_control_deficiency_tab()
        self.setup_risk_center_tab()
        self.setup_coso_framework_tab()
        self.setup_checklist_center_tab()
        self.setup_template_center_tab()
        self.setup_revenue_sales_library_tab()
        try:
            self.root.after_idle(self.maximize_main_window)
        except Exception:
            self.maximize_main_window()

    def maximize_main_window(self):
        """Maximize the main application window cleanly across platforms."""
        try:
            self.root.update_idletasks()
        except Exception:
            pass
        try:
            self.root.state("zoomed")
            return
        except Exception:
            pass
        try:
            self.root.attributes("-zoomed", True)
            return
        except Exception:
            pass
        try:
            sw = self.root.winfo_screenwidth()
            sh = self.root.winfo_screenheight()
            if sw and sh:
                self.root.geometry(f"{sw}x{sh}+0+0")
        except Exception:
            pass

    def _navigate_adjacent_workspace(self, step):
        tabs = getattr(self, "_tabs", [])
        if not tabs:
            return
        cur_title = getattr(self, "workspace_title", None)
        cur_text = ""
        if cur_title is not None:
            try:
                cur_text = cur_title.cget("text").replace("▣", "").strip()
            except Exception:
                cur_text = ""
        titles = [t for _f, t in tabs]
        idx = 0
        for i, t in enumerate(titles):
            if t in cur_text or cur_text.endswith(t):
                idx = i
                break
        nxt_idx = (idx + step) % len(titles)
        frame, title = tabs[nxt_idx]
        self.show_workspace(frame, title)

    def _navigate_adjacent_workspace_next(self):
        self._navigate_adjacent_workspace(1)

    def _navigate_adjacent_workspace_prev(self):
        self._navigate_adjacent_workspace(-1)

    def _style_dialog(self, window, min_width=480, min_height=340):
        """Delegate window/form styling to the centralized theme module."""
        return style_window(window, min_width=min_width, min_height=min_height)

    def _build_sidebar_special_actions(self, parent):
        """Place workflow-specific commands beside the unified module navigator."""
        section = ttk.Label(parent, text="اقدامات تخصصی", style="SidebarGroup.TLabel")
        section.pack(anchor="e", pady=(12, 3))
        self._sidebar_action_section = section

        self._sidebar_action_buttons = []
        self._sidebar_action_menus = []

        for label, callback in (
            ("تکمیل چک‌لیست حسابرسی", self._open_complete_checklist_from_menu),
            ("تکمیل چک‌لیست COSO", self._open_coso_checklist_from_menu),
        ):
            button = ttk.Button(parent, text=f"☑️  {label}", style="Nav.TButton", command=callback)
            button.pack(fill="x", pady=2)
            self._sidebar_action_buttons.append(button)
        self._sidebar_action_section.pack_forget()
        for button in self._sidebar_action_buttons:
            button.pack_forget()

    def _build_classic_application_menu(self, tabs, group_titles):
        """Build the application utility strip; module navigation stays in sidebar."""
        if hasattr(self, "classic_menu_bar"):
            for child in self.classic_menu_bar.winfo_children():
                child.destroy()
        else:
            self.classic_menu_bar = ttk.Frame(self.main_shell, style="Card.TFrame", padding=(6, 4))
            self.classic_menu_bar.pack(fill="x", pady=(0, 8))

        self.classic_menu_buttons = {}
        self.classic_dropdown_menus = {}
        system_menu = tk.Menu(
            self.root, tearoff=False, font=get_font("small"),
            activebackground="#DCE8F5", activeforeground="#183B63",
            background="#FFFFFF", foreground="#24364B",
        )
        system_menu.add_command(label="راهنمای برنامه", command=self.open_help_center)
        system_menu.add_command(label="محیط کار و شخصی‌سازی", command=self.open_appearance_layout_hub)
        system_menu.add_separator()
        system_menu.add_command(
            label="بازگشت به داشبورد",
            command=lambda: self.show_workspace(self.tab_dashboard, "داشبورد"),
        )
        system_menu.add_separator()
        system_menu.add_command(label="خروج", command=self.root.destroy)
        system_button = ttk.Button(
            self.classic_menu_bar, text="⚙️  سامانه  ▾", style="Secondary.TButton",
            command=lambda m=system_menu: self._popup_rtl_application_menu(m, system_button),
        )
        system_button.pack(side="right", padx=2, pady=1)
        self.classic_menu_buttons[system_menu] = system_button
        self.classic_dropdown_menus["سامانه"] = system_menu

        for label, callback in (
            ("🔄 تازه‌سازی", self._refresh_active_workspace_shortcut),
            ("❔ راهنما", self.open_help_center),
            ("🎨 محیط کار و شخصی‌سازی", self.open_appearance_layout_hub),
            ("⌨️ میانبرهای صفحه‌کلید", self.open_keyboard_shortcuts_help),
        ):
            ttk.Button(self.classic_menu_bar, text=label, style="Secondary.TButton", command=callback).pack(
                side="right", padx=2, pady=1
            )

        self.nav_quick_bar = ttk.Frame(self.classic_menu_bar, style="Card.TFrame")
        self.nav_quick_bar.pack(side="right", padx=2)
        for label, callback in (
            ("◀ بخش بعدی", self._navigate_adjacent_workspace_next),
            ("بخش قبلی ▶", self._navigate_adjacent_workspace_prev),
            ("📊 داشبورد", lambda: self.show_workspace(self.tab_dashboard, "داشبورد")),
        ):
            ttk.Button(self.nav_quick_bar, text=label, style="Secondary.TButton", command=callback).pack(
                side="right", padx=2
            )

        # No module dropdowns are created here: the sidebar is the sole module index.
        try:
            self.root.configure(menu="")
        except tk.TclError:
            pass

    def _build_workspace_ribbon(self):
        """Create a compact, contextual command ribbon inspired by Office."""
        if not hasattr(self, "workspace_ribbon"):
            return
        self._workspace_ribbon_groups = {}
        self._workspace_ribbon_buttons = {}
        group_specs = (
            ("پرونده", "project"),
            ("عملیات", "workspace"),
            ("ارتباط فرایندی", "related"),
        )
        for caption, key in group_specs:
            group = ttk.LabelFrame(
                self.workspace_ribbon, text=caption, padding=(5, 2),
                style="Card.TLabelframe",
            )
            group.pack(side="right", padx=3, fill="y")
            self._workspace_ribbon_groups[key] = group

        
    def _ribbon_add_button(self, group_key, label, callback, action_key):
        group = self._workspace_ribbon_groups[group_key]
        button = ttk.Button(
            group, text=label, style="Secondary.TButton", command=callback,
        )
        button.pack(side="right", padx=2, pady=1, fill="y")
        self._workspace_ribbon_buttons[action_key] = button
        return button

    def _refresh_workspace_ribbon(self):
        """Update only contextual commands; never change the common ribbon layout."""
        if not hasattr(self, "_workspace_ribbon_buttons"):
            return
        title = getattr(self, "current_workspace_title", "داشبورد")
        # Save and print are shown only where the destination/action is explicit.
        contextual = {
            "مرکز برنامه‌ریزی حسابرسی": (),
            "مرکز جامع گزارشات": ("print",),
            "کنترل کیفیت پرونده": ("print",),
        }
        if "save" not in self._workspace_ribbon_buttons:
            self._ribbon_add_button("workspace", "💾 ذخیره", self._save_active_workspace_shortcut, "save")
        if "print" not in self._workspace_ribbon_buttons:
            self._ribbon_add_button("workspace", "🖨️ خروجی PDF", self._print_active_workspace_shortcut, "print")
        for key in ("save", "print"):
            button = self._workspace_ribbon_buttons[key]
            if key in contextual.get(title, ()):
                button.pack(side="right", padx=2, pady=1, fill="y")
            else:
                button.pack_forget()
        related_map = {
            "مرکز ریسک": ("مرکز برنامه‌ریزی حسابرسی", "برنامه‌ها و آزمون‌های حسابرسی", "ردیابی حسابرسی"),
            "مرکز برنامه‌ریزی حسابرسی": ("مرکز ریسک", "برنامه‌ها و آزمون‌های حسابرسی"),
            "برنامه‌ها و آزمون‌های حسابرسی": ("مرکز ریسک", "اجرای یکپارچه حسابرسی", "یافته‌ها و اقدامات اصلاحی"),
            "یافته‌ها و اقدامات اصلاحی": ("برنامه‌ها و آزمون‌های حسابرسی", "ردیابی حسابرسی"),
            "ردیابی حسابرسی": ("مرکز ریسک", "برنامه‌ها و آزمون‌های حسابرسی", "یافته‌ها و اقدامات اصلاحی"),
        }
        group = self._workspace_ribbon_groups["related"]
        for child in group.winfo_children():
            child.destroy()
        related_labels = {
            "مرکز ریسک": "مرکز ریسک", "مرکز برنامه‌ریزی حسابرسی": "برنامه‌ریزی",
            "برنامه‌ها و آزمون‌های حسابرسی": "برنامه‌ها و آزمون‌ها",
            "اجرای یکپارچه حسابرسی": "اجرای یکپارچه",
            "یافته‌ها و اقدامات اصلاحی": "یافته‌ها", "ردیابی حسابرسی": "ردیابی",
        }
        for related_title in related_map.get(title, ()):
            frame = getattr(self, "workspace_pages", {}).get(related_title)
            if frame is None:
                continue
            icon = self._module_icon(related_title)
            label = related_labels.get(related_title, related_title)
            ttk.Button(
                group, text=f"{icon} {label}", style="Secondary.TButton",
                command=lambda f=frame, t=related_title: self.show_workspace(f, t),
            ).pack(side="right", padx=2, pady=1, fill="y")
        if not group.winfo_children():
            group.pack_forget()
        else:
            group.pack(side="right", padx=3, fill="y")

    def _open_complete_checklist_from_menu(self):
        self.show_workspace(self.tab_checklists, "چک‌لیست‌های حسابرسی")
        if hasattr(self, "_switch_checklist_mode") and getattr(self, "chk_mode_var", None):
            if self.chk_mode_var.get() != "general":
                self._switch_checklist_mode("general")
        self.refresh_checklists_center()
        if hasattr(self, "_complete_selected_checklist"):
            self.root.after_idle(self._complete_selected_checklist)
            self.root.after(80, self._focus_checklist_popup_if_open)

    def _open_coso_checklist_from_menu(self):
        self.show_workspace(self.tab_checklists, "چک‌لیست‌های حسابرسی")
        if hasattr(self, "_switch_checklist_mode"):
            self._switch_checklist_mode("coso")
        self.refresh_checklists_center()
        if hasattr(self, "_open_coso_response_form"):
            self.root.after_idle(self._open_coso_response_form)
            self.root.after(80, self._focus_checklist_popup_if_open)


    def _focus_checklist_popup_if_open(self):
        for child in self.root.winfo_children():
            if child.winfo_exists() and child.winfo_class() == "Toplevel":
                if child.title() in ("فرم تکمیل چک‌لیست حسابرسی", "فرم پاسخ به پرسش انتخاب‌شده"):
                    try:
                        child.lift(self.root)
                        child.attributes("-topmost", True)
                        child.after(150, lambda w=child: (w.winfo_exists() and w.attributes("-topmost", False)))
                        child.focus_force()
                    except Exception:
                        pass

    def _popup_rtl_application_menu(self, menu, button):
        """Open a dropdown with its right edge aligned to its RTL menu button."""
        if button is None:
            return
        self.root.update_idletasks()
        menu_width = max(menu.winfo_reqwidth(), 120)
        x = button.winfo_rootx() + button.winfo_width() - menu_width
        y = button.winfo_rooty() + button.winfo_height()
        try:
            menu.tk_popup(max(0, x), y)
        finally:
            try:
                menu.grab_release()
            except tk.TclError:
                pass

    def _refresh_classic_workspace_tabs(self, active_title):
        """Render opened modules as compact, scrollable right-to-left document tabs."""
        if not hasattr(self, "workspace_tabs_inner"):
            return
        if active_title not in self._opened_workspace_titles:
            self._opened_workspace_titles.append(active_title)
        for child in self.workspace_tabs_inner.winfo_children():
            child.destroy()
        self._workspace_tab_buttons = {}
        # pack(side="right") places the first child at the right edge;
        # newest/active Persian workspace tab must therefore be rendered first.
        for title in reversed(self._opened_workspace_titles):
            frame = self.workspace_pages.get(title)
            active = title == active_title
            btn = ttk.Button(
                self.workspace_tabs_inner,
                text=(("● " if active else "") + f"{self._module_icon(title)}  {title}"),
                style="WorkspaceTabActive.TButton" if active else "WorkspaceTab.TButton",
                command=lambda f=frame, t=title: self.show_workspace(f, t),
            )
            btn.pack(side="right", padx=2, pady=1)
            self._workspace_tab_buttons[title] = btn
        self.workspace_tabs_canvas.update_idletasks()
        self._position_workspace_tabs()

    def _position_workspace_tabs(self, _event=None):
        """Keep the tab strip right-aligned and scroll from the Persian start."""
        if not hasattr(self, "workspace_tabs_canvas"):
            return
        canvas_width = max(1, self.workspace_tabs_canvas.winfo_width())
        content_width = max(canvas_width, self.workspace_tabs_inner.winfo_reqwidth())
        self.workspace_tabs_canvas.itemconfigure(
            self.workspace_tabs_window, width=content_width, height=34
        )
        self.workspace_tabs_canvas.coords(self.workspace_tabs_window, content_width, 0)
        self.workspace_tabs_canvas.configure(scrollregion=(0, 0, content_width, 34))
        self.workspace_tabs_canvas.xview_moveto(1.0)

    def _module_icon(self, title):
        """Return a clear, colorful Windows emoji icon for each workspace."""
        icons = {
            "داشبورد": "📊", "مرکز قالب‌ها": "🧩", "مرکز جامع گزارشات": "📑", "مدیریت پرونده‌ها": "🗂️",
            "بایگانی پرونده‌ها": "🗄️", "ریسک‌ها": "⚠️", "مرکز ریسک": "🎯",
            "کاربرگ‌ها": "📋", "مرکز برنامه‌ریزی حسابرسی": "🧭",
            "برنامه‌ها و آزمون‌های حسابرسی": "🧾",
            "نمونه‌گیری": "🔬", "تراز آزمایشی": "🧮", "اجرای یکپارچه حسابرسی": "⚙️",
            "کنترل‌های داخلی": "🛡️", "چارچوب و چک‌لیست COSO": "🧩",
            "چک‌لیست‌های حسابرسی": "☑️", "یافته‌ها و اقدامات اصلاحی": "🔎",
            "تحریفات و اهمیت": "📉", "ارزیابی نهایی پرونده": "📝",
            "مرکز تأییدها": "✅", "اسناد و درخواست مدارک": "📁",
            "کنترل کیفیت پرونده": "🏅", "ردیابی حسابرسی": "🔗",
            "اعضای تیم": "👥", "مرکز ارتباطات تیم": "💬",
            "تحلیل بنفورد": "📈", "تحلیل M-Score": "🧠",
        }
        keywords = {
            "گزارش": "📑", "پرونده": "🗂️", "ریسک": "🎯", "کاربرگ": "📋",
            "آزمون": "🧪", "نمونه": "🔬", "تراز": "🧮", "کنترل": "🛡️",
            "چک‌لیست": "☑️", "یافته": "🔎", "تحریف": "📉", "تأیید": "✅",
            "سند": "📁", "کیفیت": "🏅", "ردیابی": "🔗", "تیم": "👥",
            "بنفورد": "📈", "M-Score": "🧠", "داشبورد": "📊",
        }
        if title in icons:
            return icons[title]
        for key, icon in keywords.items():
            if key in title:
                return icon
        return "📌"

    def _navigation_group_icon(self, group):
        return {
            "میزکار من": "🏠", "مدیریت مأموریت": "🗂️",
            "برنامه‌ریزی و ریسک": "🎯", "اجرای حسابرسی": "🧪",
            "یافته‌ها و گزارش": "📊", "نظارت و کیفیت": "🛡️",
            "ابزارهای تخصصی": "🧰",
        }.get(group, "📁")

    def _build_workspace_tabs(self, active_title):
        """Deprecated compatibility hook; unified navigation has no global tab strip."""
        return None

    def _workspace_group_for_title(self, title):
        """Return the canonical workflow group for the workspace breadcrumb."""
        return NAVIGATION_GROUP_BY_TITLE.get(title, "فضای کاری")

    def _refresh_workspace_context(self):
        """Refresh the compact, factual context shown in the workspace header."""
        project_text = self.combo_project.get().strip() if hasattr(self, "combo_project") else ""
        if not project_text or project_text.startswith("ابتدا"):
            project_text = "پرونده‌ای انتخاب نشده است"
        else:
            project_text = f"پرونده: {project_text}"
        member = getattr(self, "active_member", None)
        if member and member.get("full_name"):
            project_text += f"  |  عضو: {member['full_name']}"
        self.workspace_context.config(text=project_text)

    def show_workspace(self, frame, title=None):
        """Select a module through the single navigation sidebar."""
        title = title or "فضای کاری"
        if title == "میز کار پرونده" and hasattr(self, "workbench_chain"):
            self.refresh_workbench()
        if hasattr(self, "workspace_docking") and title in self.workspace_pages:
            self.workspace_docking.show(title)
        else:
            frame.tkraise()
        if title != "داشبورد":
            self._apply_saved_workspace_layout(title, frame)
        group = self._workspace_group_for_title(title)
        self.current_workspace_title = title
        if group in NAVIGATION_GROUP_ORDER:
            self._expanded_nav_group = group
            if hasattr(self, "_nav_group_items"):
                self._render_navigation_groups()
        self.workspace_title.config(text=f"{self._module_icon(title)}  {title}")
        self.workspace_breadcrumb.config(text=f"سامانه  ‹  {group}  ‹  {title}")
        self._refresh_workspace_context()
        self._refresh_classic_workspace_tabs(title)
        self._refresh_workspace_ribbon()
        for button, button_title, _frame, _icon in self._nav_items:
            button.configure(style=("NavCollapsedActive.TButton" if self.sidebar_collapsed else "NavActive.TButton") if button_title == title else ("NavCollapsed.TButton" if self.sidebar_collapsed else "Nav.TButton"))

    def split_workspace(self, orientation="vertical"):
        """Dock the active workspace beside the most recently opened workspace."""
        active = getattr(self, "current_workspace_title", None)
        candidates = [t for t in reversed(getattr(self, "_opened_workspace_titles", []))
                      if t in self.workspace_pages and t != active]
        if not active or not candidates:
            messagebox.showinfo("چیدمان پنجره‌ها", "ابتدا یک فضای کاری دیگر را از منوی کناری باز کنید؛ سپس می‌توانید دو فضا را کنار هم قرار دهید.")
            return
        self.workspace_docking.split(candidates[0], orientation=orientation)

    def unsplit_workspace(self):
        if hasattr(self, "workspace_docking"):
            self.workspace_docking.unsplit(getattr(self, "current_workspace_title", None))

    def _on_docking_changed(self, state):
        self._save_ui_preferences()

    def toggle_sidebar(self):
        """Collapse the workflow navigator while preserving its accordion state."""
        self.sidebar_collapsed = not self.sidebar_collapsed
        if self.sidebar_collapsed:
            self.sidebar_frame.configure(width=self.sidebar_collapsed_width)
            self.sidebar_toggle.configure(text="▶", style="Nav.TButton")
            self.sidebar_header_label.pack_forget()
            self.sidebar_search_label.pack_forget()
            self.sidebar_search_entry.pack_forget()
        else:
            self.sidebar_frame.configure(width=self.sidebar_expanded_width)
            self.sidebar_toggle.configure(text="◀ جمع‌کردن منو", style="Nav.TButton")
            self.sidebar_header_label.pack_forget()
            self.sidebar_search_label.pack_forget()
            self.sidebar_search_entry.pack_forget()
            self.sidebar_header_label.pack(anchor="e", pady=(4, 10))
            self.sidebar_search_label.pack(anchor="e")
            self.sidebar_search_entry.pack(fill="x", pady=(3, 10), ipady=5)
        self._render_navigation_groups()
        self.root.after_idle(self._restore_shell_sash)

    def _show_nav_tooltip(self, event, title):
        if not self.sidebar_collapsed:
            return
        self._hide_nav_tooltip()
        tip = tk.Toplevel(self.root)
        tip.wm_overrideredirect(True)
        tip.configure(bg=PALETTE["surface"])
        label = tk.Label(tip, text=title, bg=PALETTE["surface"], fg=PALETTE["text"],
                       font=FONTS["body"], padx=8, pady=4, relief="solid", borderwidth=1)
        label.pack()
        tip.geometry(f"+{event.x_root + 14}+{event.y_root + 8}")
        self._nav_tooltip = tip

    def _hide_nav_tooltip(self, _event=None):
        tip = getattr(self, "_nav_tooltip", None)
        if tip is not None:
            try:
                tip.destroy()
            except tk.TclError:
                pass
            self._nav_tooltip = None

    def _render_navigation_groups(self):
        """Render a compact accordion navigator; search temporarily reveals matches."""
        if not hasattr(self, "_nav_group_items"):
            return
        query = self.nav_search_var.get().strip().casefold() if hasattr(self, "nav_search_var") else ""
        for group in NAVIGATION_GROUP_ORDER:
            label = self._nav_group_label_by_name[group]
            items = self._nav_group_items[group]
            matches = [item for item in items if not query or query in item[1].casefold()]
            expanded = bool(query and matches) or (not query and group == self._expanded_nav_group)
            label.pack_forget()
            if self.sidebar_collapsed:
                label.pack_forget()
            else:
                label.configure(text=f"{'－' if expanded else '＋'}  {group}")
                label.pack(anchor="e", pady=(9, 3))
            for button, title, _frame, _icon in items:
                button.pack_forget()
                is_active = title == getattr(self, "current_workspace_title", None)
                button.configure(style=("NavCollapsedActive.TButton" if is_active else "NavCollapsed.TButton") if self.sidebar_collapsed else ("NavActive.TButton" if is_active else "Nav.TButton"))
                if self.sidebar_collapsed:
                    if expanded:
                        button.configure(text=self._module_icon(title), width=3)
                        button.pack(fill="x", pady=3)
                elif expanded and (not query or query in title.casefold()):
                    button.configure(text=f"{self._module_icon(title)}  {title}", width=0)
                    button.pack(fill="x", pady=2)
        show_special_actions = (
            not self.sidebar_collapsed and not query
            and self._expanded_nav_group == "اجرای حسابرسی"
            and hasattr(self, "_sidebar_action_section")
        )
        if show_special_actions:
            self._sidebar_action_section.pack(anchor="e", pady=(12, 3))
            for button, label in zip(self._sidebar_action_buttons, (
                "▸  تکمیل چک‌لیست حسابرسی", "▸  تکمیل چک‌لیست COSO",
            )):
                button.configure(text=label, width=0)
                button.pack(fill="x", pady=2)
        elif hasattr(self, "_sidebar_action_section"):
            self._sidebar_action_section.pack_forget()
            for button in self._sidebar_action_buttons:
                button.pack_forget()
        if hasattr(self, "sidebar_canvas"):
            self.sidebar_canvas.update_idletasks()
            self.sidebar_canvas.configure(scrollregion=self.sidebar_canvas.bbox("all"))

    def toggle_navigation_group(self, group):
        """Expand one workflow group at a time to reduce menu overload."""
        if group not in NAVIGATION_GROUP_ORDER:
            return
        self._expanded_nav_group = "" if self._expanded_nav_group == group else group
        if hasattr(self, "nav_search_var") and self.nav_search_var.get().strip():
            self.nav_search_var.set("")
        self._render_navigation_groups()

    def filter_navigation(self, *_):
        """Search all modules; matching results are revealed across groups."""
        self._render_navigation_groups()

    def load_projects(self, select_id=None):

        previous_id = (
            select_id or self.get_current_project_id()
        )

        self.projects = [
            (r[0], r[1], r[2])
            for r in self.services.projects.active()
        ]

        self.combo_project["values"] = [
            f"{pid} - {name} ({period})"
            for pid, name, period in self.projects
        ]

        if self.projects:
            ids = [row[0] for row in self.projects]

            if previous_id in ids:
                self.combo_project.current(
                    ids.index(previous_id)
                )
            else:
                self.combo_project.current(0)

        else:
            self.combo_project.set(
                "ابتدا یک پرونده ایجاد کنید"
            )

        self.refresh_active_members()
        self.refresh_all_tabs()
        if hasattr(self, "team_workspace_inbox"):
            self.refresh_team_workspace()
        if hasattr(self, "workspace_context"):
            self._refresh_workspace_context()

    def get_current_project_id(self):

        index = self.combo_project.current()

        if 0 <= index < len(self.projects):
            return self.projects[index][0]

        return None

    def refresh_active_members(self):

        self.active_member_id = None
        self.active_member = None
        self.project_members = []

        if not hasattr(self, "combo_active_member"):
            return

        project_id = self.get_current_project_id()

        self.combo_active_member.set("")
        self.combo_active_member["values"] = []

        if not project_id:
            self.lbl_active_member.config(
                text="ابتدا پرونده را انتخاب کنید"
            )
            return

        self.project_members = (
            self.services.team.for_project(
                project_id,
                active_only=True
            )
        )

        member_labels = [
            f"{row[0]} - {row[1]} ({row[2]})"
            for row in self.project_members
        ]

        self.combo_active_member["values"] = member_labels

        if member_labels:
            self.lbl_active_member.config(
                text="لطفاً عضو فعال را انتخاب کنید"
            )
        else:
            self.lbl_active_member.config(
                text="این پرونده عضو فعال ندارد"
            )

    def on_active_member_selected(self, event=None):

        index = self.combo_active_member.current()

        if not (0 <= index < len(self.project_members)):
            self.active_member_id = None
            self.active_member = None
            if hasattr(self, "task_center_tree"):
                self._refresh_task_center()
            return

        row = self.project_members[index]

        self.active_member_id = row[0]

        self.active_member = {
            "id": row[0],
            "project_id": self.get_current_project_id(),
            "full_name": row[1],
            "role": row[2],
        }

        self.lbl_active_member.config(
            text=f"عضو جاری: {row[1]} ـ {row[2]}"
        )
        self._refresh_workspace_context()
        if hasattr(self, "team_workspace_inbox"):
            self.refresh_team_workspace()
        if hasattr(self, "approval_inbox_tree"):
            self.refresh_approval_center()
        if hasattr(self, "task_center_tree"):
            self._refresh_task_center()

    def get_active_member(self):

        if not self.active_member_id:
            return None

        project_id = self.get_current_project_id()

        if not project_id:
            return None

        member = self.services.team.get(
            self.active_member_id
        )

        if not member:
            self.refresh_active_members()
            return None

        if member[1] != project_id or not member[6]:
            self.refresh_active_members()
            return None

        return {
            "id": member[0],
            "project_id": member[1],
            "full_name": member[2],
            "role": member[3],
        }

    def on_project_selected(self, event=None):

        self.selected_samples = []
        self.sample_seed = None

        self.active_member_id = None
        self.active_member = None

        self.clear_tree(self.tree_samples)

        self.lbl_sample.config(
            text="برای این پرونده هنوز نمونه‌ای انتخاب نشده است."
        )

        self.refresh_active_members()
        self.refresh_all_tabs()
        self._refresh_workspace_context()

    def popup_new_project(self):
        self.popup_project_form()

    def refresh_all_tabs(self):

        current_project_id = self.get_current_project_id()
        for view_name in ("audit_planning_view", "book1_execution_view"):
            planning_view = getattr(self, view_name, None)
            if planning_view is not None:
                planning_view.set_project_context(current_project_id)

        self.refresh_project_list()
        self.refresh_risks()
        self.refresh_workpapers()
        self.refresh_findings()
        if hasattr(self, "document_center_status"):
            self.refresh_document_center()
        if hasattr(self, "misstatement_summary"):
            self.refresh_misstatements()
        if hasattr(self, "assessment_tree"):
            self.refresh_engagement_assessment()
        if hasattr(self, "approval_tree"):
            self.refresh_approval_center()
        if hasattr(self, "unified_gap_tree"):
            self.refresh_unified_execution()
        if hasattr(self, "internal_control_tree"):
            self.refresh_internal_controls()
        if hasattr(self, "deficiency_tree"):
            self.refresh_control_deficiencies()
        if hasattr(self, "risk_center_canvas"):
            self.refresh_risk_center()
        if hasattr(self, "integrated_risk_tree"):
            self.refresh_integrated_risks()
        if hasattr(self, "coso_tree"):
            self.refresh_coso_framework()
        if hasattr(self, "chk_lists_tree"):
            self.refresh_checklists_center()
        self.refresh_trial_balance()
        self.refresh_dashboard()
        self.refresh_team()
        if hasattr(self, "team_workspace_inbox"):
            self.refresh_team_workspace()
        self.refresh_audit_tests()
        self.refresh_audit_file_quality()
        self.refresh_audit_traceability()
        self.refresh_workbench()


    # ---------------- Phase 5 Management: UX personalization ----------------

    def _group_icon(self, group):
        icons = {
            "پرونده و تیم": "▤", "برنامه‌ریزی و اجرا": "☑", "ریسک و کنترل داخلی": "⚑",
            "نتایج و گزارش": "▥", "نظارت و کیفیت": "✪", "ابزارهای تحلیلی": "∿",
            "نمای کلی": "▣", "گزارشات و تحلیل": "▥", "سایر بخش‌ها": "▣",
        }
        return icons.get(group, "▣")

    def _setup_keyboard_navigation(self):
        """Enable arrow-key navigation in the right-side module navigator."""
        self._nav_focus_index = 0
        for button, title, frame, icon in self._nav_items:
            try:
                button.configure(takefocus=True)
            except Exception:
                pass
            button.bind("<Up>", lambda event: self._move_nav_focus(-1))
            button.bind("<Down>", lambda event: self._move_nav_focus(1))
            button.bind("<Return>", self._activate_nav)
            button.bind("<space>", self._activate_nav)
        self.root.bind("<Control-Right>", lambda event: self._navigate_adjacent_workspace_next())
        self.root.bind("<Control-Left>", lambda event: self._navigate_adjacent_workspace_prev())

    def _focus_navigation_search(self):
        """Ctrl+F focuses the module navigator filter without stealing form editing."""
        if hasattr(self, "sidebar_search_entry") and self.sidebar_search_entry.winfo_exists():
            self.sidebar_search_entry.focus_set()
            self.sidebar_search_entry.selection_range(0, "end")
            return "break"
        return None

    def _save_active_workspace_shortcut(self):
        """Ctrl+S invokes only a save operation whose target is unambiguous."""
        title = getattr(self, "current_workspace_title", "")
        messagebox.showinfo(
            "ذخیره سریع",
            "برای جلوگیری از ثبت اشتباه اطلاعات، ذخیره عمومی فقط در بخش‌هایی فعال است که مقصد ذخیره‌سازی مشخص دارند. لطفاً از دکمه «ثبت/ذخیره» همان فرم استفاده کنید.",
        )
        return "break"

    def _print_active_workspace_shortcut(self):
        """Ctrl+P routes to an existing PDF export when the active workspace supports it."""
        title = getattr(self, "current_workspace_title", "")
        if title == "مرکز جامع گزارشات" and hasattr(self, "_export_standard_report_pdf"):
            self._export_standard_report_pdf()
        elif title == "کنترل کیفیت پرونده" and hasattr(self, "export_audit_quality_report"):
            self.export_audit_quality_report("pdf")
        else:
            messagebox.showinfo(
                "چاپ",
                "برای این بخش هنوز خروجی چاپی مستقیمی تعریف نشده است. در صورت وجود، از دستور خروجی PDF یا گزارش چاپی همان بخش استفاده کنید.",
            )
        return "break"

    def _new_item_shortcut(self):
        """Ctrl+N creates a project only in the project-management workspace."""
        if getattr(self, "current_workspace_title", "") == "مدیریت پرونده‌ها":
            self.popup_new_project()
            return "break"
        return None

    def _refresh_active_workspace_shortcut(self):
        """F5 refreshes only the active module when it exposes a known refresh action."""
        title = getattr(self, "current_workspace_title", "")
        refresh_actions = {
            "داشبورد": ("refresh_dashboard",),
            "مرکز ریسک": ("refresh_risk_center", "refresh_integrated_risks"),
            "برنامه‌ها و آزمون‌های حسابرسی": ("refresh_audit_tests",),
            "کنترل کیفیت پرونده": ("refresh_audit_file_quality",),
            "ردیابی حسابرسی": ("refresh_audit_traceability",),
            "چک‌لیست‌های حسابرسی": ("refresh_checklists_center",),
            "تراز آزمایشی": ("refresh_trial_balance",),
            "اعضای تیم": ("refresh_team",),
            "مرکز ارتباطات تیم": ("refresh_team_workspace",),
        }
        called = False
        for name in refresh_actions.get(title, ()):
            callback = getattr(self, name, None)
            if callable(callback):
                callback()
                called = True
        if not called:
            try:
                self.root.bell()
            except Exception:
                pass
        return "break"

    def open_keyboard_shortcuts_help(self):
        """Show a concise Persian reference for the implemented shortcuts."""
        win = tk.Toplevel(self.root)
        win.title("راهنمای میانبرهای صفحه‌کلید")
        self._style_dialog(win, min_width=560, min_height=470)
        win.transient(self.root)
        body = ttk.Frame(win, padding=16)
        body.pack(fill="both", expand=True)
        ttk.Label(body, text="⌨️ میانبرهای صفحه‌کلید AuditPro", style="Header.TLabel").pack(anchor="e", pady=(0, 10))
        rows = (
            ("Ctrl + A", "انتخاب همه متن / ردیف‌های جدول"),
            ("Ctrl + C", "کپی متن انتخاب‌شده یا ردیف‌های انتخابی جدول"),
            ("Ctrl + X", "برش متن انتخاب‌شده"),
            ("Ctrl + V", "جای‌گذاری در فیلدهای قابل ویرایش"),
            ("Ctrl + Z / Ctrl + Y", "بازگشت / انجام مجدد در ویرایشگرهای متنی"),
            ("Ctrl + S", "ذخیره کاربرگ فعال برنامه‌ریزی؛ در سایر فرم‌ها از دکمه ثبت استفاده کنید"),
            ("Ctrl + P", "خروجی PDF در مرکز گزارشات و کنترل کیفیت پرونده"),
            ("Ctrl + N", "ایجاد پرونده جدید در بخش مدیریت پرونده‌ها"),
            ("Ctrl + F", "جستجوی ماژول در نوار کناری"),
            ("Ctrl + Tab / Ctrl + Shift + Tab", "حرکت بین فضاهای کاری باز"),
            ("Ctrl + ← / Ctrl + →", "فضای کاری قبلی / بعدی"),
            ("F1", "راهنمای برنامه"),
            ("F5", "تازه‌سازی بخش فعال، در صورت پشتیبانی"),
        )
        table = ttk.Frame(body)
        table.pack(fill="both", expand=True)
        for index, (key, description) in enumerate(rows):
            bg = "#F1F5F9" if index % 2 == 0 else "#FFFFFF"
            line = tk.Frame(table, bg=bg, padx=8, pady=6)
            line.pack(fill="x")
            tk.Label(line, text=description, anchor="e", justify="right", bg=bg,
                     fg="#24364A", font=get_font("body")).pack(side="right", fill="x", expand=True)
            tk.Label(line, text=key, anchor="center", bg=bg, fg="#0F6B78",
                     font=get_font("section"), width=27).pack(side="left", padx=(8, 0))
        ttk.Button(body, text="بستن", style="Primary.TButton", command=win.destroy).pack(anchor="w", pady=(12, 0))
        win.grab_set()
        return win

    def _visible_nav_buttons(self):
        return [btn for btn, _t, _f, _i in self._nav_items if btn.winfo_ismapped()]

    def _move_nav_focus(self, delta):
        buttons = self._visible_nav_buttons()
        if not buttons:
            return
        try:
            current = buttons.index(self.root.focus_get())
        except Exception:
            current = self._nav_focus_index
        nxt = (current + delta) % len(buttons)
        self._nav_focus_index = nxt
        buttons[nxt].focus_set()
        self._scroll_nav_into_view(buttons[nxt])
        return "break"

    def _activate_nav(self, event=None):
        widget = event.widget if event else self.root.focus_get()
        for button, title, frame, icon in self._nav_items:
            if button is widget:
                self.show_workspace(frame, title)
                return "break"
        return None

    def _scroll_nav_into_view(self, button):
        try:
            canvas = self.sidebar_canvas
            canvas.update_idletasks()
            y = button.winfo_rooty() - canvas.winfo_rooty()
            if y < 0 or y > canvas.winfo_height():
                canvas.yview_moveto(max(0.0, min(1.0, y / max(1, canvas.winfo_height()))))
        except Exception:
            pass

    def toggle_dark_theme(self):
        mode = "light" if get_theme_mode() == "dark" else "dark"
        self._apply_theme_mode(mode)
        self._save_ui_preferences()
        return mode

    def _apply_theme_mode(self, mode):
        set_theme_mode(mode)
        apply_unified_theme(self.root, self.style)
        try:
            apply_oracle_fusion_component_styles(self.style)
        except Exception:
            pass
        self.palette = dict(PALETTE)
        self._reskin_tk_widgets()
        self.show_workspace(self.tab_dashboard, getattr(self, "current_workspace_title", "داشبورد"))

    def _reskin_tk_widgets(self):
        """Best-effort live re-skin of classic tk widgets after a theme change."""
        def in_sidebar(widget):
            parent = widget.winfo_parent()
            while parent:
                try:
                    widget_parent = widget._nametowidget(parent)
                except Exception:
                    return False
                if widget_parent is self.sidebar_frame:
                    return True
                parent = widget_parent.winfo_parent()
            return False

        for widget in self.root.winfo_children():
            self._reskin_widget(widget, in_sidebar)

    def _reskin_widget(self, widget, in_sidebar):
        try:
            cls = widget.winfo_class()
            dark = get_theme_mode() == "dark"
            if in_sidebar(widget):
                bg, fg = get_color("navy_deep"), get_color("sidebar_text")
            else:
                bg, fg = get_color("ivory"), get_color("text")
            if cls in ("Frame", "Canvas", "Label"):
                widget.configure(bg=bg, fg=fg)
            elif cls == "Text":
                widget.configure(bg=get_color("surface"), fg=get_color("text"), insertbackground=get_color("text"))
            elif cls == "Listbox":
                widget.configure(bg=get_color("surface"), fg=get_color("text"),
                                 selectbackground=get_color("pastel_sky"), selectforeground=get_color("navy"))
            elif cls == "Button":
                widget.configure(bg=get_color("surface"), fg=get_color("text"))
        except Exception:
            pass
        for child in widget.winfo_children():
            self._reskin_widget(child, in_sidebar)

    def _apply_font_settings(self, family, size):
        set_font_settings(family, size)
        apply_unified_theme(self.root, self.style)
        try:
            apply_oracle_fusion_component_styles(self.style)
        except Exception:
            pass
        self._reskin_tk_widgets()

    def _current_sidebar_width(self):
        """Return the visible sidebar pane width, falling back to its saved request."""
        try:
            if self.sidebar_frame.winfo_width() > 1:
                return int(self.sidebar_frame.winfo_width())
        except Exception:
            pass
        return int(self.sidebar_expanded_width if not self.sidebar_collapsed else self.sidebar_collapsed_width)

    def _restore_shell_sash(self):
        """Restore the user's sidebar width after the shell has received geometry."""
        try:
            self.root.update_idletasks()
            if len(self.main_panes.panes()) < 2:
                return
            total = self.main_panes.winfo_width()
            width = self.sidebar_collapsed_width if self.sidebar_collapsed else self.sidebar_expanded_width
            position = width if self.sidebar_side == "left" else max(220, total - width)
            self.main_panes.sashpos(0, max(180, min(total - 220, position)))
        except (tk.TclError, ValueError):
            pass

    def _on_shell_sash_release(self, _event=None):
        """Persist a direct mouse resize without writing on every pointer motion."""
        try:
            width = self._current_sidebar_width()
            if not self.sidebar_collapsed and width >= 180:
                self.sidebar_expanded_width = max(180, min(520, width))
            self._save_ui_preferences()
        except Exception:
            pass

    def set_sidebar_side(self, side):
        side = "left" if str(side).lower() in ("left", "چپ") else "right"
        try:
            self.main_panes.forget(self.sidebar_frame)
            self.main_panes.forget(self.workspace_area)
            if side == "left":
                self.main_panes.add(self.sidebar_frame, weight=0)
                self.main_panes.add(self.workspace_area, weight=1)
            else:
                self.main_panes.add(self.workspace_area, weight=1)
                self.main_panes.add(self.sidebar_frame, weight=0)
            self.sidebar_side = side
            self.sidebar_frame.grid_propagate(False)
            self.sidebar_frame.configure(width=self.sidebar_expanded_width if not self.sidebar_collapsed else self.sidebar_collapsed_width)
            self.root.after_idle(self._restore_shell_sash)
        except (tk.TclError, ValueError):
            pass

    def _preferences_path(self):
        from pathlib import Path
        return Path(self.db_path).parent / "ui_preferences.json"

    def _visual_profiles_path(self):
        """Keep named visual profiles separate from general UI preferences."""
        from pathlib import Path
        return Path(self.db_path).parent / "ui_design_profiles.json"

    def _load_visual_profiles(self):
        try:
            data = json.loads(self._visual_profiles_path().read_text(encoding="utf-8"))
        except (OSError, ValueError, TypeError):
            data = {}
        return merge_visual_profiles(data)

    def _save_visual_profiles(self, profiles):
        path = self._visual_profiles_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix(path.suffix + ".tmp")
        # Built-in presets ship with the application and are never duplicated in user storage.
        temporary.write_text(json.dumps(user_visual_profiles(profiles), ensure_ascii=False, indent=2), encoding="utf-8")
        temporary.replace(path)

    def _save_ui_preferences(self):
        try:
            data = {
                "theme": get_theme_mode(),
                "font_family": FONTS["body"][0],
                "font_size": FONTS["body"][1],
                "sidebar_side": getattr(self, "sidebar_side", "right"),
                "sidebar_width": self._current_sidebar_width(),
                "visual_designer": getattr(self, "visual_designer_settings", self._visual_designer_defaults()),
                "workspace_docking": self.workspace_docking.snapshot() if hasattr(self, "workspace_docking") else None,
            }
            self._preferences_path().write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass

    def _load_ui_preferences(self):
        try:
            data = json.loads(self._preferences_path().read_text(encoding="utf-8"))
            if data.get("theme"):
                self._apply_theme_mode(data["theme"])
            if data.get("font_family") or data.get("font_size"):
                self._apply_font_settings(data.get("font_family"), data.get("font_size"))
            if data.get("sidebar_side"):
                self.set_sidebar_side(data["sidebar_side"])
            if data.get("sidebar_width"):
                self.sidebar_expanded_width = max(180, min(520, int(data["sidebar_width"])))
                self.root.after_idle(self._restore_shell_sash)
            self._apply_visual_designer_settings(data.get("visual_designer", {}), persist=False)
            if data.get("workspace_docking") and hasattr(self, "workspace_docking"):
                self.root.after_idle(lambda state=data.get("workspace_docking"): self.workspace_docking.restore(state))
        except Exception:
            pass

    # ---------------- Visual UI Designer ----------------

    def _visual_designer_defaults(self):
        return {
            "sidebar_width": 272,
            "nav_spacing": 2,
            "sidebar_bg": "#1B2A3A",
            "accent": "#0F6B78",
            "nav_text": "#F3F6F8",
            "font_size": 10,
            "orders": {},
            "theme_name": "کلاسیک سازمانی",
        }

    def _apply_visual_theme_palette(self, theme_name):
        """Apply one complete preset to ttk and classic Tk widgets application-wide."""
        palette = THEME_PALETTES.get(theme_name, THEME_PALETTES["کلاسیک سازمانی"])
        PALETTE.clear()
        PALETTE.update(palette)
        LEGACY_PALETTE.clear()
        LEGACY_PALETTE.update(palette)
        self.palette = dict(palette)
        apply_unified_theme(self.root, self.style)
        apply_oracle_fusion_component_styles(self.style, palette)
        self._reskin_tk_widgets()

    def _apply_visual_designer_settings(self, settings=None, persist=True):
        defaults = self._visual_designer_defaults()
        merged = dict(defaults)
        if isinstance(settings, dict):
            merged.update({k: v for k, v in settings.items() if k in defaults})
        merged["sidebar_width"] = max(220, min(420, int(merged["sidebar_width"])))
        merged["nav_spacing"] = max(0, min(14, int(merged["nav_spacing"])))
        merged["font_size"] = max(8, min(18, int(merged["font_size"])))
        if merged.get("theme_name") not in THEME_PALETTES:
            merged["theme_name"] = "کلاسیک سازمانی"
        self.visual_designer_settings = merged
        self.sidebar_expanded_width = merged["sidebar_width"]
        try:
            self._apply_visual_theme_palette(merged["theme_name"])
            set_font_settings(FONTS["body"][0], merged["font_size"])
            apply_unified_theme(self.root, self.style)
            apply_oracle_fusion_component_styles(self.style)
        except Exception:
            pass
        if hasattr(self, "sidebar_frame"):
            self.sidebar_frame.configure(width=self.sidebar_collapsed_width if self.sidebar_collapsed else merged["sidebar_width"])
        try:
            self.palette["navy_deep"] = merged["sidebar_bg"]
            self.palette["sidebar_text"] = merged["nav_text"]
            self.palette["blue_primary"] = merged["accent"]
            self.style.configure("Sidebar.TFrame", background=merged["sidebar_bg"])
            self.style.configure("SidebarHeader.TLabel", background=merged["sidebar_bg"])
            self.style.configure("SidebarGroup.TLabel", background=merged["sidebar_bg"])
            self.style.configure("SidebarMuted.TLabel", background=merged["sidebar_bg"])
            self.style.configure("Nav.TButton", background=merged["sidebar_bg"], foreground=merged["nav_text"], padding=(10, 7 + merged["nav_spacing"]))
            self.style.configure("NavActive.TButton", padding=(10, 7 + merged["nav_spacing"]))
            self.style.configure("NavCollapsed.TButton", padding=(8, 7 + merged["nav_spacing"]))
            self.style.configure("NavCollapsedActive.TButton", padding=(8, 7 + merged["nav_spacing"]))
            if hasattr(self, "sidebar_canvas"):
                self.sidebar_canvas.configure(bg=merged["sidebar_bg"])
            if hasattr(self, "_nav_group_items"):
                orders = merged.get("orders") or {}
                for group, items in self._nav_group_items.items():
                    rank = {title: i for i, title in enumerate(orders.get(group, []))}
                    items.sort(key=lambda item: rank.get(item[1], len(rank) + self._nav_items.index(item)))
                self._render_navigation_groups()
        except (tk.TclError, ValueError, TypeError):
            pass
        if persist:
            self._save_ui_preferences()

    def open_visual_designer(self):
        """Open a safe, live visual editor for navigation and shell appearance."""
        from tkinter import colorchooser
        win = tk.Toplevel(self.root)
        win.title("طراح بصری AuditPro")
        self._style_dialog(win, 820, 650)
        win.minsize(720, 560)
        settings = dict(getattr(self, "visual_designer_settings", self._visual_designer_defaults()))
        settings["orders"] = {k: list(v) for k, v in (settings.get("orders") or {}).items()}
        original_settings = dict(settings)
        original_settings["orders"] = {k: list(v) for k, v in settings["orders"].items()}
        original_group_items = {group: list(items) for group, items in self._nav_group_items.items()}
        win.transient(self.root)

        ttk.Label(win, text="طراح بصری رابط کاربری", style="Title.TLabel").pack(pady=(12, 3))
        ttk.Label(win, text="چیدمان منوها، اندازه‌ها و رنگ‌ها را تغییر بده؛ پیش‌نمایش بلافاصله روی برنامه اعمال می‌شود.", wraplength=760).pack(pady=(0, 6))

        # Reusable named profiles: users can keep separate workspaces without
        # overwriting their default look. Profile data is stored atomically.
        

        body = ttk.Frame(win, padding=12)
        body.pack(fill="both", expand=True)
        left = ttk.LabelFrame(body, text="ترتیب منوها", padding=10)
        left.pack(side="left", fill="both", expand=True, padx=(0, 10))
        right = ttk.LabelFrame(body, text="ظاهر و اندازه", padding=10)
        right.pack(side="right", fill="y")

        group_var = tk.StringVar(value=NAVIGATION_GROUP_ORDER[0])
        ttk.Label(left, text="گروه منو:").pack(anchor="e")
        group_combo = ttk.Combobox(left, textvariable=group_var, values=list(NAVIGATION_GROUP_ORDER), state="readonly")
        group_combo.pack(fill="x", pady=(2, 8))
        listbox = tk.Listbox(left, height=18, activestyle="dotbox", exportselection=False, justify="right")
        listbox.pack(fill="both", expand=True)

        def current_items():
            return list(self._nav_group_items.get(group_var.get(), []))

        def refresh_list(select_index=None):
            listbox.delete(0, "end")
            for _button, title, _frame, icon in current_items():
                listbox.insert("end", f"{icon}  {title}")
            if listbox.size():
                idx = 0 if select_index is None else max(0, min(listbox.size()-1, select_index))
                listbox.selection_set(idx)
                listbox.activate(idx)

        def move_selected(delta):
            items = self._nav_group_items.get(group_var.get(), [])
            selected = listbox.curselection()
            if not selected:
                return
            old = selected[0]
            new = old + delta
            if not 0 <= new < len(items):
                return
            items[old], items[new] = items[new], items[old]
            refresh_list(new)
            self._render_navigation_groups()

        buttons = ttk.Frame(left)
        buttons.pack(fill="x", pady=(8, 0))
        ttk.Button(buttons, text="▲ انتقال به بالا", command=lambda: move_selected(-1)).pack(side="right", padx=3)
        ttk.Button(buttons, text="▼ انتقال به پایین", command=lambda: move_selected(1)).pack(side="right", padx=3)
        target_group_var = tk.StringVar(value=NAVIGATION_GROUP_ORDER[0])
        ttk.Label(left, text="انتقال گزینه انتخاب‌شده به گروه:").pack(anchor="e", pady=(10, 2))
        transfer_row = ttk.Frame(left)
        transfer_row.pack(fill="x")
        target_group_combo = ttk.Combobox(transfer_row, textvariable=target_group_var,
                                          values=list(NAVIGATION_GROUP_ORDER), state="readonly")
        target_group_combo.pack(side="right", fill="x", expand=True, padx=(0, 4))

        def transfer_selected():
            source = group_var.get()
            target = target_group_var.get()
            selected = listbox.curselection()
            if not selected or target not in self._nav_group_items or target == source:
                return
            item = self._nav_group_items[source].pop(selected[0])
            self._nav_group_items[target].append(item)
            refresh_list(min(selected[0], max(0, listbox.size() - 2)))
            self._render_navigation_groups()

        ttk.Button(transfer_row, text="انتقال", command=transfer_selected).pack(side="right")
        group_combo.bind("<<ComboboxSelected>>", lambda _e: refresh_list())
        drag_state = {"index": None}
        def drag_start(event):
            drag_state["index"] = listbox.nearest(event.y)
        def drag_end(event):
            start = drag_state.get("index")
            drag_state["index"] = None
            if start is None:
                return
            end = listbox.nearest(event.y)
            items = self._nav_group_items.get(group_var.get(), [])
            if 0 <= start < len(items) and 0 <= end < len(items) and start != end:
                items.insert(end, items.pop(start))
                refresh_list(end)
                self._render_navigation_groups()
        listbox.bind("<ButtonPress-1>", drag_start)
        listbox.bind("<ButtonRelease-1>", drag_end)
        refresh_list()

        width_var = tk.IntVar(value=settings["sidebar_width"])
        spacing_var = tk.IntVar(value=settings["nav_spacing"])
        font_var = tk.IntVar(value=settings["font_size"])
        ttk.Label(right, text="عرض منوی کناری (پیکسل)").pack(anchor="e", pady=(4, 0))
        ttk.Spinbox(right, from_=220, to=420, increment=4, textvariable=width_var, width=12).pack(fill="x", pady=4)
        ttk.Label(right, text="فاصله عمودی منوها").pack(anchor="e", pady=(8, 0))
        ttk.Spinbox(right, from_=0, to=14, textvariable=spacing_var, width=12).pack(fill="x", pady=4)
        ttk.Label(right, text="اندازه فونت پایه").pack(anchor="e", pady=(8, 0))
        ttk.Spinbox(right, from_=8, to=18, textvariable=font_var, width=12).pack(fill="x", pady=4)

        color_rows = (
            ("رنگ پس‌زمینه منو", "sidebar_bg"),
            ("رنگ تأکیدی", "accent"),
            ("رنگ نوشته منو", "nav_text"),
        )
        swatches = {}
        for label, key in color_rows:
            ttk.Label(right, text=label).pack(anchor="e", pady=(10, 2))
            swatch = tk.Label(right, text=settings[key], bg=settings[key], fg="white", relief="groove", width=18, padx=4, pady=5)
            swatch.pack(fill="x")
            swatches[key] = swatch
            def choose_color(k=key):
                chosen = colorchooser.askcolor(color=settings[k], parent=win, title="انتخاب رنگ")
                if chosen and chosen[1]:
                    settings[k] = chosen[1]
                    swatches[k].configure(text=chosen[1], bg=chosen[1])
                    preview()
            ttk.Button(right, text="انتخاب رنگ…", command=choose_color).pack(fill="x", pady=(2, 0))

        def collect():
            settings["sidebar_width"] = width_var.get()
            settings["nav_spacing"] = spacing_var.get()
            settings["font_size"] = font_var.get()
            settings["orders"] = {g: [item[1] for item in self._nav_group_items.get(g, [])] for g in NAVIGATION_GROUP_ORDER}
            return settings

        def preview(*_):
            try:
                self._apply_visual_designer_settings(collect(), persist=False)
            except (tk.TclError, ValueError):
                pass
        for variable in (width_var, spacing_var, font_var):
            variable.trace_add("write", preview)

        def save():
            self._apply_visual_designer_settings(collect(), persist=True)
            messagebox.showinfo("طراح بصری", "طراحی ذخیره شد و در اجرای بعدی نیز باقی می‌ماند.", parent=win)
            win.destroy()

        def reset():
            defaults = self._visual_designer_defaults()
            width_var.set(defaults["sidebar_width"])
            spacing_var.set(defaults["nav_spacing"])
            font_var.set(defaults["font_size"])
            for key in ("sidebar_bg", "accent", "nav_text"):
                settings[key] = defaults[key]
                swatches[key].configure(text=defaults[key], bg=defaults[key])
            for group in NAVIGATION_GROUP_ORDER:
                self._nav_group_items[group][:] = list(original_group_items.get(group, []))
            settings["orders"] = {}
            settings["theme_name"] = defaults.get("theme_name", "کلاسیک سازمانی")
            refresh_list()
            preview()

        def apply_profile():
            name = profile_name_var.get().strip()
            profile = profiles.get(name)
            if not isinstance(profile, dict):
                return
            for key in ("sidebar_width", "nav_spacing", "font_size"):
                if key in profile:
                    {"sidebar_width": width_var, "nav_spacing": spacing_var, "font_size": font_var}[key].set(profile[key])
            if profile.get("theme_name"):
                settings["theme_name"] = profile["theme_name"]
            for key in ("sidebar_bg", "accent", "nav_text"):
                if key in profile and key in swatches:
                    settings[key] = profile[key]
                    swatches[key].configure(text=profile[key], bg=profile[key])
            if isinstance(profile.get("orders"), dict):
                all_items = {item[1]: item for items in self._nav_group_items.values() for item in items}
                assigned = set()
                for group in NAVIGATION_GROUP_ORDER:
                    titles = profile["orders"].get(group, [])
                    if not isinstance(titles, list):
                        continue
                    restored = [all_items[title] for title in titles if title in all_items and title not in assigned]
                    self._nav_group_items[group][:] = restored
                    assigned.update(item[1] for item in restored)
                for group in NAVIGATION_GROUP_ORDER:
                    for item in list(all_items.values()):
                        if item[1] not in assigned and item in self._nav_group_items[group]:
                            self._nav_group_items[group].remove(item)
                # Preserve any newer/unlisted navigation entries in their current groups.
                for title, item in all_items.items():
                    if title not in assigned:
                        fallback = next((g for g, items in original_group_items.items() if item in items), NAVIGATION_GROUP_ORDER[0])
                        self._nav_group_items[fallback].append(item)
                        assigned.add(title)
                refresh_list()
                self._render_navigation_groups()
            preview()

        def save_profile():
            from tkinter import simpledialog
            name = simpledialog.askstring("ذخیره قالب", "نام قالب طراحی را وارد کن:", parent=win)
            if not name or not name.strip():
                return
            profiles[name.strip()] = dict(collect())
            try:
                self._save_visual_profiles(profiles)
                profile_combo.configure(values=sorted(profiles.keys()))
                profile_name_var.set(name.strip())
                messagebox.showinfo("قالب طراحی", "قالب با موفقیت ذخیره شد.", parent=win)
            except OSError as exc:
                messagebox.showerror("خطای ذخیره", f"ذخیره قالب انجام نشد: {exc}", parent=win)

        def delete_profile():
            name = profile_name_var.get().strip()
            if not name or name not in profiles:
                return
            if not messagebox.askyesno("حذف قالب", f"قالب «{name}» حذف شود؟", parent=win):
                return
            if name in BUILTIN_VISUAL_PROFILES:
                messagebox.showinfo("قالب آماده", "قالب‌های آماده قابل حذف نیستند؛ می‌توانی آن‌ها را اعمال و سپس با نام دیگری ذخیره کنی.", parent=win)
                return
            profiles.pop(name, None)
            try:
                self._save_visual_profiles(profiles)
                profile_combo.configure(values=sorted(profiles.keys()))
                profile_name_var.set("")
            except OSError as exc:
                messagebox.showerror("خطای حذف", f"حذف قالب انجام نشد: {exc}", parent=win)

        ttk.Button(profile_bar, text="اعمال قالب", command=apply_profile).pack(side="right", padx=3)
        ttk.Button(profile_bar, text="ذخیره به‌عنوان قالب", command=save_profile).pack(side="right", padx=3)
        ttk.Button(profile_bar, text="حذف قالب", command=delete_profile).pack(side="right", padx=3)

        footer = ttk.Frame(win, padding=(12, 0, 12, 12))
        footer.pack(fill="x")
        ttk.Button(footer, text="بازگشت به پیش‌فرض", command=reset).pack(side="left")
        ttk.Button(footer, text="ذخیره طراحی", style="Primary.TButton", command=save).pack(side="right", padx=4)
        def cancel():
            for group in NAVIGATION_GROUP_ORDER:
                self._nav_group_items[group][:] = list(original_group_items.get(group, []))
            self._apply_visual_designer_settings(original_settings, persist=False)
            win.destroy()
        ttk.Button(footer, text="انصراف", command=cancel).pack(side="right")

    def _workspace_layout_key(self, title):
        """Stable storage key for a workspace layout."""
        return "workspace:" + str(title).strip()

    def _workspace_layout_widgets(self, title, frame):
        """Capture pack-managed top-level sections of a workspace exactly once."""
        registries = getattr(self, "_workspace_layout_registries", None)
        if registries is None:
            registries = self._workspace_layout_registries = {}
        cache_key = self._workspace_layout_key(title)
        cached = registries.get(cache_key)
        if cached is not None:
            widgets, options = cached
            alive = {key: widget for key, widget in widgets.items() if widget.winfo_exists()}
            return alive, {key: options[key] for key in alive}
        counters, widgets, options = {}, {}, {}
        for widget in frame.winfo_children():
            try:
                geometry = widget.pack_info()
            except tk.TclError:
                continue
            try:
                label = str(widget.cget("text")).strip()
            except Exception:
                label = ""
            cls = widget.winfo_class()
            if label:
                key = f"{cls}:{label}"
            else:
                counters[cls] = counters.get(cls, 0) + 1
                key = f"{cls}#{counters[cls]}"
            base, suffix = key, 2
            while key in widgets:
                key = f"{base}#{suffix}"
                suffix += 1
            for reserved in ("in", "after", "before"):
                geometry.pop(reserved, None)
            widgets[key], options[key] = widget, geometry
        registries[cache_key] = (widgets, options)
        return widgets, options

    def _apply_workspace_layout(self, title, frame, layout):
        from core.page_layouts import normalize_layout
        widgets, options = self._workspace_layout_widgets(title, frame)
        if not widgets:
            return
        normalized = normalize_layout(layout, widgets.keys())
        for widget in widgets.values():
            try:
                widget.pack_forget()
            except tk.TclError:
                pass
        previous = None
        for key in normalized["order"]:
            if key in normalized["hidden"] or key not in widgets:
                continue
            geometry = dict(options[key])
            if previous is not None:
                geometry["after"] = previous
            try:
                widgets[key].pack(**geometry)
                previous = widgets[key]
            except tk.TclError:
                try:
                    widgets[key].pack(fill="x", pady=3)
                    previous = widgets[key]
                except tk.TclError:
                    pass

    def _apply_saved_workspace_layout(self, title, frame):
        from core.page_layouts import load_layouts, normalize_layout
        widgets, _options = self._workspace_layout_widgets(title, frame)
        if not widgets:
            return
        pages = load_layouts(self._dashboard_layout_file())
        key = self._workspace_layout_key(title)
        self._apply_workspace_layout(title, frame, normalize_layout(pages.get(key, {}), widgets.keys()))

    def open_page_layout_designer(self):
        """Edit the visible top-level sections of the currently active workspace."""
        from core.page_layouts import load_layouts, normalize_layout, save_layouts
        title = getattr(self, "current_workspace_title", "داشبورد")
        if title == "داشبورد":
            messagebox.showinfo("طراحی صفحه", "برای داشبورد از گزینه «طراحی چیدمان داشبورد» استفاده کن.", parent=self.root)
            return
        frame = self.workspace_pages.get(title)
        if frame is None:
            messagebox.showwarning("طراحی صفحه", "فضای کاری فعالی برای طراحی پیدا نشد.", parent=self.root)
            return
        widgets, _options = self._workspace_layout_widgets(title, frame)
        if not widgets:
            messagebox.showinfo("طراحی صفحه", "در این صفحه بخش‌های مستقلی برای جابه‌جایی شناسایی نشد.", parent=self.root)
            return
        pages = load_layouts(self._dashboard_layout_file())
        page_key = self._workspace_layout_key(title)
        current = normalize_layout(pages.get(page_key, {}), widgets.keys())
        original = {"order": list(current["order"]), "hidden": list(current["hidden"])}
        state = {"order": list(current["order"]), "hidden": set(current["hidden"])}

        win = tk.Toplevel(self.root)
        win.title(f"طراحی چیدمان | {title}")
        self._style_dialog(win, 780, 590)
        win.minsize(650, 470)
        win.transient(self.root)
        ttk.Label(win, text=f"طراحی چیدمان صفحه: {title}", style="Title.TLabel").pack(pady=(14, 5))
        ttk.Label(win, text="بخش‌های اصلی صفحه را با ماوس مرتب کن یا برای خلوت‌تر شدن صفحه پنهان کن. داده‌های حسابرسی تغییر نمی‌کنند.", wraplength=720).pack(pady=(0, 10))
        body = ttk.Frame(win, padding=12)
        body.pack(fill="both", expand=True)
        listing = tk.Listbox(body, height=17, activestyle="dotbox", exportselection=False, justify="right", font=get_font("body"))
        listing.pack(side="right", fill="both", expand=True, padx=(10, 0))
        tools = ttk.Frame(body)
        tools.pack(side="left", fill="y")
        ttk.Label(tools, text="عملیات", style="Section.TLabel").pack(anchor="e", pady=(0, 8))

        def refresh(selected=None):
            listing.delete(0, "end")
            for key in state["order"]:
                label = key.split(":", 1)[-1]
                listing.insert("end", ("☐  " if key in state["hidden"] else "☑  ") + label)
            if state["order"]:
                idx = 0 if selected is None else max(0, min(len(state["order"])-1, selected))
                listing.selection_set(idx)
                listing.see(idx)

        def preview():
            self._apply_workspace_layout(title, frame, {"order": state["order"], "hidden": list(state["hidden"])})

        def toggle(_event=None):
            selected = listing.curselection()
            if not selected:
                return
            idx = selected[0]
            key = state["order"][idx]
            state["hidden"].symmetric_difference_update({key})
            refresh(idx)
            preview()

        drag = {"index": None}
        def drag_start(event):
            drag["index"] = listing.nearest(event.y)
        def drag_end(event):
            start = drag.pop("index", None)
            if start is None or not state["order"]:
                return
            end = listing.nearest(event.y)
            if 0 <= start < len(state["order"]) and 0 <= end < len(state["order"]) and start != end:
                state["order"].insert(end, state["order"].pop(start))
                refresh(end)
                preview()

        listing.bind("<ButtonPress-1>", drag_start)
        listing.bind("<ButtonRelease-1>", drag_end)
        listing.bind("<Double-Button-1>", toggle)
        ttk.Button(tools, text="نمایش / پنهان", command=toggle).pack(fill="x", pady=3)
        def move(delta):
            selected = listing.curselection()
            if not selected:
                return
            idx, target = selected[0], selected[0] + delta
            if 0 <= target < len(state["order"]):
                state["order"][idx], state["order"][target] = state["order"][target], state["order"][idx]
                refresh(target)
                preview()
        ttk.Button(tools, text="انتقال به بالا", command=lambda: move(-1)).pack(fill="x", pady=3)
        ttk.Button(tools, text="انتقال به پایین", command=lambda: move(1)).pack(fill="x", pady=3)
        ttk.Label(tools, text="راهنما", style="Section.TLabel").pack(anchor="e", pady=(18, 5))
        ttk.Label(tools, text="• کشیدن ردیف: جابه‌جایی\n• دوبارکلیک: نمایش یا پنهان\n• بازنشانی: چیدمان اولیه", justify="right", wraplength=170).pack(anchor="e")
        footer = ttk.Frame(win, padding=(12, 0, 12, 12))
        footer.pack(fill="x")
        def reset():
            state["order"] = list(widgets.keys())
            state["hidden"].clear()
            refresh()
            preview()
        def save():
            pages[page_key] = {"order": list(state["order"]), "hidden": sorted(state["hidden"])}
            try:
                save_layouts(self._dashboard_layout_file(), pages)
            except OSError as exc:
                messagebox.showerror("خطای ذخیره", f"ذخیره چیدمان انجام نشد: {exc}", parent=win)
                return
            messagebox.showinfo("طراحی صفحه", "چیدمان این فضای کاری ذخیره شد.", parent=win)
            win.destroy()
        def cancel():
            self._apply_workspace_layout(title, frame, original)
            win.destroy()
        ttk.Button(footer, text="بازنشانی", command=reset).pack(side="left")
        ttk.Button(footer, text="ذخیره چیدمان", style="Primary.TButton", command=save).pack(side="right", padx=4)
        ttk.Button(footer, text="انصراف", command=cancel).pack(side="right")
        refresh()

    def _dashboard_layout_file(self):
        from pathlib import Path
        return Path(self.db_path).parent / "ui_page_layouts.json"

    def _dashboard_layout_key(self, widget, counters):
        """Build a readable, repeatable key for a dashboard section."""
        try:
            label = str(widget.cget("text")).strip()
        except Exception:
            label = ""
        cls = widget.winfo_class()
        if label:
            return f"{cls}:{label}"
        counters[cls] = counters.get(cls, 0) + 1
        return f"{cls}#{counters[cls]}"

    def _dashboard_layout_widgets(self):
        # Cache the original widgets and geometry before any section is hidden.
        cached = getattr(self, "_dashboard_layout_registry", None)
        if cached is not None:
            widgets, options = cached
            alive = {key: widget for key, widget in widgets.items() if widget.winfo_exists()}
            return alive, {key: options[key] for key in alive}
        container = getattr(self, "dashboard_layout_container", None)
        if container is None or not container.winfo_exists():
            return {}, {}
        counters, widgets, options = {}, {}, {}
        for widget in container.winfo_children():
            try:
                info = widget.pack_info()
            except tk.TclError:
                continue
            key = self._dashboard_layout_key(widget, counters)
            # Keep only safe geometry-manager options; parent/order are managed here.
            info.pop("in", None)
            info.pop("after", None)
            info.pop("before", None)
            widgets[key] = widget
            options[key] = info
        self._dashboard_layout_registry = (widgets, options)
        return widgets, options

    def _apply_dashboard_layout(self, layout):
        from core.page_layouts import normalize_layout
        widgets, options = self._dashboard_layout_widgets()
        if not widgets:
            return
        normalized = normalize_layout(layout, widgets.keys())
        for widget in widgets.values():
            try:
                widget.pack_forget()
            except tk.TclError:
                pass
        previous = None
        for key in normalized["order"]:
            if key in normalized["hidden"] or key not in widgets:
                continue
            widget = widgets[key]
            geometry = dict(options[key])
            if previous is not None:
                geometry["after"] = previous
            try:
                widget.pack(**geometry)
                previous = widget
            except tk.TclError:
                # A malformed geometry option must never prevent the dashboard from opening.
                try:
                    widget.pack(fill="x", pady=4)
                    previous = widget
                except tk.TclError:
                    pass
        self._active_dashboard_layout = normalized

    def _apply_saved_dashboard_layout(self):
        from core.page_layouts import load_layouts, normalize_layout
        widgets, _options = self._dashboard_layout_widgets()
        if not widgets:
            return
        pages = load_layouts(self._dashboard_layout_file())
        layout = normalize_layout(pages.get("dashboard", {}), widgets.keys())
        self._apply_dashboard_layout(layout)

    def open_dashboard_layout_designer(self):
        """Visually reorder and show/hide dashboard panels without touching audit data."""
        from core.page_layouts import load_layouts, normalize_layout, save_layouts
        win = tk.Toplevel(self.root)
        win.title("طراحی چیدمان داشبورد AuditPro")
        self._style_dialog(win, 760, 600)
        win.minsize(650, 500)
        win.transient(self.root)

        widgets, _options = self._dashboard_layout_widgets()
        if not widgets:
            messagebox.showwarning("طراحی صفحات", "ابتدا داشبورد را باز کن.", parent=win)
            win.destroy()
            return
        pages = load_layouts(self._dashboard_layout_file())
        current = normalize_layout(pages.get("dashboard", {}), widgets.keys())
        original = {"version": 1, "order": list(current["order"]), "hidden": list(current["hidden"])}
        defaults = {"version": 1, "order": list(widgets.keys()), "hidden": []}
        state = {"order": list(current["order"]), "hidden": set(current["hidden"])}

        ttk.Label(win, text="طراحی چیدمان داشبورد", style="Title.TLabel").pack(pady=(14, 4))
        ttk.Label(win, text="پنل‌ها را با ماوس جابه‌جا کن؛ برای نمایش یا پنهان‌کردن پنل، آن را انتخاب و وضعیتش را تغییر بده.", wraplength=700).pack(pady=(0, 10))
        body = ttk.Frame(win, padding=12)
        body.pack(fill="both", expand=True)
        listbox = tk.Listbox(body, height=18, activestyle="dotbox", exportselection=False, justify="right", font=get_font("body"))
        listbox.pack(side="right", fill="both", expand=True, padx=(10, 0))
        side = ttk.Frame(body)
        side.pack(side="left", fill="y")
        ttk.Label(side, text="راهنما", style="Section.TLabel").pack(anchor="e", pady=(0, 6))
        ttk.Label(side, text="• کشیدن ردیف = تغییر ترتیب\n• دوبارکلیک = نمایش/پنهان\n• پنل پنهان‌شده حذف نمی‌شود؛ هر زمان می‌توانی برگردانی.", justify="right", wraplength=190).pack(anchor="e", pady=(0, 12))

        def refresh(selected=None):
            listbox.delete(0, "end")
            for key in state["order"]:
                label = key.split(":", 1)[-1]
                marker = "☐" if key in state["hidden"] else "☑"
                listbox.insert("end", f"{marker}  {label}")
            if state["order"]:
                idx = 0 if selected is None else max(0, min(len(state["order"])-1, selected))
                listbox.selection_set(idx)
                listbox.see(idx)

        def apply_preview():
            self._apply_dashboard_layout({"order": list(state["order"]), "hidden": list(state["hidden"])})

        def toggle_visibility(_event=None):
            selection = listbox.curselection()
            if not selection:
                return
            idx = selection[0]
            key = state["order"][idx]
            if key in state["hidden"]:
                state["hidden"].remove(key)
            else:
                state["hidden"].add(key)
            refresh(idx)
            apply_preview()

        drag = {"index": None}
        def drag_start(event):
            drag["index"] = listbox.nearest(event.y)
        def drag_end(event):
            start = drag.get("index")
            drag["index"] = None
            if start is None or not state["order"]:
                return
            end = listbox.nearest(event.y)
            if 0 <= start < len(state["order"]) and 0 <= end < len(state["order"]) and start != end:
                state["order"].insert(end, state["order"].pop(start))
                refresh(end)
                apply_preview()
        listbox.bind("<Double-Button-1>", toggle_visibility)
        listbox.bind("<ButtonPress-1>", drag_start)
        listbox.bind("<ButtonRelease-1>", drag_end)

        ttk.Button(side, text="نمایش / پنهان", command=toggle_visibility).pack(fill="x", pady=3)
        def move(delta):
            selection = listbox.curselection()
            if not selection:
                return
            idx = selection[0]
            target = idx + delta
            if 0 <= target < len(state["order"]):
                state["order"][idx], state["order"][target] = state["order"][target], state["order"][idx]
                refresh(target)
                apply_preview()
        ttk.Button(side, text="انتقال به بالا", command=lambda: move(-1)).pack(fill="x", pady=3)
        ttk.Button(side, text="انتقال به پایین", command=lambda: move(1)).pack(fill="x", pady=3)

        footer = ttk.Frame(win, padding=(12, 0, 12, 12))
        footer.pack(fill="x")
        def reset():
            state["order"] = list(defaults["order"])
            state["hidden"] = set()
            refresh()
            apply_preview()
        def save():
            pages["dashboard"] = {"order": list(state["order"]), "hidden": sorted(state["hidden"])}
            try:
                save_layouts(self._dashboard_layout_file(), pages)
                messagebox.showinfo("چیدمان صفحات", "چیدمان داشبورد ذخیره شد و در اجرای بعدی نیز اعمال می‌شود.", parent=win)
                win.destroy()
            except OSError as exc:
                messagebox.showerror("خطای ذخیره", f"ذخیره چیدمان انجام نشد: {exc}", parent=win)
        def cancel():
            self._apply_dashboard_layout(original)
            win.destroy()
        ttk.Button(footer, text="بازنشانی", command=reset).pack(side="left")
        ttk.Button(footer, text="ذخیره چیدمان", style="Primary.TButton", command=save).pack(side="right", padx=4)
        ttk.Button(footer, text="انصراف", command=cancel).pack(side="right")
        refresh()

    def open_help_center(self):
        win = tk.Toplevel(self.root)
        win.title("راهنمای برنامه")
        self._style_dialog(win, 720, 520)
        ttk.Label(win, text="راهنمای سامانه حسابرسی", style="Title.TLabel").pack(pady=(14, 8))
        text = tk.Text(win, wrap="word", height=18)
        style_text_widget(text, height=18)
        text.pack(fill="both", expand=True, padx=16, pady=(0, 12))
        guide = (
            "راهنمای سریع\n\n"
            "• منوی سمت راست: با کلیدهای جهت‌دار بالا/پایین بین ماژول‌ها جابه‌جا شوید و با Enter یا Space ماژول را باز کنید.\n"
            "• Ctrl + چپ/راست: جابه‌جایی بین فضاهای کاری.\n"
            "• تم روشن/تاریک: از منوی سیستم یا مرکز شخصی‌سازی قابل تغییر است.\n"
            "• مرکز شخصی‌سازی: تنظیم تم، فونت، اندازه فونت و محل منوی کناری.\n"
            "• آیکون‌ها: در منوها، تب‌ها و فرم‌ها برای شناسایی سریع‌تر نمایش داده می‌شوند.\n"
            "• پشتیبان‌گیری: از اسکریپت‌های BACKUP_DATABASE.bat و RESTORE_DATABASE.bat استفاده کنید.\n"
        )
        text.insert("1.0", guide)
        text.configure(state="disabled")
        ttk.Button(win, text="بستن", command=win.destroy).pack(pady=10)

    def open_appearance_layout_hub(self):
        """One discoverable home for appearance, visual design and page layouts."""
        win = tk.Toplevel(self.root)
        win.title("محیط کار و شخصی‌سازی AuditPro")
        self._style_dialog(win, 760, 650)
        win.minsize(680, 560)
        win.transient(self.root)

        ttk.Label(win, text="محیط کار و شخصی‌سازی", style="Title.TLabel").pack(pady=(16, 4))
        ttk.Label(
            win,
            text="تمام ابزارهای تغییر ظاهر و چیدمان برنامه از این بخش در دسترس هستند.",
            style="Muted.TLabel",
        ).pack(pady=(0, 14))

        body = ttk.Frame(win, padding=(18, 8, 18, 12))
        body.pack(fill="both", expand=True)
        body.columnconfigure(0, weight=1)
        body.columnconfigure(1, weight=1)

        def action_card(row, column, title, description, command, button_text="باز کردن"):
            card = ttk.Frame(body, style="Card.TFrame", padding=14)
            card.grid(row=row, column=column, sticky="nsew", padx=7, pady=7)
            ttk.Label(card, text=title, style="Section.TLabel").pack(anchor="e", pady=(0, 5))
            ttk.Label(card, text=description, justify="right", wraplength=285).pack(anchor="e", fill="x", expand=True, pady=(0, 10))
            ttk.Button(card, text=button_text, style="Primary.TButton", command=command).pack(anchor="e")
            return card

        action_card(0, 0, "شخصی‌سازی ظاهر", "تنظیم فونت، اندازه نوشته، رنگ‌ها، محل منوی کناری و تنظیمات ظاهری.", self.open_personalization_center)
        action_card(0, 1, "طراح بصری", "تغییر رنگ‌ها، اندازه و فاصله منوها و مرتب‌سازی گروه‌های ناوبری.", self.open_visual_designer)
        action_card(1, 0, "چیدمان داشبورد", "جابجایی پنل‌های داشبورد، نمایش یا پنهان‌کردن آن‌ها و ذخیره چیدمان.", self.open_dashboard_layout_designer)
        action_card(1, 1, "چیدمان صفحه جاری", "مرتب‌سازی و مدیریت بخش‌های فضای کاری فعلی؛ تنظیمات هر صفحه جداگانه ذخیره می‌شود.", self.open_page_layout_designer)
        action_card(2, 0, "ویرایش فرم جاری با ماوس", "در فضای کاری باز، کنترل‌های مبتنی بر Grid را بکشید و جابه‌جا کنید؛ با Shift و کشیدن، گستره سطر و ستون را تغییر دهید.", self.open_form_layout_editor)
        action_card(2, 1, "کتابخانه قالب‌های فرم", "انتخاب از قالب‌های آماده حسابرسی، مشاهده فیلدها و ساخت نسخه شخصی قابل توسعه.", self.open_form_template_library)

        theme_card = ttk.Frame(body, style="Card.TFrame", padding=14)
        theme_card.grid(row=3, column=0, columnspan=2, sticky="ew", padx=7, pady=7)
        theme_card.columnconfigure(0, weight=1)
        current_theme = "تاریک" if get_theme_mode() == "dark" else "روشن"
        theme_label = ttk.Label(theme_card, text=f"تم فعلی: {current_theme}", style="Section.TLabel")
        theme_label.grid(row=0, column=1, sticky="e", padx=(8, 12))
        ttk.Label(theme_card, text="با یک کلیک بین حالت روشن و تاریک جابه‌جا شوید.").grid(row=0, column=0, sticky="e")

        def toggle_theme_and_refresh():
            mode = self.toggle_dark_theme()
            theme_label.configure(text=f"تم فعلی: {'تاریک' if mode == 'dark' else 'روشن'}")

        ttk.Button(theme_card, text="تغییر تم روشن / تاریک", command=toggle_theme_and_refresh).grid(row=0, column=2, padx=8)

        ttk.Label(
            win,
            text="نکته: مرز ستون‌های جدول را می‌توان با ماوس کشید؛ عرض ستون‌ها ذخیره می‌شود. پنل‌های دارای جداکننده نیز با کشیدن جداکننده قابل تغییر اندازه‌اند.",
            justify="right", wraplength=700,
        ).pack(fill="x", padx=24, pady=(0, 12))
        ttk.Button(win, text="بستن", command=win.destroy).pack(pady=(0, 12))

    def open_form_template_library(self):
        """Browse curated audit form blueprints and save user-owned copies."""
        from pathlib import Path
        library_path = Path(self.db_path).with_name("ui_custom_form_templates.json")
        library = FormTemplateLibrary(library_path)
        win = tk.Toplevel(self.root)
        win.title("کتابخانه قالب‌های فرم AuditPro")
        self._style_dialog(win, 980, 690)
        win.minsize(850, 600)
        win.transient(self.root)
        ttk.Label(win, text="کتابخانه قالب‌های آماده فرم", style="Title.TLabel").pack(pady=(14, 4))
        ttk.Label(win, text="قالب‌ها نقطه شروع طراحی هستند؛ منطق ثبت و اعتبارسنجی فرم‌های عملیاتی را خودکار جایگزین نمی‌کنند.", style="Muted.TLabel").pack(pady=(0, 10))
        top = ttk.Frame(win, padding=(16, 4))
        top.pack(fill="x")
        query = tk.StringVar()
        ttk.Label(top, text="جستجو:").pack(side="right", padx=5)
        search = ttk.Entry(top, textvariable=query, width=34)
        search.pack(side="right", padx=5)
        body = ttk.Frame(win, padding=12)
        body.pack(fill="both", expand=True)
        body.columnconfigure(0, weight=1)
        body.columnconfigure(1, weight=2)
        body.rowconfigure(0, weight=1)
        listing = tk.Listbox(body, exportselection=False, font=("Segoe UI", 10), activestyle="dotbox")
        listing.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        preview = tk.Text(body, wrap="word", font=("Segoe UI", 10), padx=12, pady=10)
        preview.grid(row=0, column=1, sticky="nsew")
        preview.configure(state="disabled")
        visible = []
        def refresh(*_):
            nonlocal visible
            visible = library.list_templates(query.get())
            listing.delete(0, "end")
            for item in visible:
                suffix = "  ★" if item.get("is_custom") else ""
                listing.insert("end", f"{item['title']}  |  {item['category']}{suffix}")
            if visible:
                listing.selection_clear(0, "end")
                listing.selection_set(0)
                show_selected()
            else:
                preview.configure(state="normal"); preview.delete("1.0", "end")
                preview.insert("1.0", "قالبی با این عبارت پیدا نشد."); preview.configure(state="disabled")
        def show_selected(_event=None):
            selected = listing.curselection()
            if not selected or selected[0] >= len(visible): return
            item = visible[selected[0]]
            lines = [item['title'], "=" * 48, f"دسته: {item['category']}", item['description'], "", f"تعداد فیلدها: {len(item['fields'])}", "", "فهرست فیلدها:"]
            for index, field in enumerate(item['fields'], 1):
                required = " (الزامی)" if field.get('required') else ""
                hint = f" — {field['hint']}" if field.get('hint') else ""
                lines.append(f"{index}. {field['label']}  [{field['type']}]{required}{hint}")
            preview.configure(state="normal"); preview.delete("1.0", "end")
            preview.insert("1.0", "\n".join(lines)); preview.configure(state="disabled")
        def save_copy():
            selected = listing.curselection()
            if not selected: return
            item = visible[selected[0]]
            try:
                saved = library.save_custom_copy(item['id'])
                messagebox.showinfo("کتابخانه قالب‌ها", f"نسخه شخصی «{saved['title']}» ذخیره شد.\nفایل: {library_path}", parent=win)
                refresh()
            except Exception as exc:
                messagebox.showerror("خطا در ذخیره قالب", str(exc), parent=win)
        query.trace_add("write", refresh)
        listing.bind("<<ListboxSelect>>", show_selected)
        buttons = ttk.Frame(win, padding=12)
        buttons.pack(fill="x")
        ttk.Button(buttons, text="ساخت نسخه شخصی", command=save_copy).pack(side="right", padx=5)
        ttk.Button(buttons, text="طراحی و فعال‌سازی فرم عملیاتی", style="Primary.TButton", command=lambda: self.open_operational_form_designer(visible[listing.curselection()[0]]) if listing.curselection() else None).pack(side="right", padx=5)
        ttk.Button(buttons, text="فرم‌های فعال من", command=self.open_operational_forms).pack(side="right", padx=5)
        ttk.Button(buttons, text="بستن", command=win.destroy).pack(side="left", padx=5)
        refresh()
        search.focus_set()

    def open_operational_form_designer(self, template):
        """Edit a template schema and publish a versioned, operational form."""
        import copy, re
        schema = copy.deepcopy(template)
        schema.setdefault('description', '')
        schema['fields'] = copy.deepcopy(schema.get('fields', []))
        # Built-in blueprints may declare a choice field without enumerated values;
        # provide editable Persian defaults so the first publication is usable.
        for field in schema['fields']:
            if field.get('type') == 'choice' and not field.get('options'):
                label = str(field.get('label', ''))
                field['options'] = ('کم|متوسط|زیاد' if any(x in label for x in ('ریسک','اهمیت','سطح'))
                                    else 'مناسب|نیازمند اصلاح|نامناسب|قابل اعمال نیست')
        service = OperationalFormService(self.db_path)
        win = tk.Toplevel(self.root); win.title('طراح فرم عملیاتی - ' + schema['title'])
        self._style_dialog(win, 1000, 720); win.minsize(850, 580); win.transient(self.root)
        header=ttk.Frame(win,padding=12); header.pack(fill='x')
        ttk.Label(header,text='عنوان فرم:').pack(side='right')
        title_var=tk.StringVar(value=schema['title']); ttk.Entry(header,textvariable=title_var,width=38).pack(side='right',padx=8)
        ttk.Label(header,text='دسته:').pack(side='right')
        category_var=tk.StringVar(value=schema.get('category','عمومی')); ttk.Entry(header,textvariable=category_var,width=18).pack(side='right',padx=8)
        ttk.Label(win,text='فیلدهای فرم را اضافه، ویرایش، حذف یا مرتب کنید. تغییرات پس از انتشار با نسخه‌بندی ذخیره می‌شوند.',style='Muted.TLabel').pack(pady=4)
        body=ttk.Frame(win,padding=12); body.pack(fill='both',expand=True)
        cols=('label','key','type','required'); tree=ttk.Treeview(body,columns=cols,show='headings',selectmode='browse')
        for col,heading,width in [('label','عنوان فیلد',300),('key','شناسه',170),('type','نوع',150),('required','الزامی',90)]:
            tree.heading(col,text=heading); tree.column(col,width=width,anchor='e')
        tree.pack(fill='both',expand=True)
        def refresh():
            tree.delete(*tree.get_children())
            for i,f in enumerate(schema['fields']): tree.insert('','end',iid=str(i),values=(f.get('label'),f.get('key'),f.get('type','text'),'بله' if f.get('required') else 'خیر'))
        def edit_field(existing=None):
            f=copy.deepcopy(existing or {'key':'field_'+str(len(schema['fields'])+1),'label':'فیلد جدید','type':'text','required':False,'options':''})
            dlg=tk.Toplevel(win); dlg.title('تعریف فیلد'); dlg.transient(win); dlg.grab_set(); dlg.geometry('470x390')
            frm=ttk.Frame(dlg,padding=14); frm.pack(fill='both',expand=True)
            key=tk.StringVar(value=f.get('key','')); label=tk.StringVar(value=f.get('label','')); typ=tk.StringVar(value=f.get('type','text')); req=tk.BooleanVar(value=bool(f.get('required'))); options=tk.StringVar(value=f.get('options',''))
            for text,var in [('شناسه انگلیسی',key),('عنوان فارسی',label),('گزینه‌ها (با | جدا کنید؛ فقط برای نوع انتخابی)',options)]:
                ttk.Label(frm,text=text).pack(anchor='e',pady=(7,2)); ttk.Entry(frm,textvariable=var).pack(fill='x')
            ttk.Label(frm,text='نوع فیلد').pack(anchor='e',pady=(7,2))
            types={'متن':'text','متن چندخطی':'multiline','عدد':'number','تاریخ':'date','انتخابی':'choice','شخص':'person','افراد':'people','امتیاز':'rating','پیوست':'attachments','جدول':'table'}
            reverse={v:k for k,v in types.items()}; type_label=tk.StringVar(value=reverse.get(typ.get(),'متن'))
            ttk.Combobox(frm,textvariable=type_label,values=list(types),state='readonly').pack(fill='x')
            ttk.Checkbutton(frm,text='تکمیل این فیلد الزامی است',variable=req).pack(anchor='e',pady=8)
            def accept():
                k=key.get().strip(); lab=label.get().strip()
                if not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]{0,63}',k): messagebox.showwarning('شناسه نامعتبر','شناسه باید با حرف انگلیسی شروع شود و فقط شامل حروف، عدد و _ باشد.',parent=dlg); return
                if not lab: messagebox.showwarning('عنوان الزامی','عنوان فیلد را وارد کنید.',parent=dlg); return
                if any(x.get('key')==k and x is not existing for x in schema['fields']): messagebox.showwarning('شناسه تکراری','این شناسه قبلاً استفاده شده است.',parent=dlg); return
                f.update(key=k,label=lab,type=types[type_label.get()],required=req.get(),options=options.get().strip())
                if existing is None: schema['fields'].append(f)
                else: existing.update(f)
                refresh(); dlg.destroy()
            ttk.Button(frm,text='تأیید',command=accept).pack(pady=12)
        def selected_index():
            sel=tree.selection(); return int(sel[0]) if sel else None
        def edit_selected():
            i=selected_index()
            if i is not None: edit_field(schema['fields'][i])
        def remove_selected():
            i=selected_index()
            if i is not None and messagebox.askyesno('حذف فیلد','فیلد انتخاب‌شده حذف شود؟',parent=win): schema['fields'].pop(i); refresh()
        def move(delta):
            i=selected_index(); j=i+delta if i is not None else -1
            if i is not None and 0<=j<len(schema['fields']): schema['fields'][i],schema['fields'][j]=schema['fields'][j],schema['fields'][i]; refresh(); tree.selection_set(str(j))
        actions=ttk.Frame(win,padding=10); actions.pack(fill='x')
        for label_text,cmd in [('افزودن فیلد',lambda:edit_field()),('ویرایش',edit_selected),('حذف',remove_selected),('بالا',lambda:move(-1)),('پایین',lambda:move(1))]: ttk.Button(actions,text=label_text,command=cmd).pack(side='right',padx=3)
        def publish():
            schema['title']=title_var.get().strip(); schema['category']=category_var.get().strip() or 'عمومی'
            try:
                existing_id=getattr(win,'_published_id',None)
                result=service.publish(schema,existing_id); win._published_id=result['id']
                messagebox.showinfo('فرم فعال شد',f"فرم «{result['title']}» با نسخه {result['version']} ذخیره و فعال شد.\nاکنون از بخش «فرم‌های فعال من» قابل استفاده است.",parent=win)
            except Exception as exc: messagebox.showerror('خطا در انتشار فرم',str(exc),parent=win)
        ttk.Button(actions,text='انتشار و ذخیره فرم عملیاتی',style='Primary.TButton',command=publish).pack(side='left',padx=4)
        refresh()

    def open_operational_forms(self):
        """List active operational forms and open a validated data-entry screen."""
        service=OperationalFormService(self.db_path)
        win=tk.Toplevel(self.root); win.title('فرم‌های عملیاتی AuditPro'); self._style_dialog(win,900,650); win.minsize(760,520); win.transient(self.root)
        ttk.Label(win,text='فرم‌های فعال و قابل استفاده',style='Title.TLabel').pack(pady=12)
        body=ttk.Frame(win,padding=12); body.pack(fill='both',expand=True); body.columnconfigure(0,weight=1); body.rowconfigure(0,weight=1)
        tree=ttk.Treeview(body,columns=('title','category','version'),show='headings',selectmode='browse')
        tree.heading('title',text='عنوان فرم'); tree.heading('category',text='دسته'); tree.heading('version',text='نسخه')
        tree.column('title',width=400); tree.column('category',width=180); tree.column('version',width=80); tree.pack(fill='both',expand=True)
        forms=service.list_forms()
        for f in forms: tree.insert('','end',iid=f['id'],values=(f['title'],f['category'],f['version']))
        def open_entry():
            sel=tree.selection()
            if not sel: return
            project_id=self.get_current_project_id()
            if not project_id:
                messagebox.showwarning('انتخاب پرونده', 'برای ثبت فرم و اتصال آن به اطلاعات حسابرسی، ابتدا یک پرونده را از نوار بالای برنامه انتخاب کنید.', parent=win)
                return
            form=service.get_form(sel[0]); schema=form['schema']
            dlg=tk.Toplevel(win); dlg.title('تکمیل فرم - '+form['title']); self._style_dialog(dlg,820,720); dlg.minsize(650,500); dlg.transient(win)
            canvas=tk.Canvas(dlg,highlightthickness=0); scroll=ttk.Scrollbar(dlg,orient='vertical',command=canvas.yview); inner=ttk.Frame(canvas,padding=18)
            inner.bind('<Configure>',lambda e:canvas.configure(scrollregion=canvas.bbox('all'))); canvas.create_window((0,0),window=inner,anchor='nw'); canvas.configure(yscrollcommand=scroll.set); canvas.pack(side='left',fill='both',expand=True); scroll.pack(side='right',fill='y')
            ttk.Label(inner,text=form['title'],style='Title.TLabel').pack(anchor='e',pady=8)
            ttk.Label(inner,text='پرونده جاری: '+str(next((x[1] for x in self.projects if x[0]==project_id), 'پرونده انتخاب‌شده'))+' | اطلاعات پس از ثبت به پرونده متصل می‌شود.',style='Muted.TLabel',wraplength=740,justify='right').pack(fill='x',anchor='e',pady=(0,10))
            widgets={}
            for f in schema['fields']:
                line=ttk.Frame(inner); line.pack(fill='x',pady=6)
                ttk.Label(line,text=f['label']+(' *' if f.get('required') else ''),width=30,anchor='e').pack(side='right',padx=8)
                typ=f.get('type','text')
                if typ=='multiline' or typ in ('attachments','table'):
                    w=tk.Text(line,width=52,height=4,wrap='word'); w.pack(side='right',fill='x',expand=True)
                    widgets[f['key']]=(w,'text')
                elif typ=='choice':
                    opts=[x.strip() for x in str(f.get('options','')).split('|') if x.strip()]
                    var=tk.StringVar(); w=ttk.Combobox(line,textvariable=var,values=opts,state='readonly'); w.pack(side='right',fill='x',expand=True); widgets[f['key']]=(var,'var')
                else:
                    var=tk.StringVar(); w=ttk.Entry(line,textvariable=var); w.pack(side='right',fill='x',expand=True); widgets[f['key']]=(var,'var')
            def submit():
                data={}
                for key,(obj,kind) in widgets.items(): data[key]=obj.get('1.0','end-1c') if kind=='text' else obj.get()
                try:
                    sid=service.submit(form['id'],data,project_id=project_id)
                    saved=next((x for x in service.list_submissions(form['id']) if x['id']==sid), {})
                    labels={'risk':'مرکز ریسک','audit_program':'برنامه‌های حسابرسی','workpaper':'کاربرگ‌های حسابرسی','finding':'یافته‌ها'}
                    linked=(f"\nرکورد اصلی در بخش «{labels.get(saved.get('linked_entity_type'), saved.get('linked_entity_type'))}» با شناسه {saved.get('linked_entity_id')} ایجاد شد." if saved.get('linked_entity_id') else '\nاین فرم به پرونده متصل و در سوابق فرم‌ها ذخیره شد.')
                    messagebox.showinfo('ثبت موفق',f"اطلاعات فرم با شناسه {sid[:8]} ذخیره شد.{linked}",parent=dlg); dlg.destroy()
                except Exception as exc: messagebox.showerror('اعتبارسنجی فرم',str(exc),parent=dlg)
            ttk.Button(inner,text='اعتبارسنجی و ثبت اطلاعات',style='Primary.TButton',command=submit).pack(anchor='w',pady=14)
        def show_history():
            sel=tree.selection()
            if not sel: return
            form_id=sel[0]; form=service.get_form(form_id); rows=service.list_submissions(form_id)
            history=tk.Toplevel(win); history.title('سوابق ثبت - '+form['title']); self._style_dialog(history,850,560); history.transient(win)
            grid=ttk.Treeview(history,columns=('date','version','summary'),show='headings')
            grid.heading('date',text='زمان ثبت'); grid.heading('version',text='نسخه فرم'); grid.heading('summary',text='خلاصه اطلاعات')
            grid.column('date',width=160); grid.column('version',width=90); grid.column('summary',width=540)
            grid.pack(fill='both',expand=True,padx=12,pady=12)
            for row in rows:
                summary='؛ '.join(f"{k}: {str(v).replace(chr(10),' ')[:70]}" for k,v in row['data'].items())
                if row.get('linked_entity_id'):
                    summary += f" | رکورد مرتبط: {row.get('linked_entity_type')} #{row.get('linked_entity_id')}"
                elif row.get('project_id'):
                    summary += f" | پرونده #{row['project_id']}"
                grid.insert('','end',values=(row['created_at'],row['version'],summary))
            if not rows: ttk.Label(history,text='هنوز اطلاعاتی برای این فرم ثبت نشده است.').pack(pady=10)
        footer=ttk.Frame(win,padding=10); footer.pack(fill='x')
        ttk.Button(footer,text='بازکردن و تکمیل فرم انتخاب‌شده',style='Primary.TButton',command=open_entry).pack(side='right',padx=4)
        ttk.Button(footer,text='مشاهده سوابق ثبت',command=show_history).pack(side='right',padx=4)
        ttk.Button(footer,text='بستن',command=win.destroy).pack(side='left',padx=4)

    def open_form_layout_editor(self):
        """Open the advanced visual form designer for the active workspace."""
        title = getattr(self, "current_workspace_title", None)
        frame = getattr(self, "workspace_pages", {}).get(title)
        if frame is None:
            messagebox.showinfo("طراح فرم", "ابتدا یک فضای کاری را از منوی اصلی باز کنید.")
            return

        settings_path = str(__import__("pathlib").Path(self.db_path).with_name("ui_form_layouts.json"))
        editor = FormLayoutEditor(frame, title, settings_path)
        win = tk.Toplevel(self.root)
        win.title(f"طراح بصری فرم - {title}")
        self._style_dialog(win, 820, 650)
        win.minsize(760, 590)
        win.transient(self.root)

        ttk.Label(win, text=f"طراح بصری فرم: {title}", style="Title.TLabel").pack(pady=(14, 5))
        ttk.Label(
            win,
            text=(f"{editor.editable_count} کنترل مبتنی بر Grid شناسایی شد. "
                  "در حالت ویرایش، کنترل را انتخاب و با ماوس جابه‌جا کنید؛ Shift + کشیدن گستره را تغییر می‌دهد."),
            justify="right", wraplength=760,
        ).pack(fill="x", padx=18, pady=(0, 10))

        status = ttk.Label(win, text="برای انتخاب و تنظیم فیلدها، حالت ویرایش را فعال کنید.", style="Muted.TLabel")
        status.pack(fill="x", padx=18, pady=5)

        controls = ttk.LabelFrame(win, text="تنظیمات کنترل انتخاب‌شده", padding=10)
        controls.pack(fill="both", expand=True, padx=18, pady=8)
        controls.columnconfigure(1, weight=1)
        controls.columnconfigure(3, weight=1)

        width_var = tk.StringVar(value="")
        height_var = tk.StringVar(value="")
        padx_var = tk.StringVar(value="4")
        pady_var = tk.StringVar(value="4")
        col_var = tk.StringVar(value="180")
        group_var = tk.StringVar(value="")

        def field(row, col, label, variable, hint):
            ttk.Label(controls, text=label).grid(row=row, column=col, sticky="e", padx=6, pady=5)
            entry = ttk.Entry(controls, textvariable=variable, width=12)
            entry.grid(row=row, column=col + 1, sticky="ew", padx=6, pady=5)
            ttk.Label(controls, text=hint, style="Muted.TLabel").grid(row=row, column=col + 2, sticky="w", padx=4)
            return entry

        field(0, 0, "عرض کنترل", width_var, "واحد متناسب با نوع کنترل")
        field(0, 3, "ارتفاع کنترل", height_var, "خط / ردیف")
        field(1, 0, "فاصله افقی", padx_var, "پیکسل")
        field(1, 3, "فاصله عمودی", pady_var, "پیکسل")
        field(2, 0, "حداقل عرض ستون", col_var, "پیکسل")
        field(3, 0, "عنوان گروه فرم", group_var, "فقط برای گروه‌های قاب‌دار")

        def selected_label():
            widget = editor.selected_widget
            if widget is None:
                return "هیچ کنترلی انتخاب نشده است."
            try:
                return f"انتخاب‌شده: {widget.winfo_class()} | {str(widget)[:65]}"
            except Exception:
                return "یک کنترل انتخاب شده است."

        selection = ttk.Label(controls, text="هیچ کنترلی انتخاب نشده است.", style="Section.TLabel")
        selection.grid(row=4, column=0, columnspan=4, sticky="e", padx=6, pady=(10, 5))

        def parse_optional(var):
            value = var.get().strip()
            return None if not value else int(value)

        def apply_adjustments():
            if editor.selected_widget is None:
                status.configure(text="ابتدا در حالت ویرایش روی یک فیلد کلیک کنید.")
                return
            try:
                ok = editor.adjust_selected(
                    width=parse_optional(width_var), height=parse_optional(height_var),
                    padx=parse_optional(padx_var), pady=parse_optional(pady_var),
                )
                col_ok = editor.set_selected_column_width(parse_optional(col_var)) if col_var.get().strip() else True
                group_ok = True
                if group_var.get().strip():
                    group_ok = editor.rename_selected_group(group_var.get())
                if ok:
                    editor.save()
                selection.configure(text=selected_label())
                if ok and col_ok:
                    status.configure(text="تنظیمات فیلد و ستون ذخیره شد." if group_ok else "فیلد ذخیره شد؛ کنترل انتخاب‌شده داخل قاب گروهی نیست.")
                else:
                    status.configure(text="این کنترل بعضی از تنظیمات درخواستی را پشتیبانی نمی‌کند؛ سایر تنظیمات حفظ شدند.")
            except (ValueError, tk.TclError):
                status.configure(text="لطفاً برای اندازه‌ها عدد معتبر وارد کنید.")

        ttk.Button(controls, text="اعمال تنظیمات و ذخیره", style="Primary.TButton", command=apply_adjustments).grid(row=5, column=0, columnspan=4, sticky="ew", padx=6, pady=8)

        move_bar = ttk.LabelFrame(controls, text="مرتب‌سازی فیلد انتخاب‌شده", padding=8)
        move_bar.grid(row=6, column=0, columnspan=4, sticky="ew", padx=6, pady=5)
        for direction, caption in (("up", "بالا"), ("down", "پایین"), ("right", "راست"), ("left", "چپ")):
            ttk.Button(move_bar, text=caption, command=lambda d=direction: (editor.move_selected(d), selection.configure(text=selected_label()))).pack(side="right", padx=4)

        actions = ttk.Frame(win, padding=(18, 8))
        actions.pack(fill="x")
        toggle = ttk.Button(actions, text="شروع ویرایش با ماوس", style="Primary.TButton")
        toggle.pack(side="right", padx=5)

        def toggle_mode():
            if editor.enabled:
                editor.disable()
                editor.save()
                toggle.configure(text="شروع ویرایش با ماوس")
                status.configure(text="تغییرات ذخیره شد؛ حالت عادی فرم‌ها فعال است.")
            else:
                count = editor.enable()
                toggle.configure(text="پایان ویرایش")
                status.configure(text=f"حالت ویرایش فعال است؛ {count} کنترل آماده انتخاب و جابه‌جایی هستند.")

        toggle.configure(command=toggle_mode)
        ttk.Button(actions, text="بازنشانی چیدمان", command=lambda: self._reset_form_layout(editor, status, toggle)).pack(side="right", padx=5)
        ttk.Button(actions, text="بستن", command=win.destroy).pack(side="left", padx=5)
        win.protocol("WM_DELETE_WINDOW", lambda: (editor.close(), win.destroy()))
        win.bind("<Escape>", lambda _event: (editor.close(), win.destroy()))

    def _reset_form_layout(self, editor, status, toggle=None):
        """Forget saved overrides and restore the page's original Grid layout."""
        from tkinter import messagebox as _messagebox
        if not _messagebox.askyesno("بازنشانی چیدمان", "چیدمان این صفحه به حالت اولیه بازگردد؟"):
            return
        editor.reset()
        if toggle is not None:
            toggle.configure(text="شروع ویرایش با ماوس")
        status.configure(text="چیدمان اولیه بازیابی شد و تنظیمات سفارشی حذف شد.")

    def open_personalization_center(self):
        win = tk.Toplevel(self.root)
        win.title("مرکز شخصی‌سازی")
        self._style_dialog(win, 520, 420)
        ttk.Label(win, text="مرکز شخصی‌سازی ظاهر و چیدمان", style="Title.TLabel").pack(pady=(14, 10))
        form = ttk.Frame(win, padding=12)
        form.pack(fill="both", expand=True)

        ttk.Label(form, text="تم برنامه:", style="Section.TLabel").grid(row=0, column=0, sticky="e", pady=6)
        theme_var = tk.StringVar(value="تاریک" if get_theme_mode() == "dark" else "روشن")
        ttk.Combobox(form, textvariable=theme_var, values=["روشن", "تاریک"], state="readonly", width=18).grid(row=0, column=1, pady=6)

        ttk.Label(form, text="فونت:", style="Section.TLabel").grid(row=1, column=0, sticky="e", pady=6)
        font_var = tk.StringVar(value=FONTS["body"][0])
        ttk.Combobox(form, textvariable=font_var, values=["Vazirmatn", "Segoe UI Semibold", "Segoe UI", "Helvetica", "IRANSans", "Calibri", "Times New Roman", "Courier New", "Georgia", "Verdana", "Trebuchet MS", "B Nazanin", "B Titr", "B Mitra", "B Yekan"], width=18).grid(row=1, column=1, pady=6)

        ttk.Label(form, text="اندازه فونت:", style="Section.TLabel").grid(row=2, column=0, sticky="e", pady=6)
        size_var = tk.StringVar(value=str(FONTS["body"][1]))
        ttk.Spinbox(form, from_=8, to=18, textvariable=size_var, width=6).grid(row=2, column=1, pady=6)

        ttk.Label(form, text="محل منوی کناری:", style="Section.TLabel").grid(row=3, column=0, sticky="e", pady=6)
        side_var = tk.StringVar(value="چپ" if self.sidebar_frame.grid_info().get("column") == 0 else "راست")
        ttk.Combobox(form, textvariable=side_var, values=["راست", "چپ"], state="readonly", width=18).grid(row=3, column=1, pady=6)

        ttk.Label(form, text="رنگ اصلی (Accent):", style="Section.TLabel").grid(row=4, column=0, sticky="e", pady=6)
        accent_var = tk.StringVar(value="فیروزه‌ای")
        ttk.Combobox(form, textvariable=accent_var, values=["فیروزه‌ای", "آبی", "سبز", "بنفش", "نارنجی", "قرمز", "صورتی", "خاکستری", "زرد", "فیروزه‌ای تیره"], state="readonly", width=18).grid(row=4, column=1, pady=6)

        ttk.Label(form, text="رنگ زمینه (Background):", style="Section.TLabel").grid(row=5, column=0, sticky="e", pady=6)
        bg_var = tk.StringVar(value="پیش‌فرض")
        ttk.Combobox(form, textvariable=bg_var, values=["پیش‌فرض", "سفید", "طوسی روشن", "کرم", "آبی روشن", "سبز روشن", "بنفش روشن", "تیره"], state="readonly", width=18).grid(row=5, column=1, pady=6)

        ttk.Label(form, text="رنگ منو (Sidebar):", style="Section.TLabel").grid(row=6, column=0, sticky="e", pady=6)
        menu_var = tk.StringVar(value="پیش‌فرض")
        ttk.Combobox(form, textvariable=menu_var, values=["پیش‌فرض", "سرمه‌ای", "خاکستری تیره", "سبز تیره", "بنفش تیره", "قهوه‌ای تیره", "مشکی"], state="readonly", width=18).grid(row=6, column=1, pady=6)

        ttk.Label(form, text="رنگ متن (Text):", style="Section.TLabel").grid(row=7, column=0, sticky="e", pady=6)
        text_var = tk.StringVar(value="پیش‌فرض")
        ttk.Combobox(form, textvariable=text_var, values=["پیش‌فرض", "مشکی", "سرمه‌ای", "خاکستری تیره", "سبز تیره", "بنفش تیره", "سفید"], state="readonly", width=18).grid(row=7, column=1, pady=6)

        def apply_settings():
            mode = "dark" if theme_var.get() == "تاریک" else "light"
            self._apply_theme_mode(mode)
            self._apply_font_settings(font_var.get(), size_var.get())
            self.set_sidebar_side(side_var.get())
            self._apply_accent_color(accent_var.get())
            self._apply_custom_colors(bg_var.get(), menu_var.get(), text_var.get())
            self._save_ui_preferences()
            messagebox.showinfo("شخصی‌سازی", "تنظیمات با موفقیت اعمال و ذخیره شد.")

        def reset_defaults():
            theme_var.set("روشن")
            font_var.set("Vazirmatn")
            size_var.set("10")
            side_var.set("راست")
            accent_var.set("فیروزه‌ای")
            bg_var.set("پیش‌فرض")
            menu_var.set("پیش‌فرض")
            text_var.set("پیش‌فرض")
            self._apply_theme_mode("light")
            self._apply_font_settings("Vazirmatn", 10)
            self.set_sidebar_side("راست")
            self._apply_accent_color("فیروزه‌ای")
            self._apply_custom_colors("پیش‌فرض", "پیش‌فرض", "پیش‌فرض")
            self._save_ui_preferences()
            messagebox.showinfo("شخصی‌سازی", "تنظیمات به حالت پیش‌فرض بازگشت.")

        ttk.Button(form, text="اعمال و ذخیره", style="Primary.TButton", command=apply_settings).grid(row=5, column=0, columnspan=2, pady=8)
        ttk.Button(form, text="بازگشت به پیش‌فرض", style="Secondary.TButton", command=reset_defaults).grid(row=6, column=0, columnspan=2, pady=4)
        ttk.Button(win, text="بستن", command=win.destroy).pack(pady=10)


    def _apply_accent_color(self, name):
        mapping = {
            "فیروزه‌ای": "#0F6B78",
            "آبی": "#1F5FA8",
            "سبز": "#1F7A4D",
            "بنفش": "#5B3FA8",
            "نارنجی": "#B85C1A",
        }
        color = mapping.get(name, "#0F6B78")
        try:
            from core import pastel_theme as theme
            theme.PALETTE["blue_primary"] = color
            theme.PALETTE["blue_hover"] = color
            apply_unified_theme(self.root, self.style)
            try:
                apply_oracle_fusion_component_styles(self.style)
            except Exception:
                pass
            self._reskin_tk_widgets()
        except Exception:
            pass


    def _apply_custom_colors(self, bg_name, menu_name, text_name):
        try:
            from core import pastel_theme as theme
            bg_map = {
                "پیش‌فرض": None, "سفید": "#FFFFFF", "طوسی روشن": "#ECEFF3",
                "کرم": "#FFF8E7", "آبی روشن": "#E8F1FA", "سبز روشن": "#EAF6EF",
                "بنفش روشن": "#F3EFFA", "تیره": "#1E252E",
            }
            menu_map = {
                "پیش‌فرض": None, "سرمه‌ای": "#1B2A3A", "خاکستری تیره": "#2F3A45",
                "سبز تیره": "#1F3A2E", "بنفش تیره": "#2E2440", "قهوه‌ای تیره": "#3A2A1F",
                "مشکی": "#10151B",
            }
            text_map = {
                "پیش‌فرض": None, "مشکی": "#111111", "سرمه‌ای": "#1B2A3A",
                "خاکستری تیره": "#333333", "سبز تیره": "#1F3A2E", "بنفش تیره": "#2E2440",
                "سفید": "#FFFFFF",
            }
            bg = bg_map.get(bg_name)
            menu = menu_map.get(menu_name)
            text = text_map.get(text_name)
            if bg:
                theme.PALETTE["ivory"] = bg
            if menu:
                theme.PALETTE["navy_deep"] = menu
                theme.PALETTE["sidebar_border"] = menu
            if text:
                theme.PALETTE["text"] = text
            apply_unified_theme(self.root, self.style)
            try:
                apply_oracle_fusion_component_styles(self.style)
            except Exception:
                pass
            self._reskin_tk_widgets()
        except Exception:
            pass
