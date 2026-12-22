# BioIDSchool

**نظام ذكي لتدبير الحضور والغياب بالمؤسسات التعليمية**
مدرسة ذكية، حضور آمن ومستقبل رقمي.

مشروع فريق **ATLAS MINDS**، الثانوية التأهيلية المنصور الذهبي، خنيفرة
(المديرية الإقليمية بخنيفرة، الأكاديمية الجهوية للتربية والتكوين لجهة بني ملال–خنيفرة).

---

## ما الذي يفعله المشروع

- تسجيل الحضور عند باب القسم **بالبصمة**، أو **بالوجه**، أو **بالرمز السري** على شاشة الباب.
- تسجيل الحضور والغياب **تلقائياً** حسب استعمال الزمن.
- تدبير حالات **التأخر** (بعد 5 دقائق من بداية الحصة) و**المنع** (بعد 3 ساعات غياب حتى تسمح الإدارة).
- التلاميذ **ينتظرون وصول الأستاذ** قبل الدخول، والأستاذ يسجّل دخوله ببصمته.
- **إشعار الإدارة وأولياء الأمور** بالتأخر والغياب، وإرسال المبرر من الهاتف.
- **مسطرة الغياب** والإحصائيات واستعمال الزمن وحضور الأساتذة.
- **فتح الباب عن بعد** من الموقع والتطبيق (الإدارة، والأستاذ الحاضر).
- **رسائل صوتية عند الباب بأصوات التلاميذ**، بالعربية ثم بالفرنسية، مع رسالة مكتوبة على الشاشة.
- **مساعد ذكي** يجيب أسئلة أولياء الأمور عن أبنائهم.
- **تغيير كلمة المرور** لكل حساب من الموقع والتطبيق.

## مكوّنات المشروع

| المجلد أو الملف | المحتوى |
|---|---|
| `config/`، `ecole/`، `templates/`، `static/`، `locale/`، `manage.py` | الموقع: Django 4.2 مع MySQL، بالعربية والفرنسية |
| `application/` | تطبيق الهاتف: Python و Flet 1.0.5 (Android و iPhone) |
| `esp32/` | برامج الباب: ESP32 مع قارئ البصمات AS608 وقفل كهربائي 12V (النسخة v13) |
| `static/voix/` | أصوات شاشة الباب: `<اسم>.mp3` بالعربية، و `fr/<اسم>.mp3` بالفرنسية (القائمة في `static/voix/LISEZ-MOI.txt`) |
| `modeles_visage/` | نموذجا التعرّف على الوجه YuNet و SFace، مع ترخيصيهما |
| `page_qr/index.html` | النسخة الأولى من صفحة الملخّص (النسخة المنشورة هي التي في مستودع GitHub، ورمز QR في الرول-أب يفتحها) |
| `donnees.json` | بيانات تجريبية **وهمية** للتجربة فقط: أقسام وتلاميذ وأساتذة واستعمال زمن (لا تُحمَّل في الموقع الحقيقي) |
| `exemples/` | مثال لملف «مسار» (بيانات وهمية) لتجربة الاستيراد |
| `requirements.txt` | مكتبات Python للموقع |
| `requirements_application.txt` | مكتبات Python لتطبيق الهاتف (Flet) |

> **تنبيه:** المفاتيح في `config/settings.py` قيم تجريبية (`change-me`).
> عند تحديث موقع يعمل، احتفظ بملف `config/settings.py` القديم، أو ضع مفتاح الباب في الملف `cle_appareil.txt` بجانب `manage.py`.

## المتطلبات

- Windows 10 أو 11 (أو Linux)، و **Python 3.11 أو 3.12**.
- **XAMPP** (MySQL أو MariaDB).
- للباب: **Arduino IDE 2** مع لوحات `esp32 by Espressif` (الإصدار 3)، ومكتبتا
  `Adafruit Fingerprint Sensor Library` و `ArduinoJson`.
- للتطبيق: `flet[all]==1.0.5` و `requests` (في `requirements_application.txt`).

## تشغيل الموقع

1. شغّل XAMPP (Apache و MySQL)، وأنشئ من phpMyAdmin قاعدة بيانات اسمها `bioschool` بترميز `utf8mb4_unicode_ci`.
2. في نافذة cmd داخل هذا المجلد:

```bat
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
pip install -r requirements_application.txt
python manage.py migrate
python manage.py createsuperuser
python compiler_traductions.py
python manage.py runserver 0.0.0.0:8000
```

3. افتح `http://127.0.0.1:8000` وادخل بحساب المدير الذي أنشأته.

> **للتجربة فقط:** `python manage.py loaddata donnees.json` يضع أقساماً وتلاميذ وأساتذة **وهميين**.
> لا تشغّله في موقع فيه معطيات حقيقية، ولا تضعه في أمر تشغيل الموقع على الإنترنت (Start Command)،
> لأنه يكتب فوق المعطيات الحقيقية في كل تشغيل.

بعد التثبيت الأول، يكفي النقر مرتين على `lancer_bioschool.bat`: يشغّل الموقع والتطبيق معاً.

## الإعدادات (متغيرات البيئة)

الأسرار لا تُكتب في الكود، بل في متغيرات البيئة. في cmd على Windows: `setx اسم_المتغير "القيمة"` ثم افتح نافذة جديدة.

| المتغير | معناه |
|---|---|
| `BIOSCHOOL_SECRET_KEY` | المفتاح السري لـ Django. **إلزامي في الخادم**، وطويل وعشوائي |
| `BIOSCHOOL_DEBUG` | `1` للتجربة، و `0` في الخادم |
| `BIOSCHOOL_ORIGINES` | عناوين https المسموح بها، مفصولة بفواصل (مثلاً رابط الخادم) |
| `BIOSCHOOL_DB_NAME`، `BIOSCHOOL_DB_USER`، `BIOSCHOOL_DB_PASSWORD`، `BIOSCHOOL_DB_HOST` | قاعدة البيانات (القيم الافتراضية تناسب XAMPP) |
| `BIOSCHOOL_CLE_APPAREIL` | مفتاح جهاز الباب، **نفس** `CLE_APPAREIL` في `esp32/pointage/secrets.h`. أو ضعه وحده في ملف `cle_appareil.txt` بجانب `manage.py` |
| `ANTHROPIC_API_KEY` | مفتاح المساعد الذكي (اختياري). أو ضعه في ملف `cle_claude.txt` بجانب `manage.py` |

قواعد المؤسسة في `config/settings.py`: `MARGE_ENTREE` (دقائق التأخر)، `ABSENCES_MAX` (ساعات الغياب قبل المنع)،
`DELAI_JUSTIFICATION` (أيام إرسال المبرر)، `MARGE_PROF`، `DELAI_JUSTIF_PROF`، `ASSISTANT_QUESTIONS_PAR_JOUR`.
ويمكن إضافة: `ATTENDRE_PROF = False` (لإلغاء انتظار الأستاذ)، و `AVANCE_ENTREE` (دقائق الدخول قبل الحصة، 15 افتراضياً).

## الباب (ESP32)

1. افتح `esp32/pointage/pointage.ino` في Arduino IDE.
2. انسخ `esp32/pointage/secrets_exemple.h` باسم `secrets.h`، واكتب فيه: شبكة WiFi وكلمة سرها، وعنوان الحاسوب الذي يعمل عليه الموقع، و `CLE_APPAREIL`.
3. اختر اللوحة `ESP32 Dev Module` ثم **Upload**.
4. برامج أخرى في نفس المجلد:
   - `enregistrer_empreinte`: لتسجيل البصمات في القارئ.
   - `test_capteur` و `test_led` و `test_relais`: لاختبار كل قطعة وحدها.
   - `porte_simple` و `porte_et_empreintes`: نسختان مبسطتان للباب.
5. التوصيل: انظر `esp32/BioSchool_ID_breadboard_v10.pdf` والملف `esp32/LISEZ-MOI.txt`.
6. الصوت (v13): شاشة الباب في الهاتف تقول الجملة بالعربية بصوت التلاميذ (`static/voix/`)، ثم اسم التلميذ بصوت الهاتف، ثم الجملة بالفرنسية بصوت التلاميذ (`static/voix/fr/`). إذا لم يوجد تسجيل فرنسي لجملة، يقرؤها الهاتف بالفرنسية.

## تطبيق الهاتف

```bat
venv\Scripts\activate
cd application
flet run src\main.py
```

(المكتبات تُثبَّت مرة واحدة بـ `pip install -r requirements_application.txt` من المجلد الرئيسي.)
للتجربة في متصفح الهاتف: `flet run --web --port 8550 src\main.py`، أو `lancer_bioschool.bat`.

عند أول فتح، اكتب عنوان الموقع، مثلاً `http://192.168.1.10:8000`.
لصنع ملف `.aab` لـ Google Play: `construire_aab.bat` في المجلد الرئيسي. **لا ترفع مفتاح التوقيع (`.jks`) ولا كلمة سره إلى أي مكان.**

## مشاركة الموقع عبر الإنترنت

`partager_bioschool.bat` يعطي روابط Cloudflare مؤقتة للموقع والتطبيق، تعمل ما دام الحاسوب مشغّلاً، وتتغيّر في كل تشغيل.

## نقل المعطيات من الحاسوب إلى الموقع على الإنترنت (v9.2)

قاعدة بيانات الموقع على الإنترنت منفصلة عن قاعدة الحاسوب. لنقل التلاميذ والأساتذة والحسابات واستعمال الزمن والحضور:

1. في الحاسوب، صفحة «النسخة الاحتياطية» (للمدير superuser، في القائمة) ← «تحميل». أو في cmd داخل مجلد الموقع:

   ```bat
   set PYTHONUTF8=1
   python manage.py dumpdata --natural-foreign --natural-primary -e contenttypes -e auth.permission -e admin.logentry -e sessions --indent 2 -o mes_donnees.json
   ```

2. في الموقع على الإنترنت: ادخل بحساب مدير (superuser)، وافتح `/sauvegarde/` ← اختر الملف ← علّم على التأكيد ← «استبدال كل المعطيات».
3. ادخل بحساب من الحاسوب (نفس الاسم وكلمة المرور).

- كل شيء يتم في عملية واحدة: إذا لم يُحمَّل الملف كاملاً، لا يُحذف شيء وتبقى المعطيات القديمة.
- الصور والوثائق المرفوعة (المجلد `media`) لا تنتقل في هذا الملف.
- بعد النقل، اعمل في الموقع على الإنترنت فقط (التطبيق والباب متصلان به)، وإلا اختلفت المعطيات بين الموقعين.
- في الملف معطيات التلاميذ وكلمات المرور المشفّرة: لا تضعه في GitHub ولا في أي مكان عام.

## الاختبارات

```bat
set DJANGO_SETTINGS_MODULE=config.settings_test
python manage.py test ecole
```

تعمل بقاعدة SQLite مؤقتة، بدون XAMPP.

## الأمان

- لا ترفع إلى GitHub أو أي مكان عام: `esp32/pointage/secrets.h`، و `cle_claude.txt`، و `cle_appareil.txt`، وقاعدة البيانات، ومجلد `media/` (فيه صور الوجوه والمبررات)، ومفتاح التوقيع `.jks`، ومجلد `venv/`. الملف `.gitignore` يستثنيها.
- غيّر `BIOSCHOOL_SECRET_KEY` و `BIOSCHOOL_CLE_APPAREIL` قبل أي تشغيل حقيقي.
- القيم المكتوبة في هذه النسخة (`change-me`) للتجربة فقط.

## الفريق

**ATLAS MINDS**: هاجر نورالدين، آية الخودي، عبد المغيث عفيفي، رضا عادل، ريان المعروفي.
الأستاذة المؤطرة: إكرام جوهار.

## التراخيص

نموذجا الوجه YuNet و SFace من OpenCV Zoo: انظر ملفي الترخيص في `modeles_visage/`.
