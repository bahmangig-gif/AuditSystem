"""Project-scoped Audit Checklists service with 8 comprehensive Iranian audit templates and CSV/Excel export."""
import csv
from pathlib import Path
from database.connection import connect
from database.migrations import ensure_schema
from config.settings import DATABASE_PATH


DEFAULT_CHECKLIST_TEMPLATES = [
    {
        "code": "CHK-PLAN",
        "title": "چک‌لیست برنامه‌ریزی و شناخت واحد مورد رسیدگی",
        "category": "برنامه‌ریزی",
        "description": "بررسی الزامات پذیرش/ادامه کار، شناخت محیط فعالیت، تعیین اهمیت و برنامه حسابرسی.",
        "items": [
            "آیا استقلال حرفه‌ای و عدم وجود تضاد منافع تمامی اعضای تیم حسابرسی و شرکا بررسی و مکتوب شده است؟",
            "آیا شرایط پذیرش یا ادامه همکاری حسابرسی، یکپارچگی مدیریت و توانمندی‌های لازم تیم ارزیابی شده است؟",
            "آیا قرارداد حسابرسی یا تفاهم‌نامه حدود رسیدگی با ذکر مسئولیت‌ها و زمان‌بندی امضا و بایگانی شده است؟",
            "آیا شناخت کافی از ماهیت فعالیت، ساختار سازمانی، مالکیت و ذینفعان کلیدی واحد مورد رسیدگی کسب شده است؟",
            "آیا قوانین، مقررات و استانداردهای حسابداری و گزارشگری مالی حاکم بر فعالیت واحد شناسایی و مستند شده‌اند؟",
            "آیا فرآیندهای کسب‌وکار، چرخه‌های عملیاتی و سیستم‌های اطلاعاتی و حسابداری کلیدی بررسی شده‌اند؟",
            "آیا کنترل‌های داخلی مرتبط با برنامه‌ریزی، ارزیابی خطر تقلب و احتمال تحریف بااهمیت تحلیل شده‌اند؟",
            "آیا سطح اهمیت کلی، اهمیت اجرایی و آستانه تحریف‌های جزئی به طور مستند محاسبه و تایید شده است؟",
            "آیا روش‌های تحلیلی مقدماتی بر روی صورت‌های مالی و اطلاعات مالی میاندوره‌ای انجام و روندها/نسبت‌ها بررسی شده‌اند؟",
            "آیا حوزه‌های پرریسک، حساب‌های برآوردی، معاملات با اشخاص وابسته و موارد مشکوک به تقلب شناسایی شده‌اند؟",
            "آیا راهبرد جامع حسابرسی و برنامه تفصیلی رسیدگی متناسب با ریسک‌های ارزیابی‌شده تدوین شده است؟",
            "آیا برنامه زمان‌بندی، تقسیم کار، نیاز به متخصصان یا کارشناسان و بودجه نفر-ساعت تدوین و ابلاغ شده است؟",
        ],
    },
    {
        "code": "CHK-IC",
        "title": "چک‌لیست ارزیابی کنترل‌های داخلی و فرآیندهای مالی",
        "category": "کنترل‌های داخلی",
        "description": "کنترل تفکیک وظایف، مجوزها، دسترسی‌های سیستم و تطبیق‌های دوره‌ای.",
        "items": [
            "آیا تفکیک مناسب وظایف میان مجوزدهی، ثبت حسابداری، نگهداری دارایی‌ها و مغایرت‌گیری رعایت شده است؟",
            "آیا صورت مغایرت‌های بانکی و تطبیق حساب‌های کنترلی به‌صورت ماهانه تهیه و به تایید مقام مجاز می‌رسد؟",
            "آیا دسترسی کاربران به نرم‌افزارهای مالی، انبار و خزانه‌داری بر اساس اصل حداقل دسترسی و شرح وظایف محدود شده است؟",
            "آیا فرآیند تصویب خریدها، قراردادها، معاملات عمده و پرداخت‌ها دارای مستندات کافی و امضاهای مجاز است؟",
            "آیا شمارش فیزیکی موجودی‌ها و دارایی‌های ثابت طبق دستورالعمل انجام و مغایرت‌ها به‌موقع پیگیری و اصلاح شده‌اند؟",
            "آیا تغییرات پارامترهای سیستم، سرفصل‌ها و دسترسی‌های ممتاز (Admin) ثبت و بازبینی دوره‌ای می‌شوند؟",
            "آیا نقاط ضعف کنترل داخلی و مغایرت‌های تکرارشونده شناسایی و به مدیریت ارشد یا کمیته حسابرسی گزارش شده‌اند؟",
            "آیا آزمون کفایت طراحی و اثربخشی عملیاتی کنترل‌های کلیدی در چرخه‌های مالی مستندسازی شده است؟",
        ],
    },
    {
        "code": "CHK-CASH",
        "title": "چک‌لیست رسیدگی به وجوه نقد، بانک‌ها و تنخواه‌گردان",
        "category": "دارایی‌های جاری",
        "description": "تاییدیه بانکی، صورت مغایرت بانکی، شمارش صندوق و بررسی تنخواه‌گردان‌ها.",
        "items": [
            "آیا تاییدیه بانکی مستقیم برای کلیه حساب‌های فعال، راکد و مسدود شده در پایان سال مالی اخذ و تطبیق شده است؟",
            "آیا صورت مغایرت بانکی پایان سال تهیه و اقلام باز (چک‌های معوق، واریزی‌های در راه و برداشت‌های ثبت‌نشده) بررسی شده‌اند؟",
            "آیا موجودی صندوق‌ها و تنخواه‌گردان‌ها در پایان دوره شمارش فیزیکی و با مانده دفاتر و اسناد هزینه‌ای تطبیق داده شده است؟",
            "آیا حساب‌های ارزی بر اساس نرخ تسعیر معتبر پایان دوره به‌درستی تسعیر و سود/زیان تسعیر ارز ثبت شده است؟",
            "آیا محدودیت‌های برداشت، توقیف یا وثایق بانکی (مسدودی بابت تسهیلات/ضمانت‌نامه) شناسایی و افشا شده‌اند؟",
            "آیا انتقالات بین‌بانکی و وجوه نقد در راه حوالی پایان دوره مالی از نظر انقطاع زمانی (Cut-off) کنترل شده‌اند؟",
            "آیا کنترل‌های مربوط به صدور چک، امضای هم‌زمان، نگهداری دسته‌چک‌های سفید و ابطال چک‌های باطل‌شده رعایت شده است؟",
        ],
    },
    {
        "code": "CHK-AR-REV",
        "title": "چک‌لیست حساب‌های دریافتنی، فروش و درآمدها",
        "category": "درآمد و مطالبات",
        "description": "انقطاع زمانی فروش، تاییدیه بدهکاران، ذخیره مطالبات مشکوک‌الوصول و سامانه مودیان.",
        "items": [
            "آیا آزمون انقطاع زمانی (Cut-off) فروش، ارسال کالا/ارائه خدمات و برگشت از فروش در حوالی پایان سال انجام شده است؟",
            "آیا برای مانده‌های بااهمیت حساب‌ها و اسناد دریافتنی تاییدیه بدهکاران ارسال و مغایرت‌ها و دریافت‌های بعد از تاریخ ترازنامه بررسی شده‌اند؟",
            "آیا جدول سنی مطالبات تهیه و کفایت ذخیره مطالبات مشکوک‌الوصول بر اساس سابقه وصول و ریسک اعتباری ارزیابی شده است؟",
            "آیا مبالغ فروش و برگشت از فروش ثبت‌شده در دفاتر با صورتحساب‌های الکترونیکی سامانه مودیان و گزارش ارزش افزوده تطبیق دارد؟",
            "آیا معاملات و مطالبات با اشخاص وابسته تفکیک و شرایط عادی تجاری، نرخ‌گذاری و افشای آن‌ها بررسی شده است؟",
            "آیا شرایط شناسایی درآمد (تحویل کالا، انتقال مخاطرات و مزایا، پیشرفت کار یا تحقق خدمات) با استانداردهای حسابداری مطابقت دارد؟",
            "آیا اسناد دریافتنی تضمینی، تنزیل‌شده، واخواست‌شده یا در جریان وصول به‌درستی طبقه‌بندی و ثبت شده‌اند؟",
        ],
    },
    {
        "code": "CHK-INV",
        "title": "چک‌لیست موجودی مواد و کالا و بهای تمام‌شده",
        "category": "دارایی‌های جاری",
        "description": "نظارت بر انبارگردانی، قیمت‌گذاری موجودی‌ها، اقلام ناباب و جذب سربار.",
        "items": [
            "آیا تیم حسابرسی بر عملیات شمارش فیزیکی پایان دوره نظارت داشته و برگه‌های شمارش و کنترل‌های انبارگردانی بررسی شده‌اند؟",
            "آیا مغایرت‌های انبارگردانی (کسری و اضافات) بررسی، دلیل آن‌ها مشخص و پس از تایید، تعدیل و ثبت شده‌اند؟",
            "آیا روش قیمت‌گذاری موجودی‌ها (میانگین موزون / FIFO / شناسایی ویژه) با استانداردهای حسابداری و ثبات رویه مطابقت دارد؟",
            "آیا موجودی‌های راکد، کندگردش، ناباب و آسیب‌دیده شناسایی و به خالص ارزش فروش (NRV) کاهش یافته‌اند؟",
            "آیا تخصیص سربار تولید، ظرفیت واقعی و تفکیک هزینه‌های جذب‌نشده در بهای تمام‌شده کالای فروش‌رفته بررسی شده است؟",
            "آیا موجودی‌های امانی نزد دیگران و موجودی‌های متعلق به دیگران نزد واحد مورد رسیدگی به‌درستی تفکیک و کنترل شده‌اند؟",
            "آیا انقطاع زمانی رسیدهای انبار، حواله‌های خروج و اسناد حمل در پایان دوره مالی آزمون و مستند شده است؟",
        ],
    },
    {
        "code": "CHK-FA",
        "title": "چک‌لیست دارایی‌های ثابت مشهود و نامشهود",
        "category": "دارایی‌های غیرجاری",
        "description": "اضافات و اسقاط دارایی‌ها، محاسبه استهلاک، مالکیت و تجدید ارزیابی.",
        "items": [
            "آیا اسناد مالکیت املاک، وسایل نقلیه و دارایی‌های عمده کنترل و از نبود رهن، توقیف یا محدودیت حقوقی اطمینان حاصل شده است؟",
            "آیا اضافات دارایی‌های ثابت در طی سال بررسی و مخارج جاری از مخارج سرمایه‌ای به‌درستی تفکیک شده‌اند؟",
            "آیا محاسبه هزینه استهلاک و استهلاک انباشته با عمر مفید، روش و نرخ‌های مصوب و تاریخ بهره‌برداری مطابقت دارد؟",
            "آیا فروش، اسقاط، انتقال یا برکناری دارایی‌ها به‌درستی از دفاتر حذف و سود یا زیان ناشی از آن شناسایی شده است؟",
            "آیا دارایی‌های در جریان تکمیل و دارایی‌های نامشهود از نظر پیشرفت کار، سرمایهizable بودن مخارج و کاهش ارزش بررسی شده‌اند؟",
            "آیا نشانه‌های کاهش ارزش دارایی‌ها یا تجدید ارزیابی دارایی‌های ثابت مشهود طبق استانداردهای حسابداری بررسی و مستند شده است؟",
            "آیا فهرست تفصیلی دارایی‌های ثابت با حساب کل، انبارگردانی/بازدید فیزیکی و یادداشت‌های توضیحی صورت‌های مالی تطبیق دارد؟",
        ],
    },
    {
        "code": "CHK-TAX",
        "title": "چک‌لیست تطبیق مالیاتی، بیمه و تکالیف قانونی",
        "category": "قوانین و مقررات",
        "description": "بررسی اظهارنامه‌ها، مالیات حقوق، ارزش افزوده، تکلیفی و لیست‌های بیمه.",
        "items": [
            "آیا اظهارنامه مالیات بر عملکرد، ترازنامه، حساب سود و زیان و دفاتر قانونی در مهلت مقرر تنظیم و تسلیم شده‌اند؟",
            "آیا مالیات حقوق و دستمزد کارکنان و مدیران مطابق نرخ‌ها و بخشنامه‌های سال جاری محاسبه و پرداخت شده است؟",
            "آیا اظهارنامه‌های مالیات بر ارزش افزوده و گزارش معاملات فصلی / سامانه مودیان با دفاتر و فروش/خرید تطبیق داده شده‌اند؟",
            "آیا کسور مالیات تکلیفی قراردادها، پیمانکاران، اجاره و حق‌الزحمه به‌درستی کسر و به سازمان امور مالیاتی پرداخت شده است؟",
            "آیا لیست‌های حق بیمه تامین اجتماعی با لیست حقوق و مزایا مطابقت دارد و بدهی‌های معوق یا جرائم احتمالی بررسی شده‌اند؟",
            "آیا ذخیره مالیات عملکرد، اختلافات و اوراق تشخیص/قطعی مالیاتی سنوات گذشته ارزیابی و به‌درستی ثبت یا افشا شده‌اند؟",
        ],
    },
    {
        "code": "CHK-COMP",
        "title": "چک‌لیست کنترل کیفیت و تکمیل پرونده حسابرسی",
        "category": "پایان کار و گزارشگری",
        "description": "بررسی کفایت شواهد، رویدادهای پس از تاریخ ترازنامه، تاییدیه مدیران و جمع‌بندی نهایی.",
        "items": [
            "آیا تمام کاربرگ‌های حسابرسی دارای عنوان، شماره ارجاع، تاریخ، امضای تهیه‌کننده و بازبین و ارتباط منطقی با اهداف رسیدگی هستند؟",
            "آیا رویدادهای بعد از تاریخ ترازنامه تا تاریخ گزارش حسابرس (تعدیلی و غیرتعدیلی) بررسی و مستند شده‌اند؟",
            "آیا دعاوی حقوقی، پرونده‌های قضایی و بدهی‌های احتمالی از طریق استعلام از مشاور حقوقی و بررسی سوابق بررسی شده‌اند؟",
            "آیا جدول جمع‌بندی تحریف‌های اصلاح‌نشده تهیه و اثر تجمعی و منفرد آن بر اظهارنظر حسابرس ارزیابی شده است؟",
            "آیا تاییدیه کتبی مدیران واحد مورد رسیدگی دریافت، تاریخ‌گذاری و در پرونده نهایی بایگانی شده است؟",
            "آیا تداوم فعالیت واحد مورد رسیدگی ارزیابی و کفایت شواهد حسابرسی برای پشتیبانی از اظهارنظر تایید شده است؟",
        ],
    },
    {
        "code": "CHK-AP-EXP",
        "title": "چک‌لیست حساب‌های پرداختنی، خرید و هزینه‌ها",
        "category": "بدهی‌ها و هزینه‌ها",
        "description": "بررسی فرآیند سفارش و دریافت کالا، انقطاع زمانی خرید و هزینه‌ها و تاییدیه بستانکاران.",
        "items": [
            "آیا تطبیق سه‌جانبه (درخواست/سفارش خرید، رسید انبار و فاکتور فروشنده) برای خریدهای بااهمیت کنترل شده است؟",
            "آیا آزمون انقطاع زمانی خرید و هزینه‌های پایان دوره برای شناسایی بدهی‌ها و هزینه‌های ثبت‌نشده انجام شده است؟",
            "آیا برای مانده‌های عمده حساب‌ها و اسناد پرداختنی تاییدیه بستانکاران ارسال و مغایرت‌ها و پرداخت‌های آتی بررسی شده‌اند؟",
            "آیا ذخیره هزینه‌های معوق (آب، برق، گاز، مخابرات، حقوق، پاداش و خدمات) بر مبنای مستندات معتبر محاسبه و ثبت شده است؟",
            "آیا هزینه‌های غیرقابل قبول مالیاتی (ماده ۱۴۸ ق.م.م و سایر مقررات) در محاسبات مالیاتی شناسایی و تفکیک شده‌اند؟",
            "آیا پیش‌پرداخت‌های خرید کالا و خدمات و تسویه به‌موقع آن‌ها با رسید کالا یا ارائه خدمات بررسی و کنترل شده‌اند؟",
        ],
    },
    {
        "code": "CHK-PAY",
        "title": "چک‌لیست حقوق و دستمزد، مزایا و ذخیره سنوات خدمت",
        "category": "منابع انسانی و مزایا",
        "description": "مطابقت لیست حقوق با احکام کارگزینی، محاسبه ذخیره مزایای پایان خدمت و کسور قانونی.",
        "items": [
            "آیا اطلاعات پرسنلی، نرخ‌های حقوق، اضافه‌کار و مزایا در لیست دستمزد با احکام کارگزینی، قراردادها و مصوبات تطبیق دارد؟",
            "آیا ذخیره مزایای پایان خدمت کارکنان (سنوات) تا پایان دوره مالی بر اساس آخرین حقوق و سنوات خدمت محاسبه و ثبت شده است؟",
            "آیا مانده مرخصی‌های ذخیره‌شده کارکنان طبق مقررات قانون کار و آیین‌نامه داخلی برآورد و ذخیره لازم منظور شده است؟",
            "آیا پرداخت‌های حقوق و مزایا از طریق سیستم بانکی با لیست‌های تاییدشده و ثبت‌های حسابداری تطبیق داده شده است؟",
            "آیا کسور قانونی (بیمه تامین اجتماعی، مالیات حقوق، اقساط وام پرسنلی و مساعده) به‌درستی محاسبه، کسر و واریز شده‌اند؟",
            "آیا تغییرات عمده در تعداد پرسنل، استخدام‌ها، تسویه‌حساب‌ها و پاداش‌های پایان سال بررسی و مستند شده‌اند؟",
        ],
    },
    {
        "code": "CHK-LOAN",
        "title": "چک‌لیست تسهیلات مالی، سود تضمین‌شده و تضامین",
        "category": "تامین مالی",
        "description": "بررسی قراردادهای بانکی، تفکیک حصه جاری و بلندمدت، محاسبه هزینه مالی و وثایق.",
        "items": [
            "آیا جدول اقساط و مانده تسهیلات مالی بررسی و حصه جاری از غیرجاری به‌درستی در ترازنامه تفکیک شده است؟",
            "آیا هزینه مالی (سود و کارمزد تسهیلات) دوره جاری طبق اصل تطابق محاسبه و شناسایی شده و تاییدیه مانده تسهیلات اخذ شده است؟",
            "آیا جرائم دیرکرد، وجه التزام و تسهیلات سررسیدگذشته/معوق بررسی و آثار مالی و قانونی آن‌ها منظور شده است؟",
            "آیا کلیه وثایق، تضامین، رهن‌ها و ضمانت‌نامه‌های بانکی صادره یا دریافت‌شده شناسایی و در یادداشت‌های توضیحی افشا شده‌اند؟",
            "آیا محل مصرف تسهیلات دریافتی با مفاد قراردادهای تسهیلاتی و اهداف اعلام‌شده مطابقت دارد؟",
        ],
    },
    {
        "code": "CHK-EQ-RPT",
        "title": "چک‌لیست سرمایه، اندوخته‌ها، اشخاص وابسته و افشای یادداشت‌ها",
        "category": "حقوق مالکانه و افشا",
        "description": "بررسی مصوبات مجامع، اندوخته قانونی، سود سهام مصوب، معاملات ماده ۱۲۹ و افشاهای استاندارد.",
        "items": [
            "آیا تغییرات سرمایه ثبت‌شده، افزایش سرمایه یا سلب حق تقدم با آگهی‌های روزنامه رسمی و مصوبات مجمع عمومی مطابقت دارد؟",
            "آیا اندوخته قانونی مطابق ماده ۱۴۰ اصلاحیه قانون تجارت (۵ درصد سود خالص تا ۱۰ درصد سرمایه) و سایر اندوخته‌ها منظور شده است؟",
            "آیا سود سهام مصوب مجمع، تقسیم سود و زمان‌بندی پرداخت آن مطابق مهلت‌های قانونی کنترل و ثبت شده است؟",
            "آیا معاملات و مانده‌های مشمول ماده ۱۲۹ اصلاحیه قانون تجارت (اشخاص وابسته) شناسایی، بررسی و در گزارش و یادداشت‌ها افشا شده‌اند؟",
            "آیا چک‌لیست افشای استانداردهای حسابداری ایران برای صورت‌های مالی و یادداشت‌های همراه تکمیل و کنترل شده است؟",
            "آیا صورت تغییرات در حقوق مالکانه و صورت جریان وجوه نقد با اقلام ترازنامه و سود و زیان کاملاً همخوانی دارد؟",
        ],
    },
]

class AuditChecklistService:
    VALID_STATUSES = (
        "انجام‌نشده",
        "در حال انجام",
        "انجام‌شده",
        "دارای مغایرت",
        "موضوعیت ندارد",
    )

    def __init__(self, db_path=None):
        self.db_path = str(db_path or DATABASE_PATH)
        ensure_schema(self.db_path)

    def _check_project(self, conn, project_id):
        if not project_id or not conn.execute("SELECT 1 FROM projects WHERE id=?", (project_id,)).fetchone():
            raise ValueError("پرونده حسابرسی معتبر نیست.")

    def get_checklist_by_code(self, project_id, code):
        code_norm = str(code or "").strip().upper()
        for chk in self.list_checklists(project_id):
            if str(chk.get("code") or "").strip().upper() == code_norm:
                full = dict(chk)
                full["items"] = self.get_items(chk["id"])
                return full
        return None

    def seed_default_checklists(self, project_id, created_by="سیستم"):
        """Load standard audit checklists for a project if not already seeded."""
        created_ids = []
        with connect(self.db_path) as conn:
            self._check_project(conn, project_id)
            for tpl in DEFAULT_CHECKLIST_TEMPLATES:
                exists = conn.execute(
                    "SELECT id FROM audit_checklists WHERE project_id=? AND code=?",
                    (project_id, tpl["code"]),
                ).fetchone()
                if exists:
                    continue
                cur = conn.execute(
                    """INSERT INTO audit_checklists(project_id, code, title, category, description, status, created_by)
                       VALUES(?,?,?,?,?,?,?)""",
                    (project_id, tpl["code"], tpl["title"], tpl["category"], tpl["description"], "در حال تکمیل", created_by),
                )
                cid = cur.lastrowid
                for idx, qtext in enumerate(tpl["items"], 1):
                    conn.execute(
                        """INSERT INTO audit_checklist_items(checklist_id, item_no, question_text, status)
                           VALUES(?,?,?,?)""",
                        (cid, idx, qtext, "انجام‌نشده"),
                    )
                conn.execute(
                    "INSERT INTO audit_checklist_history(project_id, checklist_id, action, details) VALUES(?,?,?,?)",
                    (project_id, cid, "CREATE_TEMPLATE", tpl["title"]),
                )
                created_ids.append(cid)
        return created_ids

    def create_checklist(self, project_id, title, category="عمومی", code="", description="", items=None, created_by=""):
        title = str(title or "").strip()
        if not title:
            raise ValueError("عنوان چک‌لیست الزامی است.")
        items = [str(x).strip() for x in (items or []) if str(x).strip()]
        with connect(self.db_path) as conn:
            self._check_project(conn, project_id)
            cur = conn.execute(
                """INSERT INTO audit_checklists(project_id, code, title, category, description, status, created_by)
                   VALUES(?,?,?,?,?,?,?)""",
                (project_id, str(code or "").strip(), title, str(category or "عمومی").strip(), str(description or "").strip(), "در حال تکمیل", str(created_by or "").strip()),
            )
            cid = cur.lastrowid
            for idx, qtext in enumerate(items, 1):
                conn.execute(
                    """INSERT INTO audit_checklist_items(checklist_id, item_no, question_text, status)
                       VALUES(?,?,?,?)""",
                    (cid, idx, qtext, "انجام‌نشده"),
                )
            conn.execute(
                "INSERT INTO audit_checklist_history(project_id, checklist_id, action, details) VALUES(?,?,?,?)",
                (project_id, cid, "CREATE", title),
            )
            return cid

    def add_item(self, checklist_id, question_text, owner="", due_date=""):
        question_text = str(question_text or "").strip()
        if not question_text:
            raise ValueError("متن بند چک‌لیست الزامی است.")
        with connect(self.db_path) as conn:
            row = conn.execute("SELECT project_id FROM audit_checklists WHERE id=?", (checklist_id,)).fetchone()
            if not row:
                raise ValueError("چک‌لیست انتخاب‌شده یافت نشد.")
            max_no = conn.execute(
                "SELECT COALESCE(MAX(item_no), 0) FROM audit_checklist_items WHERE checklist_id=?",
                (checklist_id,),
            ).fetchone()[0]
            cur = conn.execute(
                """INSERT INTO audit_checklist_items(checklist_id, item_no, question_text, status, owner, due_date)
                   VALUES(?,?,?,?,?,?)""",
                (checklist_id, max_no + 1, question_text, "انجام‌نشده", str(owner or "").strip(), str(due_date or "").strip()),
            )
            item_id = cur.lastrowid
            conn.execute(
                "INSERT INTO audit_checklist_history(project_id, checklist_id, item_id, action, details) VALUES(?,?,?,?,?)",
                (row[0], checklist_id, item_id, "ADD_ITEM", question_text[:120]),
            )
            self._recompute_checklist_status(conn, checklist_id)
            return item_id

    def update_item(self, item_id, status, explanation="", evidence_ref="", owner="", due_date=""):
        status = str(status or "").strip()
        if status not in self.VALID_STATUSES:
            raise ValueError("وضعیت انتخاب‌شده معتبر نیست.")
        explanation = str(explanation or "").strip()
        evidence_ref = str(evidence_ref or "").strip()
        if status in ("دارای مغایرت", "موضوعیت ندارد") and not (explanation or evidence_ref):
            raise ValueError("برای وضعیت «دارای مغایرت» یا «موضوعیت ندارد» ثبت توضیح یا ارجاع مدرک الزامی است.")
        with connect(self.db_path) as conn:
            row = conn.execute(
                """SELECT i.checklist_id, c.project_id
                   FROM audit_checklist_items i
                   JOIN audit_checklists c ON c.id = i.checklist_id
                   WHERE i.id=?""",
                (item_id,),
            ).fetchone()
            if not row:
                raise ValueError("بند چک‌لیست یافت نشد.")
            checklist_id, project_id = row
            conn.execute(
                """UPDATE audit_checklist_items
                   SET status=?, explanation=?, evidence_ref=?, owner=?, due_date=?, updated_at=CURRENT_TIMESTAMP
                   WHERE id=?""",
                (status, explanation, evidence_ref, str(owner or "").strip(), str(due_date or "").strip(), item_id),
            )
            conn.execute(
                "INSERT INTO audit_checklist_history(project_id, checklist_id, item_id, action, details) VALUES(?,?,?,?,?)",
                (project_id, checklist_id, item_id, "UPDATE_ITEM", status),
            )
            self._recompute_checklist_status(conn, checklist_id)

    def complete_checklist(self, checklist_id, mark_remaining_status="انجام‌شده", explanation="", evidence_ref="", owner=""):
        mark_remaining_status = str(mark_remaining_status or "انجام‌شده").strip()
        if mark_remaining_status not in ("انجام‌شده", "موضوعیت ندارد"):
            raise ValueError("وضعیت تکمیل دسته‌جمعی فقط می‌تواند «انجام‌شده» یا «موضوعیت ندارد» باشد.")
        explanation = str(explanation or "").strip()
        evidence_ref = str(evidence_ref or "").strip()
        if mark_remaining_status == "موضوعیت ندارد" and not (explanation or evidence_ref):
            raise ValueError("برای وضعیت «موضوعیت ندارد» ثبت توضیح یا ارجاع مدرک الزامی است.")
        with connect(self.db_path) as conn:
            chk = conn.execute(
                "SELECT id, project_id FROM audit_checklists WHERE id=?",
                (checklist_id,),
            ).fetchone()
            if not chk:
                raise ValueError("چک‌لیست یافت نشد.")
            _, project_id = chk
            pending_items = conn.execute(
                """SELECT id, explanation, evidence_ref, owner
                   FROM audit_checklist_items
                   WHERE checklist_id=? AND status='انجام‌نشده'""",
                (checklist_id,),
            ).fetchall()
            updated_count = 0
            for item_id, cur_exp, cur_ev, cur_owner in pending_items:
                final_exp = explanation or (cur_exp or "")
                final_ev = evidence_ref or (cur_ev or "")
                final_owner = str(owner or "").strip() or (cur_owner or "")
                if mark_remaining_status == "موضوعیت ندارد" and not (final_exp or final_ev):
                    final_exp = "مورد در این پرونده موضوعیت ندارد."
                conn.execute(
                    """UPDATE audit_checklist_items
                       SET status=?, explanation=?, evidence_ref=?, owner=?, updated_at=CURRENT_TIMESTAMP
                       WHERE id=?""",
                    (mark_remaining_status, final_exp, final_ev, final_owner, item_id),
                )
                conn.execute(
                    "INSERT INTO audit_checklist_history(project_id, checklist_id, item_id, action, details) VALUES(?,?,?,?,?)",
                    (project_id, checklist_id, item_id, "COMPLETE_CHECKLIST", mark_remaining_status),
                )
                updated_count += 1
            self._recompute_checklist_status(conn, checklist_id)
            conn.execute(
                "INSERT INTO audit_checklist_history(project_id, checklist_id, item_id, action, details) VALUES(?,?,?,?,?)",
                (project_id, checklist_id, None, "COMPLETE_CHECKLIST_SUMMARY", f"تعداد بند تکمیل‌شده: {updated_count}"),
            )
            return {"checklist_id": checklist_id, "updated_items_count": updated_count}

    def _recompute_checklist_status(self, conn, checklist_id):
        rows = conn.execute(
            "SELECT status FROM audit_checklist_items WHERE checklist_id=?",
            (checklist_id,),
        ).fetchall()
        if not rows:
            return
        statuses = [r[0] for r in rows]
        if any(s == "دارای مغایرت" for s in statuses):
            new_status = "دارای مغایرت"
        elif all(s in ("انجام‌شده", "موضوعیت ندارد") for s in statuses):
            new_status = "تکمیل‌شده"
        else:
            new_status = "در حال تکمیل"
        conn.execute(
            "UPDATE audit_checklists SET status=?, updated_at=CURRENT_TIMESTAMP WHERE id=?",
            (new_status, checklist_id),
        )

    def list_checklists(self, project_id):
        with connect(self.db_path) as conn:
            self._check_project(conn, project_id)
            cur = conn.execute(
                """SELECT c.id, c.project_id, c.code, c.title, c.category, c.description, c.status, c.created_by, c.updated_at,
                          COUNT(i.id) AS total_items,
                          SUM(CASE WHEN i.status IN ('انجام‌شده', 'موضوعیت ندارد') THEN 1 ELSE 0 END) AS done_items,
                          SUM(CASE WHEN i.status = 'دارای مغایرت' THEN 1 ELSE 0 END) AS issue_items
                   FROM audit_checklists c
                   LEFT JOIN audit_checklist_items i ON i.checklist_id = c.id
                   WHERE c.project_id=?
                   GROUP BY c.id
                   ORDER BY c.id""",
                (project_id,),
            )
            names = [d[0] for d in cur.description]
            result = []
            for r in cur.fetchall():
                d = dict(zip(names, r))
                total = d["total_items"] or 0
                done = d["done_items"] or 0
                d["issue_items"] = d["issue_items"] or 0
                d["done_items"] = done
                d["completion_percent"] = round((done / total) * 100, 1) if total else 0.0
                result.append(d)
            return result

    def get_items(self, checklist_id):
        with connect(self.db_path) as conn:
            cur = conn.execute(
                "SELECT * FROM audit_checklist_items WHERE checklist_id=? ORDER BY item_no, id",
                (checklist_id,),
            )
            names = [d[0] for d in cur.description]
            return [dict(zip(names, r)) for r in cur.fetchall()]

    def summary(self, project_id):
        lists = self.list_checklists(project_id)
        total_lists = len(lists)
        total_items = sum(x["total_items"] for x in lists)
        done_items = sum(x["done_items"] for x in lists)
        issue_items = sum(x["issue_items"] for x in lists)
        pct = round((done_items / total_items) * 100, 1) if total_items else 0.0
        return {
            "checklist_count": total_lists,
            "item_count": total_items,
            "completed_item_count": done_items,
            "issue_item_count": issue_items,
            "completion_percent": pct,
        }

    def export_project_checklists_csv(self, project_id, output_path):
        """Export all checklists and items of a project to UTF-8 BOM CSV."""
        out = Path(output_path)
        lists = self.list_checklists(project_id)
        rows = []
        for chk in lists:
            items = self.get_items(chk["id"])
            for it in items:
                rows.append([
                    chk["code"],
                    chk["title"],
                    chk["category"],
                    chk["status"],
                    it["item_no"],
                    it["question_text"],
                    it["status"],
                    it["explanation"],
                    it["evidence_ref"],
                    it["owner"],
                    it["due_date"],
                ])
        with out.open("w", encoding="utf-8-sig", newline="") as f:
            writer = csv.writer(f)
            writer.writerow([
                "کد چک‌لیست",
                "عنوان چک‌لیست",
                "دسته‌بندی",
                "وضعیت کلی",
                "ردیف بند",
                "شرح بند / پرسش",
                "وضعیت اجرا",
                "توضیحات / نتیجه بررسی",
                "ارجاع کاربرگ / سند",
                "مسئول",
                "سررسید",
            ])
            writer.writerows(rows)
        return len(rows)

    def export_project_checklists_xlsx(self, project_id, output_path):
        """Export project checklists and summary to a formatted Excel (.xlsx) workbook."""
        try:
            import openpyxl
            from openpyxl.styles import Font, PatternFill, Alignment
        except ImportError as exc:
            raise RuntimeError("کتابخانه openpyxl برای خروجی اکسل نصب نیست.") from exc

        out = Path(output_path)
        lists = self.list_checklists(project_id)
        wb = openpyxl.Workbook()

        # Sheet 1: Summary
        ws_sum = wb.active
        ws_sum.title = "خلاصه چک‌لیست‌ها"
        ws_sum.sheet_view.rightToLeft = True
        headers_sum = ["کد", "عنوان چک‌لیست", "دسته‌بندی", "کل بندها", "انجام‌شده", "دارای مغایرت", "درصد پیشرفت", "وضعیت"]
        ws_sum.append(headers_sum)

        header_fill = PatternFill(start_color="1F3B5B", end_color="1F3B5B", fill_type="solid")
        header_font = Font(name="Tahoma", size=10, bold=True, color="FFFFFF")
        body_font = Font(name="Tahoma", size=10)

        for cell in ws_sum[1]:
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal="right", vertical="center")

        for chk in lists:
            ws_sum.append([
                chk["code"],
                chk["title"],
                chk["category"],
                chk["total_items"],
                chk["done_items"],
                chk["issue_items"],
                chk["completion_percent"],
                chk["status"],
            ])
        for row in ws_sum.iter_rows(min_row=2):
            for cell in row:
                cell.font = body_font
                cell.alignment = Alignment(horizontal="right", vertical="center")

        # Sheet 2: Detailed Items
        ws_det = wb.create_sheet("جزئیات بندها")
        ws_det.sheet_view.rightToLeft = True
        headers_det = [
            "کد چک‌لیست", "عنوان چک‌لیست", "دسته‌بندی", "ردیف بند",
            "شرح بند / پرسش", "وضعیت اجرا", "توضیحات", "ارجاع مدرک", "مسئول", "سررسید",
        ]
        ws_det.append(headers_det)
        for cell in ws_det[1]:
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal="right", vertical="center")

        detail_count = 0
        for chk in lists:
            for it in self.get_items(chk["id"]):
                ws_det.append([
                    chk["code"],
                    chk["title"],
                    chk["category"],
                    it["item_no"],
                    it["question_text"],
                    it["status"],
                    it["explanation"],
                    it["evidence_ref"],
                    it["owner"],
                    it["due_date"],
                ])
                detail_count += 1
        for row in ws_det.iter_rows(min_row=2):
            for cell in row:
                cell.font = body_font
                cell.alignment = Alignment(horizontal="right", vertical="center", wrap_text=True)

        for ws in (ws_sum, ws_det):
            for col in ws.columns:
                max_len = max(len(str(c.value or "")) for c in col)
                ws.column_dimensions[col[0].column_letter].width = min(max(max_len + 4, 14), 52)

        wb.save(out)
        return detail_count

    def promote_item_to_finding(self, item_id, severity="متوسط"):
        """Convert a discrepant checklist item into an official audit finding in `findings`."""
        with connect(self.db_path) as conn:
            row = conn.execute(
                """SELECT i.id, i.checklist_id, i.item_no, i.question_text, i.status, i.explanation, i.evidence_ref, i.owner,
                          c.project_id, c.code, c.title
                   FROM audit_checklist_items i
                   JOIN audit_checklists c ON c.id = i.checklist_id
                   WHERE i.id=?""",
                (item_id,),
            ).fetchone()
            if not row:
                raise ValueError("بند چک‌لیست یافت نشد.")
            _, checklist_id, item_no, qtext, status, explanation, evidence_ref, owner, project_id, ccode, ctitle = row
            if status != "دارای مغایرت":
                raise ValueError("فقط بندهایی با وضعیت «دارای مغایرت» قابل تبدیل به یافته حسابرسی هستند.")

            prefix = f"[{ccode}] " if ccode else ""
            finding_title = f"{prefix}{ctitle} - بند {item_no}"
            cond_parts = [f"شرح بند چک‌لیست: {qtext}"]
            if explanation:
                cond_parts.append(f"توضیح حسابرس: {explanation}")
            if evidence_ref:
                cond_parts.append(f"ارجاع مدرک/کاربرگ: {evidence_ref}")
            condition_text = " | ".join(cond_parts)

            cols_info = {r[1] for r in conn.execute("PRAGMA table_info(findings)").fetchall()}
            insert_cols = ["project_id", "title"]
            insert_vals = [project_id, finding_title]
            optional_pairs = [
                ("severity", severity),
                ("status", "باز"),
                ("owner", owner or ""),
                ("finding_type", "چک‌لیست حسابرسی"),
                ("condition_text", condition_text),
                ("criteria_text", qtext),
                ("action_text", "اصلاح فرآیند و تکمیل مستندات مطابق الزامات بند چک‌لیست"),
            ]
            for col_name, col_val in optional_pairs:
                if col_name in cols_info:
                    insert_cols.append(col_name)
                    insert_vals.append(col_val)

            placeholders = ",".join("?" for _ in insert_cols)
            cur = conn.execute(
                f"INSERT INTO findings({','.join(insert_cols)}) VALUES({placeholders})",
                insert_vals,
            )
            finding_id = cur.lastrowid
            new_ev = f"{evidence_ref} | یافته #{finding_id}".strip(" |")
            conn.execute(
                "UPDATE audit_checklist_items SET evidence_ref=?, updated_at=CURRENT_TIMESTAMP WHERE id=?",
                (new_ev, item_id),
            )
            conn.execute(
                "INSERT INTO audit_checklist_history(project_id, checklist_id, item_id, action, details) VALUES(?,?,?,?,?)",
                (project_id, checklist_id, item_id, "PROMOTE_FINDING", f"finding_id={finding_id}"),
            )
            return finding_id

    def export_project_checklists_json(self, project_id, output_path):
        """Export project checklists and items to a portable JSON archive file."""
        import json
        out = Path(output_path)
        lists = self.list_checklists(project_id)
        payload = {
            "project_id": project_id,
            "summary": self.summary(project_id),
            "checklists": [],
        }
        for chk in lists:
            c_copy = dict(chk)
            c_copy["items"] = self.get_items(chk["id"])
            payload["checklists"].append(c_copy)
        out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        return len(lists)

    def discrepancy_overview(self, project_id):
        """Return discrepancy, missing-evidence, and finding-linked counts for a project."""
        lists = self.list_checklists(project_id)
        discrepant_items = []
        missing_evidence_items = []
        linked_to_finding_count = 0

        for chk in lists:
            for it in self.get_items(chk["id"]):
                ev = str(it.get("evidence_ref") or "").strip()
                if "یافته #" in ev:
                    linked_to_finding_count += 1
                if it.get("status") == "دارای مغایرت":
                    item_rec = dict(it)
                    item_rec["checklist_code"] = chk["code"]
                    item_rec["checklist_title"] = chk["title"]
                    item_rec["category"] = chk["category"]
                    item_rec["promoted_to_finding"] = "یافته #" in ev
                    discrepant_items.append(item_rec)
                    if not ev:
                        missing_evidence_items.append(item_rec)

        return {
            "discrepant_count": len(discrepant_items),
            "missing_evidence_count": len(missing_evidence_items),
            "linked_to_finding_count": linked_to_finding_count,
            "discrepant_items": discrepant_items,
        }

    def export_checklist_signoff_report(self, project_id, output_path, prepared_by="حسابرس", reviewed_by="سرپرست / مدیر"):
        """Generate a clean Persian Markdown/text sign-off and discrepancy report for file archival."""
        out = Path(output_path)
        lists = self.list_checklists(project_id)
        summ = self.summary(project_id)
        disc = self.discrepancy_overview(project_id)

        lines = [
            f"# گزارش وضعیت و امضای چک‌لیست‌های حسابرسی (پرونده #{project_id})",
            "",
            "## خلاصه اجرایی تکمیل چک‌لیست‌ها",
            f"- تعداد کل چک‌لیست‌ها: {summ['checklist_count']}",
            f"- تعداد کل بندها: {summ['item_count']}",
            f"- بندهای انجام‌شده / موضوعیت ندارد: {summ['completed_item_count']}",
            f"- درصد پیشرفت کلی: {summ['completion_percent']}%",
            f"- بندهای دارای مغایرت: {disc['discrepant_count']}",
            f"- مغایرت‌های تبدیل‌شده به یافته: {disc['linked_to_finding_count']}",
            "",
            "## وضعیت تفکیکی چک‌لیست‌ها",
            "| کد | عنوان چک‌لیست | دسته‌بندی | کل بند | انجام‌شده | مغایرت | پیشرفت | وضعیت |",
            "|---|---|---|---|---|---|---|---|",
        ]
        for chk in lists:
            lines.append(
                f"| {chk['code']} | {chk['title']} | {chk['category']} | {chk['total_items']} | "
                f"{chk['done_items']} | {chk['issue_items']} | {chk['completion_percent']}% | {chk['status']} |"
            )

        lines.extend(["", "## فهرست بندهای دارای مغایرت و اقدام پیگیری"])
        if not disc["discrepant_items"]:
            lines.append("- هیچ بندی در وضعیت «دارای مغایرت» ثبت نشده است.")
        else:
            for d in disc["discrepant_items"]:
                linked_txt = "ثبت‌شده به‌عنوان یافته" if d["promoted_to_finding"] else "نیازمند تبدیل به یافته/پیگیری"
                lines.append(
                    f"- **[{d['checklist_code']}] {d['checklist_title']} — بند {d['item_no']}:** "
                    f"{d['question_text']} | توضیح: {d.get('explanation') or '—'} | "
                    f"ارجاع: {d.get('evidence_ref') or '—'} | وضعیت پیگیری: {linked_txt}"
                )

        lines.extend([
            "",
            "## تایید و امضای پرونده حسابرسی",
            f"- **تهیه‌کننده:** {prepared_by}",
            f"- **بازبین / سرپرست:** {reviewed_by}",
        ])
        out.write_text("\n".join(lines), encoding="utf-8")
        return len(lists)

    def export_checklist_signoff_docx(
        self,
        project_id,
        output_path,
        prepared_by="حسابرس",
        reviewed_by="سرپرست / مدیر",
    ):
        """Export a formatted RTL Persian Word (.docx) checklist sign-off & discrepancy report."""
        try:
            import docx
            from docx.enum.table import WD_TABLE_ALIGNMENT
            from docx.enum.text import WD_ALIGN_PARAGRAPH
            from docx.oxml import OxmlElement
            from docx.oxml.ns import qn
            from docx.shared import Pt, RGBColor
        except ImportError as exc:
            raise RuntimeError("کتابخانه python-docx برای خروجی Word (.docx) نصب نیست.") from exc

        out = Path(output_path)
        lists = self.list_checklists(project_id)
        summ = self.summary(project_id)
        disc = self.discrepancy_overview(project_id)

        doc = docx.Document()

        def set_rtl_paragraph(p, text="", bold=False, size=10.5, color_rgb=None, align=WD_ALIGN_PARAGRAPH.RIGHT):
            p.alignment = align
            pPr = p._p.get_or_add_pPr()
            pPr.append(OxmlElement("w:bidi"))
            if text:
                run = p.add_run(text)
                run.bold = bold
                run.font.name = "Tahoma"
                run.font.size = Pt(size)
                if color_rgb:
                    run.font.color.rgb = RGBColor(*color_rgb)
                rPr = run._r.get_or_add_rPr()
                rPr.append(OxmlElement("w:rtl"))
                rFonts = rPr.find(qn("w:rFonts"))
                if rFonts is None:
                    rFonts = OxmlElement("w:rFonts")
                    rPr.insert(0, rFonts)
                rFonts.set(qn("w:cs"), "Tahoma")
                rFonts.set(qn("w:ascii"), "Tahoma")
                rFonts.set(qn("w:hAnsi"), "Tahoma")
            return p

        def set_rtl_table(table, headers, rows_data):
            table.alignment = WD_TABLE_ALIGNMENT.CENTER
            tblPr = table._tbl.tblPr
            tblPr.append(OxmlElement("w:bidiVisual"))
            hdr_cells = table.rows[0].cells
            for i, h in enumerate(headers):
                hdr_cells[i].text = ""
                p = hdr_cells[i].paragraphs[0]
                set_rtl_paragraph(p, str(h), bold=True, size=9.5, color_rgb=(255, 255, 255))
                tcPr = hdr_cells[i]._tc.get_or_add_tcPr()
                shd = OxmlElement("w:shd")
                shd.set(qn("w:val"), "clear")
                shd.set(qn("w:color"), "auto")
                shd.set(qn("w:fill"), "1F3B5B")
                tcPr.append(shd)

            for r_idx, r_vals in enumerate(rows_data):
                row_cells = table.add_row().cells
                bg = "F8FAFC" if r_idx % 2 == 1 else "FFFFFF"
                for c_idx, val in enumerate(r_vals):
                    row_cells[c_idx].text = ""
                    p = row_cells[c_idx].paragraphs[0]
                    set_rtl_paragraph(p, str(val), bold=False, size=9.0)
                    tcPr = row_cells[c_idx]._tc.get_or_add_tcPr()
                    shd = OxmlElement("w:shd")
                    shd.set(qn("w:val"), "clear")
                    shd.set(qn("w:color"), "auto")
                    shd.set(qn("w:fill"), bg)
                    tcPr.append(shd)

        title_p = doc.add_paragraph()
        set_rtl_paragraph(
            title_p,
            f"گزارش وضعیت، مغایرت‌ها و امضای چک‌لیست‌های حسابرسی — پرونده #{project_id}",
            bold=True,
            size=14,
            color_rgb=(23, 37, 84),
        )

        set_rtl_paragraph(doc.add_paragraph(), "۱. خلاصه اجرایی وضعیت چک‌لیست‌ها", bold=True, size=11.5, color_rgb=(30, 58, 138))
        summary_bullets = [
            f"تعداد کل چک‌لیست‌ها: {summ['checklist_count']}",
            f"تعداد کل بندهای بررسی: {summ['item_count']}",
            f"بندهای انجام‌شده / موضوعیت ندارد: {summ['completed_item_count']}",
            f"درصد پیشرفت کلی: {summ['completion_percent']}%",
            f"تعداد بندهای دارای مغایرت: {disc['discrepant_count']}",
            f"مغایرت‌های ثبت‌شده به‌عنوان یافته حسابرسی: {disc['linked_to_finding_count']}",
        ]
        for b in summary_bullets:
            set_rtl_paragraph(doc.add_paragraph(), f"• {b}", bold=False, size=10)

        set_rtl_paragraph(doc.add_paragraph(), "۲. جدول وضعیت تفکیکی چک‌لیست‌ها", bold=True, size=11.5, color_rgb=(30, 58, 138))
        t_headers = ["کد", "عنوان چک‌لیست", "دسته‌بندی", "کل بند", "انجام‌شده", "مغایرت", "پیشرفت", "وضعیت"]
        t_rows = [
            [
                chk["code"],
                chk["title"],
                chk["category"],
                chk["total_items"],
                chk["done_items"],
                chk["issue_items"],
                f"{chk['completion_percent']}%",
                chk["status"],
            ]
            for chk in lists
        ]
        tbl = doc.add_table(rows=1, cols=len(t_headers))
        set_rtl_table(tbl, t_headers, t_rows)

        set_rtl_paragraph(doc.add_paragraph(), "۳. فهرست بندهای دارای مغایرت و وضعیت پیگیری", bold=True, size=11.5, color_rgb=(154, 52, 18))
        if not disc["discrepant_items"]:
            set_rtl_paragraph(doc.add_paragraph(), "هیچ بندی در وضعیت «دارای مغایرت» ثبت نشده است.", size=10)
        else:
            d_headers = ["چک‌لیست", "بند", "شرح بند", "توضیح حسابرس", "ارجاع مدرک/یافته", "وضعیت پیگیری"]
            d_rows = [
                [
                    d["checklist_code"],
                    d["item_no"],
                    d["question_text"],
                    d.get("explanation") or "—",
                    d.get("evidence_ref") or "—",
                    "تبدیل‌شده به یافته" if d["promoted_to_finding"] else "نیازمند پیگیری/یافته",
                ]
                for d in disc["discrepant_items"]
            ]
            dtbl = doc.add_table(rows=1, cols=len(d_headers))
            set_rtl_table(dtbl, d_headers, d_rows)

        set_rtl_paragraph(doc.add_paragraph(), "۴. تایید و امضای پرونده حسابرسی", bold=True, size=11.5, color_rgb=(30, 58, 138))
        set_rtl_paragraph(doc.add_paragraph(), f"تهیه‌کننده: {prepared_by}    |    امضا: ___________________", size=10)
        set_rtl_paragraph(doc.add_paragraph(), f"بازبین / سرپرست: {reviewed_by}    |    امضا: ___________________", size=10)

        doc.save(out)
        return len(lists)

    def export_checklist_signoff_html(
        self,
        project_id,
        output_path,
        prepared_by="حسابرس",
        reviewed_by="سرپرست / مدیر",
    ):
        """Generate a clean RTL printable HTML report for browser print/PDF archival."""
        import html as _html

        out = Path(output_path)
        lists = self.list_checklists(project_id)
        summ = self.summary(project_id)
        disc = self.discrepancy_overview(project_id)

        chk_rows_html = []
        for chk in lists:
            chk_rows_html.append(
                "<tr>"
                f"<td>{_html.escape(str(chk['code']))}</td>"
                f"<td>{_html.escape(str(chk['title']))}</td>"
                f"<td>{_html.escape(str(chk['category']))}</td>"
                f"<td>{chk['total_items']}</td>"
                f"<td>{chk['done_items']}</td>"
                f"<td>{chk['issue_items']}</td>"
                f"<td>{chk['completion_percent']}%</td>"
                f"<td>{_html.escape(str(chk['status']))}</td>"
                "</tr>"
            )

        if disc["discrepant_items"]:
            disc_rows = []
            for d in disc["discrepant_items"]:
                st_txt = "تبدیل‌شده به یافته" if d["promoted_to_finding"] else "نیازمند پیگیری/یافته"
                disc_rows.append(
                    "<tr>"
                    f"<td>{_html.escape(str(d['checklist_code']))}</td>"
                    f"<td>{d['item_no']}</td>"
                    f"<td>{_html.escape(str(d['question_text']))}</td>"
                    f"<td>{_html.escape(str(d.get('explanation') or '—'))}</td>"
                    f"<td>{_html.escape(str(d.get('evidence_ref') or '—'))}</td>"
                    f"<td>{_html.escape(st_txt)}</td>"
                    "</tr>"
                )
            disc_section = (
                "<table><thead><tr>"
                "<th>چک‌لیست</th><th>بند</th><th>شرح بند</th><th>توضیح حسابرس</th><th>ارجاع مدرک/یافته</th><th>وضعیت پیگیری</th>"
                f"</tr></thead><tbody>{''.join(disc_rows)}</tbody></table>"
            )
        else:
            disc_section = "<p>هیچ بندی در وضعیت «دارای مغایرت» ثبت نشده است.</p>"

        page_html = f"""<!DOCTYPE html>
<html lang="fa" dir="rtl">
<head>
<meta charset="utf-8">
<title>گزارش امضا و مغایرت چک‌لیست‌ها - پرونده #{project_id}</title>
<style>
  body {{ font-family: Tahoma, sans-serif; direction: rtl; margin: 24px; color: #1e293b; }}
  h1 {{ color: #172554; font-size: 18px; border-bottom: 2px solid #1e3a8a; padding-bottom: 8px; }}
  h2 {{ color: #1e3a8a; font-size: 14px; margin-top: 20px; }}
  .kpi-grid {{ display: flex; gap: 12px; flex-wrap: wrap; margin: 12px 0; }}
  .kpi {{ border: 1px solid #cbd5e1; border-radius: 6px; padding: 10px 14px; background: #f8fafc; min-width: 140px; }}
  .kpi .lbl {{ font-size: 11px; color: #475569; }}
  .kpi .val {{ font-size: 15px; font-weight: bold; color: #0f172a; margin-top: 4px; }}
  table {{ width: 100%; border-collapse: collapse; margin-top: 8px; font-size: 11px; }}
  th {{ background: #1f3b5b; color: #fff; padding: 7px; text-align: right; border: 1px solid #1f3b5b; }}
  td {{ padding: 6px 7px; border: 1px solid #cbd5e1; text-align: right; }}
  tr:nth-child(even) td {{ background: #f8fafc; }}
  .sign-box {{ margin-top: 24px; display: flex; justify-content: space-between; gap: 24px; }}
  .sign-card {{ flex: 1; border: 1px dashed #64748b; padding: 14px; border-radius: 6px; }}
  @media print {{ button {{ display: none; }} body {{ margin: 10px; }} }}
</style>
</head>
<body>
  <button onclick="window.print()" style="float:left;padding:6px 14px;cursor:pointer;">چاپ / ذخیره PDF</button>
  <h1>گزارش وضعیت، مغایرت‌ها و امضای چک‌لیست‌های حسابرسی — پرونده #{project_id}</h1>
  <div class="kpi-grid">
    <div class="kpi"><div class="lbl">تعداد چک‌لیست‌ها</div><div class="val">{summ['checklist_count']}</div></div>
    <div class="kpi"><div class="lbl">پیشرفت بندها</div><div class="val">{summ['completed_item_count']}/{summ['item_count']} ({summ['completion_percent']}%)</div></div>
    <div class="kpi"><div class="lbl">موارد دارای مغایرت</div><div class="val">{disc['discrepant_count']}</div></div>
    <div class="kpi"><div class="lbl">تبدیل‌شده به یافته</div><div class="val">{disc['linked_to_finding_count']}</div></div>
  </div>
  <h2>وضعیت تفکیکی چک‌لیست‌ها</h2>
  <table>
    <thead><tr><th>کد</th><th>عنوان چک‌لیست</th><th>دسته‌بندی</th><th>کل بند</th><th>انجام‌شده</th><th>مغایرت</th><th>پیشرفت</th><th>وضعیت</th></tr></thead>
    <tbody>{''.join(chk_rows_html)}</tbody>
  </table>
  <h2>فهرست مغایرت‌ها و وضعیت پیگیری</h2>
  {disc_section}
  <div class="sign-box">
    <div class="sign-card"><strong>تهیه‌کننده:</strong> {_html.escape(prepared_by)}<br><br>امضا و تاریخ: ______________________</div>
    <div class="sign-card"><strong>بازبین / سرپرست:</strong> {_html.escape(reviewed_by)}<br><br>امضا و تاریخ: ______________________</div>
  </div>
</body>
</html>
"""
        out.write_text(page_html, encoding="utf-8")
        return len(lists)

    def audit_trail_history(self, project_id, limit=50):
        """Return recent audit trail events from `audit_checklist_history` for a project."""
        with connect(self.db_path) as conn:
            self._check_project(conn, project_id)
            cur = conn.execute(
                """SELECT h.id, h.checklist_id, h.item_id, h.action, h.details, h.created_at,
                          c.code AS checklist_code, c.title AS checklist_title
                   FROM audit_checklist_history h
                   LEFT JOIN audit_checklists c ON c.id = h.checklist_id
                   WHERE h.project_id=?
                   ORDER BY h.id DESC
                   LIMIT ?""",
                (project_id, int(limit)),
            )
            names = [d[0] for d in cur.description]
            return [dict(zip(names, r)) for r in cur.fetchall()]

    def batch_promote_discrepancies_to_findings(self, project_id, severity="متوسط"):
        """Promote all unpromoted discrepant checklist items in a project to `findings`."""
        disc = self.discrepancy_overview(project_id)
        created_ids = []
        for item in disc["discrepant_items"]:
            if not item.get("promoted_to_finding"):
                fid = self.promote_item_to_finding(item["id"], severity=severity)
                created_ids.append(fid)
        return created_ids

    def project_readiness_check(self, project_id):
        """Evaluate whether a project's checklists and discrepancies are ready for sign-off."""
        summ = self.summary(project_id)
        disc = self.discrepancy_overview(project_id)
        lists = self.list_checklists(project_id)

        unpromoted_discrepancies = [
            d for d in disc["discrepant_items"] if not d.get("promoted_to_finding")
        ]
        incomplete_checklists = [
            c["code"] or c["title"]
            for c in lists
            if c.get("status") == "در حال تکمیل"
        ]

        blockers = []
        if summ["checklist_count"] == 0:
            blockers.append("هیچ چک‌لیستی برای این پرونده ایجاد نشده است.")
        if unpromoted_discrepancies:
            blockers.append(
                f"{len(unpromoted_discrepancies)} بند دارای مغایرت هنوز به یافته حسابرسی تبدیل یا تعیین‌تکلیف نشده‌اند."
            )
        if disc["missing_evidence_count"] > 0:
            blockers.append(
                f"{disc['missing_evidence_count']} بند دارای مغایرت فاقد ارجاع مدرک یا کاربرگ است."
            )

        ready_for_signoff = len(blockers) == 0 and summ["checklist_count"] > 0
        return {
            "ready_for_signoff": ready_for_signoff,
            "completion_percent": summ["completion_percent"],
            "discrepant_count": disc["discrepant_count"],
            "unpromoted_discrepancy_count": len(unpromoted_discrepancies),
            "missing_evidence_count": disc["missing_evidence_count"],
            "incomplete_checklist_codes": incomplete_checklists,
            "blockers": blockers,
        }

    def import_checklists_json(self, project_id, json_path, code_prefix=""):
        """Import checklists and their items from a JSON export file into a target project."""
        import json

        path = Path(json_path)
        if not path.exists():
            raise FileNotFoundError("فایل JSON ورودی یافت نشد.")
        data = json.loads(path.read_text(encoding="utf-8"))
        raw_lists = data.get("checklists") if isinstance(data, dict) else data
        if not isinstance(raw_lists, list):
            raise ValueError("ساختار فایل JSON چک‌لیست‌ها معتبر نیست.")

        imported_ids = []
        for chk in raw_lists:
            base_code = str(chk.get("code") or "").strip()
            new_code = f"{code_prefix}{base_code}".strip() if code_prefix else base_code
            title = str(chk.get("title") or "").strip()
            if not title:
                continue
            category = str(chk.get("category") or "عمومی").strip()
            description = str(chk.get("description") or "").strip()
            cid = self.create_checklist(
                project_id=project_id,
                title=title,
                category=category,
                code=new_code,
                description=description,
                items=[],
                created_by="ورود JSON",
            )
            for it in chk.get("items") or []:
                qtext = str(it.get("question_text") or "").strip()
                if not qtext:
                    continue
                item_id = self.add_item(
                    checklist_id=cid,
                    question_text=qtext,
                    owner=it.get("owner") or "",
                    due_date=it.get("due_date") or "",
                )
                st = str(it.get("status") or "انجام‌نشده").strip()
                expl = str(it.get("explanation") or "").strip()
                ev = str(it.get("evidence_ref") or "").strip()
                if st != "انجام‌نشده" or expl or ev:
                    if st in ("دارای مغایرت", "موضوعیت ندارد") and not (expl or ev):
                        expl = "واردشده از آرشیو JSON"
                    if st in self.VALID_STATUSES:
                        self.update_item(
                            item_id=item_id,
                            status=st,
                            explanation=expl,
                            evidence_ref=ev,
                            owner=it.get("owner") or "",
                            due_date=it.get("due_date") or "",
                        )
            imported_ids.append(cid)
        return imported_ids

    def category_progress_breakdown(self, project_id):
        """Aggregate checklist completion percentage, items, and discrepancies per category."""
        lists = self.list_checklists(project_id)
        grouped = {}
        for chk in lists:
            cat = str(chk.get("category") or "عمومی").strip()
            entry = grouped.setdefault(
                cat,
                {
                    "category": cat,
                    "checklist_count": 0,
                    "total_items": 0,
                    "done_items": 0,
                    "issue_items": 0,
                    "completion_percent": 0.0,
                },
            )
            entry["checklist_count"] += 1
            entry["total_items"] += int(chk.get("total_items") or 0)
            entry["done_items"] += int(chk.get("done_items") or 0)
            entry["issue_items"] += int(chk.get("issue_items") or 0)

        result = []
        for cat in sorted(grouped.keys()):
            entry = grouped[cat]
            total = entry["total_items"]
            entry["completion_percent"] = round((entry["done_items"] / total) * 100.0, 1) if total > 0 else 0.0
            result.append(entry)
        return result

    def export_category_summary_csv(self, project_id, output_path):
        """Export per-category checklist progress and discrepancy counts to UTF-8 BOM CSV."""
        out = Path(output_path)
        rows = self.category_progress_breakdown(project_id)
        with out.open("w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            writer.writerow([
                "دسته‌بندی",
                "تعداد چک‌لیست",
                "کل بندها",
                "بندهای انجام‌شده/موضوعیت ندارد",
                "بندهای دارای مغایرت",
                "درصد پیشرفت",
            ])
            for r in rows:
                writer.writerow([
                    r["category"],
                    r["checklist_count"],
                    r["total_items"],
                    r["done_items"],
                    r["issue_items"],
                    f"{r['completion_percent']}%",
                ])
        return len(rows)

    def owner_workload_summary(self, project_id):
        """Summarize checklist item assignments, completions, and discrepancies per owner."""
        with connect(self.db_path) as conn:
            self._check_project(conn, project_id)
            cur = conn.execute(
                """SELECT COALESCE(NULLIF(TRIM(i.owner), ''), 'تعیین‌نشده') AS owner_name,
                          i.status,
                          i.due_date
                   FROM audit_checklist_items i
                   JOIN audit_checklists c ON c.id = i.checklist_id
                   WHERE c.project_id=?""",
                (project_id,),
            )
            rows = cur.fetchall()

        grouped = {}
        for owner_name, status, due_date in rows:
            st = str(status or "انجام‌نشده").strip()
            entry = grouped.setdefault(
                owner_name,
                {
                    "owner": owner_name,
                    "total_items": 0,
                    "completed_items": 0,
                    "open_items": 0,
                    "discrepancy_items": 0,
                    "due_dated_items": 0,
                    "completion_percent": 0.0,
                },
            )
            entry["total_items"] += 1
            if due_date and str(due_date).strip():
                entry["due_dated_items"] += 1
            if st in ("انجام‌شده", "موضوعیت ندارد"):
                entry["completed_items"] += 1
            else:
                entry["open_items"] += 1
            if st == "دارای مغایرت":
                entry["discrepancy_items"] += 1

        result = []
        for owner_name in sorted(grouped.keys()):
            entry = grouped[owner_name]
            tot = entry["total_items"]
            entry["completion_percent"] = round((entry["completed_items"] / tot) * 100.0, 1) if tot > 0 else 0.0
            result.append(entry)
        return result

    def export_owner_workload_csv(self, project_id, output_path):
        """Export per-owner checklist workload summary to UTF-8 BOM CSV."""
        out = Path(output_path)
        rows = self.owner_workload_summary(project_id)
        with out.open("w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            writer.writerow([
                "مسئول / حسابرس",
                "کل بندهای واگذار شده",
                "انجام‌شده / موضوعیت ندارد",
                "باز / در حال بررسی",
                "دارای مغایرت",
                "دارای سررسید",
                "درصد پیشرفت",
            ])
            for r in rows:
                writer.writerow([
                    r["owner"],
                    r["total_items"],
                    r["completed_items"],
                    r["open_items"],
                    r["discrepancy_items"],
                    r["due_dated_items"],
                    f"{r['completion_percent']}%",
                ])
        return len(rows)
