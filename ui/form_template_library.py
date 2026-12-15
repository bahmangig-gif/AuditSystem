"""Curated Persian audit-form template library with safe user-copy persistence."""
from __future__ import annotations
import json
from pathlib import Path
from copy import deepcopy


def _field(key, label, kind='text', required=False, hint='', options=''):
    field={'key': key, 'label': label, 'type': kind, 'required': bool(required), 'hint': hint}
    if kind == 'choice':
        field['options']=options or ('کم|متوسط|زیاد|بحرانی' if any(x in label for x in ('ریسک','اهمیت','سطح')) else 'مناسب|نیازمند اصلاح|نامناسب|قابل اعمال نیست')
    return field


def _template(template_id, title, category, description, fields, tags=()):
    return {'id': template_id, 'title': title, 'category': category,
            'description': description, 'tags': list(tags), 'version': 1,
            'fields': fields}


BUILTIN_FORM_TEMPLATES = (
 _template('audit_planning', 'برنامه‌ریزی مأموریت حسابرسی', 'برنامه‌ریزی', 'تعریف دامنه، اهداف، منابع و زمان‌بندی مأموریت.', [
  _field('engagement','عنوان مأموریت','text',True),_field('period','دوره مورد رسیدگی','text',True),_field('objectives','اهداف حسابرسی','multiline',True),_field('scope','دامنه و محدودیت‌ها','multiline'),_field('criteria','معیارهای ارزیابی','multiline'),_field('team','اعضای تیم','people'),_field('start_date','تاریخ شروع','date'),_field('due_date','تاریخ خاتمه','date'),_field('approved_by','تأییدکننده','person')],('مأموریت','برنامه')),
 _template('risk_assessment','ارزیابی ریسک حسابرسی','ریسک','شناسایی ریسک‌ها و تعیین احتمال، اثر و پاسخ حسابرسی.',[
  _field('process','فرایند / حوزه','text',True),_field('risk_title','شرح ریسک','text',True),_field('cause','علت ریسک','multiline'),_field('impact','پیامد احتمالی','multiline'),_field('likelihood','احتمال','rating',True),_field('impact_score','شدت اثر','rating',True),_field('inherent','سطح ریسک ذاتی','choice'),_field('controls','کنترل‌های موجود','multiline'),_field('response','پاسخ حسابرسی','multiline'),_field('owner','مسئول ریسک','person')],('ریسک','کنترل داخلی')),
 _template('process_understanding','شناخت فرایند و کنترل داخلی','برنامه‌ریزی','ثبت گام‌های فرایند، مالکیت، سامانه‌ها و کنترل‌های کلیدی.',[
  _field('process_name','نام فرایند','text',True),_field('process_owner','مالک فرایند','person'),_field('purpose','هدف فرایند','multiline'),_field('inputs','ورودی‌ها','multiline'),_field('activities','مراحل اصلی','multiline',True),_field('outputs','خروجی‌ها','multiline'),_field('systems','سامانه‌های مورد استفاده','multiline'),_field('key_controls','کنترل‌های کلیدی','multiline'),_field('evidence','مدارک شناخت فرایند','attachments')],('فرایند','شناخت')),
 _template('control_test','آزمون کنترل','اجرای حسابرسی','طراحی و مستندسازی آزمون اثربخشی کنترل.',[
  _field('control_id','شناسه کنترل','text',True),_field('control_desc','شرح کنترل','multiline',True),_field('objective','هدف آزمون','multiline',True),_field('population','جامعه آماری','text'),_field('sample','روش و حجم نمونه','text'),_field('procedure','روش اجرای آزمون','multiline',True),_field('evidence','مدارک بررسی‌شده','attachments'),_field('exceptions','موارد عدم انطباق','multiline'),_field('conclusion','نتیجه آزمون','choice',True),_field('reviewer','بازبین','person')],('کنترل','آزمون')),
 _template('substantive_test','آزمون محتوایی','اجرای حسابرسی','مستندسازی آزمون جزئیات و روش‌های تحلیلی.',[
  _field('account','سرفصل / حساب','text',True),_field('assertion','ادعای مدیریت','choice',True),_field('objective','هدف رسیدگی','multiline'),_field('population','جامعه مورد آزمون','text'),_field('materiality','اهمیت / آستانه','number'),_field('method','روش آزمون','choice'),_field('steps','مراحل رسیدگی','multiline',True),_field('results','نتایج و مغایرت‌ها','multiline'),_field('conclusion','نتیجه‌گیری','multiline',True)],('آزمون محتوا','حساب')),
 _template('sampling','برگه نمونه‌گیری','اجرای حسابرسی','ثبت جامعه، روش انتخاب، نمونه‌ها و ارزیابی نتایج.',[
  _field('population_desc','شرح جامعه','text',True),_field('population_size','حجم جامعه','number',True),_field('sampling_method','روش نمونه‌گیری','choice',True),_field('sample_size','حجم نمونه','number',True),_field('selection_basis','مبنای انتخاب','multiline'),_field('items','اقلام انتخاب‌شده','table'),_field('deviations','انحرافات مشاهده‌شده','multiline'),_field('projection','برآورد آثار','number'),_field('conclusion','نتیجه','multiline',True)],('نمونه','آمار')),
 _template('workpaper','کاربرگ حسابرسی','اجرای حسابرسی','قالب عمومی برای مستندسازی روش اجرا و شواهد.',[
  _field('reference','شماره مرجع کاربرگ','text',True),_field('subject','موضوع','text',True),_field('objective','هدف','multiline'),_field('source','منابع اطلاعات','multiline'),_field('procedure','روش اجرا','multiline',True),_field('evidence','شواهد','attachments'),_field('results','نتایج','multiline'),_field('conclusion','نتیجه‌گیری','multiline',True),_field('prepared_by','تهیه‌کننده','person'),_field('reviewed_by','بازبین','person')],('کاربرگ','شواهد')),
 _template('finding','برگه ثبت یافته حسابرسی','یافته‌ها','ثبت وضعیت، معیار، علت، اثر و پیشنهاد اصلاحی.',[
  _field('title','عنوان یافته','text',True),_field('condition','وضعیت موجود','multiline',True),_field('criteria','معیار / انتظار','multiline',True),_field('cause','علت ریشه‌ای','multiline'),_field('effect','اثر و پیامد','multiline'),_field('risk_level','سطح اهمیت','choice',True),_field('recommendation','پیشنهاد حسابرسی','multiline',True),_field('management_response','پاسخ مدیریت','multiline'),_field('owner','مسئول اقدام','person'),_field('due_date','مهلت اصلاح','date')],('یافته','گزارش')),
 _template('action_plan','برنامه اقدام اصلاحی','پیگیری','تبدیل پیشنهاد حسابرسی به اقدام، مسئول، موعد و شاخص تکمیل.',[
  _field('finding_ref','مرجع یافته','text',True),_field('action','شرح اقدام','multiline',True),_field('owner','مسئول اجرا','person',True),_field('start_date','تاریخ شروع','date'),_field('due_date','موعد نهایی','date',True),_field('milestones','مراحل اجرا','multiline'),_field('success_metric','معیار اثربخشی','multiline'),_field('status','وضعیت','choice'),_field('evidence','مدارک تکمیل','attachments'),_field('verified_by','تأییدکننده اثربخشی','person')],('اقدام اصلاحی','پیگیری')),
 _template('document_request','درخواست مدارک و اطلاعات','مستندات','ثبت درخواست، مالک، مهلت و وضعیت دریافت مدارک.',[
  _field('request_no','شماره درخواست','text',True),_field('description','شرح مدرک / اطلاعات','multiline',True),_field('purpose','هدف درخواست','multiline'),_field('requested_from','درخواست از','person'),_field('request_date','تاریخ درخواست','date'),_field('due_date','مهلت ارائه','date'),_field('received_date','تاریخ دریافت','date'),_field('status','وضعیت','choice'),_field('files','پیوست‌ها','attachments'),_field('notes','ملاحظات','multiline')],('مدارک','درخواست')),
 _template('closing_review','چک‌لیست بستن پرونده','نظارت و کیفیت','کنترل تکمیل مستندات، بررسی‌ها، تأییدها و نتیجه‌گیری نهایی.',[
  _field('area','حوزه کنترل','choice',True),_field('check_item','شرح کنترل بستن','text',True),_field('evidence_ref','مرجع مستند','text'),_field('status','وضعیت تکمیل','choice',True),_field('exception','استثنا / موضوع باز','multiline'),_field('responsible','مسئول رفع','person'),_field('reviewer','بازبین','person'),_field('review_date','تاریخ بررسی','date')],('بستن پرونده','کیفیت')),
 _template('follow_up','پیگیری اجرای پیشنهادها','پیگیری','ارزیابی پیشرفت و اثربخشی اقدامات اصلاحی.',[
  _field('finding_ref','مرجع یافته','text',True),_field('original_action','اقدام مصوب','multiline',True),_field('progress','پیشرفت اعلام‌شده','number'),_field('evidence','شواهد ارائه‌شده','attachments'),_field('verification_steps','روش راستی‌آزمایی','multiline'),_field('effectiveness','ارزیابی اثربخشی','choice'),_field('remaining_gap','اقدامات باقیمانده','multiline'),_field('new_due_date','مهلت جدید','date'),_field('reviewer','ارزیاب','person')],('پیگیری','اثربخشی')),
 _template('audit_report','پیش‌نویس گزارش حسابرسی','گزارش','ساختار پایه گزارش شامل خلاصه، دامنه، یافته‌ها و نتیجه‌گیری.',[
  _field('report_title','عنوان گزارش','text',True),_field('executive_summary','خلاصه مدیریتی','multiline',True),_field('scope','دامنه و روش‌شناسی','multiline',True),_field('limitations','محدودیت‌ها','multiline'),_field('findings','خلاصه یافته‌ها','table'),_field('overall_rating','ارزیابی کلی','choice'),_field('recommendations','پیشنهادهای کلیدی','multiline'),_field('management_comments','اظهارنظر مدیریت','multiline'),_field('issued_date','تاریخ گزارش','date')],('گزارش','مدیریت')),
)


def validate_template(item):
    if not isinstance(item, dict):
        raise ValueError('قالب باید یک شیء معتبر باشد')
    for key in ('id', 'title', 'category', 'fields'):
        if key not in item:
            raise ValueError(f'فیلد الزامی قالب موجود نیست: {key}')
    if not str(item['id']).replace('_','').isalnum() or len(str(item['id'])) > 64:
        raise ValueError('شناسه قالب نامعتبر است')
    if not isinstance(item['fields'], list) or not item['fields'] or len(item['fields']) > 100:
        raise ValueError('فهرست فیلدهای قالب نامعتبر است')
    seen=set()
    for field in item['fields']:
        if not isinstance(field, dict) or not field.get('key') or not field.get('label'):
            raise ValueError('تعریف فیلد ناقص است')
        if field['key'] in seen:
            raise ValueError('کلید تکراری در فیلدهای قالب')
        seen.add(field['key'])
    return True


class FormTemplateLibrary:
    def __init__(self, custom_path=None):
        self.custom_path = Path(custom_path) if custom_path else None

    def list_templates(self, query='', category=None):
        items = [deepcopy(x) for x in BUILTIN_FORM_TEMPLATES]
        if self.custom_path and self.custom_path.exists():
            try:
                payload=json.loads(self.custom_path.read_text(encoding='utf-8'))
                for item in payload.get('templates', []):
                    try: validate_template(item)
                    except ValueError: continue
                    if not any(x['id']==item['id'] for x in items): items.append(item)
            except (OSError, ValueError, TypeError): pass
        q=str(query or '').strip().casefold()
        return [x for x in items if (not category or x['category']==category) and
                (not q or q in ' '.join([x['title'],x['category'],x['description'],*x.get('tags',[])]).casefold())]

    def get(self, template_id):
        return next((x for x in self.list_templates() if x['id']==template_id), None)

    def save_custom_copy(self, template_id, title=None):
        source=self.get(template_id)
        if source is None: raise KeyError(template_id)
        if self.custom_path is None: raise ValueError('مسیر ذخیره قالب‌های شخصی تعیین نشده است')
        self.custom_path.parent.mkdir(parents=True, exist_ok=True)
        payload={'version':1,'templates':[]}
        try:
            payload=json.loads(self.custom_path.read_text(encoding='utf-8'))
            if not isinstance(payload,dict) or not isinstance(payload.get('templates'),list): raise ValueError
        except FileNotFoundError: pass
        except (OSError,ValueError,TypeError): payload={'version':1,'templates':[]}
        base=f"{template_id}_custom"
        used={x.get('id') for x in payload['templates']}
        new_id=base; suffix=2
        while new_id in used:
            new_id=f'{base}_{suffix}'; suffix+=1
        source['source_template_id']=source.get('source_template_id') or source['id']
        source['id']=new_id
        source['title']=str(title or (source['title']+' - نسخه شخصی')).strip()[:100]
        source['is_custom']=True
        validate_template(source)
        payload['templates'].append(source)
        tmp=self.custom_path.with_suffix(self.custom_path.suffix+'.tmp')
        tmp.write_text(json.dumps(payload,ensure_ascii=False,indent=2),encoding='utf-8')
        tmp.replace(self.custom_path)
        return deepcopy(source)
