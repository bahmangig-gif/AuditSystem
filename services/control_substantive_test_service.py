"""Dedicated service for generating, summarizing, and exporting
Control Tests (آزمون‌های کنترل) and Substantive Tests (آزمون‌های محتوا).
"""
import csv
import json
from pathlib import Path

from config.settings import DATABASE_PATH
from database.connection import connect
from database.migrations import ensure_schema
from repositories.audit_test_repository import AuditTestRepository
from services.audit_test_catalog import list_templates


DEFAULT_CONTROL_PACK = [
    {
        "title": "آزمون کنترل تفکیک وظایف و مجوزدهی پرداخت‌ها و خرید",
        "test_type": "کنترلی",
        "area": "خرید و پرداخت",
        "objective": "اطمینان از اینکه سفارش خرید، تأیید رسید کالا و مجوز پرداخت توسط افراد مجاز و مستقل انجام می‌شود.",
        "assertions": ["وقوع", "دقت", "حقوق و تعهدات"],
        "population_size": 120,
        "sample_size": 25,
    },
    {
        "title": "آزمون کنترل اعتبارسنجی مشتریان و صدور فاکتور فروش",
        "test_type": "کنترلی",
        "area": "فروش و دریافتنی‌ها",
        "objective": "بررسی اثربخشی کنترل‌های تایید اعتبار مشتری پیش از ارسال کالا و کنترل تطابق حواله با فاکتور.",
        "assertions": ["وجود", "دقت", "طبقه‌بندی"],
        "population_size": 150,
        "sample_size": 25,
    },
    {
        "title": "آزمون کنترل دسترسی فیزیکی و سیستمی به انبار و موجودی کالا",
        "test_type": "کنترلی",
        "area": "موجودی کالا",
        "objective": "ارزیابی کنترل‌های محدودیت ورود/خروج انبار و ثبت مستند حواله‌ها و رسیدهای انبار.",
        "assertions": ["وجود", "کامل بودن", "دقت"],
        "population_size": 100,
        "sample_size": 20,
    },
]

DEFAULT_SUBSTANTIVE_PACK = [
    {
        "title": "آزمون محتوای ردیابی فروش ثبت‌شده به حواله انبار و بارنامه",
        "test_type": "ماهوی",
        "area": "فروش و دریافتنی‌ها",
        "objective": "کسب شواهد مستقیم از وقوع، صحت مبلغ و برش زمانی درآمد فروش ثبت‌شده در دفاتر.",
        "assertions": ["وقوع", "دقت", "برش زمانی"],
        "population_size": 200,
        "sample_size": 30,
    },
    {
        "title": "آزمون محتوای تأییدیه‌گیری و بررسی وصول پس از دوره حساب‌های دریافتنی",
        "test_type": "ماهوی",
        "area": "فروش و دریافتنی‌ها",
        "objective": "رسیدگی مستقیم به وجود، ارزش‌گذاری و وصول‌پذیری مانده‌های دریافتنی پایان دوره.",
        "assertions": ["وجود", "ارزش‌گذاری", "حقوق و تعهدات"],
        "population_size": 80,
        "sample_size": 20,
    },
    {
        "title": "آزمون محتوای رسیدگی به اسناد خرید، رسید انبار و بدهی‌های پایان دوره",
        "test_type": "ماهوی",
        "area": "خرید و پرداخت",
        "objective": "اطمینان از کامل بودن و صحت ثبت خریدها و حساب‌های پرداختنی در دوره مالی صحیح.",
        "assertions": ["کامل بودن", "تعهدات", "برش زمانی"],
        "population_size": 160,
        "sample_size": 25,
    },
]


class ControlSubstantiveTestService:
    """Manage Control Tests and Substantive Tests within audit programs."""

    def __init__(self, db_path=None, repository=None):
        self.db_path = str(db_path or DATABASE_PATH)
        ensure_schema(self.db_path)
        self.repository = repository or AuditTestRepository()

    def _ensure_project(self, conn, project_id):
        if not project_id or not conn.execute("SELECT 1 FROM projects WHERE id=?", (project_id,)).fetchone():
            raise ValueError("پرونده حسابرسی معتبر نیست.")

    def _ensure_program(self, conn, project_id, program_id=None, area="کنترل و محتوا", risk_id=None):
        if program_id is not None:
            row = conn.execute(
                "SELECT id FROM audit_programs WHERE id=? AND project_id=?",
                (program_id, project_id),
            ).fetchone()
            if not row:
                raise ValueError("برنامه حسابرسی انتخاب‌شده متعلق به این پرونده نیست.")
            return int(program_id)

        existing = conn.execute(
            "SELECT id FROM audit_programs WHERE project_id=? ORDER BY id ASC LIMIT 1",
            (project_id,),
        ).fetchone()
        if existing:
            return int(existing[0])

        cur = conn.execute(
            """INSERT INTO audit_programs (project_id, title, audit_area, objective, status, risk_id)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (
                project_id,
                "برنامه جامع آزمون‌های کنترل و محتوا",
                area,
                "اجرای آزمون‌های کنترل داخلی و آزمون‌های محتوای اقلام صورت‌های مالی",
                "در حال اجرا",
                risk_id,
            ),
        )
        return int(cur.lastrowid)

    def seed_control_and_substantive_tests(self, project_id, program_id=None, risk_id=None, include_catalog=False):
        """Create standard control tests and substantive tests for a project.

        Avoids duplicating tests with the exact same title and test_type in the project.
        Returns a summary dict with created IDs and counts.
        """
        created_control_ids = []
        created_substantive_ids = []

        pack = list(DEFAULT_CONTROL_PACK) + list(DEFAULT_SUBSTANTIVE_PACK)
        if include_catalog:
            for tpl in list_templates():
                ttype = tpl.get("test_type")
                if ttype in ("کنترلی", "ماهوی"):
                    pack.append(
                        {
                            "title": tpl["title"],
                            "test_type": ttype,
                            "area": tpl.get("cycle", "عمومی"),
                            "objective": tpl.get("objective", ""),
                            "assertions": tpl.get("assertions", []),
                            "population_size": 100,
                            "sample_size": 15,
                        }
                    )

        with connect(self.db_path) as conn:
            self._ensure_project(conn, project_id)
            if risk_id is not None:
                r = conn.execute("SELECT 1 FROM risks WHERE id=? AND project_id=?", (risk_id, project_id)).fetchone()
                if not r:
                    raise ValueError("ریسک انتخاب‌شده متعلق به این پرونده نیست.")
            prog_id = self._ensure_program(conn, project_id, program_id=program_id, risk_id=risk_id)

            existing_pairs = {
                (str(row[0]).strip(), str(row[1]).strip())
                for row in conn.execute(
                    "SELECT title, test_type FROM audit_tests WHERE project_id=?",
                    (project_id,),
                ).fetchall()
            }

            for item in pack:
                key = (item["title"].strip(), item["test_type"].strip())
                if key in existing_pairs:
                    continue
                assertions_json = json.dumps(item.get("assertions", []), ensure_ascii=False)
                cur = conn.execute(
                    """INSERT INTO audit_tests (
                        project_id, program_id, title, test_type,
                        population_size, sample_size, template_objective,
                        template_assertions, status, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'جدید', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)""",
                    (
                        project_id,
                        prog_id,
                        item["title"],
                        item["test_type"],
                        int(item.get("population_size") or 0),
                        int(item.get("sample_size") or 0),
                        item.get("objective", ""),
                        assertions_json,
                    ),
                )
                test_id = int(cur.lastrowid)
                existing_pairs.add(key)
                if item["test_type"] == "کنترلی":
                    created_control_ids.append(test_id)
                else:
                    created_substantive_ids.append(test_id)

        return {
            "program_id": prog_id,
            "control_test_ids": created_control_ids,
            "substantive_test_ids": created_substantive_ids,
            "created_total": len(created_control_ids) + len(created_substantive_ids),
        }

    def list_tests_by_kind(self, project_id, kind=None):
        """Return project audit tests filtered by 'control' (کنترلی) or 'substantive' (ماهوی)."""
        with connect(self.db_path) as conn:
            self._ensure_project(conn, project_id)
            if kind is None:
                cur = conn.execute(
                    "SELECT * FROM audit_tests WHERE project_id=? AND test_type IN ('کنترلی', 'ماهوی') ORDER BY id ASC",
                    (project_id,),
                )
            else:
                normalized = str(kind).strip().lower()
                if normalized in ("control", "کنترلی"):
                    cur = conn.execute(
                        "SELECT * FROM audit_tests WHERE project_id=? AND test_type='کنترلی' ORDER BY id ASC",
                        (project_id,),
                    )
                elif normalized in ("substantive", "ماهوی", "محتوا"):
                    cur = conn.execute(
                        "SELECT * FROM audit_tests WHERE project_id=? AND test_type='ماهوی' ORDER BY id ASC",
                        (project_id,),
                    )
                else:
                    raise ValueError("نوع فیلتر آزمون باید 'control' یا 'substantive' باشد.")
            cols = [d[0] for d in cur.description]
            return [dict(zip(cols, row)) for row in cur.fetchall()]

    def summarize_control_and_substantive(self, project_id):
        """Build a structured summary comparing Control Tests and Substantive Tests."""
        controls = self.list_tests_by_kind(project_id, "control")
        substantives = self.list_tests_by_kind(project_id, "substantive")

        def _stats(rows):
            total = len(rows)
            concluded = sum(1 for r in rows if str(r.get("conclusion") or "").strip())
            pending_review = sum(1 for r in rows if str(r.get("supervisor_decision") or "").strip() != "تأیید")
            return {
                "count": total,
                "concluded_count": concluded,
                "unconcluded_count": total - concluded,
                "pending_review": pending_review,
            }

        c_stats = _stats(controls)
        s_stats = _stats(substantives)
        return {
            "project_id": project_id,
            "control_tests": c_stats,
            "substantive_tests": s_stats,
            "total_tests": c_stats["count"] + s_stats["count"],
            "rows": controls + substantives,
        }


    def update_test_outcome(self, project_id, test_id, conclusion=None, status=None, supervisor_decision=None):
        """Update conclusion, status, or supervisor decision for a project audit test."""
        allowed_statuses = {"جدید", "در حال اجرا", "تکمیل‌شده", "بررسی‌شده"}
        allowed_decisions = {"", "تأیید", "نیازمند اصلاح", "رد"}
        with connect(self.db_path) as conn:
            self._ensure_project(conn, project_id)
            row = conn.execute(
                "SELECT id, status, conclusion, supervisor_decision FROM audit_tests WHERE id=? AND project_id=?",
                (test_id, project_id),
            ).fetchone()
            if not row:
                raise ValueError("آزمون انتخاب‌شده متعلق به این پرونده نیست.")

            updates = []
            params = []

            if conclusion is not None:
                c_val = str(conclusion).strip()
                if not c_val:
                    raise ValueError("متن نتیجه‌گیری نمی‌تواند خالی باشد.")
                updates.append("conclusion = ?")
                params.append(c_val)

            if status is not None:
                s_val = str(status).strip()
                if s_val not in allowed_statuses:
                    raise ValueError("وضعیت آزمون معتبر نیست.")
                updates.append("status = ?")
                params.append(s_val)

            if supervisor_decision is not None:
                d_val = str(supervisor_decision).strip()
                if d_val not in allowed_decisions:
                    raise ValueError("نظر سرپرست معتبر نیست.")
                updates.append("supervisor_decision = ?")
                params.append(d_val)

            if not updates:
                raise ValueError("حداقل یک فیلد برای به‌روزرسانی آزمون باید مشخص شود.")

            updates.append("updated_at = CURRENT_TIMESTAMP")
            params.extend([test_id, project_id])
            conn.execute(
                f"UPDATE audit_tests SET {', '.join(updates)} WHERE id=? AND project_id=?",
                params,
            )
            return True

    def export_control_substantive_csv(self, project_id, output_path):
        """Export control and substantive tests summary to UTF-8 BOM CSV."""
        out = Path(output_path)
        summary = self.summarize_control_and_substantive(project_id)
        rows = summary["rows"]
        with out.open("w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            writer.writerow([
                "شناسه آزمون",
                "نوع آزمون",
                "عنوان آزمون",
                "وضعیت",
                "نظر سرپرست",
                "حجم جامعه",
                "حجم نمونه",
                "نتیجه‌گیری",
            ])
            for r in rows:
                writer.writerow([
                    r.get("id", ""),
                    r.get("test_type", ""),
                    r.get("title", ""),
                    r.get("status", ""),
                    r.get("supervisor_decision", ""),
                    r.get("population_size", ""),
                    r.get("sample_size", ""),
                    r.get("conclusion", ""),
                ])
        return len(rows)

    def build_comparative_report(self, project_id):
        """Return a structured comparative report for control and substantive tests."""
        base = self.summarize_control_and_substantive(project_id)
        c = base["control_tests"]
        s = base["substantive_tests"]

        c_rate = round((c["concluded_count"] / c["count"]) * 100.0, 2) if c["count"] else 0.0
        s_rate = round((s["concluded_count"] / s["count"]) * 100.0, 2) if s["count"] else 0.0
        total_concluded = c["concluded_count"] + s["concluded_count"]
        overall_rate = round((total_concluded / base["total_tests"]) * 100.0, 2) if base["total_tests"] else 0.0

        return {
            "project_id": project_id,
            "total_tests": base["total_tests"],
            "overall_conclusion_rate_percent": overall_rate,
            "control_tests": {
                **c,
                "conclusion_rate_percent": c_rate,
            },
            "substantive_tests": {
                **s,
                "conclusion_rate_percent": s_rate,
            },
            "rows": base["rows"],
        }

    def export_comparative_report_json(self, project_id, output_path):
        """Export comparative control vs substantive test report to UTF-8 JSON."""
        out = Path(output_path)
        payload = self.build_comparative_report(project_id)
        out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        return payload["total_tests"]

    def export_comparative_report_csv(self, project_id, output_path):
        """Export comparative control vs substantive metrics to UTF-8 BOM CSV."""
        out = Path(output_path)
        comp = self.build_comparative_report(project_id)
        c = comp["control_tests"]
        s = comp["substantive_tests"]
        rows = [
            ["بخش آزمون", "تعداد کل", "تعداد نتیجه‌گیری‌شده", "درصد تکمیل"],
            ["کنترلی", c["count"], c["concluded_count"], c["conclusion_rate_percent"]],
            ["ماهوی", s["count"], s["concluded_count"], s["conclusion_rate_percent"]],
            ["کل پرونده", comp["total_tests"], c["concluded_count"] + s["concluded_count"], comp["overall_conclusion_rate_percent"]],
        ]
        with out.open("w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            writer.writerows(rows)
        return comp["total_tests"]
