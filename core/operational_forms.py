"""Versioned operational forms generated from audit templates (SQLite-backed)."""
from __future__ import annotations
import json, re, sqlite3
from datetime import datetime
from pathlib import Path
from uuid import uuid4

FIELD_TYPES = {'text','multiline','number','date','choice','person','people','rating','attachments','table'}


def _connect(path):
    conn=sqlite3.connect(str(path), timeout=15)
    conn.execute('PRAGMA foreign_keys=ON')
    conn.execute('PRAGMA busy_timeout=15000')
    return conn


class OperationalFormService:
    def __init__(self, db_path):
        self.db_path=Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with _connect(self.db_path) as c:
            c.executescript('''
            CREATE TABLE IF NOT EXISTS operational_forms (
              id TEXT PRIMARY KEY, title TEXT NOT NULL, category TEXT NOT NULL,
              description TEXT NOT NULL DEFAULT '', version INTEGER NOT NULL,
              schema_json TEXT NOT NULL, active INTEGER NOT NULL DEFAULT 1,
              created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
              updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
            CREATE TABLE IF NOT EXISTS operational_form_submissions (
              id TEXT PRIMARY KEY, form_id TEXT NOT NULL REFERENCES operational_forms(id),
              form_version INTEGER NOT NULL, data_json TEXT NOT NULL,
              project_id INTEGER, linked_entity_type TEXT NOT NULL DEFAULT '',
              linked_entity_id INTEGER, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
            CREATE INDEX IF NOT EXISTS idx_operational_submissions_form
              ON operational_form_submissions(form_id, created_at);
            ''')
            # Upgrade databases created by earlier releases without discarding submissions.
            columns={r[1] for r in c.execute('PRAGMA table_info(operational_form_submissions)').fetchall()}
            for name, definition in (
                ('project_id','INTEGER'), ('linked_entity_type', "TEXT NOT NULL DEFAULT ''"),
                ('linked_entity_id','INTEGER'),
            ):
                if name not in columns:
                    c.execute(f'ALTER TABLE operational_form_submissions ADD COLUMN {name} {definition}')
            c.execute('CREATE INDEX IF NOT EXISTS idx_operational_submissions_project ON operational_form_submissions(project_id, created_at)')

    @staticmethod
    def validate_schema(schema):
        if not isinstance(schema,dict) or not str(schema.get('title','')).strip():
            raise ValueError('عنوان فرم الزامی است')
        fields=schema.get('fields')
        if not isinstance(fields,list) or not fields or len(fields)>100:
            raise ValueError('فرم باید حداقل یک و حداکثر ۱۰۰ فیلد داشته باشد')
        keys=set()
        for f in fields:
            key=str(f.get('key','')).strip()
            if not key or not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]{0,63}',key):
                raise ValueError('شناسه فیلد باید انگلیسی و یکتا باشد')
            if key in keys: raise ValueError(f'شناسه تکراری: {key}')
            keys.add(key)
            if not str(f.get('label','')).strip(): raise ValueError('عنوان همه فیلدها الزامی است')
            if f.get('type','text') not in FIELD_TYPES: raise ValueError(f"نوع فیلد نامعتبر: {f.get('type')}")
            if f.get('type')=='choice' and not [x.strip() for x in str(f.get('options','')).split('|') if x.strip()]:
                raise ValueError(f"برای فیلد «{f['label']}» گزینه تعریف کنید")
        return True

    @staticmethod
    def validate_data(schema, data):
        errors={}
        for f in schema['fields']:
            key=f['key']; value=data.get(key)
            empty=value is None or (isinstance(value,str) and not value.strip())
            if f.get('required') and empty:
                errors[key]=f"تکمیل «{f['label']}» الزامی است"; continue
            if empty: continue
            typ=f.get('type','text')
            if typ=='number':
                try: float(str(value).replace(',','.'))
                except (TypeError,ValueError): errors[key]=f"«{f['label']}» باید عددی باشد"
            elif typ=='date' and not re.fullmatch(r'\d{4}/\d{2}/\d{2}|\d{4}-\d{2}-\d{2}',str(value).strip()):
                errors[key]=f"تاریخ «{f['label']}» را به شکل ۱۴۰۵/۰۱/۳۱ وارد کنید"
            elif typ=='choice':
                opts=[x.strip() for x in str(f.get('options','')).split('|') if x.strip()]
                if str(value) not in opts: errors[key]=f"گزینه «{f['label']}» معتبر نیست"
            elif typ=='rating':
                try:
                    score=float(str(value).replace(',','.'))
                    if not 1 <= score <= 5: raise ValueError
                except (TypeError,ValueError):
                    if str(value).strip() not in {'خیلی کم','کم','متوسط','زیاد','خیلی زیاد'}:
                        errors[key]=f"امتیاز «{f['label']}» باید بین ۱ تا ۵ باشد."
        return errors

    def publish(self, schema, form_id=None):
        self.validate_schema(schema)
        form_id=form_id or str(uuid4())
        with _connect(self.db_path) as c:
            row=c.execute('SELECT version FROM operational_forms WHERE id=?',(form_id,)).fetchone()
            version=(row[0]+1) if row else 1
            c.execute('''INSERT INTO operational_forms(id,title,category,description,version,schema_json,active,updated_at)
                VALUES(?,?,?,?,?,?,1,CURRENT_TIMESTAMP) ON CONFLICT(id) DO UPDATE SET
                title=excluded.title,category=excluded.category,description=excluded.description,
                version=excluded.version,schema_json=excluded.schema_json,active=1,updated_at=CURRENT_TIMESTAMP''',
                (form_id,schema['title'].strip(),schema.get('category','عمومی'),schema.get('description',''),version,
                 json.dumps(schema,ensure_ascii=False)))
        return self.get_form(form_id)

    def get_form(self, form_id):
        with _connect(self.db_path) as c:
            row=c.execute('SELECT id,title,category,description,version,schema_json,active FROM operational_forms WHERE id=?',(form_id,)).fetchone()
        if not row:return None
        return {'id':row[0],'title':row[1],'category':row[2],'description':row[3],'version':row[4], 'schema':json.loads(row[5]),'active':bool(row[6])}

    def list_forms(self, query=''):
        with _connect(self.db_path) as c:
            rows=c.execute('SELECT id,title,category,description,version FROM operational_forms WHERE active=1 ORDER BY title').fetchall()
        q=str(query or '').casefold().strip()
        return [{'id':r[0],'title':r[1],'category':r[2],'description':r[3],'version':r[4]} for r in rows if not q or q in ' '.join(map(str,r[1:4])).casefold()]

    @staticmethod
    def _create_native_record(conn, form_id, project_id, data):
        """Create a real project record for templates with a stable domain mapping."""
        if form_id == 'risk_assessment':
            def rating(key):
                raw=str(data.get(key, '')).strip()
                try: return max(1, min(5, int(float(raw.replace(',', '.')))))
                except (TypeError, ValueError):
                    return {'خیلی کم':1,'کم':2,'متوسط':3,'زیاد':4,'خیلی زیاد':5}.get(raw, 3)
            score=rating('likelihood') * rating('impact_score')
            detail='\n'.join(x for x in (
                f"فرایند: {data.get('process','')}", f"علت: {data.get('cause','')}",
                f"پیامد: {data.get('impact','')}", f"کنترل‌های موجود: {data.get('controls','')}",
                f"پاسخ حسابرسی: {data.get('response','')}", f"مسئول: {data.get('owner','')}",
            ) if x.split(': ',1)[-1].strip())
            cur=conn.execute('INSERT INTO risks(project_id,title,score,control_desc) VALUES(?,?,?,?)',
                             (project_id, str(data.get('risk_title','')).strip(), score, detail))
            return 'risk', cur.lastrowid
        if form_id == 'audit_planning':
            cur=conn.execute("""INSERT INTO audit_programs
                (project_id,title,audit_area,objective,start_date,due_date,status,notes)
                VALUES(?,?,?,?,?,?,?,?)""",
                (project_id, str(data.get('engagement','')).strip(), str(data.get('scope','')).strip(),
                 str(data.get('objectives','')).strip(), str(data.get('start_date','')),
                 str(data.get('due_date','')), 'برنامه‌ریزی‌شده', str(data.get('criteria',''))))
            return 'audit_program', cur.lastrowid
        if form_id == 'workpaper':
            procedure='\n'.join(x for x in (str(data.get('objective','')).strip(),
                str(data.get('source','')).strip(), str(data.get('procedure','')).strip()) if x)
            result='\n'.join(x for x in (str(data.get('results','')).strip(),
                str(data.get('conclusion','')).strip(), str(data.get('evidence','')).strip()) if x)
            cur=conn.execute("""INSERT INTO workpapers(project_id,title,procedure,result,status)
                VALUES(?,?,?,?,?)""", (project_id, str(data.get('subject','')).strip(), procedure, result, 'پیش‌نویس'))
            return 'workpaper', cur.lastrowid
        if form_id == 'finding':
            severity=str(data.get('risk_level','')).strip()
            recommendation=str(data.get('recommendation','')).strip()
            detail='\n'.join(x for x in (
                f"وضعیت: {data.get('condition','')}", f"معیار: {data.get('criteria','')}",
                f"علت: {data.get('cause','')}", f"اثر: {data.get('effect','')}",
                f"پاسخ مدیریت: {data.get('management_response','')}",
            ) if x.split(': ',1)[-1].strip())
            cols={r[1] for r in conn.execute('PRAGMA table_info(findings)').fetchall()}
            names=['project_id','title','severity','action_text','owner','status']
            vals=[project_id,str(data.get('title','')).strip(),severity,
                  recommendation + ('\n' + detail if detail else ''),str(data.get('owner','')).strip(),'باز']
            if 'risk_id' in cols:
                names.append('risk_id'); vals.append(None)
            cur=conn.execute(f"INSERT INTO findings({','.join(names)}) VALUES({','.join('?' for _ in names)})", vals)
            return 'finding', cur.lastrowid
        return '', None

    def submit(self, form_id, data, project_id=None):
        form=self.get_form(form_id)
        if not form or not form['active']: raise KeyError(form_id)
        errors=self.validate_data(form['schema'],data)
        if errors: raise ValueError('\n'.join(errors.values()))
        if project_id is not None:
            with _connect(self.db_path) as c:
                if not c.execute('SELECT 1 FROM projects WHERE id=?',(project_id,)).fetchone():
                    raise ValueError('پرونده انتخاب‌شده پیدا نشد یا دیگر فعال نیست.')
        submission_id=str(uuid4())
        with _connect(self.db_path) as c:
            source_template_id=form['schema'].get('source_template_id') or form['schema'].get('id', form_id)
            entity_type, entity_id=self._create_native_record(c, source_template_id, project_id, data) if project_id else ('',None)
            c.execute("""INSERT INTO operational_form_submissions
                (id,form_id,form_version,data_json,project_id,linked_entity_type,linked_entity_id)
                VALUES(?,?,?,?,?,?,?)""",
                (submission_id,form_id,form['version'],json.dumps(data,ensure_ascii=False),
                 project_id,entity_type,entity_id))
        return submission_id

    def list_submissions(self, form_id):
        with _connect(self.db_path) as c:
            rows=c.execute('SELECT id,form_version,data_json,created_at,project_id,linked_entity_type,linked_entity_id FROM operational_form_submissions WHERE form_id=? ORDER BY created_at DESC',(form_id,)).fetchall()
        return [{'id':r[0],'version':r[1],'data':json.loads(r[2]),'created_at':r[3], 'project_id':r[4], 'linked_entity_type':r[5], 'linked_entity_id':r[6]} for r in rows]
