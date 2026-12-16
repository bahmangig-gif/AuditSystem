"""Central calculation engine for the A-1..A-8 audit-planning workpapers.

Only documented/explicit formulas are automated. Professional judgments such as
CR and AAR remain user-selected inputs; questionnaire answers are retained but
are not assigned an invented scoring model.
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path


def number(value, *, percent=False, default=None):
    if value is None:
        return default
    raw = str(value).strip().replace(',', '').replace('٬', '').replace('٫', '.')
    if not raw:
        return default
    has_percent = raw.endswith('%')
    raw = raw.rstrip('%').strip()
    try:
        result = float(raw)
    except (TypeError, ValueError):
        return default
    if percent or has_percent:
        if has_percent or result > 1:
            result /= 100.0
    return result


def _rows(rows):
    return [list(row) for row in (rows or [])]


class AuditPlanningCalculationEngine:
    """Pure calculation rules shared by the planning tabs."""

    @staticmethod
    def analytical_ratios(rows):
        calculated = _rows(rows)
        for row in calculated:
            if len(row) < 9:
                continue
            prior = number(row[4], default=None)
            current = number(row[5], default=None)
            if prior is not None and current is not None:
                change = current - prior
                row[6] = f"{change:+.2f}"
                row[7] = "—" if prior == 0 else f"{(change / abs(prior)) * 100:+.1f}%"
        return calculated

    @staticmethod
    def apr(rows):
        weighted = total_weight = 0.0
        for row in _rows(rows):
            if len(row) < 9:
                continue
            weight = number(row[1], default=0) or 0
            risk = number(row[8], percent=True)
            if weight > 0 and risk is not None:
                weighted += weight * risk
                total_weight += weight
        if total_weight <= 0:
            return None
        return weighted / total_weight

    @staticmethod
    def inherent_risk(indicator_rows, account_rows):
        irf = 0.0
        calculated_indicators = _rows(indicator_rows)
        calculated_accounts = _rows(account_rows)
        for row in calculated_indicators:
            if len(row) < 6:
                continue
            approved_weight = number(row[3], default=0) or 0
            risk_value = number(row[4], default=0) or 0
            irf += approved_weight * risk_value
            row[5] = f"{approved_weight * risk_value:.4f}"

        account_values = []
        for row in calculated_accounts:
            if len(row) < 6:
                continue
            balance_risk = number(row[2], default=0) or 0
            final_ir = max(balance_risk, irf)
            row[3] = f"{irf:.4f}"
            row[4] = f"{final_ir:.4f}"
            row[5] = f"{final_ir:.4f}"
            account_values.append(final_ir)
        overall_ir = sum(account_values) / len(account_values) if account_values else None
        return {"irf": irf, "ir": overall_ir, "indicators": calculated_indicators, "accounts": calculated_accounts}

    @staticmethod
    def account_balance_risk(rows, irf):
        result = []
        for row in _rows(rows):
            if len(row) < 10:
                continue
            factors = [number(value, default=0) or 0 for value in row[1:7]]
            average = sum(factors) / len(factors)
            final = average if irf is None else (average if average > irf else (average + irf) / 2.0)
            row[7] = f"{average:.2f}"
            row[8] = "" if irf is None else f"{irf:.4f}"
            row[9] = f"{final:.4f}"
            result.append(row)
        return result

    @staticmethod
    def control_risk(level):
        text = str(level or '').strip()
        if '0.50' in text or text.startswith('پایین'):
            return 0.50
        if '0.75' in text or text.startswith('متوسط'):
            return 0.75
        if '1.00' in text or text.startswith('بالا'):
            return 1.00
        raise ValueError('سطح خطر کنترل باید پایین، متوسط یا بالا باشد.')

    @staticmethod
    def acceptable_audit_risk(value):
        aar = number(value, percent=True)
        if aar is None or not 0.05 <= aar <= 0.12:
            raise ValueError('AAR باید بین ۵٪ تا ۱۲٪ باشد.')
        return aar

    @staticmethod
    def tddr(aar, ir, cr, apr):
        values = (aar, ir, cr, apr)
        if any(value is None for value in values):
            return None
        denominator = ir * cr * apr
        if denominator <= 0:
            return None
        return aar / denominator

    @staticmethod
    def materiality(rows, financial_statement_materiality):
        fs = number(financial_statement_materiality, default=None)
        if fs is None or fs < 0:
            raise ValueError('اهمیت سطح صورت‌های مالی باید عددی نامنفی باشد.')
        allocatable = fs * 3.0
        max_per_account = fs * 0.60
        prepared = []
        adjusted_total = 0.0
        for row in _rows(rows):
            if len(row) < 7:
                continue
            balance = number(row[1], default=0) or 0
            factor = number(row[3], default=0) or 0
            if not 0.01 <= factor <= 1.0:
                raise ValueError(f'ضریب تعدیل حساب «{row[0]}» باید بین ۱٪ تا ۱۰۰٪ باشد.')
            adjusted = abs(balance) * factor
            adjusted_total += adjusted
            row[2] = f"{abs(balance):,.0f}"
            row[4] = f"{adjusted:,.0f}"
            prepared.append(row)
        for row in prepared:
            adjusted = number(row[4], default=0) or 0
            share = adjusted / adjusted_total if adjusted_total else 0.0
            allocation = min(share * allocatable, max_per_account)
            row[5] = f"{share:.2%}"
            row[6] = f"{allocation:,.0f}"
        return {"financial_statement_materiality": fs, "allocatable": allocatable,
                "max_per_account": max_per_account, "adjusted_total": adjusted_total,
                "rows": prepared}


class AuditPlanningRepository:
    """Project-scoped JSON persistence for planning workpapers A-1..A-8."""

    def __init__(self, db_path):
        self.db_path = str(db_path)
        if not self.db_path:
            raise ValueError('مسیر پایگاه داده مشخص نشده است.')
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self.db_path, timeout=15) as conn:
            conn.execute('''CREATE TABLE IF NOT EXISTS audit_planning_workpapers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id INTEGER NOT NULL,
                workpaper_ref TEXT NOT NULL,
                period TEXT NOT NULL DEFAULT '',
                content_json TEXT NOT NULL,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(project_id, workpaper_ref)
            )''')
            conn.execute('CREATE INDEX IF NOT EXISTS idx_audit_planning_project ON audit_planning_workpapers(project_id)')

    def save(self, project_id, ref, period, payload):
        if not project_id:
            raise ValueError('برای ثبت کاربرگ ابتدا یک پرونده حسابرسی انتخاب کنید.')
        content = json.dumps(payload, ensure_ascii=False, separators=(',', ':'))
        with sqlite3.connect(self.db_path, timeout=15) as conn:
            conn.execute('''INSERT INTO audit_planning_workpapers
                (project_id, workpaper_ref, period, content_json, updated_at)
                VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(project_id, workpaper_ref) DO UPDATE SET
                period=excluded.period, content_json=excluded.content_json,
                updated_at=CURRENT_TIMESTAMP''', (int(project_id), str(ref), str(period or ''), content))

    def save_many(self, project_id, workpapers):
        if not project_id:
            raise ValueError('برای ثبت کاربرگ ابتدا یک پرونده حسابرسی انتخاب کنید.')
        records = []
        for ref, period, payload in workpapers:
            content = json.dumps(payload, ensure_ascii=False, separators=(',', ':'))
            records.append((int(project_id), str(ref), str(period or ''), content))
        with sqlite3.connect(self.db_path, timeout=15) as conn:
            conn.executemany('''INSERT INTO audit_planning_workpapers
                (project_id, workpaper_ref, period, content_json, updated_at)
                VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(project_id, workpaper_ref) DO UPDATE SET
                period=excluded.period, content_json=excluded.content_json,
                updated_at=CURRENT_TIMESTAMP''', records)

    def load_project(self, project_id):
        if not project_id:
            return {}
        with sqlite3.connect(self.db_path, timeout=15) as conn:
            rows = conn.execute('SELECT workpaper_ref, content_json FROM audit_planning_workpapers WHERE project_id=?',
                                (int(project_id),)).fetchall()
        result = {}
        for ref, content in rows:
            try:
                result[ref] = json.loads(content)
            except (TypeError, ValueError):
                continue
        return result
