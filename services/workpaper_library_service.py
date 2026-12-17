"""Importable, versioned workpaper catalog and project-scoped workpaper instances."""
from __future__ import annotations

import csv
import hashlib
import io
import json
from typing import Any

from config.settings import DATABASE_PATH
from database.connection import connect
from database.migrations import ensure_schema


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True)


def _as_json_text(value: Any, default):
    if value in (None, ""):
        return _json(default)
    if isinstance(value, str):
        try:
            return _json(json.loads(value))
        except (ValueError, TypeError):
            return _json([part.strip() for part in value.replace("\r", "").split("\n") if part.strip()])
    return _json(value)


def _normalise_item(item: dict[str, Any]) -> dict[str, str]:
    def pick(*keys):
        for key in keys:
            value = item.get(key)
            if value not in (None, ""):
                return value
        return ""

    code = str(pick("code", "id", "key", "template_code")).strip()
    title = str(pick("title", "title_fa", "name", "workpaper_title")).strip()
    if not code or not title:
        raise ValueError("هر کاربرگ باید شناسه و عنوان داشته باشد.")
    assertions = pick("assertions", "assertion", "assertions_json")
    sampling = pick("sampling", "sample", "sampling_method", "sampling_json")
    return {
        "code": code,
        "domain": str(pick("domain", "cycle", "category", "area")).strip(),
        "test_type": str(pick("type", "test_type", "method_type")).strip(),
        "title": title,
        "procedure": str(pick("procedure", "procedure_text", "steps", "audit_procedure")).strip(),
        "assertions_json": _as_json_text(assertions, []),
        "sampling_json": _as_json_text(sampling, {}),
    }


def parse_catalog_csv(content: str) -> list[dict[str, Any]]:
    """Read the CSV catalog export produced by the companion HTML workspace."""
    reader = csv.DictReader(io.StringIO(content.lstrip("\ufeff")))
    if not reader.fieldnames:
        raise ValueError("فایل CSV سرستون ندارد.")
    return [dict(row) for row in reader]


def parse_catalog_json(content: str) -> list[dict[str, Any]]:
    payload = json.loads(content)
    if isinstance(payload, list):
        items = payload
    elif isinstance(payload, dict):
        items = next((payload[key] for key in ("workpapers", "templates", "items", "catalog")
                      if isinstance(payload.get(key), list)), None)
    else:
        items = None
    if items is None:
        raise ValueError("ساختار JSON باید شامل فهرست workpapers یا templates باشد.")
    return items


class WorkpaperLibraryService:
    """Shared template catalog with immutable change history and project-owned workpapers."""

    def __init__(self, db_path=None):
        self.db_path = str(db_path or DATABASE_PATH)
        ensure_schema(self.db_path)

    def list_templates(self, query=""):
        query = str(query or "").strip()
        with connect(self.db_path) as conn:
            if query:
                pattern = f"%{query}%"
                rows = conn.execute(
                    """SELECT template_code, domain, test_type, title, procedure,
                              assertions_json, sampling_json, is_active
                       FROM workpaper_template_catalog
                       WHERE is_active=1 AND (template_code LIKE ? OR domain LIKE ?
                         OR test_type LIKE ? OR title LIKE ?)
                       ORDER BY domain, title, template_code""",
                    (pattern, pattern, pattern, pattern),
                ).fetchall()
            else:
                rows = conn.execute(
                    """SELECT template_code, domain, test_type, title, procedure,
                              assertions_json, sampling_json, is_active
                       FROM workpaper_template_catalog WHERE is_active=1
                       ORDER BY domain, title, template_code"""
                ).fetchall()
        keys = ("code", "domain", "type", "title", "procedure",
                "assertions_json", "sampling_json", "is_active")
        return [dict(zip(keys, row)) for row in rows]

    def import_catalog(self, items, actor=""):
        if not isinstance(items, list) or not items:
            raise ValueError("فهرست کاربرگ‌ها خالی است.")
        normalised = [_normalise_item(item) for item in items]
        codes = [item["code"] for item in normalised]
        if len(codes) != len(set(codes)):
            raise ValueError("شناسه تکراری در فایل ورودی وجود دارد.")
        created = updated = unchanged = 0
        with connect(self.db_path) as conn:
            for item in normalised:
                current = conn.execute(
                    """SELECT id, domain, test_type, title, procedure,
                              assertions_json, sampling_json, is_active
                       FROM workpaper_template_catalog WHERE template_code=?""",
                    (item["code"],),
                ).fetchone()
                values = (item["domain"], item["test_type"], item["title"],
                          item["procedure"], item["assertions_json"], item["sampling_json"])
                after = dict(zip(("domain", "test_type", "title", "procedure",
                                  "assertions_json", "sampling_json"), values))
                if current:
                    template_id = current[0]
                    before = dict(zip(("domain", "test_type", "title", "procedure",
                                       "assertions_json", "sampling_json", "is_active"), current[1:]))
                    if all(before[key] == after[key] for key in after) and before["is_active"] == 1:
                        unchanged += 1
                        continue
                    conn.execute(
                        """UPDATE workpaper_template_catalog SET domain=?, test_type=?, title=?,
                           procedure=?, assertions_json=?, sampling_json=?, is_active=1,
                           updated_at=CURRENT_TIMESTAMP WHERE id=?""",
                        (*values, template_id),
                    )
                    action = "UPDATE"
                    updated += 1
                else:
                    cur = conn.execute(
                        """INSERT INTO workpaper_template_catalog
                           (template_code,domain,test_type,title,procedure,assertions_json,sampling_json)
                           VALUES(?,?,?,?,?,?,?)""",
                        (item["code"], *values),
                    )
                    template_id = cur.lastrowid
                    before = None
                    action = "INSERT"
                    created += 1
                digest = hashlib.sha256(_json(item).encode("utf-8")).hexdigest()
                conn.execute(
                    """INSERT INTO workpaper_template_history
                       (template_id,template_code,action,before_json,after_json,actor,content_hash)
                       VALUES(?,?,?,?,?,?,?)""",
                    (template_id, item["code"], action,
                     _json(before) if before is not None else None,
                     _json(item), str(actor or ""), digest),
                )
        return {"created": created, "updated": updated, "unchanged": unchanged,
                "total": len(normalised)}

    def attach_templates(self, project_id, codes):
        if not project_id:
            raise ValueError("ابتدا پرونده حسابرسی را انتخاب کنید.")
        codes = list(dict.fromkeys(str(code) for code in (codes or [])))
        if not codes:
            raise ValueError("حداقل یک کاربرگ را انتخاب کنید.")
        created, existing = [], []
        with connect(self.db_path) as conn:
            if not conn.execute("SELECT 1 FROM projects WHERE id=?", (project_id,)).fetchone():
                raise ValueError("پرونده حسابرسی پیدا نشد.")
            for code in codes:
                template = conn.execute(
                    """SELECT template_code,domain,test_type,title,procedure,
                              assertions_json,sampling_json
                       FROM workpaper_template_catalog
                       WHERE template_code=? AND is_active=1""", (code,)
                ).fetchone()
                if not template:
                    raise ValueError(f"کاربرگ فعال با شناسه {code} در کتابخانه وجود ندارد.")
                row = conn.execute(
                    "SELECT id FROM workpapers WHERE project_id=? AND template_code=?",
                    (project_id, code),
                ).fetchone()
                if row:
                    existing.append(row[0])
                    continue
                cur = conn.execute(
                    """INSERT INTO workpapers
                       (project_id,title,procedure,result,status,template_code,domain,test_type,
                        assertions_json,sampling_json)
                       VALUES(?,?,?,?,?,?,?,?,?,?)""",
                    (project_id, template[3], template[4], "", "پیش‌نویس",
                     template[0], template[1], template[2], template[5], template[6]),
                )
                workpaper_id = cur.lastrowid
                created.append(workpaper_id)
                conn.execute(
                    """INSERT INTO project_workpaper_history
                       (project_id,workpaper_id,action,after_json)
                       VALUES(?,?,?,?)""",
                    (project_id, workpaper_id, "ATTACH_TEMPLATE", _json({
                        "template_code": template[0], "title": template[3]})),
                )
        return {"created_ids": created, "existing_ids": existing}

    def list_project_workpapers(self, project_id):
        if not project_id:
            return []
        with connect(self.db_path) as conn:
            rows = conn.execute(
                """SELECT id,template_code,domain,test_type,title,procedure,result,status,
                          assertions_json,sampling_json,evidence_notes,management_response,
                          preparer,reviewer,conclusion,risk_id
                   FROM workpapers WHERE project_id=? AND template_code IS NOT NULL
                   ORDER BY domain,title,id""", (project_id,)
            ).fetchall()
        keys = ("id","template_code","domain","type","title","procedure","result","status",
                "assertions_json","sampling_json","evidence_notes","management_response",
                "preparer","reviewer","conclusion","risk_id")
        return [dict(zip(keys, row)) for row in rows]

    def update_workpaper(self, project_id, workpaper_id, payload):
        allowed = {"title", "procedure", "result", "assertions_json", "sampling_json",
                   "evidence_notes", "management_response", "preparer", "reviewer", "conclusion"}
        values = {key: payload.get(key, "") for key in allowed}
        values["title"] = str(values["title"] or "").strip()
        if not values["title"]:
            raise ValueError("عنوان کاربرگ الزامی است.")
        for key in ("assertions_json", "sampling_json"):
            if isinstance(values[key], (list, dict)):
                values[key] = _json(values[key])
            elif not values[key]:
                values[key] = "[]" if key == "assertions_json" else "{}"
            else:
                json.loads(values[key])
        with connect(self.db_path) as conn:
            row = conn.execute(
                """SELECT title,procedure,result,assertions_json,sampling_json,evidence_notes,
                          management_response,preparer,reviewer,conclusion,status
                   FROM workpapers WHERE id=? AND project_id=? AND template_code IS NOT NULL""",
                (workpaper_id, project_id),
            ).fetchone()
            if not row:
                raise ValueError("کاربرگ انتخاب‌شده متعلق به این پرونده نیست.")
            if row[-1] not in ("پیش‌نویس", "نیازمند اصلاح"):
                raise ValueError("ویرایش این کاربرگ پس از ارسال برای بررسی مجاز نیست.")
            keys = ("title","procedure","result","assertions_json","sampling_json","evidence_notes",
                    "management_response","preparer","reviewer","conclusion")
            before = dict(zip(keys, row[:-1]))
            conn.execute(
                """UPDATE workpapers SET title=?,procedure=?,result=?,assertions_json=?,
                   sampling_json=?,evidence_notes=?,management_response=?,preparer=?,reviewer=?,
                   conclusion=? WHERE id=? AND project_id=?""",
                (*(values[key] for key in keys), workpaper_id, project_id),
            )
            after = {key: values[key] for key in keys}
            conn.execute(
                """INSERT INTO project_workpaper_history
                   (project_id,workpaper_id,action,before_json,after_json)
                   VALUES(?,?,?,?,?)""",
                (project_id, workpaper_id, "UPDATE_CONTENT", _json(before), _json(after)),
            )
        return True

    def export_project(self, project_id):
        return {
            "format": "AUDITPRO_WORKPAPER_BACKUP",
            "version": 1,
            "project_id": int(project_id),
            "workpapers": self.list_project_workpapers(project_id),
        }
