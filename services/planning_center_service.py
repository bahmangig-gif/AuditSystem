"""New engagement planning center: eight-stage workflow with auditable revisions.

This module deliberately does not read or migrate legacy A/C workpaper records.
It stores planning-stage state against the current project only.
"""
from __future__ import annotations

import json
from datetime import datetime
from database.connection import connect


PLANNING_STAGES = (
    (1, "پذیرش و فعالیت‌های مقدماتی", "ارزیابی پذیرش/تداوم، استقلال، توافق شرایط و منابع اولیه."),
    (2, "شناخت واحد مورد رسیدگی و محیط آن", "شناخت فعالیت، ساختار، محیط قانونی، سیستم اطلاعاتی و عوامل بیرونی."),
    (3, "تعیین اهمیت", "تعیین اهمیت صورت‌های مالی، اهمیت عملکرد و اهمیت اختصاصی در صورت لزوم."),
    (4, "شناسایی و ارزیابی خطرهای تحریف بااهمیت", "پیوند خطرهای تجاری با خطرهای سطح صورت‌های مالی و ادعاها."),
    (5, "شناخت و ارزیابی کنترل‌های داخلی", "شناخت طراحی و استقرار کنترل‌ها و تعیین امکان اتکا به اثربخشی عملیاتی."),
    (6, "تعیین راهبرد کلی حسابرسی", "تعیین دامنه، زمان‌بندی، ترکیب تیم و رویکرد آزمون‌های کنترل و محتوا."),
    (7, "طراحی روش‌های حسابرسی", "تبدیل خطرها و ادعاها به برنامه‌ها و روش‌های اجرایی و تعیین ماهیت، زمان و میزان."),
    (8, "بازبینی و تصویب برنامه حسابرسی", "کنترل کامل‌بودن برنامه، رفع موارد باز و ثبت بازبینی و تصویب حرفه‌ای."),
)

STATUSES = ("شروع‌نشده", "در حال انجام", "نیازمند اصلاح", "آماده بازبینی", "تأییدشده")

# Structured, versionable input sections for the first two operational stages.
# Each field is (key, Persian label, multiline).
STAGE_WORKPAPER_SECTIONS = {
    1: (
        ("acceptance", "ارزیابی پذیرش یا تداوم کار", (
            ("decision", "تصمیم پذیرش/تداوم (پذیرش، عدم پذیرش، تداوم)", False),
            ("integrity", "ارزیابی درستکاری و اعتبار مدیریت و مالکان", True),
            ("independence", "بررسی استقلال، تهدیدها و اقدامات حفاظتی", True),
            ("competence", "صلاحیت، تجربه و منابع لازم تیم حسابرسی", True),
            ("preconditions", "بررسی پیش‌شرط‌های انجام حسابرسی و چارچوب گزارشگری", True),
            ("engagement_terms", "شرایط توافق کار، دامنه و مسئولیت‌ها", True),
            ("limitations", "محدودیت‌ها، ریسک‌های پذیرش و موضوعات حل‌نشده", True),
            ("conclusion", "نتیجه‌گیری و مبنای تصمیم", True),
            ("responsible", "تهیه‌کننده / مسئول تصمیم", False),
            ("decision_date", "تاریخ تصمیم", False),
        )),
        ("team", "تیم و منابع اولیه", (
            ("team_members", "اعضای تیم و نقش‌ها", True),
            ("specialists", "نیاز به استفاده از کارشناس یا متخصص", True),
            ("time_budget", "برآورد زمان و منابع", True),
            ("constraints", "محدودیت‌های زمانی یا دسترسی", True),
        )),
    ),
    2: (
        ("entity_profile", "شناخت عمومی واحد مورد رسیدگی", (
            ("legal_name", "نام و شخصیت حقوقی واحد", False),
            ("ownership", "ساختار مالکیت و اشخاص وابسته", True),
            ("governance", "ساختار راهبری، هیئت‌مدیره و کمیته‌ها", True),
            ("locations", "محل فعالیت‌ها، شعب و واحدهای عملیاتی", True),
            ("business_model", "مدل کسب‌وکار، محصولات و خدمات و جریان درآمد", True),
            ("objectives", "اهداف، راهبردها و ریسک‌های تجاری شناخته‌شده", True),
        )),
        ("environment", "صنعت، محیط قانونی و عوامل بیرونی", (
            ("industry", "ویژگی‌ها و شرایط صنعت", True),
            ("regulations", "قوانین و مقررات مؤثر و الزامات ناظر", True),
            ("economic", "شرایط اقتصادی، بازار و عوامل بیرونی", True),
            ("competition", "رقابت، تأمین‌کنندگان و مشتریان عمده", True),
            ("changes", "تغییرات مهم دوره و رویدادهای اثرگذار", True),
        )),
        ("accounting_it", "سیستم گزارشگری مالی و فناوری اطلاعات", (
            ("framework", "چارچوب گزارشگری مالی و مبانی تهیه صورت‌ها", True),
            ("policies", "رویه‌ها و برآوردهای حسابداری مهم", True),
            ("systems", "سیستم‌های اطلاعاتی و نرم‌افزارهای مالی", True),
            ("data_flows", "چرخه ورود، پردازش و گزارش اطلاعات مالی", True),
            ("it_controls", "شناخت اولیه کنترل‌های عمومی و کاربردی فناوری اطلاعات", True),
        )),
        ("processes", "فرایندها، عملکرد و منابع شناخت", (
            ("key_processes", "فرایندهای اصلی کسب‌وکار و چرخه‌های مالی", True),
            ("performance", "شاخص‌های سنجش عملکرد و اطلاعات مدیریتی", True),
            ("sources", "منابع شناخت: مصاحبه، مشاهده، بررسی اسناد و تحلیل", True),
            ("documents", "مراجع و مستندات بررسی‌شده", True),
            ("preliminary_conclusion", "جمع‌بندی شناخت و موضوعات نیازمند پیگیری", True),
        )),
    ),
    5: (
        ("control_environment", "محیط کنترلی و شناخت کنترل‌ها", (
            ("governance_control", "ساختار راهبری و مسئولیت نظارت بر کنترل‌های داخلی", True),
            ("control_environment", "ارزیابی محیط کنترلی، فرهنگ و پاسخگویی", True),
            ("key_processes", "فرایندها و چرخه‌های مالی مشمول کنترل", True),
            ("information_systems", "سیستم‌های اطلاعاتی و کنترل‌های فناوری اطلاعات مرتبط", True),
            ("control_inventory_refs", "شناسه یا عنوان کنترل‌های ثبت‌شده در مرکز کنترل‌های داخلی", True),
        )),
        ("control_design", "ارزیابی طراحی و استقرار کنترل‌ها", (
            ("key_controls", "کنترل‌های کلیدی و هدف هر کنترل", True),
            ("design_assessment", "ارزیابی طراحی کنترل‌ها و نحوه پیشگیری یا کشف تحریف", True),
            ("implementation_evidence", "روش بررسی استقرار کنترل و شواهد مشاهده‌شده", True),
            ("deficiencies", "نارسایی‌های شناسایی‌شده؛ با تفکیک از یافته حسابرسی", True),
            ("control_risk_conclusion", "نتیجه ارزیابی اولیه خطر کنترل و توجیه آن", True),
        )),
        ("control_reliance", "تصمیم اتکا و برنامه آزمون کنترل", (
            ("reliance_decision", "تصمیم حسابرس درباره اتکا به کنترل‌ها (اتکا / عدم اتکا / نیازمند آزمون)", False),
            ("reliance_rationale", "مبنای تصمیم اتکا یا عدم اتکا", True),
            ("operating_effectiveness_plan", "کنترل‌های منتخب برای آزمون اثربخشی عملیاتی", True),
            ("test_nature_extent", "ماهیت و میزان آزمون کنترل، جامعه و روش انتخاب نمونه", True),
            ("stage5_conclusion", "جمع‌بندی مرحله و آثار آن بر راهبرد و آزمون‌های محتوا", True),
        )),
    ),
    6: (
        ("overall_strategy", "راهبرد کلی و دامنه حسابرسی", (
            ("scope", "دامنه حسابرسی، واحدها، شعب و حوزه‌های مشمول", True),
            ("reporting_framework", "چارچوب گزارشگری و الزامات گزارش‌دهی", True),
            ("materiality_reference", "ارجاع به اهمیت کلی و اهمیت عملکردی مصوب مرحله سوم", True),
            ("risk_focus", "حوزه‌های پرخطر، خطرهای بااهمیت و موضوعات با توجه ویژه", True),
            ("approach", "رویکرد کلی حسابرسی و میزان اتکا به کنترل‌ها یا روش‌های محتوا", True),
        )),
        ("timing_resources", "زمان‌بندی، تیم و هدایت کار", (
            ("interim_final_timing", "زمان‌بندی رسیدگی‌های میان‌دوره و پایان‌دوره", True),
            ("team_assignment", "ترکیب تیم، مسئولیت‌ها و تخصیص حوزه‌ها", True),
            ("specialists", "نیاز به متخصصان، کارشناسان و حسابرسان دیگر", True),
            ("supervision_review", "سطح سرپرستی، نظارت و بازبینی کار", True),
            ("coordination", "هماهنگی با مدیریت، ارکان راهبری و سایر اشخاص", True),
            ("strategy_approval", "تهیه‌کننده، تاریخ و نتیجه تصویب راهبرد کلی", True),
        )),
    ),
    7: (
        ("audit_programs", "برنامه‌های حسابرسی مبتنی بر خطر", (
            ("risk_program_links", "ارتباط هر خطر پرونده با برنامه یا برنامه‌های حسابرسی مربوط", True),
            ("accounts_assertions", "حساب‌ها، گروه معاملات، افشاها و ادعاهای مرتبط", True),
            ("program_objectives", "هدف هر برنامه و خطر تحریف مورد پاسخ", True),
            ("procedures", "روش‌های حسابرسی طراحی‌شده و معیار نتیجه‌گیری", True),
            ("responsibility", "مسئول اجرا، بازبین و ارجاع کاربرگ‌ها", True),
        )),
        ("control_tests", "آزمون‌های کنترل", (
            ("controls_selected", "کنترل‌های منتخب برای آزمون و ریسک‌های مرتبط", True),
            ("control_test_nature", "ماهیت آزمون و شواهد مورد انتظار", True),
            ("control_test_timing", "زمان اجرای آزمون و دوره تحت پوشش", True),
            ("control_test_extent", "جامعه، روش نمونه‌گیری، حجم نمونه و مبنای آن", True),
            ("deviation_evaluation", "نحوه ارزیابی انحراف‌ها و آثار آن بر خطر کنترل", True),
        )),
        ("substantive_tests", "آزمون‌های محتوا", (
            ("substantive_required", "پوشش الزامی روش‌های محتوا برای گروه معاملات، مانده‌ها و افشاهای بااهمیت", True),
            ("substantive_nature", "ماهیت روش‌ها: آزمون جزئیات و روش‌های تحلیلی", True),
            ("substantive_timing", "زمان اجرای روش‌ها و دوره مورد رسیدگی", True),
            ("sampling_parameters", "جامعه، واحد نمونه‌گیری، خطر نمونه‌گیری و تحریف قابل تحمل", True),
            ("substantive_extent", "میزان رسیدگی، حجم نمونه و توجیه آن", True),
        )),
    ),
    8: (
        ("completion_checklist", "کنترل کامل‌بودن برنامه حسابرسی", (
            ("risk_coverage", "آیا تمام خطرهای شناسایی‌شده به پاسخ حسابرسی متصل شده‌اند؟", True),
            ("assertion_coverage", "آیا ادعاهای مرتبط با اقلام بااهمیت پوشش داده شده‌اند؟", True),
            ("control_substantive_coverage", "آیا آزمون‌های کنترل و روش‌های محتوا به‌درستی تعیین شده‌اند؟", True),
            ("resources_timing", "آیا منابع، زمان‌بندی و مسئولیت‌ها تعیین شده‌اند؟", True),
            ("open_items", "موارد باز، نواقص برنامه و اقدامات لازم پیش از تصویب", True),
        )),
        ("review_approval", "بازبینی و تصویب حرفه‌ای", (
            ("prepared_by", "تهیه‌کننده برنامه", False),
            ("prepared_date", "تاریخ تهیه", False),
            ("reviewed_by", "بازبین / سرپرست حسابرسی", False),
            ("review_comments", "نظرات بازبینی و اصلاحات درخواستی", True),
            ("approval_decision", "نتیجه: تأیید / تأیید مشروط / اعاده برای اصلاح", False),
            ("approval_rationale", "مبنای تصمیم تصویب یا اعاده", True),
            ("approved_by", "مقام تصویب‌کننده و تاریخ تصویب", False),
        )),
    ),
}



class PlanningCenterService:
    def __init__(self, db_path):
        self.db_path = str(db_path)
        self.ensure_schema()

    def ensure_schema(self):
        with connect(self.db_path) as conn:
            conn.execute("""CREATE TABLE IF NOT EXISTS planning_stage_records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id INTEGER NOT NULL,
                stage_no INTEGER NOT NULL CHECK(stage_no BETWEEN 1 AND 8),
                status TEXT NOT NULL DEFAULT 'شروع‌نشده',
                notes TEXT NOT NULL DEFAULT '',
                updated_by TEXT NOT NULL DEFAULT '',
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(project_id, stage_no),
                FOREIGN KEY(project_id) REFERENCES projects(id) ON DELETE CASCADE
            )""")
            conn.execute("""CREATE TABLE IF NOT EXISTS planning_stage_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id INTEGER NOT NULL,
                stage_no INTEGER NOT NULL,
                old_status TEXT,
                new_status TEXT NOT NULL,
                old_notes TEXT NOT NULL DEFAULT '',
                new_notes TEXT NOT NULL DEFAULT '',
                actor TEXT NOT NULL DEFAULT '',
                changed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(project_id) REFERENCES projects(id) ON DELETE CASCADE
            )""")
            conn.execute("""CREATE TABLE IF NOT EXISTS planning_stage_workpapers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id INTEGER NOT NULL,
                stage_no INTEGER NOT NULL CHECK(stage_no BETWEEN 1 AND 8),
                section_key TEXT NOT NULL,
                payload_json TEXT NOT NULL DEFAULT '{}',
                updated_by TEXT NOT NULL DEFAULT '',
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(project_id, stage_no, section_key),
                FOREIGN KEY(project_id) REFERENCES projects(id) ON DELETE CASCADE
            )""")
            conn.execute("""CREATE TABLE IF NOT EXISTS planning_workpaper_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id INTEGER NOT NULL,
                stage_no INTEGER NOT NULL,
                section_key TEXT NOT NULL,
                old_payload_json TEXT NOT NULL DEFAULT '{}',
                new_payload_json TEXT NOT NULL,
                actor TEXT NOT NULL DEFAULT '',
                changed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(project_id) REFERENCES projects(id) ON DELETE CASCADE
            )""")
            # Stage 3 extends the existing materiality record used by misstatement
            # evaluation. Existing columns remain authoritative for downstream modules.
            conn.execute("""CREATE TABLE IF NOT EXISTS project_materiality (
                project_id INTEGER PRIMARY KEY, overall_materiality REAL NOT NULL DEFAULT 0,
                performance_materiality REAL NOT NULL DEFAULT 0, clearly_trivial REAL NOT NULL DEFAULT 0,
                basis TEXT NOT NULL DEFAULT '', updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""")
            conn.execute("""CREATE TABLE IF NOT EXISTS project_materiality_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT, project_id INTEGER NOT NULL,
                event_type TEXT NOT NULL, previous_values TEXT NOT NULL DEFAULT '',
                new_values TEXT NOT NULL DEFAULT '', actor_member_id INTEGER,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""")
            materiality_columns = {
                "basis_amount": "REAL", "overall_percentage": "REAL",
                "performance_percentage": "REAL", "trivial_percentage": "REAL",
                "currency_unit": "TEXT NOT NULL DEFAULT ''", "rationale": "TEXT NOT NULL DEFAULT ''",
                "specific_materialities_json": "TEXT NOT NULL DEFAULT '[]'",
                "prepared_by": "TEXT NOT NULL DEFAULT ''", "prepared_date": "TEXT NOT NULL DEFAULT ''",
                "reviewed_by": "TEXT NOT NULL DEFAULT ''", "review_note": "TEXT NOT NULL DEFAULT ''",
            }
            existing = {row[1] for row in conn.execute("PRAGMA table_info(project_materiality)").fetchall()}
            for column, definition in materiality_columns.items():
                if column not in existing:
                    conn.execute(f"ALTER TABLE project_materiality ADD COLUMN {column} {definition}")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_planning_stage_history_project ON planning_stage_history(project_id, stage_no, id)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_planning_workpaper_history ON planning_workpaper_history(project_id, stage_no, section_key, id)")
            conn.execute("""CREATE TRIGGER IF NOT EXISTS trg_planning_workpaper_history_no_update
                BEFORE UPDATE ON planning_workpaper_history BEGIN
                SELECT RAISE(ABORT, 'planning workpaper history is append-only'); END""")
            conn.execute("""CREATE TRIGGER IF NOT EXISTS trg_planning_workpaper_history_no_delete
                BEFORE DELETE ON planning_workpaper_history BEGIN
                SELECT RAISE(ABORT, 'planning workpaper history is append-only'); END""")
            conn.execute("""CREATE TRIGGER IF NOT EXISTS trg_planning_stage_history_no_update
                BEFORE UPDATE ON planning_stage_history BEGIN
                SELECT RAISE(ABORT, 'planning stage history is append-only'); END""")
            conn.execute("""CREATE TRIGGER IF NOT EXISTS trg_planning_stage_history_no_delete
                BEFORE DELETE ON planning_stage_history BEGIN
                SELECT RAISE(ABORT, 'planning stage history is append-only'); END""")

    def list_stages(self, project_id):
        if not project_id:
            return []
        with connect(self.db_path) as conn:
            rows = conn.execute(
                "SELECT stage_no,status,notes,updated_by,updated_at FROM planning_stage_records WHERE project_id=?",
                (int(project_id),),
            ).fetchall()
        saved = {row[0]: row[1:] for row in rows}
        result = []
        for number, title, description in PLANNING_STAGES:
            status, notes, updated_by, updated_at = saved.get(number, ("شروع‌نشده", "", "", ""))
            result.append({"stage_no": number, "title": title, "description": description,
                           "status": status, "notes": notes, "updated_by": updated_by, "updated_at": updated_at})
        return result

    def save_stage(self, project_id, stage_no, status, notes="", actor=""):
        if not project_id:
            raise ValueError("ابتدا پرونده جاری را انتخاب کنید.")
        stage_no = int(stage_no)
        if stage_no not in range(1, 9):
            raise ValueError("مرحله برنامه‌ریزی معتبر نیست.")
        if status not in STATUSES:
            raise ValueError("وضعیت انتخاب‌شده معتبر نیست.")
        notes = str(notes or "").strip()
        actor = str(actor or "").strip()
        now = datetime.now().isoformat(timespec="seconds")
        with connect(self.db_path) as conn:
            old = conn.execute(
                "SELECT status,notes FROM planning_stage_records WHERE project_id=? AND stage_no=?",
                (int(project_id), stage_no),
            ).fetchone()
            old_status, old_notes = old if old else (None, "")
            conn.execute("""INSERT INTO planning_stage_records
                (project_id,stage_no,status,notes,updated_by,updated_at) VALUES(?,?,?,?,?,?)
                ON CONFLICT(project_id,stage_no) DO UPDATE SET status=excluded.status,
                notes=excluded.notes,updated_by=excluded.updated_by,updated_at=excluded.updated_at""",
                (int(project_id), stage_no, status, notes, actor, now))
            if old_status != status or old_notes != notes:
                conn.execute("""INSERT INTO planning_stage_history
                    (project_id,stage_no,old_status,new_status,old_notes,new_notes,actor)
                    VALUES(?,?,?,?,?,?,?)""",
                    (int(project_id), stage_no, old_status, status, old_notes, notes, actor))
        return self.list_stages(project_id)[stage_no - 1]

    def save_workpaper(self, project_id, stage_no, section_key, payload, actor=""):
        """Persist structured user-entered planning data and append an immutable revision."""
        if not project_id:
            raise ValueError("ابتدا پرونده جاری را انتخاب کنید.")
        stage_no = int(stage_no)
        allowed = {key for key, _title, _fields in STAGE_WORKPAPER_SECTIONS.get(stage_no, ())}
        if section_key not in allowed:
            raise ValueError("بخش کاربرگ برای این مرحله معتبر نیست.")
        if not isinstance(payload, dict):
            raise ValueError("اطلاعات کاربرگ باید به‌صورت مجموعه فیلدها ارسال شود.")
        clean = {str(k): str(v or "").strip() for k, v in payload.items()}
        allowed_fields = {field[0] for _key, _title, fields in STAGE_WORKPAPER_SECTIONS[stage_no] if _key == section_key for field in fields}
        if set(clean) - allowed_fields:
            raise ValueError("یک یا چند فیلد ناشناخته در اطلاعات ارسالی وجود دارد.")
        serialized = json.dumps(clean, ensure_ascii=False, sort_keys=True)
        now = datetime.now().isoformat(timespec="seconds")
        with connect(self.db_path) as conn:
            row = conn.execute("SELECT payload_json FROM planning_stage_workpapers WHERE project_id=? AND stage_no=? AND section_key=?",
                               (int(project_id), stage_no, section_key)).fetchone()
            old_payload = row[0] if row else "{}"
            if old_payload != serialized:
                conn.execute("""INSERT INTO planning_stage_workpapers
                    (project_id,stage_no,section_key,payload_json,updated_by,updated_at) VALUES(?,?,?,?,?,?)
                    ON CONFLICT(project_id,stage_no,section_key) DO UPDATE SET
                    payload_json=excluded.payload_json,updated_by=excluded.updated_by,updated_at=excluded.updated_at""",
                    (int(project_id), stage_no, section_key, serialized, str(actor or "").strip(), now))
                conn.execute("""INSERT INTO planning_workpaper_history
                    (project_id,stage_no,section_key,old_payload_json,new_payload_json,actor)
                    VALUES(?,?,?,?,?,?)""",
                    (int(project_id), stage_no, section_key, old_payload, serialized, str(actor or "").strip()))
        return self.get_workpaper(project_id, stage_no, section_key)

    def get_workpaper(self, project_id, stage_no, section_key):
        if not project_id:
            return {"payload": {}, "updated_by": "", "updated_at": ""}
        with connect(self.db_path) as conn:
            row = conn.execute("SELECT payload_json,updated_by,updated_at FROM planning_stage_workpapers WHERE project_id=? AND stage_no=? AND section_key=?",
                               (int(project_id), int(stage_no), str(section_key))).fetchone()
        if not row:
            return {"payload": {}, "updated_by": "", "updated_at": ""}
        try:
            payload = json.loads(row[0] or "{}")
        except (TypeError, json.JSONDecodeError):
            payload = {}
        return {"payload": payload, "updated_by": row[1], "updated_at": row[2]}

    def workpaper_history(self, project_id, stage_no, section_key):
        with connect(self.db_path) as conn:
            rows = conn.execute("""SELECT old_payload_json,new_payload_json,actor,changed_at
                FROM planning_workpaper_history WHERE project_id=? AND stage_no=? AND section_key=? ORDER BY id DESC""",
                (int(project_id), int(stage_no), str(section_key))).fetchall()
        return [{"old_payload": json.loads(r[0] or "{}"), "new_payload": json.loads(r[1] or "{}"),
                 "actor": r[2], "changed_at": r[3]} for r in rows]

    @staticmethod
    def calculate_materiality(basis_amount, overall_percentage, performance_percentage, trivial_percentage):
        """Calculate suggested thresholds; percentages are auditor-selected, not standards-mandated."""
        def numeric(value):
            text = str(value).strip().translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789"))
            text = text.replace(",", "").replace("٬", "").replace("٫", ".").replace(" ", "")
            return float(text)
        try:
            amount = numeric(basis_amount)
            overall_pct = numeric(overall_percentage)
            performance_pct = numeric(performance_percentage)
            trivial_pct = numeric(trivial_percentage)
        except (TypeError, ValueError):
            raise ValueError("مبلغ مبنا و درصدها باید عددی باشند.")
        if amount <= 0:
            raise ValueError("مبلغ مبنای انتخاب‌شده باید بزرگ‌تر از صفر باشد.")
        if not (0 < overall_pct <= 100 and 0 < performance_pct <= 100 and 0 < trivial_pct <= 100):
            raise ValueError("درصدها باید بزرگ‌تر از صفر و حداکثر ۱۰۰ باشند.")
        overall = round(amount * overall_pct / 100, 2)
        performance = round(overall * performance_pct / 100, 2)
        trivial = round(overall * trivial_pct / 100, 2)
        if performance > overall:
            raise ValueError("درصد اهمیت عملکردی نباید باعث شود مبلغ آن از اهمیت کلی بیشتر شود.")
        if trivial > performance:
            raise ValueError("حد اقلام ناچیز نباید از اهمیت عملکردی بیشتر باشد.")
        return {"basis_amount": amount, "overall_percentage": overall_pct,
                "performance_percentage": performance_pct, "trivial_percentage": trivial_pct,
                "overall_materiality": overall, "performance_materiality": performance,
                "clearly_trivial": trivial}

    def save_materiality(self, project_id, values, actor=""):
        if not project_id:
            raise ValueError("ابتدا پرونده جاری را انتخاب کنید.")
        if not isinstance(values, dict):
            raise ValueError("اطلاعات اهمیت معتبر نیست.")
        calculated = self.calculate_materiality(values.get("basis_amount"), values.get("overall_percentage"),
                                                values.get("performance_percentage"), values.get("trivial_percentage"))
        basis = str(values.get("basis") or "").strip()
        if basis not in ("سود قبل از مالیات", "درآمد عملیاتی", "جمع دارایی‌ها", "حقوق مالکانه", "سایر"):
            raise ValueError("مبنای اهمیت را از فهرست معتبر انتخاب کنید.")
        rationale = str(values.get("rationale") or "").strip()
        if not rationale:
            raise ValueError("توجیه انتخاب مبنا و درصدها الزامی است.")
        specific = values.get("specific_materialities", [])
        if isinstance(specific, str):
            specific = [line.strip() for line in specific.splitlines() if line.strip()]
        if not isinstance(specific, list):
            raise ValueError("اهمیت‌های اختصاصی باید به‌صورت فهرست ثبت شوند.")
        specific_clean = []
        for item in specific:
            if isinstance(item, dict):
                label = str(item.get("item") or "").strip()
                try: amount = float(item.get("amount"))
                except (TypeError, ValueError): raise ValueError("مبلغ اهمیت اختصاصی معتبر نیست.")
                reason = str(item.get("reason") or "").strip()
                if not label or amount <= 0: raise ValueError("عنوان و مبلغ مثبت برای اهمیت اختصاصی الزامی است.")
                specific_clean.append({"item": label, "amount": round(amount, 2), "reason": reason})
            else:
                specific_clean.append({"item": str(item), "amount": None, "reason": ""})
        import json
        payload = {**calculated, "basis": basis, "currency_unit": str(values.get("currency_unit") or "").strip(),
                   "rationale": rationale, "specific_materialities": specific_clean,
                   "prepared_by": str(values.get("prepared_by") or actor or "").strip(),
                   "prepared_date": str(values.get("prepared_date") or "").strip(),
                   "reviewed_by": str(values.get("reviewed_by") or "").strip(),
                   "review_note": str(values.get("review_note") or "").strip()}
        payload["actor"] = str(actor or "").strip()
        serialized = json.dumps(payload, ensure_ascii=False, sort_keys=True)
        with connect(self.db_path) as conn:
            if not conn.execute("SELECT 1 FROM projects WHERE id=?", (int(project_id),)).fetchone():
                raise ValueError("پرونده حسابرسی پیدا نشد.")
            cursor = conn.execute("SELECT * FROM project_materiality WHERE project_id=?", (int(project_id),))
            row = cursor.fetchone()
            previous = dict(zip([column[0] for column in cursor.description], row)) if row else {}
            conn.execute("""INSERT INTO project_materiality
                (project_id,overall_materiality,performance_materiality,clearly_trivial,basis,
                 basis_amount,overall_percentage,performance_percentage,trivial_percentage,currency_unit,
                 rationale,specific_materialities_json,prepared_by,prepared_date,reviewed_by,review_note,updated_at)
                VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,CURRENT_TIMESTAMP)
                ON CONFLICT(project_id) DO UPDATE SET overall_materiality=excluded.overall_materiality,
                 performance_materiality=excluded.performance_materiality,clearly_trivial=excluded.clearly_trivial,
                 basis=excluded.basis,basis_amount=excluded.basis_amount,overall_percentage=excluded.overall_percentage,
                 performance_percentage=excluded.performance_percentage,trivial_percentage=excluded.trivial_percentage,
                 currency_unit=excluded.currency_unit,rationale=excluded.rationale,
                 specific_materialities_json=excluded.specific_materialities_json,prepared_by=excluded.prepared_by,
                 prepared_date=excluded.prepared_date,reviewed_by=excluded.reviewed_by,review_note=excluded.review_note,
                 updated_at=CURRENT_TIMESTAMP""",
                (int(project_id), calculated["overall_materiality"], calculated["performance_materiality"],
                 calculated["clearly_trivial"], basis, calculated["basis_amount"], calculated["overall_percentage"],
                 calculated["performance_percentage"], calculated["trivial_percentage"], payload["currency_unit"],
                 rationale, json.dumps(specific_clean, ensure_ascii=False), payload["prepared_by"], payload["prepared_date"],
                 payload["reviewed_by"], payload["review_note"]))
            conn.execute("INSERT INTO project_materiality_history(project_id,event_type,previous_values,new_values,actor_member_id) VALUES(?,?,?,?,NULL)",
                         (int(project_id), "UPDATED" if previous else "CREATED",
                          json.dumps(previous, ensure_ascii=False, default=str), serialized))
            if previous:
                changed = any(
                    str(previous.get(key) or "") != str(new_value)
                    for key, new_value in (
                        ("overall_materiality", calculated["overall_materiality"]),
                        ("performance_materiality", calculated["performance_materiality"]),
                        ("clearly_trivial", calculated["clearly_trivial"]),
                        ("basis", basis),
                        ("specific_materialities_json", json.dumps(specific_clean, ensure_ascii=False)),
                    )
                )
                if changed:
                    # A changed materiality can affect risk evaluation and procedure extent.
                    # Preserve prior approvals but flag downstream planning stages for reassessment.
                    for affected_stage in (4, 7):
                        prior = conn.execute(
                            "SELECT status,notes FROM planning_stage_records WHERE project_id=? AND stage_no=?",
                            (int(project_id), affected_stage),
                        ).fetchone()
                        if prior and prior[0] in ("آماده بازبینی", "تأییدشده"):
                            conn.execute("UPDATE planning_stage_records SET status='نیازمند اصلاح',updated_by=?,updated_at=CURRENT_TIMESTAMP WHERE project_id=? AND stage_no=?",
                                         (str(actor or "").strip(), int(project_id), affected_stage))
                            conn.execute("INSERT INTO planning_stage_history(project_id,stage_no,old_status,new_status,old_notes,new_notes,actor) VALUES(?,?,?,?,?,?,?)",
                                         (int(project_id), affected_stage, prior[0], "نیازمند اصلاح", prior[1] or "", prior[1] or "",
                                          str(actor or "").strip()))
        return self.get_materiality(project_id)

    def get_materiality(self, project_id):
        if not project_id:
            return {}
        import json
        with connect(self.db_path) as conn:
            cursor = conn.execute("SELECT * FROM project_materiality WHERE project_id=?", (int(project_id),))
            row = cursor.fetchone()
            columns = [column[0] for column in cursor.description] if cursor.description else []
        if not row:
            return {}
        result = dict(zip(columns, row))
        try: result["specific_materialities"] = json.loads(result.pop("specific_materialities_json", "[]") or "[]")
        except (TypeError, ValueError): result["specific_materialities"] = []
        return result

    def materiality_history(self, project_id):
        import json
        with connect(self.db_path) as conn:
            rows = conn.execute("SELECT event_type,previous_values,new_values,created_at FROM project_materiality_history WHERE project_id=? ORDER BY id DESC", (int(project_id),)).fetchall()
        result = []
        for row in rows:
            try: previous = json.loads(row[1] or "{}")
            except (TypeError, ValueError): previous = {}
            raw = row[2] or "{}"
            try: new = json.loads(raw)
            except (TypeError, ValueError): new = {"snapshot": raw}
            result.append({"event_type": row[0], "previous_values": previous, "new_values": new, "created_at": row[3]})
        return result

    def stage_history(self, project_id, stage_no=None):
        sql = "SELECT stage_no,old_status,new_status,old_notes,new_notes,actor,changed_at FROM planning_stage_history WHERE project_id=?"
        args = [int(project_id)]
        if stage_no is not None:
            sql += " AND stage_no=?"
            args.append(int(stage_no))
        sql += " ORDER BY id DESC"
        with connect(self.db_path) as conn:
            rows = conn.execute(sql, args).fetchall()
        return [dict(zip(("stage_no", "old_status", "new_status", "old_notes", "new_notes", "actor", "changed_at"), row)) for row in rows]
