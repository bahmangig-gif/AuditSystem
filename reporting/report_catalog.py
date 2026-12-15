"""Curated, permission-conscious catalogue of standard engagement reports."""

REPORT_CATALOG = (
    {"id": "integrated_review_delivery_package", "category": "مدیریتی", "title": "بسته یکپارچه بازبینی و تحویل پرونده", "description": "تجمیع شاخص‌های کلیدی پرونده، وضعیت آزمون‌های کنترلی و ماهوی، ریسک‌ها و یافته‌های باز، تحریف‌های اصلاح‌نشده (به ریال) و آمادگی بستن پرونده در یک خروجی منسجم.", "source": "integrated_review_delivery_package"},
    {"id": "full_engagement_opinion_remediation_report", "category": "مدیریتی", "title": "گزارش جامع رسیدگی، ریسک‌ها، آزمون‌ها و اظهارنظر اصلاحی", "description": "نمای یکپارچه اطلاعات رسیدگی، ریسک‌ها، آزمون‌های کنترلی و ماهوی، یافته‌ها و تحریف‌ها (به ریال) همراه با اظهارنظر درباره موارد اشکال و پیشنهاد رفع آن‌ها.", "source": "full_engagement_opinion_remediation_report"},
    {"id": "statistical_sampling_misstatement_anomalies", "category": "ریسک و کنترل", "title": "گزارش ناهنجاری‌های آماری، نمونه‌گیری و تحریف", "description": "استخراج آزمون‌های با نسبت نمونه پایین (کمتر از ۵٪)، یافته‌های باز و تحریف‌های اصلاح‌نشده (به ریال) همراه با اولویت اقدام برای بازبینی سرپرست.", "source": "statistical_sampling_misstatement_anomalies"},
    {"id": "risk_test_finding_misstatement_matrix", "category": "ریسک و کنترل", "title": "گزارش ماتریس ریسک به آزمون، یافته و تحریف", "description": "ردیابی زنجیره ارتباطی هر ریسک با برنامه‌ها و آزمون‌های مرتبط، یافته‌های ثبت‌شده و تحریف‌های فعال به ریال.", "source": "risk_test_finding_misstatement_matrix"},
    {"id": "control_substantive_comprehensive", "category": "اجرای حسابرسی", "title": "گزارش جامع وضعیت آزمون‌های کنترل و محتوا", "description": "نرخ تکمیل تفکیکی آزمون‌های کنترلی و ماهوی، وضعیت تأیید سرپرست و موارد باقی‌مانده بدون نتیجه.", "source": "control_substantive_comprehensive"},
    {"id": "risk_findings_misstatements_integrated", "category": "یافته‌ها و تحریفات", "title": "گزارش یکپارچه ریسک، یافته‌ها و تحریف‌ها", "description": "تلفیق ریسک‌های بااهمیت، یافته‌های باز و تحریف‌های اصلاح‌نشده (به ریال) در یک نمای تحلیلی.", "source": "risk_findings_misstatements_integrated"},
    {"id": "project_closing_readiness_checklist", "category": "مدیریتی", "title": "چک‌لیست آمادگی بستن پرونده و بازبینی", "description": "ارزیابی خودکار آمادگی نهایی پرونده پیش از بستن؛ شامل وضعیت آزمون‌های کنترلی و ماهوی، یافته‌های باز، تحریف‌های اصلاح‌نشده (به ریال) و سطح هشدار هوشمند.", "source": "project_closing_readiness_checklist"},
    {"id": "ai_executive_brief_recommendations", "category": "مدیریتی", "title": "گزارش خلاصه مدیریتی و توصیه‌های هوشمند", "description": "جمع‌بندی سطح هشدار پرونده، شاخص‌های کلیدی و پیشنهادهای اولویت‌دار دستیار هوشمند برای بازبینی.", "source": "ai_executive_brief_recommendations"},
    {"id": "executive_summary", "category": "مدیریتی", "title": "خلاصه مدیریتی پرونده", "description": "نمای کلی ریسک‌ها، کاربرگ‌ها، یافته‌ها، آزمون‌ها و وضعیت اجرای حسابرسی.", "source": "summary"},
    {"id": "risk_register", "category": "ریسک و کنترل", "title": "دفتر ثبت ریسک‌ها", "description": "فهرست ریسک‌های ثبت‌شده در پرونده و امتیازهای ارزیابی.", "source": "risks"},
    {"id": "workpaper_status", "category": "اجرای حسابرسی", "title": "وضعیت کاربرگ‌ها", "description": "فهرست کاربرگ‌ها، روش اجرا، نتیجه و وضعیت رسیدگی.", "source": "workpapers"},
    {"id": "audit_programs", "category": "اجرای حسابرسی", "title": "برنامه‌های حسابرسی", "description": "برنامه‌ها، حوزه رسیدگی، مسئول اجرا، مهلت و وضعیت.", "source": "audit_programs"},
    {"id": "audit_tests", "category": "اجرای حسابرسی", "title": "آزمون‌های حسابرسی", "description": "آزمون‌ها، نوع آزمون، نتیجه و نتیجه‌گیری ثبت‌شده.", "source": "audit_tests"},
    {"id": "findings", "category": "یافته‌ها و تحریفات", "title": "یافته‌ها و اقدامات اصلاحی", "description": "یافته‌ها، شدت، مسئول پیگیری و وضعیت اقدام اصلاحی.", "source": "findings"},
    {"id": "management_letter", "category": "یافته‌ها و تحریفات", "title": "گزارش یافته‌ها و نامه مدیریت", "description": "گزارش ساختاریافته وضعیت، معیار، علت، پیامد، پیشنهاد اصلاحی، مسئول، مهلت، وضعیت پیگیری و مستندات هر یافته؛ صرفاً بر پایه اطلاعات ثبت‌شده پرونده.", "source": "management_letter"},
    {"id": "misstatements", "category": "یافته‌ها و تحریفات", "title": "تحریفات حسابرسی", "description": "تحریفات فعال و وضعیت اصلاح یا اختلاف.", "source": "audit_misstatements"},
    {"id": "document_requests", "category": "اسناد و شواهد", "title": "درخواست‌های مدارک", "description": "درخواست‌های مدارک، مسئول، مهلت و وضعیت تکمیل.", "source": "document_requests"},
    {"id": "evidence", "category": "اسناد و شواهد", "title": "مستندات یافته‌ها", "description": "فهرست مستندات پیوست‌شده به یافته‌های حسابرسی.", "source": "finding_evidence"},
    {"id": "trial_balance", "category": "اطلاعات مالی", "title": "تراز آزمایشی", "description": "اقلام تراز آزمایشی و اطلاعات بدهکار، بستانکار و خالص.", "source": "trial_balance"},
    {"id": "internal_controls", "category": "ریسک و کنترل", "title": "کنترل‌های داخلی", "description": "کنترل‌های ثبت‌شده، مالک کنترل و مشخصات طراحی کنترل.", "source": "internal_controls"},
    {"id": "control_tests", "category": "ریسک و کنترل", "title": "آزمون کنترل‌ها", "description": "نتایج آزمون کنترل‌ها، حجم نمونه و استثناهای ثبت‌شده.", "source": "control_tests"},
    {"id": "coso_assessment", "category": "استانداردها و انطباق", "title": "ارزیابی چارچوب COSO", "description": "خلاصه ارزیابی، تکمیل پرسش‌ها و خلأهای شواهد در صورت وجود داده.", "source": "coso"},
    {"id": "misstatement_history", "category": "سوابق و ردیابی", "title": "سوابق تغییر وضعیت تحریفات", "description": "تاریخچه تغییرات ثبت‌شده برای تحریفات پرونده.", "source": "misstatement_history"},
)


def get_report_definition(report_id):
    for item in REPORT_CATALOG:
        if item["id"] == report_id:
            return dict(item)
    raise ValueError("گزارش انتخاب‌شده در فهرست گزارشات تعریف نشده است.")
