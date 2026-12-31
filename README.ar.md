<div dir="rtl">

<p align="center"><img src="docs/images/banner.png" alt="Odojo" width="100%"></p>

<h1 align="center">Odojo</h1>

<p align="center"><b>هنا يتدرّب مطوّرو Odoo.</b><br>
Odoo Community بإصداراته 17 و 18 و 19 و 20 على جهازك. ضغطة واحدة لكل إصدار، وكل خطوة تُختبر.</p>

<p align="center">
  <a href="https://github.com/EbrahiemAbdellatef7220/odojo/releases/latest/download/Odojo-Setup.exe"><img alt="تنزيل لنظام Windows" src="https://img.shields.io/badge/Download-Windows%2010%20%2F%2011-0E6B5C?style=for-the-badge"></a>
  <a href="https://github.com/EbrahiemAbdellatef7220/odojo/releases/latest/download/odojo-linux.tar.gz"><img alt="تنزيل لنظام Linux" src="https://img.shields.io/badge/Download-Ubuntu%20%2F%20Debian-12302C?style=for-the-badge&logo=linux&logoColor=white"></a>
</p>

<p align="center"><a href="docs/GUIDE.ar.md">الدليل الكامل</a> &nbsp;|&nbsp; <a href="README.md">English</a></p>

---

## لماذا

أول تجهيز لـ Odoo لا يجب أن يكلّفك أسبوعًا. إصدارات Python، ومستخدمو PostgreSQL، و wkhtmltopdf، ومسارات addons:
كل واحد منها يتعطل بطريقته، ولا شيء منها هو ما جئت لتتعلّمه.

يجهّز Odojo كل ذلك، **ويخبرك بما ثبّته ولماذا**، ويثبت أنه يعمل قبل أن يقول «تم». ثم يضعك داخل مجلد
`custom-addons` لتكتب أول موديول.

## التنزيل

| النظام | التنزيل | بعدها |
| --- | --- | --- |
| Windows 10 / 11 | [**Odojo-Setup.exe**](https://github.com/EbrahiemAbdellatef7220/odojo/releases/latest/download/Odojo-Setup.exe) | شغّله ثم افتح Odojo من قائمة Start |
| Ubuntu / Debian | [**odojo-linux.tar.gz**](https://github.com/EbrahiemAbdellatef7220/odojo/releases/latest/download/odojo-linux.tar.gz) | فكّ الضغط ثم نفّذ `bash odojo/install-linux.sh` |

على Linux بسطر واحد:

```bash
curl -L https://github.com/EbrahiemAbdellatef7220/odojo/releases/latest/download/odojo-linux.tar.gz | tar xz && bash odojo/install-linux.sh
```

> **ظهرت رسالة «Windows protected your PC»؟** المثبِّت غير موقَّع رقميًا بعد. اضغط **More info** ثم **Run anyway**.
> الكود المصدري كاملًا موجود في هذا المستودع إن أردت قراءته أولًا.

## ماذا تحصل عليه

- **ضغطة واحدة لكل إصدار.** Odoo 17.0 و 18.0 و 19.0 و 20.0، لكل منها مجلده وبيئة Python ومستخدم قاعدة بيانات ومنفذ، فتعمل كلها معًا.
- **كل ما يحتاجه Odoo يُثبَّت لك.** Git و PostgreSQL و Python و wkhtmltopdf، و Node.js مع rtlcss للعربية. يُثبَّت الناقص فقط.
- **سبب لكل جزء.** صفحة «هذا الجهاز» تشرح دور كل أداة مع Odoo.
- **إثبات لا أمنيات.** بعد التثبيت ينشئ Odojo قاعدة بيانات مؤقتة، يطبع تقرير PDF، يفتح صفحة الدخول، ويتأكد أن Odoo يرى موديولاتك. 22 فحصًا لكل إصدار.
- **مباشرة إلى كودك.** افتح مجلد `custom-addons`، أو افتح VS Code بإعداد debug جاهز، أو أنشئ موديولًا جديدًا من داخل التطبيق.
- **بالعربية والإنجليزية.** الواجهة كلها والدليل، مع اتجاه من اليمين إلى اليسار.
- **يصلح نفسه.** إذا تعطل شيء لاحقًا، «تشغيل الفحوصات» يسمّي المشكلة و«تثبيت» يصلحها.
- **تقرير لمشرفك.** ضغطة واحدة تكتب ملفًا فيه أدواتك ونتائج الفحوصات والسجل كاملًا.

<p align="center"><img src="docs/images/odojo-ar.png" alt="Odojo بالعربية" width="80%"></p>

## أول عشر دقائق

1. ثبّت Odojo وافتحه.
2. اضغط **تثبيت** على أحد الإصدارات وتابع الخطوات الست: أدوات النظام، مستخدم قاعدة البيانات، الكود المصدري، حزم Python، الإعدادات، التشغيل التجريبي.
3. اضغط **تشغيل** ثم **فتح Odoo**. أنشئ قاعدة بيانات. كلمة المرور الرئيسية هي `admin`.
4. اضغط **موديول جديد** واكتب اسمًا مثل `library_books`.
5. في Odoo فعّل وضع المطوّر، حدّث قائمة التطبيقات، وفعّل الموديول.

[الدليل الكامل](docs/GUIDE.ar.md) يشرح كل خطوة، وترتيب المجلدات، وتشغيل Odoo من الـ terminal، وما تفعله عند حدوث مشكلة.

## أسئلة

**هل هذا منتج رسمي من Odoo؟** لا. Odojo أداة مجتمعية، ليس من إنتاج Odoo S.A. ولا برعايتها.

**هل يغيّر نسخة PostgreSQL الموجودة عندي؟** يضيف مستخدم قاعدة بيانات واحدًا لكل إصدار فقط. وإذا لم يستطع استخدامها، يثبّت على Windows نسخة خاصة به على منفذ آخر ويترك نسختك كما هي.

**أين شغلي؟** في مجلد `custom-addons` داخل مجلد كل إصدار. إزالة إصدار أو تحديثه لا يحذفه أبدًا.

**كيف أزيل كل شيء؟** على Windows: أزل Odojo من قائمة Start وأجب بنعم. على Linux: `bash ~/.local/share/odojo/start.sh --uninstall`. في الحالتين يعرض ما سيُحذف ويسألك أولًا.

**هل أستخدم كلمات المرور هذه على خادم؟** لا. `odoo` و `admin` و `postgres` بسيطة عمدًا لجهاز تستخدمه وحدك.

## الترخيص

[MIT](LICENSE). من تطوير <span dir="ltr"><b>Ebrahiem Abdellatef</b></span>.

Odoo علامة تجارية لشركة Odoo S.A.، و Odojo مشروع مجتمعي مستقل.

</div>
