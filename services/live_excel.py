"""Live, read-only access to the engagement Excel workbooks.

The workbooks remain the source of truth.  This module never imports their
contents into SQLite; it creates an immutable, fingerprinted snapshot for the
current UI session.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
import hashlib
import os
from pathlib import Path
import shutil
import tempfile
from typing import Iterable

from openpyxl import load_workbook


class LiveExcelError(Exception):
    """A user-facing Excel source failure with a stable machine code."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass(frozen=True)
class ExcelFingerprint:
    sha256: str
    size: int
    modified_at: str


@dataclass
class WorkbookSnapshot:
    path: Path
    source_type: str
    company_name: str
    fiscal_period: str
    sheet_names: list[str]
    fingerprint: ExcelFingerprint
    _temp_path: Path | None = field(default=None, repr=False)
    _workbook: object | None = field(default=None, repr=False)

    @property
    def display_name(self) -> str:
        return self.path.name

    def close(self):
        if self._workbook is not None:
            try:
                self._workbook.close()
            finally:
                self._workbook = None
        if self._temp_path and self._temp_path.exists():
            try:
                self._temp_path.unlink()
            except OSError:
                pass
            self._temp_path = None

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.close()

    def has_sheet(self, reference: str) -> bool:
        wanted = _compact_ref(reference)
        return any(_compact_ref(name) == wanted for name in self.sheet_names)

    def sheet_name(self, reference: str) -> str | None:
        wanted = _compact_ref(reference)
        for name in self.sheet_names:
            if _compact_ref(name) == wanted:
                return name
        return None

    def sheet_rows(self, reference: str, max_columns: int = 14) -> list[list]:
        """Return [row_number, display_text] rows for template-style sheets."""
        name = self.sheet_name(reference)
        if not name:
            return []
        worksheet = self._workbook[name]
        rows: list[list] = []
        for row_number, values in enumerate(
            worksheet.iter_rows(
                min_row=1,
                max_row=worksheet.max_row,
                max_col=min(worksheet.max_column, max_columns),
                values_only=True,
            ),
            start=1,
        ):
            clean = [str(value).strip() for value in values if value not in (None, "")]
            if not clean:
                continue
            text = " | ".join(clean)
            rows.append([row_number, text])
        return rows


def _compact_ref(value: str) -> str:
    return "".join(ch.lower() for ch in str(value) if ch.isalnum())


def _hash_file(path: Path) -> ExcelFingerprint:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    stat = path.stat()
    return ExcelFingerprint(
        sha256=digest.hexdigest(),
        size=stat.st_size,
        modified_at=datetime.fromtimestamp(stat.st_mtime).isoformat(timespec="seconds"),
    )


def _copy_for_reading(path: Path) -> Path:
    """Read a stable copy so Excel's file lock cannot break the application."""
    suffix = path.suffix or ".xlsx"
    fd, temp_name = tempfile.mkstemp(prefix="auditpro_live_", suffix=suffix)
    os.close(fd)
    temp_path = Path(temp_name)
    try:
        shutil.copy2(path, temp_path)
    except Exception:
        temp_path.unlink(missing_ok=True)
        raise
    return temp_path


def _first_text(worksheet, rows: int = 12, columns: int = 12) -> list[str]:
    values: list[str] = []
    for row in worksheet.iter_rows(min_row=1, max_row=min(worksheet.max_row, rows),
                                   max_col=min(worksheet.max_column, columns),
                                   values_only=True):
        for value in row:
            if value not in (None, ""):
                text = str(value).strip()
                if text:
                    values.append(text)
    return values


def _detect_company(workbook) -> str:
    if "COVER" in workbook.sheetnames:
        values = _first_text(workbook["COVER"], rows=8, columns=6)
        if values:
            return values[0]
    if "defult" in workbook.sheetnames:
        for row in workbook["defult"].iter_rows(values_only=True):
            clean = [str(v).strip() for v in row if v not in (None, "")]
            if len(clean) >= 2 and "شرکت" in clean[0]:
                return clean[1]
    return "نامشخص"


def _detect_period(workbook) -> str:
    for sheet in workbook.worksheets[:3]:
        for row in sheet.iter_rows(min_row=1, max_row=min(sheet.max_row, 12),
                                   max_col=min(sheet.max_column, 20),
                                   values_only=True):
            clean = [str(v).strip() for v in row if v not in (None, "")]
            for index, value in enumerate(clean):
                if "دوره مورد رسیدگی" in value:
                    if index + 1 < len(clean):
                        return clean[index + 1].replace("دوره مورد رسیدگی", "").strip(" :|")
                    if ":" in value:
                        return value.split(":", 1)[1].strip()
                if "دوره مالی" in value and index + 1 < len(clean):
                    return clean[index + 1]
    return "نامشخص"


def detect_source_type(workbook) -> str:
    names = {_compact_ref(name) for name in workbook.sheetnames}
    if {"d1", "d2", "c14"}.issubset(names) and any(n.startswith("f") for n in names):
        return "SUBSTANTIVE"
    if {"a1", "a8", "c3", "c16"}.issubset(names):
        return "PLANNING"
    raise LiveExcelError(
        "WRONG_WORKBOOK_TYPE",
        "نوع فایل اکسل قابل تشخیص نیست؛ فایل باید یکی از دو قالب برنامه‌ریزی/کنترل یا آزمون محتوا باشد.",
    )


class LiveExcelReader:
    """Open an Excel workbook into a read-only, disposable snapshot."""

    def open(self, file_path: str | os.PathLike, expected_type: str | None = None) -> WorkbookSnapshot:
        path = Path(file_path).expanduser()
        if not path.is_file():
            raise LiveExcelError("FILE_NOT_FOUND", f"فایل اکسل پیدا نشد: {path}")
        if path.suffix.lower() not in {".xlsx", ".xlsm"}:
            raise LiveExcelError("UNSUPPORTED_FORMAT", "فقط فایل‌های xlsx و xlsm پشتیبانی می‌شوند.")

        fingerprint = _hash_file(path)
        temp_path = None
        try:
            temp_path = _copy_for_reading(path)
            workbook = load_workbook(temp_path, read_only=True, data_only=True)
        except PermissionError as exc:
            if temp_path:
                temp_path.unlink(missing_ok=True)
            raise LiveExcelError("FILE_LOCKED", "فایل اکسل در دسترس نیست یا توسط برنامه دیگری قفل شده است.") from exc
        except Exception as exc:
            if temp_path:
                temp_path.unlink(missing_ok=True)
            raise LiveExcelError("FILE_UNREADABLE", f"خواندن فایل اکسل ناموفق بود: {exc}") from exc

        try:
            source_type = detect_source_type(workbook)
            if expected_type and source_type != expected_type:
                raise LiveExcelError(
                    "WRONG_WORKBOOK_TYPE",
                    "فایل انتخاب‌شده با نوع منبع مورد انتظار مطابقت ندارد.",
                )
            return WorkbookSnapshot(
                path=path,
                source_type=source_type,
                company_name=_detect_company(workbook),
                fiscal_period=_detect_period(workbook),
                sheet_names=list(workbook.sheetnames),
                fingerprint=fingerprint,
                _temp_path=temp_path,
                _workbook=workbook,
            )
        except Exception:
            workbook.close()
            if temp_path:
                temp_path.unlink(missing_ok=True)
            raise
