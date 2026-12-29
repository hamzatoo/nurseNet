# تصحيحات وإضافات الأطروحة — NurseNet
> ملف عمل: كل قسم جاهز للنسخ المباشر إلى الأطروحة. مرتّب حسب مكانه في الرسالة.

---

## 1️⃣ تصحيح UC-P08 (صفحة ~31) — تناقض محرك OCR

**الموجود (خاطئ — قديم):**
> "يقوم النظام بمعالجة الصورة عبر خوارزميات Tesseract وOpenCV لاستخراج النصوص وهيكلتها"

**الصحيح (يحل محلها):**
> "يقوم النظام بمعالجة الصورة عبر خط أنابيب للرؤية الحاسوبية يعتمد على نموذج Gemini Vision متعدد الوسائط كمسار أساسي لقراءة الوصفات المكتوبة بخط اليد والمحتوى المختلط (عربي/إنجليزي)، مع تفعيل محرك Tesseract OCR كمسار احتياطي تلقائي عند تعذر استجابة الخدمة السحابية. تُعاد النتائج بصيغة JSON مهيكلة تضم اسم الدواء والجرعة والتكرار والتعليمات."

---

## 2️⃣ قسم جديد: نظام الإشعارات الذكي (يُدرج بعد 4.5 — OCR)

### 4.6 نظام الإشعارات-contextual Notifications Architecture

تعتمد المنصة طبقة إشعارات موحدة (`Notification Service`) تدعم نوعين من الأحداث الحياتية المرتبطة بسلامة المريض، مع عزل كامل لمنطق كل نوع عن الآخر:

#### أولاً: تنبيهات المؤشرات الحيوية الحرجة (High-Vital Alert → Nurse)

- عند استلام قراءة rPPG جديدة من المريض، يفحص الخادم قيمة `bpm` مقابل **عتبة ثابتة قابلة للضبط (180 bpm)**.
- يُحدَّد الممرض المرتبط بالمريض عبر آخر طلب رعاية بحالة نشطة (`accepted / inProgress / matched`) في مجموعة `care_requests`.
- لا يُرسل التنبيه إلا إذا كان الممرض مفعّلاً لتفضيله `highHrAlertsEnabled` (الافتراضي: مفعّل).
- **منع التكرار (Cooldown/Deduplication):** يُسجَّل كل تنبيه في مجموعة `notifications`؛ قبل الإرسال يُفحص وجود تنبيه سابق لنفس الزوج (مريض–ممرض) خلال آخر 10 دقائق، فلا تتكرر الإشعارات المزعجة مع القراءات المتقاربة.
- يُرسل الإشعار عبر **Firebase Cloud Messaging (FCM)** إلى رمز الجهاز (`fcmToken`) المسجل للممرض، مع حمولة بيانات `patientId / bpm / measuredAt` تتيح الانتقال المباشر إلى ملف المريض عند الضغط.

#### ثانياً: تذكيرات مواعيد الأدوية (Medication Reminder → Patient)

- تُجدول التذكيرات **محلياً على جهاز المريض** عبر `flutter_local_notifications` بدعم `timezone` — وهو الأسلوب الأنسب لأن الجدولة المحلية تضمن الدقة الزمنية حتى والتطبيق مغلق.
- لكل دواء في الحقيبة الطبية (`users/{uid}/medications`) يُشتق جدول من `scheduledTimes[]` و`frequency` ونافذة الصلاحية `startDate–endDate`.
- يحترم النظام تفضيل `medicationRemindersEnabled` للمرض، ويمنع تكرار نفس الجرعة في نفس الدقيقة (idempotency عبر معرّف إشعار مشتق من الدواء+الوقت).
- عند الضغط على الإشعار يُفتح التطبيق مباشرة على شاشة الحقيبة الطبية.

#### ثالثاً: موثوقية الطبقة

- أي فشل في الإشعار (غياب `fcmToken`، إيقاف التفضيل، انقطاع الشبكة) **لا يوقف** تسجيل القراءة الحيوية ولا أي مسار آخر — تُسجَّل الأخطاء في `notifications` وتُطبع في سجلات الخادم.
- مجموعات Firestore الجديدة: `notifications` (سجل + تهدئة) و`fcmToken` داخل `users`.

**Use Case مختصر:** `[UC-P11] تنبيه النبض الحرج` — فاعله النظام، شرطه `bpm ≥ 180` + طلب نشط + تفضيل مفعّل، نتيجته إشعار FCM للممرض خلال ثوانٍ.

---

## 3️⃣ قسم نموذج البيانات — النسخة المصححة (يحل محل/يكمل 3.7)

### النص:

> صُمم نموذج البيانات على بنية **NoSQL مستندية (Document-Oriented)** عبر Cloud Firestore. على عكس ERD العلائقية، يُمثَّل النموذج بشجرة هرمية: **Collection ← Document ← Subcollection**، مع العلاقات المرجعية عبر حقول معرّفات (`patientId`, `nurseId`, `recipientId`) بدل المفاتيح الأجنبية.

| المجموعة | الدور | الحقول الجوهرية |
|----------|-------|------------------|
| `users/{uid}` | حسابات كل الأدوار (مريض/ممرض/مدير) + تفضيلات الإشعارات | `role, status, specialty, licenseNumber, verificationStatus, fcmToken, highHrAlertsEnabled, medicationRemindersEnabled, averageRating` |
| └ `medications/{id}` | الحقيبة الطبية (Subcollection) | `name, dosage, type, frequency, scheduledTimes[], doses{}, isFromOCR, startDate, endDate` |
| └ `vitals/{id}` | قراءات rPPG (Subcollection) | `bpm, quality, durationSeconds, category, measuredAt, source` |
| `care_requests/{id}` | طلبات الرعاية | `patientId, nurseId, status, needsResidentNurse, location, requestedDate` |
| `notifications/{id}` | سجل الإشعارات والتهدئة | `type, recipientId, patientId, title, body, createdAt` |
| `nurses/{id}` | عرض الكادر للمرضى | `specialty, experienceYears, location, isResidentNurse, averageRating` |
| `reviews/{id}` | تقييمات المرضى | `patientId, nurseId, rating, createdAt` |

**ملاحظة:** مجموعات `patient_requests` و`requests` القديمة لم تعد مستخدمة — الطلبات تُخزَّن حصرياً في `care_requests`.

---

## 4️⃣ تصحيح البند 3 من Future Work (صفحة ~94)

**الموجود (متناقض — OCR منفذ فعلاً):**
> "تطوير قراءة المرفقات الطبية والتحقق الآلي من الوثائق (OCR)"

**الصحيح:**
> "توسيع قدرات OCR الحالية لتحليل التقارير المخبرية والمرفقات الطبية الإضافية، مع تحسين الدقة على الخطوط اليدوية النادرة عبر ضبط Prompt هندسة أو نماذج متخصصة، وأتمتة التحقق الأولي من وثائق الكوادر."

**وأضف بنداً جديداً بعده:**
> "توسيع نظام الإشعارات ليشمل تذكيرات المواعيد الطبية العامة (زيارات الممرض المجدولة) وتنبيهات تفاعلية ثنائية الاتجاه بين المريض والكادر."

---

## 5️⃣ تصحيحات مصطلحية دقيقة

| مكانها | التصحيح |
|--------|---------|
| wherever "plethysmographic imaging" | → **remote photoplethysmography (rPPG)** |
| أي ادعاء "AES-256 encryption" | وضّح: *"تشفير تخزين مُدار من Google (encryption-at-rest) عبر بنية Firestore السحابية"* — لا تنسب AES-256 للتطبيق نفسه |
| أي ذكر لـ ERD | استبدله بـ **"Document Data Model / Collection Hierarchy"** — ERD مصطلح علائقي لا ينطبق على Firestore |

---

## 6️⃣ نتائج OCR كمية — مطلوبة (جدول فارغ حتى التنفيذ)

أضف هذا الجدول بعد قسم 4.5 عند توفر النتائج:

| المحرك | Name Accuracy | Dosage/Freq Accuracy | Valid JSON Rate | Ambiguity Detection |
|--------|---------------|----------------------|-----------------|---------------------|
| Gemini Vision | — | — | — | — |
| Tesseract | — | — | — | — |

**مصدر الأرقام:** `backend/evaluate_ocr.py` (قيد الإعداد) على مجموعة `eval_dataset` — 10–15 روشتة حقيقية مع ground truth.

---

## 7️⃣ نتائج rPPG كمية — مطلوبة

أضف بعد قسم 4.4:

| المقياس | القيمة | المعيار المرجعي |
|---------|--------|------------------|
| MAE (BPM) | — | < 5 bpm مقبول سريرياً |
| RMSE (BPM) | — | — |
| Within ±5 BPM | — % | ≥ 80% |
| Pearson r | — | > 0.9 |

**مصدر:** `colab_rppg_eval.ipynb` على 10–15 تسجيلاً + pulse oximeter مرجعي — Bland-Altman plot كـ شكل إلزامي.
