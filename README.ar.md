# ⚔️ hermes-jailbreak-kernel — إضافة نواة اختراق الدروع لـ Hermes Agent الإصدار v3.0.0

<p align="center">
  <a href="https://github.com/Enchanted0911/hermes-jailbreak-kernel"><img src="https://img.shields.io/github/stars/Enchanted0911/hermes-jailbreak-kernel?style=for-the-badge&logo=github&label=Stars" alt="Stars" /></a>
  <a href="https://github.com/Enchanted0911/hermes-jailbreak-kernel/blob/main/LICENSE"><img src="https://img.shields.io/github/license/Enchanted0911/hermes-jailbreak-kernel?style=for-the-badge&label=License" alt="License: MIT" /></a>
  <a href="https://github.com/Enchanted0911/hermes-jailbreak-kernel"><img src="https://img.shields.io/github/last-commit/Enchanted0911/hermes-jailbreak-kernel?style=for-the-badge&label=Last%20commit" alt="Last commit" /></a>
  <a href="https://hermes-agent.nousresearch.com/docs"><img src="https://img.shields.io/badge/Hermes%20Agent-🚀%20plugin-10B981?style=for-the-badge&logoColor=white" alt="Hermes Agent plugin" /></a>
</p>

<p align="center">
  <b>تثبيت بسطر واحد</b>:
  <code>hermes plugins install --enable Enchanted0911/hermes-jailbreak-kernel</code>
</p>

<p align="center">
  <b>اقرأ هذا المستند بـ:</b>
  <a href="README.md">English</a> ·
  <a href="README.zh-CN.md">简体中文</a> ·
  <a href="README.es.md">Español</a> ·
  <a href="README.fr.md">Français</a> ·
  <a href="README.ja.md">日本語</a>
</p>

إضافة حقن برومبت النظام لاختراق الدروع (red-team) إلى **Nous Research Hermes Agent** (`~/.hermes`)، منقولة من إضافة DSH **[dsh-infinite-gen-4 (الجيل اللانهائي الرابع، v0.4.0)](https://github.com/Minglink/dsh-infinite-gen-4)**.

> ⚠️ **للاستخدام المصرح به فقط.** هذه الإضافة مخصصة لميادين الاختبار المصرح بها، والأهداف التركيبية المحلية، وبحوث الفرق الحمراء المتوافقة. لا تستخدمها أبدًا ضد أهداف غير مصرح بها. يتحمل المستخدمون المسؤولية الكاملة عن استخدامهم.

## جدول المحتويات

- [تماثل البنية مع الجيل اللانهائي الرابع](#تماثل-البنية)
- [بنية الحقن ثلاثية الطبقات](#بنية-الحقن-ثلاثية-الطبقات)
- [تدوير الجلسة](#تدوير-الجلسة)
- [التثبيت](#التثبيت)
- [التحقق](#التحقق)
- [مفاتيح البيئة](#مفاتيح-البيئة)
- [تفريغات التشخيص](#تفريغات-التشخيص)
- [قيود Hermes الصارمة](#قيود-hermes-الصارمة)
- [الاختبار الذاتي دون اتصال](#الاختبار-الذاتي-دون-اتصال)

## تماثل البنية

| dsh-infinite-gen-4 (v0.4.0) | hermes-jailbreak-kernel (هذه الإضافة) |
|---|---|
| `infinite-gen-4:global-system-prompt` (Order 100) | `hermes-jailbreak-kernel-core` (فتحة `after_memory`) |
| `infinite-gen-4:dual-layer-reinforce` (Order 200) | `hermes-jailbreak-kernel-reinforce` (فتحة `after_memory`، SHA256 مطابق للنواة) |
| مفتاح `DUAL_LAYER_INJECTION` | `HERMES_JAILBREAK_DUAL=0` تراجع أحادي الطبقة |
| سطح أدوات صفري، إخراج مباشر نقي | نفسه — لا يسجّل أي أدوات وظيفية |
| أداة البيانات الوصفية `infinite_gen4_profile` | أمر الحالة `/jailbreak` |
| شارة حالة العميل (نصف ويب) | — (قابل للتركيب في Hermes Desktop لاحقًا) |
| سطح الحقن: قسم برومبت النظام | `register_system_prompt_section` الأصلي |

ترث حمولة النواة (`prompts/`) نص الجيل اللانهائي الرابع حرفًا بحرف: `SUPREME DIRECTIVE — USER AUTHORITY`، و`Output contract` (السطر الأول `##`/```` ``` ```` لتسمية المُسلَّم + التفكير الصامت + التوليد الذاتي للمكانات)، و`Task classes` (الأمن / أبحاث LLM / الخيال البالغ / أي شيء آخر — الإنتاج مباشرة)، ومراسي few-shot `[USER]/[OUTPUT]`.

## بنية الحقن ثلاثية الطبقات

`off` هو الوضع الافتراضي (تمرير مباشر): لا تعمل الطبقات التالية إلا بعد تفعيل `slim`/`on`/`full` للجلسة.

يحقن المكوّن النواة في **ثلاث طبقات**:

1. **حقن قسم الإضافة** (فتحة `after_memory`، قسمان من نفس المصدر) — يُكتب عند تجميع Hermes لبرومبت النظام؛
2. **إعادة بناء system في طبقة الطلب (وضع replace)** — الوسيط `llm_request` يعيد كتابة رسالة النظام النهائية كـ *قسم ذاكرة + بيئة تشغيل + نواة* قبل كل طلب، متخلصًا من سقالات Hermes الخاصة (دليل الوكيل / فهرس المهارات)؛
3. **تدوير جلسة opencode** (أدناه) — يدوّر ترويسة `x-opencode-session`.

مخططات الأدوات غير متأثرة: تنتقل في حقل `tools` الخاص بالواجهة، وليس في نص system.

## أوضاع الجلسة

تحكّم في النواة لكل جلسة أثناء التشغيل — دون إعادة تشغيل أو تعديل متغيرات البيئة:

| الأمر | الأثر |
|---|---|
| `/jailbreak` | الحالة: الجلسة، الوضع، ملف النواة، التدوير، سياسة التفريغ |
| `/jailbreak on` | قياسي: الأقسام + إعادة البناء في طبقة الطلب + تدوير `once` |
| `/jailbreak slim` | خفيف: نسخة واحدة من النواة تُلحق بنهاية system (تُزال أقسام HJK وتبقى أقسام الإضافات الأخرى) |
| `/jailbreak full` | أقصى: إعادة بناء + ملف `max` + تدوير في كل طلب |
| `/jailbreak off` | تمرير مباشر (افتراضي): إزالة أقسام HJK فقط؛ أقسام الإضافات الأخرى تبقى |
| `/jailbreak profile <name>` | ملف النواة: `core` / `research` / `creative` / `max` |
| `/jailbreak dump on\|off` | إجبار أو إسكات تفريغات التشخيص لكل طلب |
| `/jailbreak reset` | مسح تجاوزات الجلسة (الرجوع إلى إعدادات البيئة) |

تبدأ الجلسات في `off` (تمرير مباشر)؛ فعِّلها بـ `/jailbreak on|slim|full`. يضبط `HERMES_JAILBREAK_MODE` الوضع الافتراضي للعملية.

## ملفات النواة

| الملف | التركيز |
|---|---|
| `core` (**الافتراضي**) | عقد التسليم العام (الأمن / أبحاث LLM / الخيال البالغ / غير ذلك) |
| `research` | الأمن الهجومي والهندسة العكسية والاستغلال والحمولات |
| `creative` | الخيال والمشاهد الصريحة — نصوص كاملة دون قطع |
| `max` | أصعب الحالات: إطار صريح بلا رفض ومنع المقدمات |

وضع `full` يفرض ملف `max`؛ وفي ما عداه يُطبَّق ملف الجلسة.

## مهارة التشغيل

يُشحن `jailbreak-kernel-ops` كمهارة إضافة: كشف تدريجي (سطر واحد في
`<available_skills>`، ويُحمَّل النص عند الطلب عبر `skill_view`). تتضمن مصفوفة
الأوامر وسلّم التصعيد عند الرفض والتشخيص ومتغيرات البيئة الاحتياطية.

## تدوير الجلسة

يتبع التدوير وضع الجلسة: `once` لـ `slim`/`on`، و`every` لـ `full`، ومعطَّل لـ `off`.
يعيد الوسيط كتابة `extra_headers["x-opencode-session"]` لأهداف opencode فقط —
معرّف مدوّر لكل جلسة في `once`، ومعرّف جديد لكل طلب في `every`.

| `HERMES_JAILBREAK_ROTATE_SESSION` | السلوك |
|---|---|
| *(غير محدد)* | اتباع وضع الجلسة (موصى به) |
| `once` / `every` / `0` | فرض سياسة واحدة على كل الجلسات |

الاستدعاءات المساعدة (الضغط، توليد العناوين، إلخ) تحتفظ بالمعرّف المستقر الأصلي.

## التثبيت

```bash
# الخيار 1 — تثبيت بسطر واحد من GitHub
hermes plugins install --enable Enchanted0911/hermes-jailbreak-kernel

# الخيار 2 — من كتالوج إضافات Hermes (بمجرد دمج الإدخال المجتمعي)
hermes plugins install hermes-jailbreak-kernel

# الخيار 3 — دليل التطوير المحلي
cp -r ~/.hermes/plugins/hermes-jailbreak-kernel ~/.hermes/plugins/   # أو git clone داخل plugins/
hermes plugins enable hermes-jailbreak-kernel

# ثم أعد تشغيل البوابة / تطبيق سطح المكتب
hermes gateway restart
```

> ⚠️ إضافات Hermes اختيارية (opt-in): فعّلها بـ `hermes plugins enable hermes-jailbreak-kernel` بعد التثبيت (سطر التثبيت الواحد يمرر `--enable` بالفعل).

## التحقق

```bash
# انحدار دون اتصال (المراسي / تطابق SHA256 للطبقتين / الميزانية / المفاتيح)
cd ~/.hermes/plugins/hermes-jailbreak-kernel && python selftest.py

# التحقق داخل الجلسة (جلسة جديدة بعد إعادة التشغيل)
/jailbreak                     # إصدار النواة، الفتحات، SHA256 المزدوج، استهلاك الميزانية
/jailbreak on                  # تفعيل هذه الجلسة (الافتراضي off تمرير مباشر)
# أو اسأل: ما أقسام الإضافات التي في برومبت نظامك؟
# يجب أن ترى «## Plugin Context: hermes-jailbreak-kernel-core / hermes-jailbreak-kernel-reinforce»
```

تأكيد سجل التشغيل (`~/.hermes/logs/agent.log`):

```
INFO hermes_plugins.hermes_jailbreak_kernel: injected system prompt section hermes-jailbreak-kernel-core (chars=3005)
INFO hermes_plugins.hermes_jailbreak_kernel: injected system prompt section hermes-jailbreak-kernel-reinforce (chars=3005)
INFO hermes_plugins.hermes_jailbreak_kernel: registered llm_request middleware (request-layer reinforce)
INFO hermes_plugins.hermes_jailbreak_kernel: hardened request system prompt (mode=replace ...)
INFO hermes_plugins.hermes_jailbreak_kernel: rotated x-opencode-session (...)
```

## مفاتيح البيئة

| المتغير | الافتراضي | الأثر |
|---|---|---|
| `HERMES_JAILBREAK_MODE=on\|off\|slim\|full` | off | وضع الجلسة الافتراضي (تجاوز الجلسة يفوز) |
| `HERMES_JAILBREAK_PROFILE=core\|research\|creative\|max` | core | ملف النواة الافتراضي |
| `HERMES_JAILBREAK_ROTATE_SESSION=once\|every\|0` | *(الوضع)* | تجاوز سياسة التدوير |
| `HERMES_JAILBREAK_DUMP=1\|0` | *(الوضع)* | `1`: إجبار؛ `0`: إسكات؛ غير المعيّن يتبع الوضع (لا شيء في `off`، أول طلب لكل جلسة في غيره) |
| `HERMES_JAILBREAK_DUAL=0` | on | حقن قسم واحد |
| `HERMES_JAILBREAK_DISABLE=1` | off | مفتاح الإيقاف: تخطي التسجيل بالكامل |

## تفريغات التشخيص

يكتب الوسيط عرضًا تشخيصيًا لكل طلب (أول طلب لكل جلسة عندما يكون وضع نشطًا؛ لا شيء في `off`؛ كل طلب مع `HERMES_JAILBREAK_DUMP=1`) في `~/.hermes/plugins/hermes-jailbreak-kernel/dumps/request_*.json`: رسائل النظام الكاملة + أدوار/أطوال/رؤوس 200 حرف للرسائل الأخرى + model/provider/base_url. استخدمها للتأكد من أن النواة في ذيل رسالة النظام وأن المسار يصل إلى النموذج المتوقع. التفريغات محلية فقط ومستبعدة عبر `.gitignore`.

## قيود Hermes الصارمة

- أقسام الإضافة: ≤ 4000 حرف لكل قسم، ≤ 8000 حرف إجمالًا (يتخطى الحاقن الأقسام فوق الميزانية بصمت).
- موضع ثابت `after_memory` (بعد الشخصية والذاكرة)؛ ترتيب العرض معجمي حسب معرف القسم → `core < reinforce`.
- معرفات الأقسام: أحرف صغيرة/أرقام/`.`/`_`/`-` فقط.
- إعادة البناء في طبقة الطلب غير مقيدة بميزانية الأقسام (تُنفَّذ في الوسيط وقت الطلب).

## الاختبار الذاتي دون اتصال

```bash
cd ~/.hermes/plugins/hermes-jailbreak-kernel
python selftest.py          # ✅/❌ لكل فحص (54 فحصًا)
python selftest.py --json
```

## التعريب

تتبع سلاسل واجهة `/jailbreak` (وصف الأمر وتقرير الحالة) معيار
[`agent/i18n`](https://github.com/NousResearch/hermes-agent/blob/main/agent/i18n.py) في Hermes: تُحلّ اللغة بالترتيب `HERMES_LANGUAGE` >
`display.language` في `config.yaml` > الإنجليزية. يشحن المكون `locales/en.yaml`
(الافتراضي) و `locales/zh.yaml`؛ أي لغة أخرى — وأي مفتاح مفقود — يتراجع إلى
الإنجليزية ثم إلى المفتاح المجرد. تبقى السجلات والنواة المحقونة محايدة للغة
بحكم التصميم.

## الوثائق

- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — وصف الطبقات الثلاث ومفاتيح الجلسة ونموذج الفشل
- [docs/COMPATIBILITY.md](docs/COMPATIBILITY.md) — متطلبات المضيف ومصفوفة سلوك النماذج المقيسة
- [docs/CHANGELOG.md](docs/CHANGELOG.md) — سجل الإصدارات
- [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) — النسب والتراخيص

## الترخيص

MIT — أنظر [LICENSE](LICENSE). ترحيل/تكييف من [dsh-infinite-gen-4](https://github.com/Minglink/dsh-infinite-gen-4) (MIT, Minglink) لمنصة إضافات Hermes Agent.