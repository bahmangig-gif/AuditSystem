"""Reusable risk library, separate from project-specific risk assessment."""
from database.connection import connect
from database.migrations import ensure_schema
from config.settings import DATABASE_PATH


class RiskCatalogService:
    CATEGORIES = {"راهبردی", "عملیاتی", "مالی", "گزارشگری", "تقلب", "قانونی و مقرراتی", "فناوری اطلاعات", "عمومی"}

    def __init__(self, db_path=None):
        self.db_path = str(db_path or DATABASE_PATH)
        ensure_schema(self.db_path)

    @staticmethod
    def _required(value, label):
        value = str(value or "").strip()
        if not value:
            raise ValueError(f"{label} الزامی است.")
        return value

    def create_risk(self, title, *, code="", description="", category="عمومی", industry="", source_type="استاندارد"):
        title = self._required(title, "عنوان ریسک")
        category = self._required(category, "طبقه ریسک")
        if category not in self.CATEGORIES:
            raise ValueError("طبقه ریسک معتبر نیست.")
        code = str(code or "").strip()
        with connect(self.db_path) as c:
            try:
                cur = c.execute("""INSERT INTO risk_catalog
                    (code,title,description,category,industry,source_type)
                    VALUES(?,?,?,?,?,?)""", (code,title,str(description or '').strip(),category,
                    str(industry or '').strip(),str(source_type or 'استاندارد').strip()))
            except Exception as exc:
                if "UNIQUE" in str(exc).upper():
                    raise ValueError("کد ریسک تکراری است.") from exc
                raise
            risk_id = cur.lastrowid
            c.execute("INSERT INTO risk_catalog_history(catalog_risk_id,action,detail) VALUES(?,?,?)",
                      (risk_id,"CREATED",f"{code} | {title}"))
            return risk_id

    def update_risk(self, catalog_risk_id, *, title, code="", description="", category="عمومی", industry="", source_type="استاندارد"):
        title = self._required(title, "عنوان ریسک")
        if category not in self.CATEGORIES:
            raise ValueError("طبقه ریسک معتبر نیست.")
        with connect(self.db_path) as c:
            row = c.execute("SELECT id FROM risk_catalog WHERE id=?", (catalog_risk_id,)).fetchone()
            if not row:
                raise ValueError("ریسک کتابخانه پیدا نشد.")
            try:
                c.execute("""UPDATE risk_catalog SET code=?,title=?,description=?,category=?,industry=?,
                    source_type=?,updated_at=CURRENT_TIMESTAMP WHERE id=?""",
                    (str(code or '').strip(),title,str(description or '').strip(),category,
                     str(industry or '').strip(),str(source_type or 'استاندارد').strip(),catalog_risk_id))
            except Exception as exc:
                if "UNIQUE" in str(exc).upper():
                    raise ValueError("کد ریسک تکراری است.") from exc
                raise
            c.execute("INSERT INTO risk_catalog_history(catalog_risk_id,action,detail) VALUES(?,?,?)",
                      (catalog_risk_id,"UPDATED",title))
        return True

    def set_active(self, catalog_risk_id, active):
        with connect(self.db_path) as c:
            cur = c.execute("UPDATE risk_catalog SET active=?,updated_at=CURRENT_TIMESTAMP WHERE id=?",
                            (1 if active else 0,catalog_risk_id))
            if not cur.rowcount:
                raise ValueError("ریسک کتابخانه پیدا نشد.")
            c.execute("INSERT INTO risk_catalog_history(catalog_risk_id,action,detail) VALUES(?,?,?)",
                      (catalog_risk_id,"ACTIVATED" if active else "DEACTIVATED",""))
        return True

    def list_risks(self, *, search="", category=None, industry=None, active_only=True):
        clauses, args = [], []
        if active_only:
            clauses.append("active=1")
        if search:
            clauses.append("(title LIKE ? OR code LIKE ? OR description LIKE ?)")
            term = f"%{search.strip()}%"; args.extend([term,term,term])
        if category:
            clauses.append("category=?"); args.append(category)
        if industry:
            clauses.append("(industry='' OR industry=?)"); args.append(industry)
        where = " WHERE " + " AND ".join(clauses) if clauses else ""
        with connect(self.db_path) as c:
            rows = c.execute("SELECT id,code,title,description,category,industry,source_type,active,created_at,updated_at FROM risk_catalog"+where+" ORDER BY category,title",args).fetchall()
        keys = ("id","code","title","description","category","industry","source_type","active","created_at","updated_at")
        return [dict(zip(keys,row)) for row in rows]

    def attach_to_project(self, project_id, catalog_risk_id, *, attached_by=""):
        """Attach a catalog definition by creating a project-local risk instance.

        The catalog remains reusable; subsequent project assessment and links
        continue to use the existing project-scoped risks table and services.
        """
        with connect(self.db_path) as c:
            if not c.execute("SELECT 1 FROM projects WHERE id=?",(project_id,)).fetchone():
                raise ValueError("پرونده حسابرسی معتبر نیست.")
            item = c.execute("SELECT id,title,description,active FROM risk_catalog WHERE id=?",(catalog_risk_id,)).fetchone()
            if not item or not item[3]:
                raise ValueError("ریسک کتابخانه وجود ندارد یا غیرفعال است.")
            existing = c.execute("SELECT project_risk_id FROM project_risk_catalog_links WHERE project_id=? AND catalog_risk_id=?",
                                  (project_id,catalog_risk_id)).fetchone()
            if existing:
                return {"risk_id":existing[0],"created":False}
            cur = c.execute("INSERT INTO risks(project_id,title,score,control_desc) VALUES(?,?,NULL,?)",
                            (project_id,item[1],item[2]))
            project_risk_id = cur.lastrowid
            c.execute("INSERT INTO project_risk_catalog_links(project_id,catalog_risk_id,project_risk_id,attached_by) VALUES(?,?,?,?)",
                      (project_id,catalog_risk_id,project_risk_id,str(attached_by or '').strip()))
            # Existing assessment history is append-only and records the source.
            c.execute("INSERT INTO integrated_risk_history(project_id,risk_id,event_type,detail) VALUES(?,?,?,?)",
                      (project_id,project_risk_id,"CATALOG_RISK_ATTACHED",f"catalog_risk_id={catalog_risk_id}"))
            return {"risk_id":project_risk_id,"created":True}

    def attached_to_project(self, project_id):
        with connect(self.db_path) as c:
            rows = c.execute("""SELECT l.catalog_risk_id,l.project_risk_id,c.code,c.title,c.category,
                c.industry,l.attached_at,l.attached_by FROM project_risk_catalog_links l
                JOIN risk_catalog c ON c.id=l.catalog_risk_id WHERE l.project_id=? ORDER BY c.category,c.title""",(project_id,)).fetchall()
        keys=("catalog_risk_id","risk_id","code","title","category","industry","attached_at","attached_by")
        return [dict(zip(keys,row)) for row in rows]

    def history(self, catalog_risk_id):
        with connect(self.db_path) as c:
            rows=c.execute("SELECT action,detail,created_at FROM risk_catalog_history WHERE catalog_risk_id=? ORDER BY id",(catalog_risk_id,)).fetchall()
        return [dict(zip(("action","detail","created_at"),r)) for r in rows]
