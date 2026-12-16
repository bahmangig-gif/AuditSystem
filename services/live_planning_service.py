"""Live planning snapshot built from the two engagement workbooks."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from services.live_excel import LiveExcelError, LiveExcelReader, WorkbookSnapshot


PLANNING_REQUIRED_SHEETS = ("A-1", "A-2", "A-3", "A-4", "A-5", "A-6", "A-7", "A-8")
CONTROL_SHEETS = ("C1", "C2", "C3", "C4", "C5", "C6", "C7", "C8", "C9", "C10",
                  "C11", "C12", "C13", "C14", "C15", "C-16", "C-17", "C-18",
                  "C-19", "C-20", "C-21", "C-22", "C-23", "C-24", "C-25", "C-26")
SUBSTANTIVE_SHEETS = ("D-1", "D-2", "D-3", "D-4", "D-5", "D-6", "D-7", "D-8", "D-9",
                      "F-1", "F-2", "F-3", "F-4", "Q", "S", "U", "V", "W", "X", "Y", "Z")


@dataclass
class LiveIssue:
    code: str
    message: str
    severity: str = "warning"


@dataclass
class LivePlanningSnapshot:
    planning: WorkbookSnapshot
    substantive: WorkbookSnapshot
    control_rows: dict[str, list[list]]
    substantive_titles: dict[str, str]
    issues: list[LiveIssue] = field(default_factory=list)
    loaded_at: str = field(default_factory=lambda: datetime.now().isoformat(timespec="seconds"))

    @property
    def company_name(self) -> str:
        return self.planning.company_name

    @property
    def fiscal_period(self) -> str:
        return self.planning.fiscal_period

    @property
    def is_valid(self) -> bool:
        return not any(issue.severity == "error" for issue in self.issues)

    def rows_for(self, reference: str) -> list[list] | None:
        for key, rows in self.control_rows.items():
            if self._same_ref(key, reference):
                return rows
        return None

    @staticmethod
    def _same_ref(left: str, right: str) -> bool:
        compact = lambda value: "".join(ch.lower() for ch in str(value) if ch.isalnum())
        return compact(left) == compact(right)

    def status_text(self) -> str:
        if not self.is_valid:
            return "منبع اکسل نیازمند اصلاح است"
        return f"داده زنده: {self.company_name} | دوره {self.fiscal_period}"

    def close(self):
        self.planning.close()
        self.substantive.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.close()


class LivePlanningService:
    """Validate and expose the live planning/control and substantive workbooks."""

    def __init__(self, reader: LiveExcelReader | None = None):
        self.reader = reader or LiveExcelReader()

    def load(self, planning_path, substantive_path, strict_identity: bool = False) -> LivePlanningSnapshot:
        planning = self.reader.open(planning_path, expected_type="PLANNING")
        try:
            substantive = self.reader.open(substantive_path, expected_type="SUBSTANTIVE")
        except Exception:
            planning.close()
            raise

        issues: list[LiveIssue] = []
        missing_planning = [ref for ref in PLANNING_REQUIRED_SHEETS if not planning.has_sheet(ref)]
        missing_substantive = [ref for ref in SUBSTANTIVE_SHEETS if not substantive.has_sheet(ref)]
        if missing_planning:
            issues.append(LiveIssue("MISSING_SHEET", "شیت‌های الزامی برنامه‌ریزی موجود نیستند: " + "، ".join(missing_planning), "error"))
        if missing_substantive:
            issues.append(LiveIssue("MISSING_SHEET", "شیت‌های آزمون محتوا موجود نیستند: " + "، ".join(missing_substantive), "error"))

        if planning.company_name != substantive.company_name:
            severity = "error" if strict_identity else "warning"
            issues.append(LiveIssue(
                "COMPANY_MISMATCH",
                f"نام شرکت در دو فایل یکسان نیست: «{planning.company_name}» و «{substantive.company_name}».",
                severity,
            ))
        if planning.fiscal_period != substantive.fiscal_period and "نامشخص" not in (planning.fiscal_period, substantive.fiscal_period):
            severity = "error" if strict_identity else "warning"
            issues.append(LiveIssue(
                "PERIOD_MISMATCH",
                f"دوره مالی دو فایل یکسان نیست: «{planning.fiscal_period}» و «{substantive.fiscal_period}».",
                severity,
            ))

        control_rows: dict[str, list[list]] = {}
        for ref in CONTROL_SHEETS:
            if planning.has_sheet(ref):
                control_rows[planning.sheet_name(ref)] = planning.sheet_rows(ref)
        control_rows["C14"] = planning.sheet_rows("C14") if planning.has_sheet("C14") else []

        substantive_titles: dict[str, str] = {}
        for ref in SUBSTANTIVE_SHEETS:
            actual = substantive.sheet_name(ref)
            if actual:
                rows = substantive.sheet_rows(actual, max_columns=8)
                title = next((text for number, text in rows if number <= 5 and "آزمون محتوا" not in text), "")
                substantive_titles[actual] = title or actual

        return LivePlanningSnapshot(
            planning=planning,
            substantive=substantive,
            control_rows=control_rows,
            substantive_titles=substantive_titles,
            issues=issues,
        )

    def validate_only(self, planning_path, substantive_path) -> list[LiveIssue]:
        with self.load(planning_path, substantive_path) as snapshot:
            return list(snapshot.issues)
