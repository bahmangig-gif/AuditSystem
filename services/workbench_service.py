"""One risk, its whole audit chain: the data behind the engagement workbench."""
from database.connection import connect
from repositories.audit_test_repository import AuditTestRepository
from repositories.audit_traceability_repository import AuditTraceabilityRepository
from repositories.finding_repository import FindingRepository
from repositories.risk_repository import RiskRepository
from repositories.workpaper_repository import WorkpaperRepository
from services.internal_control_service import InternalControlService


def _node(label, module=None, status="", children=None):
    return {"label": label, "module": module, "status": status or "", "children": children or []}


class WorkbenchService:
    def risks(self, project_id):
        return RiskRepository().for_project(project_id) if project_id else []

    def chain(self, project_id, risk_id):
        data = AuditTraceabilityRepository().for_project(project_id)
        with connect() as conn:
            controls = conn.execute(
                "SELECT id, title FROM internal_controls WHERE project_id=? AND risk_id=? "
                "AND archived_at IS NULL ORDER BY id", (project_id, risk_id)).fetchall()
            control_tests = conn.execute(
                "SELECT control_id, test_stage, result FROM control_tests WHERE project_id=? ORDER BY id",
                (project_id,)).fetchall()

        def docs(kind, record_id):
            return [_node(f"سند: {d['document_title']}", "اسناد")
                    for d in data["document_links"]
                    if d["relation_type"] == kind and d["relation_id"] == record_id]

        control_nodes = [_node(f"کنترل {cid}: {title}", "کنترل‌های داخلی", children=[
            _node(f"آزمون کنترل: {stage}", "کنترل‌های داخلی", result)
            for owner, stage, result in control_tests if owner == cid]) for cid, title in controls]

        programs = []
        for p in (p for p in data["programs"] if p["risk_id"] == risk_id):
            tests = [_node(f"آزمون {t['id']}: {t['title']}", "برنامه‌ها و آزمون", t["status"], [
                _node(f"نمونه {s['sample_no']}", "برنامه‌ها و آزمون", s["result"], docs("sample", s["id"]))
                for s in data["samples"] if s["test_id"] == t["id"]] + docs("audit_test", t["id"]))
                for t in data["tests"] if t["program_id"] == p["id"]]
            programs.append(_node(f"برنامه {p['id']}: {p['title']}", "برنامه‌ها و آزمون", p["status"],
                                  tests + docs("audit_program", p["id"])))

        workpapers = [w for w in data["workpapers"] if w["risk_id"] == risk_id]
        wp_ids = {w["id"] for w in workpapers}
        wp_nodes = [_node(f"کاربرگ {w['id']}: {w['title']}", "کاربرگ", w["status"],
                          docs("workpaper", w["id"])) for w in workpapers]
        findings = [_node(f"یافته {f['id']}: {f['title']}", "یافته", f["status"], docs("finding", f["id"]))
                    for f in data["findings"]
                    if f["risk_id"] == risk_id or f["workpaper_id"] in wp_ids]

        groups = [("کنترل‌ها", control_nodes), ("برنامه و آزمون", programs),
                  ("کاربرگ‌ها", wp_nodes), ("یافته‌ها", findings)]
        result = [_node(f"{name} ({len(items)})", status="" if items else "ثبت نشده", children=items)
                  for name, items in groups]
        return result + docs("risk", risk_id)

    def add(self, project_id, risk_id, kind, title):
        """Create a record of ``kind`` already linked to the selected risk."""
        if not project_id or not RiskRepository().get(project_id, risk_id):
            raise ValueError("ابتدا یک ریسک از همین پرونده انتخاب کنید.")
        title = str(title or "").strip()
        if not title:
            raise ValueError("عنوان الزامی است.")
        if kind == "control":
            return InternalControlService().create_control(project_id, title, risk_id=risk_id)
        if kind == "program":
            return AuditTestRepository().create_program(project_id, title, risk_id=risk_id)
        if kind == "workpaper":
            return WorkpaperRepository().create(project_id, title, risk_id=risk_id)
        if kind == "finding":
            workpapers = [w for w in AuditTraceabilityRepository().for_project(project_id)["workpapers"]
                          if w["risk_id"] == risk_id]
            if not workpapers:
                raise ValueError("برای ثبت یافته، ابتدا یک کاربرگ برای این ریسک ثبت کنید.")
            return FindingRepository().create(project_id, title, workpaper_id=workpapers[-1]["id"])
        raise ValueError("نوع رکورد ناشناخته است.")
