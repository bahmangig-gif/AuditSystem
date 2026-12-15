"""Read-only report catalogue and execution over existing AuditSystem services."""

from datetime import datetime
from services.integrated_report_service import IntegratedReportService
from reporting.report_catalog import REPORT_CATALOG, get_report_definition
from services.control_substantive_test_service import ControlSubstantiveTestService
from services.control_substantive_ai_assistant_service import ControlSubstantiveAiAssistantService


class ReportCenterService:
    """Build standard reports from the existing integrated engagement snapshot."""

    def __init__(self, db_path):
        self.integrated = IntegratedReportService(db_path)

    @staticmethod
    def catalogue():
        return [dict(item) for item in REPORT_CATALOG]

    def build(self, project_id, report_id):
        definition = get_report_definition(report_id)
        snapshot = self.integrated.build(project_id)
        source = definition["source"]
        if source == "summary":
            rows = [{"شاخص": key, "مقدار": value}
                    for key, value in snapshot["summary"].items()]
        elif source == "management_letter":
            findings = snapshot["sections"].get("findings", [])
            actions = snapshot["sections"].get("corrective_actions", [])
            evidence = snapshot["sections"].get("finding_evidence", [])
            actions_by_finding = {}
            for action in actions:
                actions_by_finding.setdefault(action.get("finding_id"), []).append(action)
            evidence_counts = {}
            for item in evidence:
                evidence_counts[item.get("finding_id")] = evidence_counts.get(item.get("finding_id"), 0) + 1
            rows = []
            for finding in findings:
                linked_actions = actions_by_finding.get(finding.get("id"), [])
                action_texts = []
                for action in linked_actions:
                    details = " | ".join(str(action.get(key) or "") for key in
                        ("title", "owner", "due_date", "status", "progress_note", "followup_result") if action.get(key))
                    if details:
                        action_texts.append(details)
                rows.append({
                    "شناسه یافته": finding.get("id", ""),
                    "نوع یافته": finding.get("finding_type") or "عمومی",
                    "عنوان یافته": finding.get("title", ""),
                    "وضعیت": finding.get("status", ""),
                    "درجه اهمیت": finding.get("severity", ""),
                    "وضعیت موجود": finding.get("condition_text", ""),
                    "معیار": finding.get("criteria_text", ""),
                    "علت": finding.get("cause_text", ""),
                    "پیامد": finding.get("effect_text", ""),
                    "اقدام پیشنهادی ثبت‌شده": finding.get("action_text", ""),
                    "اقدامات اصلاحی و پیگیری": " ؛ ".join(action_texts),
                    "مسئول پیگیری": finding.get("owner", ""),
                    "تعداد مستندات پیوست": evidence_counts.get(finding.get("id"), 0),
                    "شناسه کاربرگ": finding.get("workpaper_id", ""),
                    "شناسه ریسک": finding.get("risk_id", ""),
                })
            if not rows:
                rows = [{"پیام": "برای این پرونده هنوز یافته‌ای ثبت نشده است."}]
        elif source == "integrated_review_delivery_package":
            proj = snapshot.get("project") or {}
            ai_svc = ControlSubstantiveAiAssistantService(self.integrated.db_path)
            brief = ai_svc.build_executive_brief(project_id)
            t = brief["test_analysis"]
            fm = brief["findings_and_misstatements"]
            risks = snapshot["sections"].get("risks", [])
            findings = snapshot["sections"].get("findings", [])
            misstatements = [
                m for m in snapshot["sections"].get("audit_misstatements", [])
                if not m.get("archived_at")
            ]
            open_findings = [
                f for f in findings
                if str(f.get("status") or "").strip() not in ("بسته‌شده", "حل‌شده", "تأییدشده")
            ]
            uncorrected_mis = [
                m for m in misstatements
                if str(m.get("status") or "").strip() not in ("اصلاح‌شده", "تاییدشده", "ردشده")
            ]
            total_uncorrected_rial = round(sum(float(m.get("amount") or 0) for m in uncorrected_mis), 2)
            unconcluded_total = int(t.get("unconcluded_control_count") or 0) + int(t.get("unconcluded_substantive_count") or 0)

            ready_for_close = (
                unconcluded_total == 0
                and len(open_findings) == 0
                and len(uncorrected_mis) == 0
            )
            closing_status = "آماده بستن نهایی" if ready_for_close else "نیازمند تکمیل اقلام باقی‌مانده"
            top_rec = ""
            if fm.get("recommendations"):
                top_rec = str(fm["recommendations"][0].get("recommendation") or "")
            elif t.get("prioritized_actions"):
                top_rec = str(t["prioritized_actions"][0].get("recommendation") or "")
            else:
                top_rec = "بررسی نهایی کاربرگ‌ها و تأیید پرونده توسط مدیر حسابرسی."

            rows = [
                {
                    "بخش بسته تحویلی": "مشخصات و سطح هشدار پرونده",
                    "خلاصه وضعیت": f"پرونده: {proj.get('name') or project_id} | دوره: {proj.get('period') or 'نامشخص'} | سطح هشدار: {brief.get('overall_alert_level', 'نامشخص')}",
                    "شاخص کمی/مالی": f"ریسک‌ها: {len(risks)} | یافته‌های باز: {len(open_findings)}",
                    "وضعیت تحویل": closing_status,
                    "اقدام اولویت‌دار": top_rec,
                },
                {
                    "بخش بسته تحویلی": "وضعیت آزمون‌های کنترل و محتوا",
                    "خلاصه وضعیت": f"آزمون‌های بدون نتیجه: {unconcluded_total} مورد",
                    "شاخص کمی/مالی": f"نرخ تکمیل کل: {t.get('overall_conclusion_rate_percent', 0)}%",
                    "وضعیت تحویل": "تکمیل‌شده" if unconcluded_total == 0 else "در جریان تکمیل",
                    "اقدام اولویت‌دار": "ثبت نتیجه‌گیری و تأیید سرپرست برای آزمون‌های باقی‌مانده",
                },
                {
                    "بخش بسته تحویلی": "تحریف‌های اصلاح‌نشده و آمادگی بستن",
                    "خلاصه وضعیت": f"تحریف اصلاح‌نشده: {len(uncorrected_mis)} قلم",
                    "شاخص کمی/مالی": f"{total_uncorrected_rial:,.0f} ریال",
                    "وضعیت تحویل": closing_status,
                    "اقدام اولویت‌دار": "ارزیابی اثر تحریف‌ها و اخذ تأیید نهایی بستن پرونده",
                },
            ]
        elif source == "full_engagement_opinion_remediation_report":
            proj = snapshot.get("project") or {}
            ai_svc = ControlSubstantiveAiAssistantService(self.integrated.db_path)
            brief = ai_svc.build_executive_brief(project_id)
            t = brief["test_analysis"]
            fm = brief["findings_and_misstatements"]
            risks = snapshot["sections"].get("risks", [])
            findings = snapshot["sections"].get("findings", [])
            misstatements = [
                m for m in snapshot["sections"].get("audit_misstatements", [])
                if not m.get("archived_at")
            ]
            open_findings = [
                f for f in findings
                if str(f.get("status") or "").strip() not in ("بسته‌شده", "حل‌شده", "تأییدشده")
            ]
            uncorrected_mis = [
                m for m in misstatements
                if str(m.get("status") or "").strip() not in ("اصلاح‌شده", "تاییدشده", "ردشده")
            ]
            total_uncorrected_rial = round(sum(float(m.get("amount") or 0) for m in uncorrected_mis), 2)
            high_risk_cnt = int(t.get("high_risk_count") or 0)

            ctrl_total = int(t.get("control_conclusion_rate_percent") is not None and len([x for x in snapshot["sections"].get("audit_tests", []) if x.get("test_type") == "کنترلی"]) or 0)
            ctrl_conc = len([x for x in snapshot["sections"].get("audit_tests", []) if x.get("test_type") == "کنترلی" and str(x.get("conclusion") or "").strip()])
            sub_total = len([x for x in snapshot["sections"].get("audit_tests", []) if x.get("test_type") == "ماهوی"])
            sub_conc = len([x for x in snapshot["sections"].get("audit_tests", []) if x.get("test_type") == "ماهوی" and str(x.get("conclusion") or "").strip()])

            unconcluded_total = int(t.get("unconcluded_control_count") or 0) + int(t.get("unconcluded_substantive_count") or 0)

            if not open_findings and not uncorrected_mis and unconcluded_total == 0:
                opinion_text = "مطلوب — اشکال بااهمیت باز یا آزمون تعیین‌تکلیف‌نشده باقی نمانده است."
                remediation_text = "تکمیل مستندات نهایی بایگانی و ثبت امضای بازبینی سرپرست و مدیر پرونده."
            else:
                opinion_text = (
                    f"مشروط/نیازمند اصلاح — {len(open_findings)} یافته باز، "
                    f"{len(uncorrected_mis)} تحریف اصلاح‌نشده ({total_uncorrected_rial:,.0f} ریال) و "
                    f"{unconcluded_total} آزمون بدون نتیجه ثبت شده است."
                )
                remediation_text = (
                    "تعیین‌تکلیف آزمون‌های باقی‌مانده، پیگیری رفع یافته‌های باز با مسئول مربوط و "
                    "بررسی ثبت تعدیل یا افشای تحریف‌های اصلاح‌نشده پیش از صدور گزارش نهایی."
                )

            rows = [
                {
                    "بخش گزارش": "اطلاعات رسیدگی و پرونده",
                    "جزئیات کلیدی": f"پرونده: {proj.get('name') or project_id} | دوره: {proj.get('period') or 'نامشخص'} | وضعیت: {proj.get('status') or 'نامشخص'}",
                    "وضعیت و شاخص": f"سطح هشدار: {brief.get('overall_alert_level', 'نامشخص')}",
                    "اظهارنظر در مورد اشکال": "اطلاعات پایه پرونده بررسی و مبنای ارزیابی قرار گرفت.",
                    "پیشنهاد رفع اشکال": "اطمینان از تکمیل اطلاعات دوره رسیدگی و تراز آزمایشی قبل از بستن نهایی.",
                },
                {
                    "بخش گزارش": "ریسک‌های شناسایی‌شده",
                    "جزئیات کلیدی": f"تعداد ریسک‌های ثبت‌شده: {len(risks)}",
                    "وضعیت و شاخص": f"ریسک پرخطر: {high_risk_cnt}",
                    "اظهارنظر در مورد اشکال": "ریسک‌های باامتیاز بالا نیازمند پوشش مؤثر آزمون‌های کنترلی و ماهوی هستند." if high_risk_cnt > 0 else "ریسک باامتیاز بالا در وضعیت کنترل‌شده ارزیابی شده است.",
                    "پیشنهاد رفع اشکال": "کنترل پوشش هر ریسک پرخطر در ماتریس ردیابی و ثبت شواهد کافی و مناسب.",
                },
                {
                    "بخش گزارش": "آزمون‌های کنترلی و ماهوی",
                    "جزئیات کلیدی": f"کنترلی: {ctrl_conc}/{ctrl_total} | ماهوی: {sub_conc}/{sub_total}",
                    "وضعیت و شاخص": f"نرخ کل تکمیل: {t.get('overall_conclusion_rate_percent', 0)}%",
                    "اظهارنظر در مورد اشکال": opinion_text,
                    "پیشنهاد رفع اشکال": remediation_text,
                },
                {
                    "بخش گزارش": "یافته‌ها و تحریفات (ریال)",
                    "جزئیات کلیدی": f"یافته‌های باز: {len(open_findings)} | تحریف‌های اصلاح‌نشده: {len(uncorrected_mis)}",
                    "وضعیت و شاخص": f"جمع تحریف اصلاح‌نشده: {total_uncorrected_rial:,.0f} ریال",
                    "اظهارنظر در مورد اشکال": "وجود یافته باز یا تحریف اصلاح‌نشده بر اطمینان نهایی گزارش تاثیرگذار است." if (open_findings or uncorrected_mis) else "یافته باز یا تحریف اصلاح‌نشده بااهمیت گزارش نشده است.",
                    "پیشنهاد رفع اشکال": "تعیین وضعیت قطعی هر یافته، اخذ پاسخ مدیریت و بررسی تعدیل حساب‌ها به ریال.",
                },
            ]
        elif source == "statistical_sampling_misstatement_anomalies":
            ai_svc = ControlSubstantiveAiAssistantService(self.integrated.db_path)
            test_an = ai_svc.analyze_project(project_id)
            findings = snapshot["sections"].get("findings", [])
            misstatements = [
                m for m in snapshot["sections"].get("audit_misstatements", [])
                if not m.get("archived_at")
                and str(m.get("status") or "").strip() not in ("اصلاح‌شده", "تاییدشده", "ردشده")
            ]

            rows = []
            for item in test_an.get("low_sample_ratio_tests", []):
                rows.append({
                    "نوع ناهنجاری": "نسبت پایین نمونه به جامعه",
                    "شناسه/مرجع": item.get("id", ""),
                    "عنوان/شرح": f"{item.get('title', '')} ({item.get('test_type', '')}) — نسبت نمونه: {item.get('sample_ratio_percent', 0)}%",
                    "مقدار/مبلغ (ریال)": 0,
                    "اولویت اقدام": "متوسط",
                })

            for f in findings:
                if str(f.get("status") or "").strip() not in ("بسته‌شده", "حل‌شده", "تأییدشده"):
                    sev = str(f.get("severity") or "")
                    prio = "بالا" if any(k in sev for k in ("بالا", "بحرانی", "زیاد")) else "متوسط"
                    rows.append({
                        "نوع ناهنجاری": "یافته باز حسابرسی",
                        "شناسه/مرجع": f.get("id", ""),
                        "عنوان/شرح": f"{f.get('title', '')} | شدت: {sev or 'ثبت‌نشده'} | وضعیت: {f.get('status', '')}",
                        "مقدار/مبلغ (ریال)": 0,
                        "اولویت اقدام": prio,
                    })

            for m in misstatements:
                amt = round(float(m.get("amount") or 0), 2)
                rows.append({
                    "نوع ناهنجاری": "تحریف اصلاح‌نشده",
                    "شناسه/مرجع": m.get("id", ""),
                    "عنوان/شرح": f"{m.get('title', '')} | حساب: {m.get('account_name') or 'نامشخص'} | وضعیت: {m.get('status', '')}",
                    "مقدار/مبلغ (ریال)": amt,
                    "اولویت اقدام": "بالا",
                })

            if not rows:
                rows = [{
                    "نوع ناهنجاری": "وضعیت مطلوب",
                    "شناسه/مرجع": "",
                    "عنوان/شرح": "ناهنجاری نمونه‌گیری، یافته باز یا تحریف اصلاح‌نشده در پرونده ثبت نشده است.",
                    "مقدار/مبلغ (ریال)": 0,
                    "اولویت اقدام": "عادی",
                }]
        elif source == "risk_test_finding_misstatement_matrix":
            risks = snapshot["sections"].get("risks", [])
            programs = snapshot["sections"].get("audit_programs", [])
            tests = snapshot["sections"].get("audit_tests", [])
            findings = snapshot["sections"].get("findings", [])
            misstatements = [
                m for m in snapshot["sections"].get("audit_misstatements", [])
                if not m.get("archived_at")
            ]

            prog_by_risk = {}
            prog_to_risk = {}
            for p in programs:
                pid_val = p.get("id")
                rid_val = p.get("risk_id")
                if rid_val is not None:
                    prog_by_risk.setdefault(rid_val, []).append(p)
                    if pid_val is not None:
                        prog_to_risk[pid_val] = rid_val

            test_ids_by_risk = {}
            test_titles_by_risk = {}
            for t in tests:
                tid_val = t.get("id")
                rid_val = prog_to_risk.get(t.get("program_id"))
                if rid_val is not None:
                    if tid_val is not None:
                        test_ids_by_risk.setdefault(rid_val, set()).add(tid_val)
                    if t.get("title"):
                        test_titles_by_risk.setdefault(rid_val, []).append(str(t.get("title")))

            finding_ids_by_risk = {}
            finding_titles_by_risk = {}
            for f in findings:
                fid_val = f.get("id")
                rid_val = f.get("risk_id")
                if rid_val is not None:
                    if fid_val is not None:
                        finding_ids_by_risk.setdefault(rid_val, set()).add(fid_val)
                    if f.get("title"):
                        finding_titles_by_risk.setdefault(rid_val, []).append(str(f.get("title")))

            rows = []
            for r in risks:
                rid_val = r.get("id")
                linked_tests = test_titles_by_risk.get(rid_val, [])
                linked_findings = finding_titles_by_risk.get(rid_val, [])
                linked_t_ids = test_ids_by_risk.get(rid_val, set())
                linked_f_ids = finding_ids_by_risk.get(rid_val, set())
                linked_mis = [
                    m for m in misstatements
                    if (m.get("audit_test_id") in linked_t_ids and linked_t_ids)
                    or (m.get("finding_id") in linked_f_ids and linked_f_ids)
                ]
                mis_amount_rial = round(sum(float(m.get("amount") or 0) for m in linked_mis), 2)
                rows.append({
                    "شناسه ریسک": rid_val,
                    "عنوان ریسک": r.get("title", ""),
                    "امتیاز ریسک": r.get("score", ""),
                    "تعداد آزمون مرتبط": len(linked_tests),
                    "عناوین آزمون‌های مرتبط": " ؛ ".join(linked_tests) if linked_tests else "بدون آزمون مرتبط",
                    "تعداد یافته مرتبط": len(linked_findings),
                    "عناوین یافته‌های مرتبط": " ؛ ".join(linked_findings) if linked_findings else "بدون یافته مرتبط",
                    "تعداد تحریف مرتبط": len(linked_mis),
                    "جمع مبالغ تحریف مرتبط (ریال)": mis_amount_rial,
                })
            if not rows:
                rows = [{
                    "شناسه ریسک": "",
                    "عنوان ریسک": "هیچ ریسکی برای این پرونده ثبت نشده است.",
                    "امتیاز ریسک": "",
                    "تعداد آزمون مرتبط": 0,
                    "عناوین آزمون‌های مرتبط": "",
                    "تعداد یافته مرتبط": 0,
                    "عناوین یافته‌های مرتبط": "",
                    "تعداد تحریف مرتبط": 0,
                    "جمع مبالغ تحریف مرتبط (ریال)": 0,
                }]
        elif source == "control_substantive_comprehensive":
            cs_svc = ControlSubstantiveTestService(self.integrated.db_path)
            comp = cs_svc.build_comparative_report(project_id)
            c = comp["control_tests"]
            s = comp["substantive_tests"]
            unconcluded_c = max(0, c["count"] - c["concluded_count"])
            unconcluded_s = max(0, s["count"] - s["concluded_count"])
            rows = [
                {
                    "بخش آزمون": "آزمون‌های کنترلی",
                    "تعداد کل": c["count"],
                    "تعداد نتیجه‌گیری‌شده": c["concluded_count"],
                    "باقی‌مانده بدون نتیجه": unconcluded_c,
                    "درصد تکمیل": c["conclusion_rate_percent"],
                },
                {
                    "بخش آزمون": "آزمون‌های محتوا (ماهوی)",
                    "تعداد کل": s["count"],
                    "تعداد نتیجه‌گیری‌شده": s["concluded_count"],
                    "باقی‌مانده بدون نتیجه": unconcluded_s,
                    "درصد تکمیل": s["conclusion_rate_percent"],
                },
                {
                    "بخش آزمون": "کل پرونده",
                    "تعداد کل": comp["total_tests"],
                    "تعداد نتیجه‌گیری‌شده": c["concluded_count"] + s["concluded_count"],
                    "باقی‌مانده بدون نتیجه": unconcluded_c + unconcluded_s,
                    "درصد تکمیل": comp["overall_conclusion_rate_percent"],
                },
            ]
        elif source == "risk_findings_misstatements_integrated":
            ai_svc = ControlSubstantiveAiAssistantService(self.integrated.db_path)
            fm = ai_svc.analyze_findings_and_misstatements(project_id)
            high_risk_count = snapshot.get("summary", {}).get("high_risk_count", 0)
            total_risk_count = snapshot.get("summary", {}).get("risk_count", 0)
            rows = [
                {
                    "حوزه": "ریسک‌های پرونده",
                    "تعداد/مقدار کل": total_risk_count,
                    "موارد پرریسک/باز/اصلاح‌نشده": high_risk_count,
                    "مبلغ/جمع شاخص (ریال)": 0,
                    "وضعیت تحلیلی": f"{high_risk_count} ریسک با امتیاز ۱۶ و بالاتر از {total_risk_count} ریسک ثبت‌شده",
                },
                {
                    "حوزه": "یافته‌های حسابرسی",
                    "تعداد/مقدار کل": len(snapshot["sections"].get("findings", [])),
                    "موارد پرریسک/باز/اصلاح‌نشده": fm["open_finding_count"],
                    "مبلغ/جمع شاخص (ریال)": 0,
                    "وضعیت تحلیلی": f"{fm['open_finding_count']} یافته باز (شامل {fm['high_risk_open_finding_count']} یافته با شدت بالا)",
                },
                {
                    "حوزه": "تحریف‌های حسابرسی",
                    "تعداد/مقدار کل": len(snapshot["sections"].get("audit_misstatements", [])),
                    "موارد پرریسک/باز/اصلاح‌نشده": fm["uncorrected_misstatement_count"],
                    "مبلغ/جمع شاخص (ریال)": fm["uncorrected_misstatement_total_rial"],
                    "وضعیت تحلیلی": f"{fm['uncorrected_misstatement_count']} تحریف اصلاح‌نشده به مبلغ {fm['uncorrected_misstatement_total_rial']:,.0f} ریال",
                },
            ]
        elif source == "project_closing_readiness_checklist":
            ai_svc = ControlSubstantiveAiAssistantService(self.integrated.db_path)
            brief = ai_svc.build_executive_brief(project_id)
            t = brief["test_analysis"]
            fm = brief["findings_and_misstatements"]

            ctrl_ready = (t["unconcluded_control_count"] == 0)
            sub_ready = (t["unconcluded_substantive_count"] == 0)
            findings_ready = (fm["high_risk_open_finding_count"] == 0 and fm["open_finding_count"] == 0)
            mis_ready = (fm["uncorrected_misstatement_count"] == 0)

            rows = [
                {
                    "معیار بازبینی و بستن پرونده": "تعیین‌تکلیف آزمون‌های کنترلی",
                    "وضعیت فعلی": f"{t['unconcluded_control_count']} آزمون بدون نتیجه (نرخ تکمیل {t['control_conclusion_rate_percent']}%)",
                    "آماده برای بستن": "بله" if ctrl_ready else "خیر",
                    "اقدام لازم پیش از بستن نهایی": "تکمیل و ثبت نتیجه‌گیری همه آزمون‌های کنترلی" if not ctrl_ready else "مطلوب — نیاز به اقدام جدید نیست",
                },
                {
                    "معیار بازبینی و بستن پرونده": "تعیین‌تکلیف آزمون‌های محتوا (ماهوی)",
                    "وضعیت فعلی": f"{t['unconcluded_substantive_count']} آزمون بدون نتیجه (نرخ تکمیل {t['substantive_conclusion_rate_percent']}%)",
                    "آماده برای بستن": "بله" if sub_ready else "خیر",
                    "اقدام لازم پیش از بستن نهایی": "تکمیل شواهد و نتیجه‌گیری همه آزمون‌های ماهوی" if not sub_ready else "مطلوب — نیاز به اقدام جدید نیست",
                },
                {
                    "معیار بازبینی و بستن پرونده": "بستن یا تعیین‌تکلیف یافته‌های باز",
                    "وضعیت فعلی": f"{fm['open_finding_count']} یافته باز (شدت بالا: {fm['high_risk_open_finding_count']})",
                    "آماده برای بستن": "بله" if findings_ready else "خیر",
                    "اقدام لازم پیش از بستن نهایی": "بررسی شواهد رفع ایراد و تعیین وضعیت یافته‌های باز" if not findings_ready else "مطلوب — یافته باز باقی نمانده است",
                },
                {
                    "معیار بازبینی و بستن پرونده": "بررسی تحریف‌های اصلاح‌نشده (ریال)",
                    "وضعیت فعلی": f"{fm['uncorrected_misstatement_count']} قلم | جمع ناخالص: {fm['uncorrected_misstatement_total_rial']:,.0f} ریال",
                    "آماده برای بستن": "بله" if mis_ready else "خیر",
                    "اقدام لازم پیش از بستن نهایی": "ارزیابی اثر تجمعی و تصمیم‌گیری نهایی درباره تحریف‌های اصلاح‌نشده" if not mis_ready else "مطلوب — تحریف اصلاح‌نشده باقی نمانده است",
                },
            ]
        elif source == "ai_executive_brief_recommendations":
            ai_svc = ControlSubstantiveAiAssistantService(self.integrated.db_path)
            brief = ai_svc.build_executive_brief(project_id)
            rows = [
                {
                    "منبع تحلیل": "خلاصه وضعیت پرونده",
                    "اولویت": brief["overall_alert_level"],
                    "حوزه": "سطح هشدار کلی",
                    "توصیه و جمع‌بندی": (
                        f"هشدار کلی: {brief['overall_alert_level']} | "
                        f"تکمیل آزمون‌ها: {brief['test_analysis']['overall_conclusion_rate_percent']}% | "
                        f"یافته‌های باز: {brief['findings_and_misstatements']['open_finding_count']} | "
                        f"تحریف اصلاح‌نشده: {brief['findings_and_misstatements']['uncorrected_misstatement_total_rial']:,.0f} ریال"
                    ),
                }
            ]
            for act in brief["test_analysis"].get("prioritized_actions", []):
                rows.append({
                    "منبع تحلیل": "دستیار آزمون‌ها",
                    "اولویت": act.get("priority", ""),
                    "حوزه": act.get("area", ""),
                    "توصیه و جمع‌بندی": act.get("recommendation", ""),
                })
            for rec in brief["findings_and_misstatements"].get("recommendations", []):
                rows.append({
                    "منبع تحلیل": "دستیار یافته‌ها و تحریف‌ها",
                    "اولویت": rec.get("priority", ""),
                    "حوزه": rec.get("area", ""),
                    "توصیه و جمع‌بندی": rec.get("recommendation", ""),
                })
        elif source == "coso":
            coso = snapshot.get("coso_assessment_report")
            rows = []
            if coso:
                rows.append({"شاخص": "وضعیت کلی", "مقدار": coso.get("summary", {}).get("overall_status", "")})
                rows.extend({"شاخص": key, "مقدار": value}
                            for key, value in coso.get("summary", {}).items())
                rows.extend({"مؤلفه": item.get("component", ""),
                             "تعداد پرسش": item.get("question_count", 0),
                             "درصد تکمیل": item.get("completion_percent", 0),
                             "وضعیت": item.get("assessment_status", "")}
                            for item in coso.get("components", []))
        else:
            rows = snapshot["sections"].get(source, [])
        project = snapshot["project"]
        return {
            "report": definition,
            "project": project,
            "project_id": snapshot["project_id"],
            "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
            "row_count": (len(snapshot["sections"].get("findings", []))
                          if source == "management_letter" else len(rows)),
            "columns": list(rows[0].keys()) if rows else [],
            "rows": rows,
            "unavailable_sections": snapshot.get("unavailable_sections", []),
            "limitations": snapshot.get("limitations", []),
            "report_notes": ([
                "این گزارش نامه مدیریتِ مبتنی بر یافته‌های ثبت‌شده در سامانه است و پیش‌نویس قابل بازبینی محسوب می‌شود.",
                "فیلدهای خالی به معنی نبود اطلاعات ثبت‌شده هستند و نباید به‌عنوان نبود مشکل یا نبود اثر تفسیر شوند.",
                "درج معیار، وضعیت، علت، پیامد و اقدام اصلاحی فقط در صورت ثبت در پرونده انجام می‌شود؛ متن یا نتیجه‌ای به‌صورت خودکار ساخته نشده است.",
                "این گزارش به‌تنهایی جایگزین ارزیابی اهمیت، کفایت شواهد، پاسخ مدیریت یا قضاوت حرفه‌ای حسابرس نیست.",
            ] if source == "management_letter" else []),
        }
