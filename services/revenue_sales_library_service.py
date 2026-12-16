"""Versioned revenue audit library, native catalog bridges and frozen engagement snapshots."""
from __future__ import annotations

import copy
import hashlib
import json
import uuid
from pathlib import Path
from typing import Any

from config.settings import DATABASE_PATH
from database.connection import connect
from database.migrations import ensure_schema

CATALOG_PATH = Path(__file__).resolve().parents[1] / "data" / "library" / "revenue_sales_receivables.json"


def _canonical_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _sha256(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def load_catalog(path: str | Path | None = None) -> dict[str, Any]:
    source = Path(path) if path else CATALOG_PATH
    with source.open("r", encoding="utf-8") as handle:
        catalog = json.load(handle)
    validate_catalog(catalog)
    return catalog


def validate_catalog(catalog: dict[str, Any]) -> None:
    if catalog.get("package_id") != "PKG-FIN-SALES-001":
        raise ValueError("Unexpected audit library package identifier")
    for key in ("processes", "risks", "controls", "procedures", "checklists"):
        values = catalog.get(key)
        if not isinstance(values, list):
            raise ValueError(f"Catalog field {key!r} must be a list")
        ids = [item.get("id") for item in values]
        if any(not item_id for item_id in ids) or len(ids) != len(set(ids)):
            raise ValueError(f"Missing or duplicate identifiers in {key}")
    for checklist in catalog["checklists"]:
        questions = checklist.get("questions", [])
        if checklist.get("question_count") != len(questions):
            raise ValueError(f"Question count mismatch in {checklist.get('id')}")
        ids = [item.get("id") for item in questions]
        if any(not item_id for item_id in ids) or len(ids) != len(set(ids)):
            raise ValueError(f"Missing or duplicate question identifier in {checklist.get('id')}")
    risk_ids = {item["id"] for item in catalog["risks"]}
    control_ids = {item["id"] for item in catalog["controls"]}
    for link in catalog.get("risk_control_links", []):
        if link["risk_id"] not in risk_ids or not set(link["control_ids"]).issubset(control_ids):
            raise ValueError("Risk/control mapping references an unknown identifier")


def build_engagement_snapshot(catalog: dict[str, Any], selected_ids: dict[str, list[str]] | None = None) -> dict[str, Any]:
    """Build a detached and internally consistent snapshot for one audit file."""
    validate_catalog(catalog)
    snapshot = copy.deepcopy(catalog)
    selected_ids = selected_ids or {}
    collections = {"processes", "risks", "controls", "procedures", "checklists"}
    unknown_collections = set(selected_ids) - collections
    if unknown_collections:
        raise ValueError(f"Unsupported snapshot collections: {sorted(unknown_collections)}")
    selected: dict[str, set[str]] = {}
    for collection in collections:
        requested = selected_ids.get(collection)
        allowed = {item["id"] for item in snapshot[collection]}
        chosen = set(requested) if requested is not None else allowed
        unknown = chosen - allowed
        if unknown:
            raise ValueError(f"Unknown {collection} identifiers: {sorted(unknown)}")
        selected[collection] = chosen
        snapshot[collection] = [item for item in snapshot[collection] if item["id"] in chosen]
    filtered_links = []
    for link in snapshot.get("risk_control_links", []):
        if link["risk_id"] not in selected["risks"]:
            continue
        selected_controls = [code for code in link["control_ids"] if code in selected["controls"]]
        if selected_controls:
            filtered_links.append({**link, "control_ids": selected_controls})
    snapshot["risk_control_links"] = filtered_links
    snapshot["snapshot_kind"] = "ENGAGEMENT_CONTENT_SNAPSHOT"
    snapshot["library_package_version"] = catalog.get("version")
    return snapshot


class RevenueSalesLibraryService:
    """Application-facing service for the shared, versioned revenue audit library."""

    def __init__(self, db_path=None):
        self.db_path = str(db_path or DATABASE_PATH)

    def load(self) -> dict[str, Any]:
        return load_catalog()

    def get_checklists(self) -> list[dict[str, Any]]:
        return load_catalog()["checklists"]

    def get_risks(self, include_retired: bool = False) -> list[dict[str, Any]]:
        items = load_catalog()["risks"]
        return items if include_retired else [item for item in items if item.get("status") == "ACTIVE"]

    def get_controls(self, include_retired: bool = False) -> list[dict[str, Any]]:
        items = load_catalog()["controls"]
        return items if include_retired else [item for item in items if item.get("status") == "ACTIVE"]

    def install_catalog(self, catalog: dict[str, Any] | None = None) -> dict[str, Any]:
        """Idempotently persist a package version and bridge risks/checklists to native catalogs.

        Existing native records are never overwritten. Conflicting identifiers fail closed.
        """
        catalog = copy.deepcopy(catalog or load_catalog())
        validate_catalog(catalog)
        ensure_schema(self.db_path)
        payload = _canonical_json(catalog)
        digest = _sha256(payload)
        with connect(self.db_path) as conn:
            package = conn.execute(
                "SELECT id FROM audit_library_packages WHERE package_code=?",
                (catalog["package_id"],),
            ).fetchone()
            if package:
                package_id = package[0]
            else:
                cur = conn.execute(
                    "INSERT INTO audit_library_packages(package_code,title_fa,title_en) VALUES(?,?,?)",
                    (catalog["package_id"], catalog.get("title_fa", ""), catalog.get("title_en", "")),
                )
                package_id = cur.lastrowid

            version = conn.execute(
                "SELECT id,content_hash FROM audit_library_package_versions WHERE package_id=? AND version=?",
                (package_id, str(catalog.get("version", "1.0.0"))),
            ).fetchone()
            if version:
                if version[1] != digest:
                    raise ValueError("این نسخه از بسته با محتوای دیگری قبلاً ثبت شده است؛ برای تغییر محتوا باید نسخه جدید ایجاد شود.")
                version_id = version[0]
                return {"package_id": package_id, "package_version_id": version_id,
                        "content_hash": digest, "created": False}
            cur = conn.execute(
                """INSERT INTO audit_library_package_versions
                   (package_id,version,schema_version,publication_status,content_hash,content_json)
                   VALUES(?,?,?,?,?,?)""",
                (package_id, str(catalog.get("version", "1.0.0")),
                 str(catalog.get("schema_version", "1.0.0")),
                 str(catalog.get("publication_status", "DRAFT_FOR_REVIEW")), digest, payload),
            )
            version_id = cur.lastrowid

            for collection in ("processes", "risks", "controls", "procedures", "checklists"):
                for item in catalog[collection]:
                    native_id = None
                    if collection == "risks":
                        native_id = self._bridge_risk(conn, catalog, item)
                    elif collection == "checklists":
                        native_id = self._bridge_checklist(conn, item)
                    conn.execute(
                        """INSERT INTO audit_library_items
                           (package_version_id,collection_name,item_code,item_status,native_record_id,content_json)
                           VALUES(?,?,?,?,?,?)""",
                        (version_id, collection, item["id"], item.get("status", "ACTIVE"),
                         native_id, _canonical_json(item)),
                    )

            for link in catalog.get("risk_control_links", []):
                for control_code in link["control_ids"]:
                    conn.execute(
                        """INSERT INTO audit_library_relationships
                           (package_version_id,relation_type,from_collection,from_code,to_collection,to_code)
                           VALUES(?,?,?,?,?,?)""",
                        (version_id, "RISK_COVERED_BY_CONTROL", "risks", link["risk_id"],
                         "controls", control_code),
                    )
            for process in catalog["processes"]:
                for collection in ("risks", "controls"):
                    for item in catalog[collection]:
                        if process["id"] in item.get("process_ids", []):
                            conn.execute(
                                """INSERT OR IGNORE INTO audit_library_relationships
                                   (package_version_id,relation_type,from_collection,from_code,to_collection,to_code)
                                   VALUES(?,?,?,?,?,?)""",
                                (version_id, "PROCESS_HAS_ITEM", "processes", process["id"],
                                 collection, item["id"]),
                            )
            return {"package_id": package_id, "package_version_id": version_id,
                    "content_hash": digest, "created": True}

    @staticmethod
    def _bridge_risk(conn, catalog, item):
        row = conn.execute("SELECT id,title FROM risk_catalog WHERE code=?", (item["id"],)).fetchone()
        if row:
            if row[1] != item.get("title_fa", ""):
                raise ValueError(f"Risk code conflict in native catalog: {item['id']}")
            return row[0]
        cur = conn.execute(
            """INSERT INTO risk_catalog(code,title,description,category,industry,source_type,active)
               VALUES(?,?,?,?,?,?,?)""",
            (item["id"], item.get("title_fa") or item["id"],
             item.get("description", ""), "مالی", "عمومی", catalog["package_id"],
             1 if item.get("status") == "ACTIVE" else 0),
        )
        return cur.lastrowid

    @staticmethod
    def _bridge_checklist(conn, item):
        row = conn.execute(
            "SELECT id,title FROM audit_checklist_templates WHERE code=?", (item["id"],)
        ).fetchone()
        if row:
            if row[1] != item.get("title_fa", ""):
                raise ValueError(f"Checklist code conflict in native catalog: {item['id']}")
            template_id = row[0]
        else:
            cur = conn.execute(
                """INSERT INTO audit_checklist_templates
                   (public_id,code,title,category,description,is_active,created_by)
                   VALUES(?,?,?,?,?,?,?)""",
                (str(uuid.uuid4()), item["id"], item.get("title_fa") or item["id"],
                 "فروش و درآمد", item.get("description", ""), 1, "PKG-FIN-SALES-001"),
            )
            template_id = cur.lastrowid
        version_no = int(str(item.get("version", "1")).split(".")[0])
        existing = conn.execute(
            "SELECT id FROM audit_checklist_template_versions WHERE template_id=? AND version_no=?",
            (template_id, version_no),
        ).fetchone()
        if existing:
            return template_id
        cur = conn.execute(
            """INSERT INTO audit_checklist_template_versions
               (public_id,template_id,version_no,status,title,category,description,allowed_scope,created_by)
               VALUES(?,?,?,?,?,?,?,?,?)""",
            (str(uuid.uuid4()), template_id, version_no, "پیش‌نویس",
             item.get("title_fa") or item["id"], "فروش و درآمد",
             item.get("description", ""), "both", "PKG-FIN-SALES-001"),
        )
        version_id = cur.lastrowid
        for number, question in enumerate(item.get("questions", []), 1):
            guidance = " | ".join(
                str(value) for value in (question.get("section"), question.get("follow_up_trigger"))
                if value
            )
            conn.execute(
                """INSERT INTO audit_checklist_template_items
                   (version_id,item_no,question_text,is_required,guidance)
                   VALUES(?,?,?,?,?)""",
                (version_id, number, question.get("text_fa") or question.get("text") or question["id"],
                 1 if question.get("evidence_required", True) else 0, guidance),
            )
        return template_id

    def attach_to_project(self, project_id: int, selected_ids=None, actor="") -> dict[str, Any]:
        """Create project-scoped risk/control records using the application's existing services."""
        ensure_schema(self.db_path)
        from services.risk_catalog_service import RiskCatalogService
        from services.internal_control_service import InternalControlService
        from services.planning_integration_service import PlanningIntegrationService

        with connect(self.db_path) as conn:
            package = conn.execute(
                """SELECT p.id,v.id,v.content_json,v.content_hash FROM audit_library_packages p
                   JOIN audit_library_package_versions v ON v.package_id=p.id
                   WHERE p.package_code=? ORDER BY v.id DESC LIMIT 1""",
                ("PKG-FIN-SALES-001",),
            ).fetchone()
            if not package:
                raise ValueError("ابتدا نسخه کتابخانه را در پایگاه داده نصب کنید.")
            catalog = json.loads(package[2])
            if _sha256(_canonical_json(catalog)) != package[3]:
                raise ValueError("یکپارچگی محتوای نسخه نصب‌شده کتابخانه تأیید نشد.")
            if not conn.execute("SELECT 1 FROM projects WHERE id=?", (project_id,)).fetchone():
                raise ValueError("پرونده حسابرسی معتبر نیست.")

        selected_ids = selected_ids or {}
        risk_items = {item["id"]: item for item in catalog["risks"]}
        control_items = {item["id"]: item for item in catalog["controls"]}
        risk_codes = selected_ids.get("risks", [
            code for code, item in risk_items.items() if item.get("status") == "ACTIVE"
        ])
        control_codes = selected_ids.get("controls", [
            code for code, item in control_items.items() if item.get("status") == "ACTIVE"
        ])
        if set(risk_codes) - set(risk_items) or set(control_codes) - set(control_items):
            raise ValueError("انتخاب شامل شناسه‌ای خارج از نسخه نصب‌شده کتابخانه است.")
        if any(risk_items[code].get("status") != "ACTIVE" for code in risk_codes):
            raise ValueError("ریسک منسوخ‌شده قابل افزودن به پرونده جدید نیست.")
        if any(control_items[code].get("status") != "ACTIVE" for code in control_codes):
            raise ValueError("کنترل منسوخ‌شده قابل افزودن به پرونده جدید نیست.")

        risk_service = RiskCatalogService(self.db_path)
        control_service = InternalControlService(self.db_path)
        relationships = PlanningIntegrationService(self.db_path)
        project_risks = {}
        created_risks = 0
        for code in risk_codes:
            with connect(self.db_path) as conn:
                native = conn.execute("SELECT id FROM risk_catalog WHERE code=? AND active=1", (code,)).fetchone()
            if not native:
                raise ValueError(f"تعریف ریسک در کاتالوگ بومی پیدا نشد: {code}")
            result = risk_service.attach_to_project(project_id, native[0], attached_by=actor)
            project_risks[code] = result["risk_id"]
            created_risks += int(result["created"])

        risk_links = {
            link["risk_id"]: link["control_ids"]
            for link in catalog.get("risk_control_links", [])
        }
        created_controls = 0
        project_controls = {}
        for code in control_codes:
            item = control_items[code]
            with connect(self.db_path) as conn:
                existing = conn.execute(
                    """SELECT native_record_id FROM audit_library_project_item_links
                       WHERE project_id=? AND package_version_id=? AND collection_name='controls' AND item_code=?""",
                    (project_id, package[1], code),
                ).fetchone()
                if existing:
                    control_id = existing[0]
                else:
                    marker = f"[{code}]"
                    fallback = conn.execute(
                        "SELECT id FROM internal_controls WHERE project_id=? AND criteria LIKE ? ORDER BY id LIMIT 1",
                        (project_id, f"%{marker}%"),
                    ).fetchone()
                    control_id = fallback[0] if fallback else None
            if control_id is None:
                raw_type = str(item.get("control_type", "")).upper()
                control_type = ("کاشفانه" if "DETECT" in raw_type else
                                "اصلاحی" if "CORRECT" in raw_type else "پیشگیرانه")
                raw_method = str(item.get("method", "")).upper()
                method = ("خودکار" if "AUTOMAT" in raw_method and "DEPENDENT" not in raw_method else
                          "ترکیبی" if "IT" in raw_method or "MIX" in raw_method else "دستی")
                criteria = " | ".join([
                    marker,
                    f"اجراکننده: {item.get('performer_role', '')}",
                    f"بازبین: {item.get('reviewer_role', '')}",
                    f"شواهد: {'؛ '.join(item.get('evidence_required', []))}",
                    f"مدیریت استثنا: {item.get('exception_handling', '')}",
                ])
                initial_risk = next(
                    (project_risks[risk_code] for risk_code in risk_codes
                     if code in risk_links.get(risk_code, [])),
                    None,
                )
                control_id = control_service.create_control(
                    project_id, item.get("title_fa") or code,
                    objective=item.get("objective", ""),
                    risk_id=initial_risk,
                    owner=item.get("owner_role", ""),
                    frequency=item.get("frequency", ""),
                    control_type=control_type, method=method, criteria=criteria,
                )
                created_controls += 1
            with connect(self.db_path) as conn:
                conn.execute(
                    """INSERT OR IGNORE INTO audit_library_project_item_links
                       (project_id,package_version_id,collection_name,item_code,native_record_id)
                       VALUES(?,?,?,?,?)""",
                    (project_id, package[1], "controls", code, control_id),
                )
            project_controls[code] = control_id
            for risk_code in risk_codes:
                if code in risk_links.get(risk_code, []) and risk_code in project_risks:
                    relationships.link_control_to_risk(
                        project_id, control_id, project_risks[risk_code],
                        rationale=f"نگاشت کتابخانه‌ای {risk_code} ← {code}",
                    )

        return {
            "project_id": project_id,
            "package_version_id": package[1],
            "risk_ids": project_risks,
            "control_ids": project_controls,
            "created_risks": created_risks,
            "created_controls": created_controls,
            "risk_control_links": len([
                (risk_code, control_code)
                for risk_code in risk_codes
                for control_code in risk_links.get(risk_code, [])
                if control_code in project_controls
            ]),
        }

    def create_engagement_snapshot(self, project_id: int, selected_ids=None, created_by="") -> dict[str, Any]:
        """Persist a frozen selection for an existing audit project."""
        ensure_schema(self.db_path)
        ensure_schema(self.db_path)
        with connect(self.db_path) as conn:
            if not conn.execute("SELECT 1 FROM projects WHERE id=?", (project_id,)).fetchone():
                raise ValueError("پرونده حسابرسی معتبر نیست.")
            package = conn.execute(
                """SELECT p.id,v.id,v.content_json,v.content_hash FROM audit_library_packages p
                   JOIN audit_library_package_versions v ON v.package_id=p.id
                   WHERE p.package_code=? ORDER BY v.id DESC LIMIT 1""",
                ("PKG-FIN-SALES-001",),
            ).fetchone()
            if not package:
                raise ValueError("ابتدا نسخه کتابخانه را در پایگاه داده نصب کنید.")
            catalog = json.loads(package[2])
            if _sha256(_canonical_json(catalog)) != package[3]:
                raise ValueError("یکپارچگی محتوای نسخه نصب‌شده کتابخانه تأیید نشد.")
            snapshot = build_engagement_snapshot(catalog, selected_ids or {})
            payload = _canonical_json(snapshot)
            digest = _sha256(payload)
            cur = conn.execute(
                """INSERT INTO audit_library_engagement_snapshots
                   (project_id,package_version_id,snapshot_hash,snapshot_json,created_by)
                   VALUES(?,?,?,?,?)""",
                (project_id, package[1], digest, payload, str(created_by or "")),
            )
            return {"snapshot_id": cur.lastrowid, "snapshot_hash": digest,
                    "project_id": project_id, "package_version_id": package[1]}

    def get_engagement_snapshots(self, project_id: int) -> list[dict[str, Any]]:
        ensure_schema(self.db_path)
        with connect(self.db_path) as conn:
            rows = conn.execute(
                """SELECT id,project_id,package_version_id,snapshot_hash,created_by,created_at
                   FROM audit_library_engagement_snapshots WHERE project_id=? ORDER BY id""",
                (project_id,),
            ).fetchall()
        keys = ("id", "project_id", "package_version_id", "snapshot_hash", "created_by", "created_at")
        return [dict(zip(keys, row)) for row in rows]
