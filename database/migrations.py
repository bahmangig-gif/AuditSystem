
"""Safe, non-destructive database migrations."""

from database.connection import connect
from config.settings import DATABASE_PATH
from database.schema import initialize


PROJECT_COLUMNS = {
    "audit_type": "TEXT NOT NULL DEFAULT 'مستقل'",
    "manager": "TEXT NOT NULL DEFAULT ''",
    "start_date": "TEXT NOT NULL DEFAULT ''",
    "end_date": "TEXT NOT NULL DEFAULT ''",
    "status": "TEXT NOT NULL DEFAULT 'جدید'",
    "description": "TEXT NOT NULL DEFAULT ''",
    "updated_at": "TEXT",
}

WORKPAPER_COLUMNS = {
    "assigned_member_id": "INTEGER",
    "reviewer_member_id": "INTEGER",
    "approved_by_member_id": "INTEGER",
    "reviewed_at": "TEXT",
    "approved_at": "TEXT",
    "template_code": "TEXT",
    "domain": "TEXT NOT NULL DEFAULT ''",
    "test_type": "TEXT NOT NULL DEFAULT ''",
    "assertions_json": "TEXT NOT NULL DEFAULT '[]'",
    "sampling_json": "TEXT NOT NULL DEFAULT '{}'",
    "evidence_notes": "TEXT NOT NULL DEFAULT ''",
    "management_response": "TEXT NOT NULL DEFAULT ''",
    "preparer": "TEXT NOT NULL DEFAULT ''",
    "reviewer": "TEXT NOT NULL DEFAULT ''",
    "conclusion": "TEXT NOT NULL DEFAULT ''",
}

FINDING_COLUMNS = {
    "risk_id": "INTEGER",
}


def add_missing_columns(conn, table_name, columns):
    existing = {
        row[1]
        for row in conn.execute(
            f"PRAGMA table_info({table_name})"
        ).fetchall()
    }

    for column, definition in columns.items():
        if column not in existing:
            conn.execute(
                f"ALTER TABLE {table_name} "
                f"ADD COLUMN {column} {definition}"
            )


def migrate_projects(conn):
    add_missing_columns(conn, "projects", PROJECT_COLUMNS)

    conn.execute("""
        UPDATE projects
        SET updated_at = COALESCE(updated_at, created_at)
        WHERE updated_at IS NULL
    """)


def migrate_workpapers(conn):
    add_missing_columns(conn, "workpapers", WORKPAPER_COLUMNS)


def migrate_findings(conn):
    """Add direct risk linkage while preserving legacy workpaper links."""
    add_missing_columns(conn, "findings", FINDING_COLUMNS)
    conn.execute("""
        UPDATE findings
        SET risk_id = (
            SELECT w.risk_id FROM workpapers w
            WHERE w.id = findings.workpaper_id
              AND w.project_id = findings.project_id
        )
        WHERE risk_id IS NULL AND workpaper_id IS NOT NULL
    """)
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_findings_project_risk "
        "ON findings(project_id, risk_id)"
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_findings_project_workpaper "
        "ON findings(project_id, workpaper_id)"
    )
    conn.execute("""
        CREATE TABLE IF NOT EXISTS finding_evidence (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id INTEGER NOT NULL,
            finding_id INTEGER NOT NULL,
            file_path TEXT NOT NULL,
            description TEXT NOT NULL DEFAULT '',
            added_by_member_id INTEGER,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_finding_evidence_finding "
        "ON finding_evidence(project_id, finding_id)"
    )


def create_team_tables(conn):
    conn.execute("""
        CREATE TABLE IF NOT EXISTS team_members (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id INTEGER NOT NULL,
            full_name TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'حسابرس',
            phone TEXT NOT NULL DEFAULT '',
            email TEXT NOT NULL DEFAULT '',
            is_active INTEGER NOT NULL DEFAULT 1,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    conn.execute("""
        CREATE INDEX IF NOT EXISTS
        idx_team_members_project
        ON team_members(project_id)
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS workpaper_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id INTEGER NOT NULL,
            workpaper_id INTEGER NOT NULL,
            action TEXT NOT NULL,
            previous_status TEXT,
            new_status TEXT,
            actor_member_id INTEGER,
            notes TEXT NOT NULL DEFAULT '',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    conn.execute("""
        CREATE INDEX IF NOT EXISTS
        idx_workpaper_history_workpaper
        ON workpaper_history(workpaper_id)
    """)



def create_team_communication_tables(conn):
    """Create append-only, project-scoped workpaper communication records."""
    conn.execute("""
        CREATE TABLE IF NOT EXISTS team_communications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id INTEGER NOT NULL,
            workpaper_id INTEGER NOT NULL,
            event_type TEXT NOT NULL,
            author_member_id INTEGER NOT NULL,
            recipient_member_id INTEGER,
            body TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_team_communications_inbox ON team_communications(project_id, recipient_member_id, id)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_team_communications_thread ON team_communications(project_id, workpaper_id, id)")
    conn.execute("CREATE TRIGGER IF NOT EXISTS team_communications_no_update BEFORE UPDATE ON team_communications BEGIN SELECT RAISE(ABORT, 'team communications are append-only'); END")
    conn.execute("CREATE TRIGGER IF NOT EXISTS team_communications_no_delete BEFORE DELETE ON team_communications BEGIN SELECT RAISE(ABORT, 'team communications are append-only'); END")


AUDIT_TEST_COLUMNS = {
    "workpaper_id": "INTEGER",
    "finding_id": "INTEGER",
    "submitted_by_member_id": "INTEGER",
    "submitted_at": "TEXT",
    "supervisor_decision": "TEXT",
    "supervisor_member_id": "INTEGER",
    "supervisor_reviewed_at": "TEXT",
    "supervisor_comment": "TEXT",
    "manager_member_id": "INTEGER",
    "manager_approved_at": "TEXT",
    "manager_comment": "TEXT",
    "template_id": "TEXT NOT NULL DEFAULT ''",
    "template_objective": "TEXT NOT NULL DEFAULT ''",
    "template_assertions": "TEXT NOT NULL DEFAULT '[]'",
    "expected_evidence": "TEXT NOT NULL DEFAULT ''",
}

SAMPLE_COLUMNS = {
    "document_ref": "TEXT NOT NULL DEFAULT ''",
    "description": "TEXT NOT NULL DEFAULT ''",
    "amount": "REAL",
    "misstatement_amount": "REAL",
    "exception_description": "TEXT NOT NULL DEFAULT ''",
    "evidence_path": "TEXT NOT NULL DEFAULT ''",
    "tested_by_member_id": "INTEGER",
    "tested_at": "TEXT",
}

def create_audit_test_tables(conn):
    """Create audit-test tables and safely upgrade older installations."""
    conn.execute("""
        CREATE TABLE IF NOT EXISTS audit_programs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id INTEGER NOT NULL, title TEXT NOT NULL,
            audit_area TEXT NOT NULL DEFAULT '', objective TEXT NOT NULL DEFAULT '',
            risk_id INTEGER, workpaper_id INTEGER, assigned_member_id INTEGER,
            start_date TEXT NOT NULL DEFAULT '', due_date TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'برنامه‌ریزی‌شده',
            notes TEXT NOT NULL DEFAULT '', created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS audit_tests (
            id INTEGER PRIMARY KEY AUTOINCREMENT, project_id INTEGER NOT NULL,
            program_id INTEGER NOT NULL, title TEXT NOT NULL,
            test_type TEXT NOT NULL DEFAULT 'ماهوی', procedure TEXT NOT NULL DEFAULT '',
            population_description TEXT NOT NULL DEFAULT '',
            population_size INTEGER NOT NULL DEFAULT 0, sample_size INTEGER NOT NULL DEFAULT 0,
            sampling_method TEXT NOT NULL DEFAULT 'تصادفی ساده', random_seed INTEGER,
            assigned_member_id INTEGER, status TEXT NOT NULL DEFAULT 'جدید',
            conclusion TEXT NOT NULL DEFAULT '', created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT, workpaper_id INTEGER, finding_id INTEGER,
            submitted_by_member_id INTEGER, submitted_at TEXT, supervisor_decision TEXT,
            supervisor_member_id INTEGER, supervisor_reviewed_at TEXT,
            supervisor_comment TEXT, manager_member_id INTEGER,
            manager_approved_at TEXT, manager_comment TEXT
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS audit_test_samples (
            id INTEGER PRIMARY KEY AUTOINCREMENT, project_id INTEGER NOT NULL,
            test_id INTEGER NOT NULL, sample_no INTEGER NOT NULL, population_row INTEGER,
            document_ref TEXT NOT NULL DEFAULT '', description TEXT NOT NULL DEFAULT '',
            amount REAL, result TEXT NOT NULL DEFAULT 'رسیدگی‌نشده',
            exception_description TEXT NOT NULL DEFAULT '', evidence_path TEXT NOT NULL DEFAULT '',
            tested_by_member_id INTEGER, tested_at TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(test_id, sample_no)
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS audit_test_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT, project_id INTEGER NOT NULL,
            test_id INTEGER NOT NULL, sample_id INTEGER, action TEXT NOT NULL,
            details TEXT NOT NULL DEFAULT '', actor_member_id INTEGER,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)
    add_missing_columns(conn, "audit_tests", AUDIT_TEST_COLUMNS)
    add_missing_columns(conn, "audit_test_samples", SAMPLE_COLUMNS)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_audit_programs_project ON audit_programs(project_id)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_audit_tests_program ON audit_tests(program_id)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_audit_samples_test ON audit_test_samples(test_id)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_audit_history_test ON audit_test_history(test_id)")
    conn.execute("""
        CREATE TABLE IF NOT EXISTS audit_sample_findings (
            id INTEGER PRIMARY KEY AUTOINCREMENT, project_id INTEGER NOT NULL,
            test_id INTEGER NOT NULL, sample_id INTEGER NOT NULL, finding_id INTEGER NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP, UNIQUE(sample_id, finding_id)
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_audit_sample_findings_test ON audit_sample_findings(test_id)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_audit_sample_findings_finding ON audit_sample_findings(finding_id)")



PROJECT_ARCHIVE_COLUMNS = {
    "archived_at": "TEXT",
    "archive_reason": "TEXT NOT NULL DEFAULT ''",
    "archived_by_member_id": "INTEGER",
    "archived_previous_status": "TEXT NOT NULL DEFAULT ''",
}


def migrate_project_archive(conn):
    """Add reversible, auditable soft-archive support for audit projects."""
    add_missing_columns(conn, "projects", PROJECT_ARCHIVE_COLUMNS)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS project_archive_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id INTEGER NOT NULL,
            event_type TEXT NOT NULL CHECK(event_type IN ('ARCHIVE', 'RESTORE')),
            reason TEXT NOT NULL DEFAULT '',
            actor_member_id INTEGER,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_project_archive_history_project "
        "ON project_archive_history(project_id, id)"
    )
    # Backward compatibility: projects already marked as archived are retained
    # and receive archive metadata without changing their status.
    conn.execute("""
        UPDATE projects
        SET archived_at = COALESCE(archived_at, updated_at, created_at),
            archived_previous_status = CASE
                WHEN archived_previous_status = '' THEN 'تکمیل‌شده'
                ELSE archived_previous_status END,
            archive_reason = CASE
                WHEN archive_reason = '' THEN 'بایگانی‌شده در نسخه پیشین سامانه'
                ELSE archive_reason END
        WHERE status = 'بایگانی' AND archived_at IS NULL
    """)
    conn.execute("""
        INSERT INTO project_archive_history (project_id, event_type, reason, created_at)
        SELECT p.id, 'ARCHIVE', p.archive_reason, p.archived_at
        FROM projects p
        WHERE p.archived_at IS NOT NULL
          AND NOT EXISTS (
              SELECT 1 FROM project_archive_history h
              WHERE h.project_id = p.id AND h.event_type = 'ARCHIVE'
          )
    """)
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_projects_archived_at "
        "ON projects(archived_at, id)"
    )

def migrate_document_repository(conn):
    """Create shared project-scoped document and request tables safely."""
    conn.execute("""CREATE TABLE IF NOT EXISTS engagement_documents (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        project_id INTEGER NOT NULL,
        title TEXT NOT NULL,
        category TEXT NOT NULL DEFAULT 'عمومی',
        file_path TEXT NOT NULL,
        file_name TEXT NOT NULL DEFAULT '',
        size_bytes INTEGER NOT NULL DEFAULT 0,
        sha256 TEXT NOT NULL DEFAULT '',
        description TEXT NOT NULL DEFAULT '',
        uploaded_by_member_id INTEGER,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        archived_at TEXT,
        archive_reason TEXT NOT NULL DEFAULT '',
        archived_by_member_id INTEGER
    )""")
    conn.execute("""CREATE TABLE IF NOT EXISTS document_links (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        project_id INTEGER NOT NULL,
        document_id INTEGER NOT NULL,
        relation_type TEXT NOT NULL,
        relation_id INTEGER NOT NULL,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        UNIQUE(project_id, document_id, relation_type, relation_id)
    )""")
    conn.execute("""CREATE TABLE IF NOT EXISTS document_history (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        project_id INTEGER NOT NULL,
        document_id INTEGER NOT NULL,
        event_type TEXT NOT NULL,
        details TEXT NOT NULL DEFAULT '',
        actor_member_id INTEGER,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    )""")
    conn.execute("""CREATE TABLE IF NOT EXISTS document_requests (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        project_id INTEGER NOT NULL,
        title TEXT NOT NULL,
        description TEXT NOT NULL DEFAULT '',
        requested_from TEXT NOT NULL DEFAULT '',
        assigned_member_id INTEGER,
        due_date TEXT NOT NULL DEFAULT '',
        priority TEXT NOT NULL DEFAULT 'عادی',
        status TEXT NOT NULL DEFAULT 'جدید',
        created_by_member_id INTEGER,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT,
        completed_at TEXT,
        archived_at TEXT,
        archive_reason TEXT NOT NULL DEFAULT '',
        archived_by_member_id INTEGER
    )""")
    conn.execute("""CREATE TABLE IF NOT EXISTS document_request_history (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        project_id INTEGER NOT NULL,
        request_id INTEGER NOT NULL,
        event_type TEXT NOT NULL,
        old_status TEXT,
        new_status TEXT,
        actor_member_id INTEGER,
        details TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    )""")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_engagement_documents_project ON engagement_documents(project_id, archived_at, id)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_document_links_target ON document_links(project_id, relation_type, relation_id)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_document_requests_project ON document_requests(project_id, archived_at, status)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_document_request_history ON document_request_history(project_id, request_id, id)")



def migrate_misstatement_evaluation(conn):
    """Add project materiality settings and auditable misstatement register."""
    conn.execute("""CREATE TABLE IF NOT EXISTS project_materiality (
        project_id INTEGER PRIMARY KEY, overall_materiality REAL NOT NULL,
        performance_materiality REAL NOT NULL, clearly_trivial REAL NOT NULL,
        basis TEXT NOT NULL DEFAULT '', updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    )""")
    conn.execute("""CREATE TABLE IF NOT EXISTS project_materiality_history (
        id INTEGER PRIMARY KEY AUTOINCREMENT, project_id INTEGER NOT NULL,
        event_type TEXT NOT NULL, previous_values TEXT NOT NULL DEFAULT '',
        new_values TEXT NOT NULL DEFAULT '', actor_member_id INTEGER,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    )""")
    conn.execute("""CREATE TABLE IF NOT EXISTS audit_misstatements (
        id INTEGER PRIMARY KEY AUTOINCREMENT, project_id INTEGER NOT NULL,
        title TEXT NOT NULL, misstatement_type TEXT NOT NULL,
        account_name TEXT NOT NULL DEFAULT '', description TEXT NOT NULL DEFAULT '',
        source TEXT NOT NULL DEFAULT '', amount REAL NOT NULL DEFAULT 0,
        status TEXT NOT NULL DEFAULT 'اصلاح‌نشده', finding_id INTEGER,
        workpaper_id INTEGER, audit_test_id INTEGER, tax_effect REAL,
        created_by_member_id INTEGER, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT, archived_at TEXT, archive_reason TEXT NOT NULL DEFAULT '',
        archived_by_member_id INTEGER
    )""")
    conn.execute("""CREATE TABLE IF NOT EXISTS misstatement_history (
        id INTEGER PRIMARY KEY AUTOINCREMENT, project_id INTEGER NOT NULL,
        misstatement_id INTEGER NOT NULL, event_type TEXT NOT NULL,
        old_status TEXT, new_status TEXT, details TEXT NOT NULL DEFAULT '',
        actor_member_id INTEGER, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    )""")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_materiality_history_project ON project_materiality_history(project_id, id)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_misstatements_project ON audit_misstatements(project_id, archived_at, status)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_misstatement_history ON misstatement_history(project_id, misstatement_id, id)")


def migrate_approval_workflow(conn):
    """Create version-bound, append-only multi-stage approval records."""
    conn.execute("""CREATE TABLE IF NOT EXISTS approval_requests (
        id INTEGER PRIMARY KEY AUTOINCREMENT, project_id INTEGER NOT NULL,
        entity_type TEXT NOT NULL, entity_id INTEGER NOT NULL,
        snapshot_hash TEXT NOT NULL, submitted_by_member_id INTEGER NOT NULL,
        supervisor_member_id INTEGER NOT NULL, manager_member_id INTEGER NOT NULL,
        quality_member_id INTEGER NOT NULL, current_stage TEXT NOT NULL,
        status TEXT NOT NULL, submitted_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        completed_at TEXT, archived_at TEXT,
        UNIQUE(project_id, entity_type, entity_id)
    )""")
    conn.execute("""CREATE TABLE IF NOT EXISTS approval_history (
        id INTEGER PRIMARY KEY AUTOINCREMENT, project_id INTEGER NOT NULL,
        request_id INTEGER NOT NULL, event_type TEXT NOT NULL, stage TEXT NOT NULL,
        actor_member_id INTEGER NOT NULL, actor_role TEXT NOT NULL,
        comment TEXT NOT NULL DEFAULT '', snapshot_hash TEXT NOT NULL,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    )""")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_approval_requests_project ON approval_requests(project_id, status, id)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_approval_history_request ON approval_history(project_id, request_id, id)")
    conn.execute("CREATE TRIGGER IF NOT EXISTS approval_history_no_update BEFORE UPDATE ON approval_history BEGIN SELECT RAISE(ABORT, 'approval history is append-only'); END")
    conn.execute("CREATE TRIGGER IF NOT EXISTS approval_history_no_delete BEFORE DELETE ON approval_history BEGIN SELECT RAISE(ABORT, 'approval history is append-only'); END")



def migrate_internal_control_engine(conn):
    """Add internal-control records while extending the shared findings model."""
    add_missing_columns(conn, "findings", {
        "finding_type": "TEXT NOT NULL DEFAULT 'عمومی'",
        "condition_text": "TEXT NOT NULL DEFAULT ''",
        "criteria_text": "TEXT NOT NULL DEFAULT ''",
        "cause_text": "TEXT NOT NULL DEFAULT ''",
        "effect_text": "TEXT NOT NULL DEFAULT ''",
        "likelihood": "INTEGER NOT NULL DEFAULT 3",
        "impact": "INTEGER NOT NULL DEFAULT 3",
        "control_id": "INTEGER",
    })
    conn.execute("""CREATE TABLE IF NOT EXISTS internal_controls (
        id INTEGER PRIMARY KEY AUTOINCREMENT, project_id INTEGER NOT NULL,
        title TEXT NOT NULL, objective TEXT NOT NULL DEFAULT '', risk_id INTEGER,
        owner TEXT NOT NULL DEFAULT '', frequency TEXT NOT NULL DEFAULT '',
        control_type TEXT NOT NULL, method TEXT NOT NULL, criteria TEXT NOT NULL DEFAULT '',
        archived_at TEXT, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_internal_controls_project ON internal_controls(project_id,archived_at,id)")
    conn.execute("""CREATE TABLE IF NOT EXISTS control_tests (
        id INTEGER PRIMARY KEY AUTOINCREMENT, project_id INTEGER NOT NULL, control_id INTEGER NOT NULL,
        test_stage TEXT NOT NULL, result TEXT NOT NULL, sample_size INTEGER NOT NULL DEFAULT 0,
        exceptions INTEGER NOT NULL DEFAULT 0, evidence TEXT NOT NULL DEFAULT '', tester TEXT NOT NULL DEFAULT '',
        notes TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_control_tests_project_control ON control_tests(project_id,control_id,id)")
    conn.execute("""CREATE TABLE IF NOT EXISTS corrective_actions (
        id INTEGER PRIMARY KEY AUTOINCREMENT, project_id INTEGER NOT NULL, finding_id INTEGER NOT NULL,
        title TEXT NOT NULL, owner TEXT NOT NULL, due_date TEXT NOT NULL, milestones TEXT NOT NULL DEFAULT '',
        status TEXT NOT NULL DEFAULT 'باز', progress_note TEXT NOT NULL DEFAULT '',
        closure_evidence TEXT NOT NULL DEFAULT '', followup_result TEXT NOT NULL DEFAULT '',
        updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_corrective_actions_project_finding ON corrective_actions(project_id,finding_id,id)")
    conn.execute("CREATE VIEW IF NOT EXISTS internal_control_findings AS SELECT * FROM findings WHERE finding_type='کنترل داخلی'")
    conn.execute("""CREATE TABLE IF NOT EXISTS internal_control_history (
        id INTEGER PRIMARY KEY AUTOINCREMENT, project_id INTEGER NOT NULL, entity_type TEXT NOT NULL,
        entity_id INTEGER NOT NULL, event_type TEXT NOT NULL, detail TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_internal_control_history_entity ON internal_control_history(project_id,entity_type,entity_id,id)")
    conn.execute("CREATE TRIGGER IF NOT EXISTS internal_control_history_no_update BEFORE UPDATE ON internal_control_history BEGIN SELECT RAISE(ABORT,'internal control history is append-only'); END")
    conn.execute("CREATE TRIGGER IF NOT EXISTS internal_control_history_no_delete BEFORE DELETE ON internal_control_history BEGIN SELECT RAISE(ABORT,'internal control history is append-only'); END")


def migrate_coso_framework(conn):
    """Install COSO's five components and 17 principles, plus project-scoped mappings."""
    conn.execute("""CREATE TABLE IF NOT EXISTS coso_principles (
        code TEXT PRIMARY KEY, component_no INTEGER NOT NULL, component TEXT NOT NULL,
        principle_no INTEGER NOT NULL, title TEXT NOT NULL, description TEXT NOT NULL DEFAULT '')""")
    principles = [
        ("P01",1,"محیط کنترلی",1,"تعهد به درستکاری و ارزش‌های اخلاقی"),("P02",1,"محیط کنترلی",2,"اعمال مسئولیت نظارتی"),("P03",1,"محیط کنترلی",3,"تعیین ساختار، اختیار و مسئولیت"),("P04",1,"محیط کنترلی",4,"تعهد به شایستگی"),("P05",1,"محیط کنترلی",5,"پاسخگویی نسبت به مسئولیت‌ها"),
        ("P06",2,"ارزیابی ریسک",6,"تعیین اهداف روشن"),("P07",2,"ارزیابی ریسک",7,"شناسایی و تحلیل ریسک"),("P08",2,"ارزیابی ریسک",8,"ارزیابی ریسک تقلب"),("P09",2,"ارزیابی ریسک",9,"شناسایی و ارزیابی تغییرات مهم"),
        ("P10",3,"فعالیت‌های کنترلی",10,"انتخاب و توسعه فعالیت‌های کنترلی"),("P11",3,"فعالیت‌های کنترلی",11,"کنترل‌های عمومی فناوری"),("P12",3,"فعالیت‌های کنترلی",12,"استقرار کنترل از طریق سیاست‌ها و رویه‌ها"),
        ("P13",4,"اطلاعات و ارتباطات",13,"استفاده از اطلاعات مرتبط و باکیفیت"),("P14",4,"اطلاعات و ارتباطات",14,"ارتباطات داخلی"),("P15",4,"اطلاعات و ارتباطات",15,"ارتباطات با طرف‌های برون‌سازمانی"),
        ("P16",5,"فعالیت‌های نظارتی",16,"ارزیابی‌های مستمر و مستقل"),("P17",5,"فعالیت‌های نظارتی",17,"ارزیابی و گزارش نارسایی‌ها")]
    conn.executemany("INSERT OR IGNORE INTO coso_principles(code,component_no,component,principle_no,title) VALUES(?,?,?,?,?)", principles)
    conn.execute("""CREATE TABLE IF NOT EXISTS coso_control_mappings (
        id INTEGER PRIMARY KEY AUTOINCREMENT, project_id INTEGER NOT NULL, control_id INTEGER NOT NULL,
        principle_code TEXT NOT NULL, risk_id INTEGER, rationale TEXT NOT NULL DEFAULT '',
        updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        UNIQUE(project_id,control_id,principle_code))""")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_coso_mapping_project_principle ON coso_control_mappings(project_id,principle_code)")
    conn.execute("""CREATE TABLE IF NOT EXISTS coso_principle_assessments (
        id INTEGER PRIMARY KEY AUTOINCREMENT, project_id INTEGER NOT NULL, principle_code TEXT NOT NULL,
        rating INTEGER NOT NULL CHECK(rating BETWEEN 1 AND 5), evidence TEXT NOT NULL,
        conclusion TEXT NOT NULL DEFAULT '', assessor TEXT NOT NULL DEFAULT '',
        assessed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, UNIQUE(project_id,principle_code))""")
    conn.execute("""CREATE TABLE IF NOT EXISTS coso_history (
        id INTEGER PRIMARY KEY AUTOINCREMENT, project_id INTEGER NOT NULL, entity_type TEXT NOT NULL,
        entity_id INTEGER NOT NULL, event_type TEXT NOT NULL, detail TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_coso_history_entity ON coso_history(project_id,entity_type,entity_id,id)")
    conn.execute("CREATE TRIGGER IF NOT EXISTS coso_history_no_update BEFORE UPDATE ON coso_history BEGIN SELECT RAISE(ABORT,'COSO history is append-only'); END")
    conn.execute("CREATE TRIGGER IF NOT EXISTS coso_history_no_delete BEFORE DELETE ON coso_history BEGIN SELECT RAISE(ABORT,'COSO history is append-only'); END")
    conn.execute("""CREATE TABLE IF NOT EXISTS coso_checklist_questions (
        id INTEGER PRIMARY KEY AUTOINCREMENT, principle_code TEXT NOT NULL,
        question_no INTEGER NOT NULL, question_text TEXT NOT NULL,
        guidance TEXT NOT NULL DEFAULT '', expected_evidence TEXT NOT NULL DEFAULT '',
        UNIQUE(principle_code,question_no))""")
    conn.execute("""CREATE TABLE IF NOT EXISTS coso_checklist_responses (
        id INTEGER PRIMARY KEY AUTOINCREMENT, project_id INTEGER NOT NULL,
        question_id INTEGER NOT NULL, answer TEXT NOT NULL DEFAULT 'پاسخ‌داده‌نشده'
            CHECK(answer IN ('بله','خیر','تاحدی','قابل‌اعمال نیست','پاسخ‌داده‌نشده')),
        explanation TEXT NOT NULL DEFAULT '', evidence_ref TEXT NOT NULL DEFAULT '',
        weakness TEXT NOT NULL DEFAULT '', corrective_action TEXT NOT NULL DEFAULT '',
        owner TEXT NOT NULL DEFAULT '', due_date TEXT NOT NULL DEFAULT '',
        assessor TEXT NOT NULL DEFAULT '', updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        UNIQUE(project_id,question_id))""")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_coso_checklist_project ON coso_checklist_responses(project_id,question_id)")
    conn.execute("""CREATE TABLE IF NOT EXISTS coso_checklist_history (
        id INTEGER PRIMARY KEY AUTOINCREMENT, project_id INTEGER NOT NULL,
        question_id INTEGER NOT NULL, response_id INTEGER, event_type TEXT NOT NULL,
        detail TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_coso_checklist_history ON coso_checklist_history(project_id,question_id,id)")
    conn.execute("CREATE TRIGGER IF NOT EXISTS coso_checklist_history_no_update BEFORE UPDATE ON coso_checklist_history BEGIN SELECT RAISE(ABORT,'COSO checklist history is append-only'); END")
    conn.execute("CREATE TRIGGER IF NOT EXISTS coso_checklist_history_no_delete BEFORE DELETE ON coso_checklist_history BEGIN SELECT RAISE(ABORT,'COSO checklist history is append-only'); END")
    # Five practical, evidence-oriented assessment prompts for each of the 17 principles.
    checklist = {
      'P01': ['مدیریت ارشد الگوی رفتاری روشن و قابل مشاهده‌ای از درستکاری و اخلاق حرفه‌ای ارائه می‌کند؟','آیین‌نامه اخلاقی و تعارض منافع تدوین، ابلاغ و به کارکنان آموزش داده شده است؟','سازوکار محرمانه و قابل اتکایی برای گزارش تخلف و حمایت از گزارش‌دهنده وجود دارد؟','موارد نقض اخلاقی به‌موقع بررسی و اقدامات انضباطی متناسب و مستند اعمال می‌شود؟','رعایت ارزش‌های اخلاقی به‌طور دوره‌ای ارزیابی و نتایج آن به ارکان نظارتی گزارش می‌شود؟'],
      'P02': ['هیئت‌مدیره یا رکن نظارتی مستقل، مسئولیت نظارت بر طراحی و عملکرد کنترل داخلی را پذیرفته است؟','ترکیب اعضا از تخصص و استقلال کافی برای نظارت برخوردار است؟','جلسات نظارتی منظم برگزار و صورت‌جلسات و تصمیم‌ها مستند می‌شوند؟','گزارش‌های ریسک، تخلف، کنترل داخلی و حسابرسی به‌موقع به رکن نظارتی می‌رسد؟','پیگیری اجرای مصوبات و رفع نواقص تا حصول نتیجه انجام می‌شود؟'],
      'P03': ['ساختار سازمانی متناسب با اهداف و ریسک‌های شرکت طراحی و تصویب شده است؟','حدود اختیار، مسئولیت و خطوط گزارش‌دهی واحدها و اشخاص روشن و مستند است؟','تفکیک وظایف ناسازگار در فرایندهای حساس رعایت می‌شود؟','تغییرات ساختار و اختیارات با ارزیابی آثار کنترلی تصویب و ابلاغ می‌شود؟','ساختار واقعی فعالیت‌ها با ساختار مصوب تطبیق داده و انحراف‌ها اصلاح می‌شوند؟'],
      'P04': ['شایستگی‌های لازم برای نقش‌های کلیدی و حساس تعریف شده‌اند؟','فرایند جذب، انتصاب و ارتقای کارکنان بر مبنای صلاحیت و تجربه مرتبط انجام می‌شود؟','نیازهای آموزشی کارکنان در حوزه کنترل داخلی و وظایف تخصصی شناسایی می‌شود؟','آموزش‌ها و ارزیابی اثربخشی آن‌ها مستند و قابل ردیابی است؟','برای کمبود مهارت یا وابستگی به افراد کلیدی برنامه جانشین‌پروری وجود دارد؟'],
      'P05': ['انتظارات عملکردی و مسئولیت هر فرد در قبال کنترل‌های داخلی ابلاغ شده است؟','شاخص‌های ارزیابی عملکرد، رعایت کنترل‌ها و کیفیت انجام وظایف را نیز پوشش می‌دهند؟','عملکرد مسئولان کنترل به‌صورت دوره‌ای ارزیابی و مستند می‌شود؟','برای عدم انجام مسئولیت‌ها یا دور زدن کنترل‌ها پاسخگویی متناسب اعمال می‌شود؟','پاداش‌ها و مشوق‌ها رفتار پرریسک یا گزارشگری نادرست را ترغیب نمی‌کنند؟'],
      'P06': ['اهداف عملیاتی، گزارشگری و رعایت قوانین به‌صورت روشن و قابل سنجش تعیین شده‌اند؟','اهداف در سطوح شرکت، واحدها و فرایندها با یکدیگر همسو هستند؟','اهداف گزارشگری مالی و غیرمالی از نظر دقت، زمان‌بندی و قابلیت اتکا مشخص‌اند؟','ریسک‌های دستیابی به اهداف در زمان تعیین اهداف مورد توجه قرار می‌گیرند؟','اهداف و شاخص‌ها به مسئولان مربوط ابلاغ و در صورت تغییر شرایط بازنگری می‌شوند؟'],
      'P07': ['فرایند رسمی و مستندی برای شناسایی ریسک در سطح شرکت و فرایندها وجود دارد؟','ریسک‌ها با توجه به احتمال وقوع و آثار مالی، عملیاتی و قانونی تحلیل می‌شوند؟','ریسک ذاتی و ریسک باقیمانده از یکدیگر تفکیک و مستند می‌شوند؟','مالک ریسک، پاسخ ریسک و کنترل‌های مرتبط برای ریسک‌های مهم تعیین شده‌اند؟','فهرست ریسک‌ها با تغییرات فعالیت و نتایج پایش به‌روزرسانی می‌شود؟'],
      'P08': ['سناریوهای تقلب متناسب با فعالیت، دارایی‌ها و فرایندهای شرکت شناسایی شده‌اند؟','ریسک دستکاری گزارشگری، سوءاستفاده از دارایی و فساد بررسی می‌شود؟','عوامل فشار، فرصت و توجیه تقلب در ارزیابی ریسک لحاظ می‌شوند؟','کنترل‌های پیشگیرانه و کشف‌کننده تقلب و مسیر گزارش موارد مشکوک تعریف شده‌اند؟','نشانه‌ها و ادعاهای تقلب بررسی، مستند و به مرجع مناسب ارجاع می‌شوند؟'],
      'P09': ['فرایندی برای شناسایی تغییرات داخلی و بیرونی اثرگذار بر کنترل داخلی وجود دارد؟','تغییرات فناوری، قوانین، مدیران، مدل کسب‌وکار و ساختار ارزیابی می‌شوند؟','پیش از اجرای تغییرات بااهمیت، آثار آن‌ها بر ریسک و کنترل بررسی می‌شود؟','کنترل‌ها و مستندات پس از تغییرات مهم به‌روزرسانی می‌شوند؟','مسئول پایش تغییرات و گزارش پیامدهای آن مشخص است؟'],
      'P10': ['کنترل‌ها بر مبنای ریسک‌های ارزیابی‌شده و سطح قابل قبول ریسک انتخاب شده‌اند؟','ترکیبی متناسب از کنترل‌های پیشگیرانه، کشف‌کننده و اصلاحی طراحی شده است؟','کنترل‌های کلیدی، مالک، تناوب، شواهد اجرا و معیار موفقیت مشخص دارند؟','کنترل‌های جبرانی در موارد محدودیت تفکیک وظایف طراحی و مستند شده‌اند؟','طراحی کنترل‌ها از نظر تناسب هزینه، پوشش ریسک و امکان اجرا بازبینی می‌شود؟'],
      'P11': ['دسترسی کاربران به سامانه‌ها بر اساس نقش و اصل حداقل دسترسی تخصیص می‌یابد؟','ایجاد، تغییر و لغو دسترسی‌ها تأیید و به‌موقع انجام می‌شود؟','تغییرات برنامه‌ها، تنظیمات و زیرساخت فناوری کنترل و ثبت می‌شوند؟','پشتیبان‌گیری، بازیابی، تداوم کسب‌وکار و امنیت اطلاعات آزمون می‌شوند؟','گزارش رخدادهای فناوری و دسترسی‌های ممتاز به‌صورت دوره‌ای بازبینی می‌شود؟'],
      'P12': ['سیاست‌ها و رویه‌های کنترل داخلی برای فرایندهای کلیدی تدوین و تصویب شده‌اند؟','مسئول اجرا، زمان اجرا و شواهد مورد انتظار هر رویه مشخص است؟','رویه‌ها به کارکنان مرتبط ابلاغ و دسترسی به نسخه معتبر فراهم شده است؟','اجرای واقعی رویه‌ها با نمونه‌گیری یا نظارت بررسی می‌شود؟','عدم رعایت رویه‌ها ثبت، تحلیل و با اقدام اصلاحی پیگیری می‌شود؟'],
      'P13': ['اطلاعات موردنیاز برای اجرای کنترل‌ها از منابع معتبر و به‌موقع تهیه می‌شود؟','کامل بودن، صحت، اعتبار، دسترس‌پذیری و محرمانگی اطلاعات ارزیابی می‌شود؟','منابع داده و مالک اطلاعات برای گزارش‌های کلیدی مشخص هستند؟','کنترل‌های ورود، پردازش، انتقال و گزارش‌گیری داده‌ها برقرارند؟','کیفیت اطلاعات مورد استفاده مدیریت و حسابرسان به‌صورت دوره‌ای ارزیابی می‌شود؟'],
      'P14': ['مسیرهای ارتباطی رسمی برای انتقال مسئولیت‌ها و انتظارات کنترل داخلی وجود دارد؟','کارکنان می‌دانند تخلف، نقص کنترل یا ریسک جدید را چگونه گزارش کنند؟','اطلاعات مرتبط با تغییر سیاست‌ها و رویه‌ها به‌موقع به افراد ذی‌ربط می‌رسد؟','ارتباط میان واحدها برای کنترل فرایندهای بین‌بخشی برقرار و مستند است؟','اثربخشی ارتباطات داخلی و رفع موانع گزارش‌دهی ارزیابی می‌شود؟'],
      'P15': ['الزامات ارتباط با سهامداران، نهادهای ناظر، حسابرسان و سایر ذی‌نفعان مشخص است؟','اطلاعات برون‌سازمانی کامل، دقیق، مجاز و در موعد مقرر منتشر می‌شود؟','کانال دریافت شکایت، گزارش تخلف و بازخورد طرف‌های بیرونی وجود دارد؟','محدودیت‌های محرمانگی و مجوز انتشار اطلاعات رعایت می‌شوند؟','بازخوردهای بیرونی تحلیل و در صورت لزوم به اصلاح کنترل‌ها منجر می‌شوند؟'],
      'P16': ['ارزیابی‌های مستمر در جریان عملیات برای بررسی عملکرد کنترل‌ها انجام می‌شود؟','ارزیابی‌های مستقل با دامنه، تناوب و صلاحیت مناسب برنامه‌ریزی می‌شوند؟','روش‌ها و معیارهای ارزیابی کنترل‌ها مستند و قابل تکرار هستند؟','نتایج ارزیابی‌ها با شواهد کافی پشتیبانی و به مسئولان ذی‌ربط گزارش می‌شوند؟','دامنه و تناوب پایش با سطح ریسک و تغییرات محیط کنترل متناسب است؟'],
      'P17': ['نواقص کنترل داخلی بر اساس معیار مشخص شناسایی و طبقه‌بندی می‌شوند؟','شدت، علت ریشه‌ای، آثار و دامنه انتشار هر نقص ارزیابی می‌شود؟','نواقص مهم بدون تأخیر به مدیریت ارشد و رکن نظارتی گزارش می‌شوند؟','برای هر نقص، مسئول، مهلت و اقدام اصلاحی قابل سنجش تعیین می‌شود؟','اجرای اقدام اصلاحی با شواهد و آزمون پیگیری تأیید و وضعیت نقص به‌روز می‌شود؟']
    }
    guidance = 'پاسخ را بر اساس شواهد قابل اتکا ثبت کنید؛ در صورت پاسخ «قابل‌اعمال نیست» توجیه مستند ارائه شود.'
    evidence = 'سیاست/دستورالعمل، صورت‌جلسه، گزارش، نمونه تراکنش، لاگ سامانه، مصاحبه یا مشاهده مستقیم حسب موضوع'
    for code, questions in checklist.items():
        for qno, question in enumerate(questions, 1):
            conn.execute("INSERT OR IGNORE INTO coso_checklist_questions(principle_code,question_no,question_text,guidance,expected_evidence) VALUES(?,?,?,?,?)", (code,qno,question,guidance,evidence))


def migrate_audit_checklists(conn):
    """Create tables for general & custom audit checklists scoped per project."""
    conn.execute("""CREATE TABLE IF NOT EXISTS audit_checklists (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        project_id INTEGER NOT NULL,
        code TEXT NOT NULL DEFAULT '',
        title TEXT NOT NULL,
        category TEXT NOT NULL DEFAULT 'عمومی',
        description TEXT NOT NULL DEFAULT '',
        status TEXT NOT NULL DEFAULT 'در حال تکمیل',
        created_by TEXT NOT NULL DEFAULT '',
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT DEFAULT CURRENT_TIMESTAMP
    )""")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_audit_checklists_project ON audit_checklists(project_id)")

    conn.execute("""CREATE TABLE IF NOT EXISTS audit_checklist_items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        checklist_id INTEGER NOT NULL,
        item_no INTEGER NOT NULL DEFAULT 1,
        question_text TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'انجام‌نشده',
        explanation TEXT NOT NULL DEFAULT '',
        evidence_ref TEXT NOT NULL DEFAULT '',
        owner TEXT NOT NULL DEFAULT '',
        due_date TEXT NOT NULL DEFAULT '',
        updated_at TEXT DEFAULT CURRENT_TIMESTAMP
    )""")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_audit_checklist_items_cid ON audit_checklist_items(checklist_id)")

    conn.execute("""CREATE TABLE IF NOT EXISTS audit_checklist_history (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        project_id INTEGER NOT NULL,
        checklist_id INTEGER NOT NULL,
        item_id INTEGER,
        action TEXT NOT NULL,
        details TEXT NOT NULL DEFAULT '',
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    )""")
    conn.execute("""CREATE TRIGGER IF NOT EXISTS trg_audit_checklist_history_no_update
        BEFORE UPDATE ON audit_checklist_history
        BEGIN SELECT RAISE(ABORT, 'audit_checklist_history is append-only'); END;""")
    conn.execute("""CREATE TRIGGER IF NOT EXISTS trg_audit_checklist_history_no_delete
        BEFORE DELETE ON audit_checklist_history
        BEGIN SELECT RAISE(ABORT, 'audit_checklist_history is append-only'); END;""")


def migrate_integrated_risk_engine(conn):
    """Add project-scoped structured risk assessments without rewriting legacy risks."""
    conn.execute("""CREATE TABLE IF NOT EXISTS risk_assessments (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        project_id INTEGER NOT NULL,
        risk_id INTEGER NOT NULL,
        inherent_likelihood INTEGER NOT NULL CHECK(inherent_likelihood BETWEEN 1 AND 5),
        inherent_impact INTEGER NOT NULL CHECK(inherent_impact BETWEEN 1 AND 5),
        inherent_score INTEGER NOT NULL CHECK(inherent_score BETWEEN 1 AND 25),
        residual_likelihood INTEGER NOT NULL CHECK(residual_likelihood BETWEEN 1 AND 5),
        residual_impact INTEGER NOT NULL CHECK(residual_impact BETWEEN 1 AND 5),
        residual_score INTEGER NOT NULL CHECK(residual_score BETWEEN 1 AND 25),
        control_summary TEXT NOT NULL DEFAULT '',
        rationale TEXT NOT NULL DEFAULT '',
        response_strategy TEXT NOT NULL DEFAULT 'کاهش',
        response_plan TEXT NOT NULL DEFAULT '',
        owner TEXT NOT NULL DEFAULT '',
        due_date TEXT NOT NULL DEFAULT '',
        assessor TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        UNIQUE(project_id, risk_id)
    )""")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_risk_assessments_project_score ON risk_assessments(project_id, residual_score DESC)")
    # Stage 4 planning fields are additive to preserve existing risk assessments.
    risk_columns = {
        "risk_level": "TEXT NOT NULL DEFAULT 'سطح ادعا'",
        "financial_statement_effect": "TEXT NOT NULL DEFAULT ''",
        "significant_risk": "INTEGER NOT NULL DEFAULT 0",
        "significant_risk_rationale": "TEXT NOT NULL DEFAULT ''",
    }
    existing_risk_columns = {row[1] for row in conn.execute("PRAGMA table_info(risk_assessments)").fetchall()}
    for column, definition in risk_columns.items():
        if column not in existing_risk_columns:
            conn.execute(f"ALTER TABLE risk_assessments ADD COLUMN {column} {definition}")

    conn.execute("""CREATE TABLE IF NOT EXISTS risk_account_mappings (
        id INTEGER PRIMARY KEY AUTOINCREMENT, project_id INTEGER NOT NULL, risk_id INTEGER NOT NULL,
        account_code TEXT NOT NULL DEFAULT '', account_name TEXT NOT NULL,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        UNIQUE(project_id, risk_id, account_code, account_name)
    )""")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_risk_account_mappings_project ON risk_account_mappings(project_id, risk_id)")
    conn.execute("""CREATE TABLE IF NOT EXISTS risk_assertion_mappings (
        id INTEGER PRIMARY KEY AUTOINCREMENT, project_id INTEGER NOT NULL, risk_id INTEGER NOT NULL,
        assertion TEXT NOT NULL, rationale TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        UNIQUE(project_id, risk_id, assertion)
    )""")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_risk_assertion_mappings_project ON risk_assertion_mappings(project_id, risk_id)")
    conn.execute("""CREATE TABLE IF NOT EXISTS integrated_risk_history (
        id INTEGER PRIMARY KEY AUTOINCREMENT, project_id INTEGER NOT NULL, risk_id INTEGER NOT NULL,
        event_type TEXT NOT NULL, detail TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    )""")
    conn.execute("""CREATE TRIGGER IF NOT EXISTS trg_integrated_risk_history_no_update
        BEFORE UPDATE ON integrated_risk_history BEGIN
        SELECT RAISE(ABORT, 'integrated_risk_history is append-only'); END""")
    conn.execute("""CREATE TRIGGER IF NOT EXISTS trg_integrated_risk_history_no_delete
        BEFORE DELETE ON integrated_risk_history BEGIN
        SELECT RAISE(ABORT, 'integrated_risk_history is append-only'); END""")


def _ensure_public_id_column(conn, table_name):
    """Add and backfill immutable public UUIDs without changing legacy primary keys."""
    existing = {row[1] for row in conn.execute(f"PRAGMA table_info({table_name})").fetchall()}
    if not existing:
        return
    if "public_id" not in existing:
        conn.execute(f"ALTER TABLE {table_name} ADD COLUMN public_id TEXT")
    rows = conn.execute(f"SELECT id, public_id FROM {table_name} WHERE public_id IS NULL OR TRIM(public_id) = ''").fetchall()
    import uuid
    for row_id, _ in rows:
        conn.execute(f"UPDATE {table_name} SET public_id = ? WHERE id = ?", (str(uuid.uuid4()), row_id))
    conn.execute(f"CREATE UNIQUE INDEX IF NOT EXISTS idx_{table_name}_public_id ON {table_name}(public_id)")


def migrate_stable_ids_and_relationship_bridges(conn):
    """Add stable public IDs and normalized many-to-many links, preserving legacy rows."""
    # Stable identifiers are additive; existing integer primary keys remain unchanged.
    for table in ("projects", "risks", "workpapers", "findings", "internal_controls",
                  "audit_programs", "audit_tests", "audit_test_samples"):
        _ensure_public_id_column(conn, table)

    # Normalized links replace the legacy single risk_id as the authoritative relationship.
    conn.execute("""CREATE TABLE IF NOT EXISTS control_risk_links (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        project_id INTEGER NOT NULL REFERENCES projects(id),
        control_id INTEGER NOT NULL REFERENCES internal_controls(id),
        risk_id INTEGER NOT NULL REFERENCES risks(id),
        relationship_type TEXT NOT NULL DEFAULT 'پوشش می‌دهد',
        rationale TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        UNIQUE(project_id, control_id, risk_id)
    )""")
    conn.execute("""CREATE TABLE IF NOT EXISTS program_risk_links (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        project_id INTEGER NOT NULL REFERENCES projects(id),
        program_id INTEGER NOT NULL REFERENCES audit_programs(id),
        risk_id INTEGER NOT NULL REFERENCES risks(id),
        relationship_type TEXT NOT NULL DEFAULT 'پاسخ می‌دهد',
        rationale TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        UNIQUE(project_id, program_id, risk_id)
    )""")
    conn.execute("""CREATE TABLE IF NOT EXISTS test_risk_links (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        project_id INTEGER NOT NULL REFERENCES projects(id),
        test_id INTEGER NOT NULL REFERENCES audit_tests(id),
        risk_id INTEGER NOT NULL REFERENCES risks(id),
        relationship_type TEXT NOT NULL DEFAULT 'آزمون می‌کند',
        rationale TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        UNIQUE(project_id, test_id, risk_id)
    )""")
    conn.execute("""CREATE TABLE IF NOT EXISTS test_control_links (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        project_id INTEGER NOT NULL REFERENCES projects(id),
        test_id INTEGER NOT NULL REFERENCES audit_tests(id),
        control_id INTEGER NOT NULL REFERENCES internal_controls(id),
        relationship_type TEXT NOT NULL DEFAULT 'آزمون اثربخشی',
        rationale TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        UNIQUE(project_id, test_id, control_id)
    )""")

    for table, left_col, right_table, right_col in (
        ("control_risk_links", "control_id", "internal_controls", "id"),
        ("control_risk_links", "risk_id", "risks", "id"),
        ("program_risk_links", "program_id", "audit_programs", "id"),
        ("program_risk_links", "risk_id", "risks", "id"),
        ("test_risk_links", "test_id", "audit_tests", "id"),
        ("test_risk_links", "risk_id", "risks", "id"),
        ("test_control_links", "test_id", "audit_tests", "id"),
        ("test_control_links", "control_id", "internal_controls", "id"),
    ):
        conn.execute(f"CREATE INDEX IF NOT EXISTS idx_{table}_{left_col} ON {table}({left_col})")

    # Project-scope guards prevent accidental cross-engagement links.
    scope_rules = (
        ("control_risk_links", "control_id", "internal_controls"),
        ("control_risk_links", "risk_id", "risks"),
        ("program_risk_links", "program_id", "audit_programs"),
        ("program_risk_links", "risk_id", "risks"),
        ("test_risk_links", "test_id", "audit_tests"),
        ("test_risk_links", "risk_id", "risks"),
        ("test_control_links", "test_id", "audit_tests"),
        ("test_control_links", "control_id", "internal_controls"),
    )
    for link_table, link_col, target_table in scope_rules:
        trigger_base = f"trg_{link_table}_{link_col}_project_scope"
        conn.execute(f"""CREATE TRIGGER IF NOT EXISTS {trigger_base}_insert
            BEFORE INSERT ON {link_table}
            WHEN NOT EXISTS (SELECT 1 FROM {target_table} t
                             WHERE t.id = NEW.{link_col} AND t.project_id = NEW.project_id)
            BEGIN SELECT RAISE(ABORT, 'cross-project relationship is not allowed'); END""")
        conn.execute(f"""CREATE TRIGGER IF NOT EXISTS {trigger_base}_update
            BEFORE UPDATE OF project_id, {link_col} ON {link_table}
            WHEN NOT EXISTS (SELECT 1 FROM {target_table} t
                             WHERE t.id = NEW.{link_col} AND t.project_id = NEW.project_id)
            BEGIN SELECT RAISE(ABORT, 'cross-project relationship is not allowed'); END""")

    # Backfill existing one-to-many links. INSERT OR IGNORE makes this migration repeatable.
    conn.execute("""INSERT OR IGNORE INTO control_risk_links(project_id, control_id, risk_id, rationale)
        SELECT c.project_id, c.id, c.risk_id, 'انتقال از ارتباط قدیمی internal_controls.risk_id'
        FROM internal_controls c JOIN risks r ON r.id = c.risk_id AND r.project_id = c.project_id
        WHERE c.risk_id IS NOT NULL""")
    conn.execute("""INSERT OR IGNORE INTO program_risk_links(project_id, program_id, risk_id, rationale)
        SELECT p.project_id, p.id, p.risk_id, 'انتقال از ارتباط قدیمی audit_programs.risk_id'
        FROM audit_programs p JOIN risks r ON r.id = p.risk_id AND r.project_id = p.project_id
        WHERE p.risk_id IS NOT NULL""")

    # Record migration completion and backfill counts for auditable rollout.
    conn.execute("""CREATE TABLE IF NOT EXISTS schema_migration_log (
        migration_key TEXT PRIMARY KEY, applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        details_json TEXT NOT NULL DEFAULT '{}'
    )""")
    import json
    counts = {
        "control_risk_links": conn.execute("SELECT COUNT(*) FROM control_risk_links").fetchone()[0],
        "program_risk_links": conn.execute("SELECT COUNT(*) FROM program_risk_links").fetchone()[0],
        "test_risk_links": conn.execute("SELECT COUNT(*) FROM test_risk_links").fetchone()[0],
        "test_control_links": conn.execute("SELECT COUNT(*) FROM test_control_links").fetchone()[0],
    }
    conn.execute("INSERT OR IGNORE INTO schema_migration_log(migration_key, details_json) VALUES(?, ?)",
                 ("stable_ids_relationship_bridges_v1", json.dumps(counts, ensure_ascii=False, sort_keys=True)))


def migrate_audit_entity_and_permanent_files(conn):
    """Create client-level audit entities and permanent files without guessing legacy ownership."""
    conn.execute("""CREATE TABLE IF NOT EXISTS audit_entities (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        public_id TEXT,
        legal_name TEXT NOT NULL,
        entity_code TEXT NOT NULL DEFAULT '',
        national_id TEXT NOT NULL DEFAULT '',
        entity_type TEXT NOT NULL DEFAULT '',
        industry TEXT NOT NULL DEFAULT '',
        address TEXT NOT NULL DEFAULT '',
        description TEXT NOT NULL DEFAULT '',
        status TEXT NOT NULL DEFAULT 'فعال',
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    )""")
    import uuid
    rows = conn.execute("SELECT id, public_id FROM audit_entities WHERE public_id IS NULL OR TRIM(public_id) = ''").fetchall()
    for entity_id, _ in rows:
        conn.execute("UPDATE audit_entities SET public_id = ? WHERE id = ?", (str(uuid.uuid4()), entity_id))
    conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_audit_entities_public_id ON audit_entities(public_id)")
    conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_audit_entities_national_id ON audit_entities(national_id) WHERE TRIM(national_id) <> ''")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_audit_entities_name ON audit_entities(legal_name)")

    project_columns = {row[1] for row in conn.execute("PRAGMA table_info(projects)").fetchall()}
    if "audit_entity_id" not in project_columns:
        conn.execute("ALTER TABLE projects ADD COLUMN audit_entity_id INTEGER REFERENCES audit_entities(id)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_projects_audit_entity ON projects(audit_entity_id, id)")

    conn.execute("""CREATE TABLE IF NOT EXISTS permanent_audit_files (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        public_id TEXT,
        audit_entity_id INTEGER NOT NULL REFERENCES audit_entities(id),
        file_code TEXT NOT NULL DEFAULT '',
        title TEXT NOT NULL DEFAULT 'پرونده دائمی',
        status TEXT NOT NULL DEFAULT 'فعال',
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        UNIQUE(audit_entity_id)
    )""")
    rows = conn.execute("SELECT id, public_id FROM permanent_audit_files WHERE public_id IS NULL OR TRIM(public_id) = ''").fetchall()
    for file_id, _ in rows:
        conn.execute("UPDATE permanent_audit_files SET public_id = ? WHERE id = ?", (str(uuid.uuid4()), file_id))
    conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_permanent_files_public_id ON permanent_audit_files(public_id)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_permanent_files_entity ON permanent_audit_files(audit_entity_id)")

    conn.execute("""CREATE TABLE IF NOT EXISTS audit_entity_history (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        audit_entity_id INTEGER NOT NULL REFERENCES audit_entities(id),
        event_type TEXT NOT NULL,
        details TEXT NOT NULL DEFAULT '',
        actor_member_id INTEGER,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    )""")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_audit_entity_history_entity ON audit_entity_history(audit_entity_id, id)")
    conn.execute("""CREATE TRIGGER IF NOT EXISTS trg_audit_entity_history_no_update
        BEFORE UPDATE ON audit_entity_history BEGIN
        SELECT RAISE(ABORT, 'audit_entity_history is append-only'); END""")
    conn.execute("""CREATE TRIGGER IF NOT EXISTS trg_audit_entity_history_no_delete
        BEFORE DELETE ON audit_entity_history BEGIN
        SELECT RAISE(ABORT, 'audit_entity_history is append-only'); END""")

    # Reject attaching a project to a nonexistent client entity.
    conn.execute("""CREATE TRIGGER IF NOT EXISTS trg_projects_entity_scope_insert
        BEFORE INSERT ON projects WHEN NEW.audit_entity_id IS NOT NULL
        AND NOT EXISTS (SELECT 1 FROM audit_entities e WHERE e.id = NEW.audit_entity_id)
        BEGIN SELECT RAISE(ABORT, 'audit entity does not exist'); END""")
    conn.execute("""CREATE TRIGGER IF NOT EXISTS trg_projects_entity_scope_update
        BEFORE UPDATE OF audit_entity_id ON projects WHEN NEW.audit_entity_id IS NOT NULL
        AND NOT EXISTS (SELECT 1 FROM audit_entities e WHERE e.id = NEW.audit_entity_id)
        BEGIN SELECT RAISE(ABORT, 'audit entity does not exist'); END""")

    conn.execute("""CREATE TABLE IF NOT EXISTS schema_migration_log (
        migration_key TEXT PRIMARY KEY, applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        details_json TEXT NOT NULL DEFAULT '{}'
    )""")
    import json
    counts = {
        "audit_entities": conn.execute("SELECT COUNT(*) FROM audit_entities").fetchone()[0],
        "permanent_audit_files": conn.execute("SELECT COUNT(*) FROM permanent_audit_files").fetchone()[0],
        "legacy_projects_left_unassigned": conn.execute("SELECT COUNT(*) FROM projects WHERE audit_entity_id IS NULL").fetchone()[0],
    }
    conn.execute("INSERT OR IGNORE INTO schema_migration_log(migration_key, details_json) VALUES(?, ?)",
                 ("audit_entity_permanent_file_v1", json.dumps(counts, ensure_ascii=False, sort_keys=True)))



def migrate_checklist_template_catalog(conn):
    """Create an independent, versioned catalog of audit checklist templates (Phase 133)."""
    conn.execute("""CREATE TABLE IF NOT EXISTS audit_checklist_templates (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        public_id TEXT NOT NULL UNIQUE,
        code TEXT NOT NULL UNIQUE,
        title TEXT NOT NULL,
        category TEXT NOT NULL DEFAULT 'عمومی',
        description TEXT NOT NULL DEFAULT '',
        is_active INTEGER NOT NULL DEFAULT 1 CHECK(is_active IN (0,1)),
        created_by TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    )""")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_checklist_templates_active_category ON audit_checklist_templates(is_active, category, title)")
    conn.execute("""CREATE TABLE IF NOT EXISTS audit_checklist_template_versions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        public_id TEXT NOT NULL UNIQUE,
        template_id INTEGER NOT NULL REFERENCES audit_checklist_templates(id) ON DELETE RESTRICT,
        version_no INTEGER NOT NULL CHECK(version_no > 0),
        status TEXT NOT NULL DEFAULT 'پیش‌نویس' CHECK(status IN ('پیش‌نویس','منتشرشده')),
        title TEXT NOT NULL,
        category TEXT NOT NULL DEFAULT 'عمومی',
        description TEXT NOT NULL DEFAULT '',
        allowed_scope TEXT NOT NULL DEFAULT 'both' CHECK(allowed_scope IN ('permanent','current','both')),
        created_by TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        published_at TEXT,
        UNIQUE(template_id, version_no)
    )""")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_checklist_template_versions ON audit_checklist_template_versions(template_id, version_no DESC)")
    conn.execute("""CREATE TABLE IF NOT EXISTS audit_checklist_template_items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        version_id INTEGER NOT NULL REFERENCES audit_checklist_template_versions(id) ON DELETE RESTRICT,
        item_no INTEGER NOT NULL CHECK(item_no > 0),
        question_text TEXT NOT NULL,
        is_required INTEGER NOT NULL DEFAULT 1 CHECK(is_required IN (0,1)),
        guidance TEXT NOT NULL DEFAULT '',
        UNIQUE(version_id, item_no)
    )""")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_checklist_template_items_version ON audit_checklist_template_items(version_id, item_no)")
    # Published versions are immutable snapshots. Draft versions remain editable.
    conn.execute("""CREATE TRIGGER IF NOT EXISTS trg_checklist_published_version_no_update
        BEFORE UPDATE ON audit_checklist_template_versions WHEN OLD.status='منتشرشده'
        BEGIN SELECT RAISE(ABORT, 'published checklist template versions are immutable'); END""")
    conn.execute("""CREATE TRIGGER IF NOT EXISTS trg_checklist_published_version_no_delete
        BEFORE DELETE ON audit_checklist_template_versions WHEN OLD.status='منتشرشده'
        BEGIN SELECT RAISE(ABORT, 'published checklist template versions cannot be deleted'); END""")
    for action in ('INSERT','UPDATE','DELETE'):
        ref = 'NEW.version_id' if action != 'DELETE' else 'OLD.version_id'
        conn.execute(f"""CREATE TRIGGER IF NOT EXISTS trg_checklist_published_item_no_{action.lower()}
            BEFORE {action} ON audit_checklist_template_items
            WHEN EXISTS (SELECT 1 FROM audit_checklist_template_versions v WHERE v.id={ref} AND v.status='منتشرشده')
            BEGIN SELECT RAISE(ABORT, 'items in published checklist template versions are immutable'); END""")
    conn.execute("""CREATE TABLE IF NOT EXISTS audit_checklist_template_history (
        id INTEGER PRIMARY KEY AUTOINCREMENT, template_id INTEGER NOT NULL REFERENCES audit_checklist_templates(id),
        version_id INTEGER REFERENCES audit_checklist_template_versions(id), action TEXT NOT NULL,
        details TEXT NOT NULL DEFAULT '', actor TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    )""")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_checklist_template_history ON audit_checklist_template_history(template_id, id)")
    conn.execute("""CREATE TRIGGER IF NOT EXISTS trg_checklist_template_history_no_update BEFORE UPDATE ON audit_checklist_template_history
        BEGIN SELECT RAISE(ABORT, 'audit_checklist_template_history is append-only'); END""")
    conn.execute("""CREATE TRIGGER IF NOT EXISTS trg_checklist_template_history_no_delete BEFORE DELETE ON audit_checklist_template_history
        BEGIN SELECT RAISE(ABORT, 'audit_checklist_template_history is append-only'); END""")



def migrate_checklist_instances(conn):
    """Create immutable template snapshots and execution instances for permanent/current files (Phase 134)."""
    conn.execute("""CREATE TABLE IF NOT EXISTS checklist_instances (
        id INTEGER PRIMARY KEY AUTOINCREMENT, public_id TEXT NOT NULL UNIQUE,
        template_version_id INTEGER NOT NULL REFERENCES audit_checklist_template_versions(id) ON DELETE RESTRICT,
        template_code TEXT NOT NULL, template_title TEXT NOT NULL, template_version_no INTEGER NOT NULL,
        scope TEXT NOT NULL CHECK(scope IN ('permanent','current')),
        audit_entity_id INTEGER REFERENCES audit_entities(id) ON DELETE RESTRICT,
        permanent_file_id INTEGER REFERENCES permanent_audit_files(id) ON DELETE RESTRICT,
        project_id INTEGER REFERENCES projects(id) ON DELETE RESTRICT,
        title TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'در حال اجرا'
            CHECK(status IN ('در حال اجرا','تکمیل‌شده','بسته‌شده')),
        created_by TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        CHECK((scope='permanent' AND permanent_file_id IS NOT NULL AND project_id IS NULL) OR
              (scope='current' AND project_id IS NOT NULL AND permanent_file_id IS NULL))
    )""")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_checklist_instances_permanent ON checklist_instances(permanent_file_id, created_at)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_checklist_instances_project ON checklist_instances(project_id, created_at)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_checklist_instances_entity ON checklist_instances(audit_entity_id, scope)")
    conn.execute("""CREATE TABLE IF NOT EXISTS checklist_instance_items (
        id INTEGER PRIMARY KEY AUTOINCREMENT, instance_id INTEGER NOT NULL REFERENCES checklist_instances(id) ON DELETE RESTRICT,
        source_item_no INTEGER NOT NULL, item_no INTEGER NOT NULL CHECK(item_no > 0), question_text TEXT NOT NULL,
        is_required INTEGER NOT NULL DEFAULT 1 CHECK(is_required IN (0,1)), guidance TEXT NOT NULL DEFAULT '',
        UNIQUE(instance_id,item_no)
    )""")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_checklist_instance_items_instance ON checklist_instance_items(instance_id,item_no)")
    conn.execute("""CREATE TABLE IF NOT EXISTS checklist_instance_responses (
        id INTEGER PRIMARY KEY AUTOINCREMENT, instance_item_id INTEGER NOT NULL UNIQUE REFERENCES checklist_instance_items(id) ON DELETE RESTRICT,
        response_status TEXT NOT NULL DEFAULT 'بدون پاسخ' CHECK(response_status IN ('بدون پاسخ','انجام‌شده','انجام‌نشده','تاحدی','موضوعیت ندارد')),
        explanation TEXT NOT NULL DEFAULT '', evidence_ref TEXT NOT NULL DEFAULT '', owner TEXT NOT NULL DEFAULT '',
        due_date TEXT NOT NULL DEFAULT '', updated_by TEXT NOT NULL DEFAULT '', updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    )""")
    conn.execute("""CREATE TABLE IF NOT EXISTS checklist_instance_history (
        id INTEGER PRIMARY KEY AUTOINCREMENT, instance_id INTEGER NOT NULL REFERENCES checklist_instances(id) ON DELETE RESTRICT,
        action TEXT NOT NULL, details TEXT NOT NULL DEFAULT '', actor TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    )""")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_checklist_instance_history ON checklist_instance_history(instance_id,id)")
    conn.execute("""CREATE TRIGGER IF NOT EXISTS trg_checklist_instance_scope_insert
        BEFORE INSERT ON checklist_instances BEGIN
          SELECT CASE WHEN NEW.scope='permanent' AND NOT EXISTS (SELECT 1 FROM permanent_audit_files p WHERE p.id=NEW.permanent_file_id)
            THEN RAISE(ABORT,'permanent audit file does not exist') END;
          SELECT CASE WHEN NEW.scope='current' AND NOT EXISTS (SELECT 1 FROM projects p WHERE p.id=NEW.project_id)
            THEN RAISE(ABORT,'current audit project does not exist') END;
          SELECT CASE WHEN NEW.scope='permanent' AND NEW.audit_entity_id IS NOT NULL AND
            NOT EXISTS (SELECT 1 FROM permanent_audit_files p WHERE p.id=NEW.permanent_file_id AND p.audit_entity_id=NEW.audit_entity_id)
            THEN RAISE(ABORT,'permanent file entity mismatch') END;
          SELECT CASE WHEN NEW.scope='current' AND NEW.audit_entity_id IS NOT NULL AND
            NOT EXISTS (SELECT 1 FROM projects p WHERE p.id=NEW.project_id AND (p.audit_entity_id IS NULL OR p.audit_entity_id=NEW.audit_entity_id))
            THEN RAISE(ABORT,'current project entity mismatch') END;
          SELECT CASE WHEN NOT EXISTS (SELECT 1 FROM audit_checklist_template_versions v JOIN audit_checklist_templates t ON t.id=v.template_id
            WHERE v.id=NEW.template_version_id AND v.status='منتشرشده' AND t.is_active=1
              AND (v.allowed_scope='both' OR v.allowed_scope=NEW.scope))
            THEN RAISE(ABORT,'published active template version with matching scope is required') END;
        END""")
    conn.execute("""CREATE TRIGGER IF NOT EXISTS trg_checklist_instance_identity_immutable
        BEFORE UPDATE OF template_version_id,template_code,template_title,template_version_no,scope,audit_entity_id,permanent_file_id,project_id
        ON checklist_instances BEGIN SELECT RAISE(ABORT,'checklist instance identity and target are immutable'); END""")
    for action in ('UPDATE','DELETE'):
        conn.execute(f"""CREATE TRIGGER IF NOT EXISTS trg_checklist_instance_item_no_{action.lower()}
            BEFORE {action} ON checklist_instance_items
            BEGIN SELECT RAISE(ABORT,'checklist execution item snapshots are immutable'); END""")
    conn.execute("""CREATE TRIGGER IF NOT EXISTS trg_checklist_instance_history_no_update BEFORE UPDATE ON checklist_instance_history
        BEGIN SELECT RAISE(ABORT,'checklist instance history is append-only'); END""")
    conn.execute("""CREATE TRIGGER IF NOT EXISTS trg_checklist_instance_history_no_delete BEFORE DELETE ON checklist_instance_history
        BEGIN SELECT RAISE(ABORT,'checklist instance history is append-only'); END""")
    conn.execute("INSERT OR IGNORE INTO schema_migration_log(migration_key,details_json) VALUES(?,?)",
                 ("checklist_execution_instances_v1", '{"scope":"permanent,current","snapshot":"immutable"}'))



def migrate_checklist_traceability(conn):
    """Add project-scoped traceability for checklist observations (Phase 135)."""
    conn.execute("""CREATE TABLE IF NOT EXISTS checklist_observations (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        public_id TEXT NOT NULL UNIQUE,
        instance_item_id INTEGER NOT NULL REFERENCES checklist_instance_items(id) ON DELETE RESTRICT,
        project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE RESTRICT,
        title TEXT NOT NULL, description TEXT NOT NULL DEFAULT '',
        observation_type TEXT NOT NULL DEFAULT 'مورد قابل پیگیری',
        severity TEXT NOT NULL DEFAULT 'متوسط' CHECK(severity IN ('کم','متوسط','زیاد','بحرانی')) ,
        status TEXT NOT NULL DEFAULT 'باز' CHECK(status IN ('باز','در حال بررسی','مرتبط نیست','ارجاع‌شده','بسته‌شده')),
        risk_id INTEGER REFERENCES risks(id) ON DELETE RESTRICT,
        control_id INTEGER REFERENCES internal_controls(id) ON DELETE RESTRICT,
        program_id INTEGER REFERENCES audit_programs(id) ON DELETE RESTRICT,
        test_id INTEGER REFERENCES audit_tests(id) ON DELETE RESTRICT,
        finding_id INTEGER REFERENCES findings(id) ON DELETE RESTRICT,
        created_by TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        CHECK(test_id IS NULL OR program_id IS NOT NULL)
    )""")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_checklist_observations_project ON checklist_observations(project_id,status,id)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_checklist_observations_item ON checklist_observations(instance_item_id,id)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_checklist_observations_risk ON checklist_observations(project_id,risk_id)")
    conn.execute("""CREATE TABLE IF NOT EXISTS checklist_observation_history (
        id INTEGER PRIMARY KEY AUTOINCREMENT, observation_id INTEGER NOT NULL REFERENCES checklist_observations(id) ON DELETE RESTRICT,
        action TEXT NOT NULL, details TEXT NOT NULL DEFAULT '', actor TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    )""")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_checklist_observation_history ON checklist_observation_history(observation_id,id)")
    conn.execute("""CREATE TRIGGER IF NOT EXISTS trg_checklist_observation_validate_insert
        BEFORE INSERT ON checklist_observations BEGIN
          SELECT CASE WHEN NOT EXISTS (SELECT 1 FROM checklist_instance_items x JOIN checklist_instances i ON i.id=x.instance_id
            WHERE x.id=NEW.instance_item_id AND i.scope='current' AND i.project_id=NEW.project_id)
            THEN RAISE(ABORT,'observation must belong to a current-file checklist item') END;
          SELECT CASE WHEN NEW.risk_id IS NOT NULL AND NOT EXISTS (SELECT 1 FROM risks WHERE id=NEW.risk_id AND project_id=NEW.project_id)
            THEN RAISE(ABORT,'observation risk project mismatch') END;
          SELECT CASE WHEN NEW.control_id IS NOT NULL AND NOT EXISTS (SELECT 1 FROM internal_controls WHERE id=NEW.control_id AND project_id=NEW.project_id)
            THEN RAISE(ABORT,'observation control project mismatch') END;
          SELECT CASE WHEN NEW.program_id IS NOT NULL AND NOT EXISTS (SELECT 1 FROM audit_programs WHERE id=NEW.program_id AND project_id=NEW.project_id)
            THEN RAISE(ABORT,'observation program project mismatch') END;
          SELECT CASE WHEN NEW.test_id IS NOT NULL AND NOT EXISTS (SELECT 1 FROM audit_tests WHERE id=NEW.test_id AND project_id=NEW.project_id AND program_id=NEW.program_id)
            THEN RAISE(ABORT,'observation test project/program mismatch') END;
          SELECT CASE WHEN NEW.finding_id IS NOT NULL AND NOT EXISTS (SELECT 1 FROM findings WHERE id=NEW.finding_id AND project_id=NEW.project_id)
            THEN RAISE(ABORT,'observation finding project mismatch') END;
        END""")
    conn.execute("""CREATE TRIGGER IF NOT EXISTS trg_checklist_observation_validate_update
        BEFORE UPDATE OF instance_item_id,project_id,risk_id,control_id,program_id,test_id,finding_id ON checklist_observations BEGIN
          SELECT CASE WHEN NOT EXISTS (SELECT 1 FROM checklist_instance_items x JOIN checklist_instances i ON i.id=x.instance_id
            WHERE x.id=NEW.instance_item_id AND i.scope='current' AND i.project_id=NEW.project_id)
            THEN RAISE(ABORT,'observation must belong to a current-file checklist item') END;
          SELECT CASE WHEN NEW.risk_id IS NOT NULL AND NOT EXISTS (SELECT 1 FROM risks WHERE id=NEW.risk_id AND project_id=NEW.project_id)
            THEN RAISE(ABORT,'observation risk project mismatch') END;
          SELECT CASE WHEN NEW.control_id IS NOT NULL AND NOT EXISTS (SELECT 1 FROM internal_controls WHERE id=NEW.control_id AND project_id=NEW.project_id)
            THEN RAISE(ABORT,'observation control project mismatch') END;
          SELECT CASE WHEN NEW.program_id IS NOT NULL AND NOT EXISTS (SELECT 1 FROM audit_programs WHERE id=NEW.program_id AND project_id=NEW.project_id)
            THEN RAISE(ABORT,'observation program project mismatch') END;
          SELECT CASE WHEN NEW.test_id IS NOT NULL AND NOT EXISTS (SELECT 1 FROM audit_tests WHERE id=NEW.test_id AND project_id=NEW.project_id AND program_id=NEW.program_id)
            THEN RAISE(ABORT,'observation test project/program mismatch') END;
          SELECT CASE WHEN NEW.finding_id IS NOT NULL AND NOT EXISTS (SELECT 1 FROM findings WHERE id=NEW.finding_id AND project_id=NEW.project_id)
            THEN RAISE(ABORT,'observation finding project mismatch') END;
        END""")
    conn.execute("""CREATE TRIGGER IF NOT EXISTS trg_checklist_observation_history_no_update BEFORE UPDATE ON checklist_observation_history
        BEGIN SELECT RAISE(ABORT,'checklist observation history is append-only'); END""")
    conn.execute("""CREATE TRIGGER IF NOT EXISTS trg_checklist_observation_history_no_delete BEFORE DELETE ON checklist_observation_history
        BEGIN SELECT RAISE(ABORT,'checklist observation history is append-only'); END""")
    conn.execute("INSERT OR IGNORE INTO schema_migration_log(migration_key,details_json) VALUES(?,?)",
                 ("checklist_observation_traceability_v1", '{"scope":"current","links":"risk,control,program,test,optional-finding"}'))


def migrate_independent_risk_catalog(conn):
    """Create reusable risk definitions and explicit project attachment links.

    Existing project-scoped risks and assessments are intentionally preserved;
    no legacy risk is silently promoted into the reusable catalog.
    """
    conn.execute("""CREATE TABLE IF NOT EXISTS risk_catalog (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        code TEXT NOT NULL DEFAULT '',
        title TEXT NOT NULL,
        description TEXT NOT NULL DEFAULT '',
        category TEXT NOT NULL DEFAULT 'عمومی',
        industry TEXT NOT NULL DEFAULT '',
        source_type TEXT NOT NULL DEFAULT 'استاندارد',
        active INTEGER NOT NULL DEFAULT 1 CHECK(active IN (0,1)),
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    )""")
    conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_risk_catalog_code ON risk_catalog(code) WHERE code <> ''")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_risk_catalog_active_category ON risk_catalog(active, category, industry)")
    conn.execute("""CREATE TABLE IF NOT EXISTS project_risk_catalog_links (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        project_id INTEGER NOT NULL REFERENCES projects(id),
        catalog_risk_id INTEGER NOT NULL REFERENCES risk_catalog(id),
        project_risk_id INTEGER NOT NULL REFERENCES risks(id),
        attached_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        attached_by TEXT NOT NULL DEFAULT '',
        UNIQUE(project_id, catalog_risk_id),
        UNIQUE(project_id, project_risk_id)
    )""")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_project_risk_catalog_project ON project_risk_catalog_links(project_id)")
    conn.execute("""CREATE TABLE IF NOT EXISTS risk_catalog_history (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        catalog_risk_id INTEGER NOT NULL REFERENCES risk_catalog(id),
        action TEXT NOT NULL, detail TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    )""")
    conn.execute("""CREATE TRIGGER IF NOT EXISTS trg_risk_catalog_history_no_update
        BEFORE UPDATE ON risk_catalog_history BEGIN
        SELECT RAISE(ABORT, 'risk_catalog_history is append-only'); END""")
    conn.execute("""CREATE TRIGGER IF NOT EXISTS trg_risk_catalog_history_no_delete
        BEFORE DELETE ON risk_catalog_history BEGIN
        SELECT RAISE(ABORT, 'risk_catalog_history is append-only'); END""")



def migrate_engagement_closure(conn):
    """Persist final engagement closure and controlled reopening history."""
    conn.execute("""CREATE TABLE IF NOT EXISTS engagement_closures (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        project_id INTEGER NOT NULL,
        report_path TEXT NOT NULL,
        closure_comment TEXT NOT NULL,
        closed_by_member_id INTEGER NOT NULL,
        previous_project_status TEXT NOT NULL DEFAULT '',
        status TEXT NOT NULL DEFAULT 'بسته',
        closed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        reopened_by_member_id INTEGER,
        reopened_at TEXT,
        reopen_reason TEXT NOT NULL DEFAULT ''
    )""")
    conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_engagement_closures_active ON engagement_closures(project_id) WHERE status='بسته'")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_engagement_closures_project ON engagement_closures(project_id,id)")
    conn.execute("""CREATE TABLE IF NOT EXISTS engagement_closure_history (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        project_id INTEGER NOT NULL,
        closure_id INTEGER NOT NULL,
        event_type TEXT NOT NULL,
        actor_member_id INTEGER NOT NULL,
        details TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    )""")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_engagement_closure_history ON engagement_closure_history(project_id,closure_id,id)")
    conn.execute("CREATE TRIGGER IF NOT EXISTS engagement_closure_history_no_update BEFORE UPDATE ON engagement_closure_history BEGIN SELECT RAISE(ABORT,'engagement closure history is append-only'); END")
    conn.execute("CREATE TRIGGER IF NOT EXISTS engagement_closure_history_no_delete BEFORE DELETE ON engagement_closure_history BEGIN SELECT RAISE(ABORT,'engagement closure history is append-only'); END")


def migrate_closed_project_write_guards(conn):
    """Block all direct writes to records belonging to a finally closed project.

    Project scope is resolved through project_id columns and foreign-key paths,
    so child tables without their own project_id are protected as well.
    """
    protected_exceptions = {"engagement_closures", "engagement_closure_history"}
    tables = [r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
    ).fetchall()]
    table_set = set(tables)
    columns = {
        table: {r[1] for r in conn.execute(f'PRAGMA table_info("{table}")').fetchall()}
        for table in tables
    }
    foreign_keys = {
        table: conn.execute(f'PRAGMA foreign_key_list("{table}")').fetchall()
        for table in tables
    }
    alias_counter = [0]

    def quote(identifier):
        return '"' + str(identifier).replace('"', '""') + '"'

    def closed_scope_expression(table, row_alias, visited=None):
        visited = set(visited or ())
        if table in visited:
            return None
        visited.add(table)
        if "project_id" in columns.get(table, set()):
            return (
                "EXISTS (SELECT 1 FROM engagement_closures ec "
                f"WHERE ec.project_id={row_alias}.project_id AND ec.status='بسته')"
            )
        alternatives = []
        for fk in foreign_keys.get(table, []):
            parent = fk[2]
            child_column = fk[3]
            parent_column = fk[4] or "id"
            if parent not in table_set or not child_column:
                continue
            alias_counter[0] += 1
            alias = f"scope_parent_{alias_counter[0]}"
            nested = closed_scope_expression(parent, alias, visited)
            if nested:
                alternatives.append(
                    f"EXISTS (SELECT 1 FROM {quote(parent)} {alias} "
                    f"WHERE {alias}.{quote(parent_column)}={row_alias}.{quote(child_column)} "
                    f"AND ({nested}))"
                )
        return " OR ".join(alternatives) if alternatives else None

    # The project row itself is protected while an active closure exists.
    conn.execute("DROP TRIGGER IF EXISTS trg_closed_project_no_update")
    conn.execute("DROP TRIGGER IF EXISTS trg_closed_project_no_delete")
    conn.execute("""CREATE TRIGGER trg_closed_project_no_update
        BEFORE UPDATE ON projects
        WHEN EXISTS (SELECT 1 FROM engagement_closures ec
                     WHERE ec.project_id=OLD.id AND ec.status='بسته')
        BEGIN SELECT RAISE(ABORT, 'AUDITPRO_PROJECT_CLOSED: پرونده بسته‌شده قابل تغییر نیست؛ ابتدا آن را رسماً بازگشایی کنید.'); END""")
    conn.execute("""CREATE TRIGGER trg_closed_project_no_delete
        BEFORE DELETE ON projects
        WHEN EXISTS (SELECT 1 FROM engagement_closures ec
                     WHERE ec.project_id=OLD.id AND ec.status='بسته')
        BEGIN SELECT RAISE(ABORT, 'AUDITPRO_PROJECT_CLOSED: پرونده بسته‌شده قابل حذف نیست.'); END""")

    # Closure records are immutable except for one authorized reopen transition.
    conn.execute("DROP TRIGGER IF EXISTS trg_engagement_closures_no_delete")
    conn.execute("DROP TRIGGER IF EXISTS trg_engagement_closures_controlled_reopen")
    conn.execute("""CREATE TRIGGER trg_engagement_closures_no_delete
        BEFORE DELETE ON engagement_closures
        BEGIN SELECT RAISE(ABORT, 'AUDITPRO_CLOSURE_IMMUTABLE: سابقه بستن پرونده قابل حذف نیست.'); END""")
    conn.execute("""CREATE TRIGGER trg_engagement_closures_controlled_reopen
        BEFORE UPDATE ON engagement_closures
        WHEN NOT (
            OLD.status='بسته' AND NEW.status='بازگشایی‌شده'
            AND NEW.project_id IS OLD.project_id
            AND NEW.report_path IS OLD.report_path
            AND NEW.closure_comment IS OLD.closure_comment
            AND NEW.closed_by_member_id IS OLD.closed_by_member_id
            AND NEW.previous_project_status IS OLD.previous_project_status
            AND NEW.closed_at IS OLD.closed_at
            AND NEW.reopened_by_member_id IS NOT NULL
            AND NEW.reopened_at IS NOT NULL
            AND TRIM(COALESCE(NEW.reopen_reason,''))<>''
            AND EXISTS (
                SELECT 1 FROM team_members tm
                WHERE tm.id=NEW.reopened_by_member_id
                  AND tm.project_id=NEW.project_id AND tm.is_active=1
                  AND tm.role IN ('مدیر حسابرسی','مسئول کنترل کیفیت')
            )
        )
        BEGIN SELECT RAISE(ABORT, 'AUDITPRO_CLOSURE_IMMUTABLE: فقط بازگشایی رسمی با عضو مجاز امکان‌پذیر است.'); END""")

    # Rebuild guards so newly introduced project tables are covered on upgrade.
    for table in tables:
        if table in protected_exceptions or table == "projects":
            continue
        for operation in ("INSERT", "UPDATE", "DELETE"):
            trigger_name = f"trg_closed_scope_{table}_{operation.lower()}"
            conn.execute(f"DROP TRIGGER IF EXISTS {quote(trigger_name)}")
            if operation == "INSERT":
                predicate = closed_scope_expression(table, "NEW")
            elif operation == "DELETE":
                predicate = closed_scope_expression(table, "OLD")
            else:
                old_predicate = closed_scope_expression(table, "OLD")
                new_predicate = closed_scope_expression(table, "NEW")
                parts = [part for part in (old_predicate, new_predicate) if part]
                predicate = " OR ".join(f"({part})" for part in parts) if parts else None
            if not predicate:
                continue
            conn.execute(
                f"CREATE TRIGGER {quote(trigger_name)} BEFORE {operation} ON {quote(table)} "
                f"WHEN ({predicate}) BEGIN "
                "SELECT RAISE(ABORT, 'AUDITPRO_PROJECT_CLOSED: تغییر اطلاعات پرونده بسته‌شده مجاز نیست؛ ابتدا پرونده را رسماً بازگشایی کنید.'); "
                "END"
            )


def migrate_control_deficiency_center(conn):
    """Create a distinct, project-scoped control-deficiency register (Phase 154)."""
    conn.execute("""CREATE TABLE IF NOT EXISTS control_deficiencies (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE RESTRICT,
        public_id TEXT,
        title TEXT NOT NULL,
        condition_text TEXT NOT NULL,
        criteria_text TEXT NOT NULL DEFAULT '',
        cause_text TEXT NOT NULL DEFAULT '',
        effect_text TEXT NOT NULL DEFAULT '',
        severity TEXT NOT NULL DEFAULT 'متوسط' CHECK(severity IN ('کم','متوسط','زیاد','بحرانی')),
        status TEXT NOT NULL DEFAULT 'باز' CHECK(status IN ('باز','در حال بررسی','در انتظار اقدام','رفع‌شده','پذیرفته‌شده')),
        response_approach TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    )""")
    conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_control_deficiencies_public_id ON control_deficiencies(public_id) WHERE public_id IS NOT NULL")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_control_deficiencies_project_status ON control_deficiencies(project_id,status,id)")
    link_specs = (
        ("deficiency_controls", "control_id", "internal_controls"),
        ("deficiency_risks", "risk_id", "risks"),
        ("deficiency_tests", "test_id", "audit_tests"),
        ("deficiency_documents", "document_id", "engagement_documents"),
        ("deficiency_findings", "finding_id", "findings"),
    )
    for table, target_col, target_table in link_specs:
        conn.execute(f"""CREATE TABLE IF NOT EXISTS {table} (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE RESTRICT,
            deficiency_id INTEGER NOT NULL REFERENCES control_deficiencies(id) ON DELETE RESTRICT,
            {target_col} INTEGER NOT NULL REFERENCES {target_table}(id) ON DELETE RESTRICT,
            relationship_type TEXT NOT NULL DEFAULT '',
            rationale TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(project_id, deficiency_id, {target_col})
        )""")
        conn.execute(f"CREATE INDEX IF NOT EXISTS idx_{table}_deficiency ON {table}(project_id,deficiency_id,id)")
        conn.execute(f"""CREATE TRIGGER IF NOT EXISTS trg_{table}_{target_col}_scope_insert
            BEFORE INSERT ON {table}
            WHEN NOT EXISTS (SELECT 1 FROM {target_table} t WHERE t.id=NEW.{target_col} AND t.project_id=NEW.project_id)
              OR NOT EXISTS (SELECT 1 FROM control_deficiencies d WHERE d.id=NEW.deficiency_id AND d.project_id=NEW.project_id)
            BEGIN SELECT RAISE(ABORT,'cross-project deficiency relationship is not allowed'); END""")
        conn.execute(f"""CREATE TRIGGER IF NOT EXISTS trg_{table}_{target_col}_scope_update
            BEFORE UPDATE OF project_id,deficiency_id,{target_col} ON {table}
            WHEN NOT EXISTS (SELECT 1 FROM {target_table} t WHERE t.id=NEW.{target_col} AND t.project_id=NEW.project_id)
              OR NOT EXISTS (SELECT 1 FROM control_deficiencies d WHERE d.id=NEW.deficiency_id AND d.project_id=NEW.project_id)
            BEGIN SELECT RAISE(ABORT,'cross-project deficiency relationship is not allowed'); END""")
    conn.execute("""CREATE TABLE IF NOT EXISTS control_deficiency_history (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE RESTRICT,
        deficiency_id INTEGER NOT NULL REFERENCES control_deficiencies(id) ON DELETE RESTRICT,
        event_type TEXT NOT NULL, detail TEXT NOT NULL DEFAULT '',
        actor_member_id INTEGER, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    )""")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_control_deficiency_history ON control_deficiency_history(project_id,deficiency_id,id)")
    conn.execute("""CREATE TRIGGER IF NOT EXISTS trg_control_deficiency_history_no_update
        BEFORE UPDATE ON control_deficiency_history BEGIN SELECT RAISE(ABORT,'control deficiency history is append-only'); END""")
    conn.execute("""CREATE TRIGGER IF NOT EXISTS trg_control_deficiency_history_no_delete
        BEFORE DELETE ON control_deficiency_history BEGIN SELECT RAISE(ABORT,'control deficiency history is append-only'); END""")

def migrate_versioned_audit_library(conn):
    """Persist reusable, versioned audit-library packages and immutable engagement snapshots."""
    conn.execute("""CREATE TABLE IF NOT EXISTS audit_library_packages (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        package_code TEXT NOT NULL UNIQUE,
        title_fa TEXT NOT NULL,
        title_en TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    )""")
    conn.execute("""CREATE TABLE IF NOT EXISTS audit_library_package_versions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        package_id INTEGER NOT NULL REFERENCES audit_library_packages(id) ON DELETE RESTRICT,
        version TEXT NOT NULL,
        schema_version TEXT NOT NULL DEFAULT '1.0.0',
        publication_status TEXT NOT NULL DEFAULT 'DRAFT_FOR_REVIEW',
        content_hash TEXT NOT NULL,
        content_json TEXT NOT NULL,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        UNIQUE(package_id, version)
    )""")
    conn.execute("""CREATE TABLE IF NOT EXISTS audit_library_items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        package_version_id INTEGER NOT NULL REFERENCES audit_library_package_versions(id) ON DELETE RESTRICT,
        collection_name TEXT NOT NULL,
        item_code TEXT NOT NULL,
        item_status TEXT NOT NULL DEFAULT 'ACTIVE',
        native_record_id INTEGER,
        content_json TEXT NOT NULL,
        UNIQUE(package_version_id, collection_name, item_code)
    )""")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_audit_library_items_code ON audit_library_items(collection_name,item_code)")
    conn.execute("""CREATE TABLE IF NOT EXISTS audit_library_relationships (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        package_version_id INTEGER NOT NULL REFERENCES audit_library_package_versions(id) ON DELETE RESTRICT,
        relation_type TEXT NOT NULL,
        from_collection TEXT NOT NULL,
        from_code TEXT NOT NULL,
        to_collection TEXT NOT NULL,
        to_code TEXT NOT NULL,
        rationale TEXT NOT NULL DEFAULT '',
        UNIQUE(package_version_id,relation_type,from_collection,from_code,to_collection,to_code)
    )""")
    conn.execute("""CREATE TABLE IF NOT EXISTS audit_library_engagement_snapshots (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE RESTRICT,
        package_version_id INTEGER NOT NULL REFERENCES audit_library_package_versions(id) ON DELETE RESTRICT,
        snapshot_hash TEXT NOT NULL,
        snapshot_json TEXT NOT NULL,
        created_by TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    )""")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_audit_library_snapshots_project ON audit_library_engagement_snapshots(project_id,id)")

    conn.execute("""CREATE TABLE IF NOT EXISTS audit_library_project_item_links (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE RESTRICT,
        package_version_id INTEGER NOT NULL REFERENCES audit_library_package_versions(id) ON DELETE RESTRICT,
        collection_name TEXT NOT NULL,
        item_code TEXT NOT NULL,
        native_record_id INTEGER NOT NULL,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        UNIQUE(project_id,package_version_id,collection_name,item_code)
    )""")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_audit_library_project_item_links ON audit_library_project_item_links(project_id,collection_name)")

    # Package versions, their item payloads, relationships and engagement snapshots
    # are append-only. A new library release creates a new version.
    for table in ("audit_library_package_versions", "audit_library_items",
                  "audit_library_relationships", "audit_library_engagement_snapshots"):
        conn.execute(f"""CREATE TRIGGER IF NOT EXISTS trg_{table}_no_update
            BEFORE UPDATE ON {table}
            BEGIN SELECT RAISE(ABORT, '{table} is immutable; create a new version'); END""")
        conn.execute(f"""CREATE TRIGGER IF NOT EXISTS trg_{table}_no_delete
            BEFORE DELETE ON {table}
            BEGIN SELECT RAISE(ABORT, '{table} is immutable; history cannot be deleted'); END""")


def migrate_workpaper_library(conn):
    """Add a reusable workpaper catalog and project-scoped workpaper completion fields."""
    add_missing_columns(conn, "workpapers", {
        "template_code": "TEXT",
        "domain": "TEXT NOT NULL DEFAULT ''",
        "test_type": "TEXT NOT NULL DEFAULT ''",
        "assertions_json": "TEXT NOT NULL DEFAULT '[]'",
        "sampling_json": "TEXT NOT NULL DEFAULT '{}'",
        "evidence_notes": "TEXT NOT NULL DEFAULT ''",
        "management_response": "TEXT NOT NULL DEFAULT ''",
        "preparer": "TEXT NOT NULL DEFAULT ''",
        "reviewer": "TEXT NOT NULL DEFAULT ''",
        "conclusion": "TEXT NOT NULL DEFAULT ''",
    })
    conn.execute("""CREATE TABLE IF NOT EXISTS workpaper_template_catalog (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        template_code TEXT NOT NULL UNIQUE,
        domain TEXT NOT NULL DEFAULT '',
        test_type TEXT NOT NULL DEFAULT '',
        title TEXT NOT NULL,
        procedure TEXT NOT NULL DEFAULT '',
        assertions_json TEXT NOT NULL DEFAULT '[]',
        sampling_json TEXT NOT NULL DEFAULT '{}',
        is_active INTEGER NOT NULL DEFAULT 1,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    )""")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_workpaper_template_search ON workpaper_template_catalog(is_active,domain,test_type,title)")
    conn.execute("""CREATE TABLE IF NOT EXISTS workpaper_template_history (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        template_id INTEGER NOT NULL,
        template_code TEXT NOT NULL,
        action TEXT NOT NULL,
        before_json TEXT,
        after_json TEXT NOT NULL,
        actor TEXT NOT NULL DEFAULT '',
        content_hash TEXT NOT NULL,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    )""")
    conn.execute("""CREATE TABLE IF NOT EXISTS project_workpaper_history (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        project_id INTEGER NOT NULL,
        workpaper_id INTEGER NOT NULL,
        action TEXT NOT NULL,
        before_json TEXT,
        after_json TEXT,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    )""")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_project_workpaper_history ON project_workpaper_history(project_id,workpaper_id,id)")
    conn.execute("""CREATE UNIQUE INDEX IF NOT EXISTS idx_workpapers_project_template
        ON workpapers(project_id,template_code)
        WHERE template_code IS NOT NULL AND TRIM(template_code) <> ''""")
    for table in ("workpaper_template_history", "project_workpaper_history"):
        conn.execute(f"""CREATE TRIGGER IF NOT EXISTS trg_{table}_no_update
            BEFORE UPDATE ON {table}
            BEGIN SELECT RAISE(ABORT, '{table} is append-only'); END""")
        conn.execute(f"""CREATE TRIGGER IF NOT EXISTS trg_{table}_no_delete
            BEFORE DELETE ON {table}
            BEGIN SELECT RAISE(ABORT, '{table} is append-only'); END""")


def ensure_schema(db_path=None):
    """Initialize and migrate the selected database; defaults to app database."""
    with connect(db_path or DATABASE_PATH) as conn:
        initialize(conn)
        migrate_projects(conn)
        migrate_audit_entity_and_permanent_files(conn)
        migrate_project_archive(conn)
        migrate_workpapers(conn)
        migrate_workpaper_library(conn)
        migrate_findings(conn)
        create_team_tables(conn)
        create_team_communication_tables(conn)
        create_audit_test_tables(conn)
        migrate_document_repository(conn)
        migrate_misstatement_evaluation(conn)
        migrate_approval_workflow(conn)
        migrate_internal_control_engine(conn)
        migrate_control_deficiency_center(conn)
        migrate_engagement_closure(conn)
        migrate_integrated_risk_engine(conn)
        migrate_independent_risk_catalog(conn)
        migrate_stable_ids_and_relationship_bridges(conn)
        migrate_coso_framework(conn)
        migrate_audit_checklists(conn)
        migrate_checklist_template_catalog(conn)
        migrate_checklist_instances(conn)
        migrate_checklist_traceability(conn)
        migrate_versioned_audit_library(conn)
        conn.execute("""CREATE TABLE IF NOT EXISTS audit_template_library (
            template_id TEXT PRIMARY KEY, content_json TEXT NOT NULL,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP)""")
        conn.execute("""CREATE TABLE IF NOT EXISTS audit_project_template_overrides (
            id INTEGER PRIMARY KEY AUTOINCREMENT, project_id INTEGER NOT NULL,
            template_id TEXT NOT NULL, content_json TEXT NOT NULL,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(project_id, template_id))""")
        conn.execute("""CREATE TABLE IF NOT EXISTS audit_template_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT, scope TEXT NOT NULL,
            project_id INTEGER, template_id TEXT NOT NULL, content_json TEXT NOT NULL,
            action TEXT NOT NULL DEFAULT '', actor_member_id INTEGER,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP)""")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_audit_template_history ON audit_template_history(template_id, id)")
        migrate_closed_project_write_guards(conn)
