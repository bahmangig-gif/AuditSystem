"""Local, explainable analytical AI assistant for Control Tests and Substantive Tests."""
import csv
import json
from pathlib import Path

from config.settings import DATABASE_PATH
from database.connection import connect
from database.migrations import ensure_schema
from services.control_substantive_test_service import ControlSubstantiveTestService


class ControlSubstantiveAiAssistantService:
    """Analyze control and substantive audit test coverage, bottlenecks, and next actions."""

    def __init__(self, db_path=None):
        self.db_path = str(db_path or DATABASE_PATH)
        ensure_schema(self.db_path)
        self.cs_service = ControlSubstantiveTestService(self.db_path)

    def analyze_project(self, project_id):
        """Produce a structured smart analysis and prioritized recommendations for a project."""
        with connect(self.db_path) as conn:
            proj = conn.execute(
                "SELECT id, name, period, status FROM projects WHERE id=?",
                (project_id,),
            ).fetchone()
            if not proj:
                raise ValueError("پرونده حسابرسی معتبر نیست.")
            high_risks = conn.execute(
                "SELECT id, title, score FROM risks WHERE project_id=? AND CAST(score AS REAL) >= 16 ORDER BY CAST(score AS REAL) DESC",
                (project_id,),
            ).fetchall()

        comp = self.cs_service.build_comparative_report(project_id)
        rows = comp.get("rows", [])
        c_stats = comp["control_tests"]
        s_stats = comp["substantive_tests"]

        unconcluded_controls = [
            r for r in rows if r.get("test_type") == "کنترلی" and not str(r.get("conclusion") or "").strip()
        ]
        unconcluded_substantives = [
            r for r in rows if r.get("test_type") == "ماهوی" and not str(r.get("conclusion") or "").strip()
        ]
        low_sample_tests = []
        for r in rows:
            pop = float(r.get("population_size") or 0)
            samp = float(r.get("sample_size") or 0)
            if pop > 0 and samp > 0 and (samp / pop) < 0.05:
                low_sample_tests.append(
                    {
                        "id": r.get("id"),
                        "title": r.get("title"),
                        "test_type": r.get("test_type"),
                        "sample_ratio_percent": round((samp / pop) * 100.0, 2),
                    }
                )

        prioritized_actions = []
        if comp["total_tests"] == 0:
            prioritized_actions.append(
                {
                    "priority": "بالا",
                    "area": "طراحی برنامه آزمون",
                    "recommendation": "بسته استاندارد آزمون‌های کنترل و محتوا را برای پرونده ایجاد کنید تا پوشش کنترلی و ماهوی آغاز شود.",
                }
            )
        if len(high_risks) > 0 and comp["total_tests"] == 0:
            prioritized_actions.append(
                {
                    "priority": "بالا",
                    "area": "پاسخ به ریسک‌های بااهمیت",
                    "recommendation": f"{len(high_risks)} ریسک با امتیاز بالا ثبت شده است؛ آزمون‌های کنترلی و محتوای مرتبط را تعریف و اجرا کنید.",
                }
            )
        if unconcluded_controls:
            prioritized_actions.append(
                {
                    "priority": "متوسط تا بالا",
                    "area": "آزمون‌های کنترل",
                    "recommendation": f"{len(unconcluded_controls)} آزمون کنترلی هنوز نتیجه‌گیری ثبت‌شده ندارند؛ اثربخشی کنترل‌ها را مستند و بررسی کنید.",
                }
            )
        if unconcluded_substantives:
            prioritized_actions.append(
                {
                    "priority": "بالا",
                    "area": "آزمون‌های محتوا (ماهوی)",
                    "recommendation": f"{len(unconcluded_substantives)} آزمون ماهوی بدون نتیجه‌گیری باقی مانده است؛ شواهد مستقیم اقلام صورت‌های مالی را تکمیل کنید.",
                }
            )
        if low_sample_tests:
            prioritized_actions.append(
                {
                    "priority": "متوسط",
                    "area": "کفایت حجم نمونه",
                    "recommendation": f"در {len(low_sample_tests)} آزمون، نسبت حجم نمونه به جامعه کمتر از ۵٪ است؛ کفایت نمونه را با توجه به ریسک بازبینی کنید.",
                }
            )
        if not prioritized_actions:
            prioritized_actions.append(
                {
                    "priority": "عادی",
                    "area": "کیفیت و پایش مستمر",
                    "recommendation": "وضعیت آزمون‌های کنترل و محتوا در وضعیت مطلوب است؛ تایید نهایی سرپرست و پیوند یافته‌ها را کنترل کنید.",
                }
            )

        risk_alert_level = "بالا" if (unconcluded_substantives or (high_risks and comp["total_tests"] == 0)) else (
            "متوسط" if (unconcluded_controls or low_sample_tests) else "پایین"
        )

        return {
            "project_id": project_id,
            "project_name": proj[1],
            "risk_alert_level": risk_alert_level,
            "high_risk_count": len(high_risks),
            "overall_conclusion_rate_percent": comp["overall_conclusion_rate_percent"],
            "control_conclusion_rate_percent": c_stats["conclusion_rate_percent"],
            "substantive_conclusion_rate_percent": s_stats["conclusion_rate_percent"],
            "unconcluded_control_count": len(unconcluded_controls),
            "unconcluded_substantive_count": len(unconcluded_substantives),
            "low_sample_ratio_tests": low_sample_tests,
            "prioritized_actions": prioritized_actions,
        }

    def export_analysis_json(self, project_id, output_path):
        """Export smart analysis result for a project to UTF-8 JSON."""
        out = Path(output_path)
        payload = self.analyze_project(project_id)
        out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        return len(payload["prioritized_actions"])

    def export_analysis_csv(self, project_id, output_path):
        """Export prioritized recommendations to UTF-8 BOM CSV."""
        out = Path(output_path)
        payload = self.analyze_project(project_id)
        with out.open("w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            writer.writerow(["اولویت", "حوزه", "پیشنهاد اقدام"])
            for act in payload["prioritized_actions"]:
                writer.writerow([act.get("priority", ""), act.get("area", ""), act.get("recommendation", "")])
        return len(payload["prioritized_actions"])

    def analyze_findings_and_misstatements(self, project_id):
        """Analyze open findings and uncorrected misstatements for a project."""
        with connect(self.db_path) as conn:
            proj = conn.execute(
                "SELECT id, name, period, status FROM projects WHERE id=?",
                (project_id,),
            ).fetchone()
            if not proj:
                raise ValueError("پرونده حسابرسی معتبر نیست.")

            findings = conn.execute(
                "SELECT id, title, severity, status FROM findings WHERE project_id=?",
                (project_id,),
            ).fetchall()
            misstatements = conn.execute(
                "SELECT id, title, amount, status FROM audit_misstatements WHERE project_id=? AND archived_at IS NULL",
                (project_id,),
            ).fetchall()

        open_findings = [
            f for f in findings
            if str(f[3] or "").strip() not in ("بسته‌شده", "حل‌شده", "تأییدشده")
        ]
        high_risk_findings = [
            f for f in open_findings
            if any(k in str(f[2] or "") for k in ("بالا", "بحرانی", "زیاد"))
        ]
        uncorrected_misstatements = [
            m for m in misstatements
            if str(m[3] or "").strip() not in ("اصلاح‌شده", "تاییدشده", "ردشده")
        ]
        uncorrected_total = round(sum(float(m[2] or 0) for m in uncorrected_misstatements), 2)

        recommendations = []
        if high_risk_findings:
            recommendations.append(
                {
                    "priority": "بالا",
                    "area": "یافته‌های با شدت بالا",
                    "recommendation": f"{len(high_risk_findings)} یافته باز با شدت بالا وجود دارد؛ اقدام اصلاحی و شواهد رفع ایراد را اولویت دهید.",
                }
            )
        elif open_findings:
            recommendations.append(
                {
                    "priority": "متوسط",
                    "area": "یافته‌های باز پرونده",
                    "recommendation": f"{len(open_findings)} یافته باز ثبت شده است؛ وضعیت پیگیری و تایید آن‌ها را به‌روزرسانی کنید.",
                }
            )
        if uncorrected_misstatements:
            recommendations.append(
                {
                    "priority": "بالا",
                    "area": "تحریف‌های اصلاح‌نشده",
                    "recommendation": f"{len(uncorrected_misstatements)} قلم تحریف اصلاح‌نشده با جمع ناخالص {uncorrected_total:,.0f} ریال ثبت شده است؛ اثر تجمعی و تعدیل پیشنهادی را ارزیابی کنید.",
                }
            )
        if not recommendations:
            recommendations.append(
                {
                    "priority": "عادی",
                    "area": "وضعیت یافته‌ها و تحریف‌ها",
                    "recommendation": "یافته باز یا تحریف اصلاح‌نشده بحرانی در پرونده ثبت نشده است؛ مستندات نهایی بازبینی را کنترل کنید.",
                }
            )

        return {
            "project_id": project_id,
            "project_name": proj[1],
            "open_finding_count": len(open_findings),
            "high_risk_open_finding_count": len(high_risk_findings),
            "uncorrected_misstatement_count": len(uncorrected_misstatements),
            "uncorrected_misstatement_total_rial": uncorrected_total,
            "recommendations": recommendations,
        }

    def build_executive_brief(self, project_id):
        """Combine control/substantive test analysis and findings/misstatements analysis."""
        test_analysis = self.analyze_project(project_id)
        fm_analysis = self.analyze_findings_and_misstatements(project_id)
        overall_alert = "بالا" if (
            test_analysis["risk_alert_level"] == "بالا"
            or fm_analysis["high_risk_open_finding_count"] > 0
            or fm_analysis["uncorrected_misstatement_count"] > 0
        ) else ("متوسط" if (
            test_analysis["risk_alert_level"] == "متوسط"
            or fm_analysis["open_finding_count"] > 0
        ) else "پایین")

        return {
            "project_id": project_id,
            "project_name": test_analysis["project_name"],
            "overall_alert_level": overall_alert,
            "test_analysis": test_analysis,
            "findings_and_misstatements": fm_analysis,
        }

    def format_executive_brief_text(self, project_id):
        """Render a readable Persian executive brief draft from build_executive_brief."""
        brief = self.build_executive_brief(project_id)
        t = brief["test_analysis"]
        fm = brief["findings_and_misstatements"]
        lines = [
            f"پیش‌نویس خلاصه مدیریتی هوشمند — {brief['project_name']} (کد پرونده: {brief['project_id']})",
            "=" * 72,
            f"سطح هشدار کلی پرونده: {brief['overall_alert_level']}",
            "",
            "[وضعیت آزمون‌های کنترل و محتوا]",
            f"• نرخ تکمیل کنترلی: {t['control_conclusion_rate_percent']}% | ماهوی: {t['substantive_conclusion_rate_percent']}% | کل: {t['overall_conclusion_rate_percent']}%",
            f"• آزمون‌های بدون نتیجه‌گیری: کنترلی={t['unconcluded_control_count']}، ماهوی={t['unconcluded_substantive_count']}",
            "",
            "[وضعیت یافته‌ها و تحریف‌ها]",
            f"• یافته‌های باز: {fm['open_finding_count']} (با شدت بالا: {fm['high_risk_open_finding_count']})",
            f"• تحریف‌های اصلاح‌نشده: {fm['uncorrected_misstatement_count']} قلم | جمع ناخالص: {fm['uncorrected_misstatement_total_rial']:,.0f} ریال",
            "",
            "[پیشنهادهای اولویت‌دار بازبینی]",
        ]
        for idx, act in enumerate(t.get("prioritized_actions", []), 1):
            lines.append(f"{idx}. [{act['priority']}] {act['area']}: {act['recommendation']}")
        for act in fm.get("recommendations", []):
            lines.append(f"• [{act['priority']}] {act['area']}: {act['recommendation']}")
        return "\n".join(lines)

    def export_executive_brief_draft(self, project_id, output_path):
        """Save executive brief draft as TXT or JSON depending on file extension."""
        out = Path(output_path)
        if out.suffix.lower() == ".json":
            payload = self.build_executive_brief(project_id)
            out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        else:
            draft_text = self.format_executive_brief_text(project_id)
            out.write_text(draft_text, encoding="utf-8")
        return True
