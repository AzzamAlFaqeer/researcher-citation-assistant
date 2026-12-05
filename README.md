# مساعد توثيق الباحث / Researcher Citation Assistant

## ما هذا؟ / What is it?

تطبيق للباحثين: ترفع كتاباً أو بحثاً (PDF بأي لغة، نصي أو ممسوح ضوئياً)، تكتب موضوعك أو سؤالك، ويُرجع لك:

An app for researchers: upload a book or paper (PDF, any language, text or scanned), type your topic or question, and get:

- **اقتباسات حرفية** من المستند، كل اقتباس مع اسم الملف ورقم الصفحة ورقم الفقرة — **verbatim quotes**, each with file, page and paragraph.
- **مرجعاً بصيغة APA** مبنياً من بيانات الملف الوصفية — an **APA reference** built from the PDF metadata (with fallbacks).
- **شرحاً آلياً** موسوماً بوضوح بأنه ليس نصاً من المرجع — a **machine explanation**, clearly labeled as not part of the source.

## لمن؟ / Who is it for?

لطالب الماجستير والدكتوراه وكل من يكتب بحثاً موثقاً: لا ننقل بالمعنى داخل الاقتباسات أبداً، والشرح الآلي يظهر في قسم منفصل موسوم حتى لا يختلط بنص المرجع.

Graduate students and anyone writing cited research. Quotes are never paraphrased, and the machine explanation lives in its own labeled section so it can never be mistaken for the source.

## المزايا / Features

- عربي RTL أولاً، مع دعم كامل للإنجليزية ولغات أخرى / Arabic-first RTL UI, full English and other-language support.
- نصي وممسوح ضوئياً: OCR تلقائي (Tesseract) مع كشف لغة الصفحة تلقائياً / text and scanned PDFs: automatic OCR with per-book language detection.
- إصلاح تلقائي للعربية المخزنة بترتيب بصري معكوس / automatic recovery of visual-order Arabic text.
- تسامح مع أخطاء الماسح بحرف واحد / one-character OCR-error tolerance in search.
- أخطاء مهذبة معتذرة مع حلول مقترحة بالعربية والإنجليزية / polite bilingual errors with suggested fixes.
- يعمل محلياً بالكامل بدون إنترنت / runs fully offline; semantic mode is opt-in.

## العرض / Demo

[فيديو توضيحي صامت / Silent demo video (mp4)](docs/researcher-demo.mp4) (3.3 MB). تسجيل شاشة للتطبيق ببيانات تجريبية اصطناعية، وليس على جهاز حقيقي. / Screen recording of the app with synthetic demo data, not recorded on a physical phone.

لا يغطيه الفيديو: نسخة الجوال على جهاز حقيقي، وOCR العربية على مسح ضوئي حقيقي (غير مُختبر). OCR العربية أضعف جزء، واقتباسات OCR موسومة وتُنصح مراجعتها.

_Not covered by the video: the mobile app on a real device, and Arabic OCR on real scans (not validated). Arabic OCR is the weakest part, so OCR quotes are flagged for review._

## لقطات / Screenshots

لقطات من نسخة الويب التجريبية مع بيانات عينة (ملف عينة اصطناعي مولّد محلياً) / Web demo with sample data (a locally generated synthetic sample PDF):

| الرئيسية / Home | بعد الرفع / After upload |
|---|---|
| ![Home screen with the empty state](docs/screenshots/01-home.png) | ![Library after uploading the sample PDF](docs/screenshots/02-uploaded.png) |
| النتائج بالإنجليزية / Results, English | مرجع APA / APA reference |
| ![Verbatim quotes with page and paragraph, English](docs/screenshots/03-results-en.png) | ![APA reference and copy button](docs/screenshots/04-apa-en.png) |
| النتائج بالعربية / Results, Arabic | خطأ مهذب / Polite error |
| ![Verbatim quotes, Arabic](docs/screenshots/05-results-ar.png) | ![Apologetic error card with suggested fixes](docs/screenshots/06-error-noresults.png) |
| صفحة الاقتباس، داكن / Quote page, dark | النتائج، داكن بالعربية / Results, dark |
| ![Quote page in dark mode, English](docs/screenshots/07-quote-page-dark-en.png) | ![Results in dark mode](docs/screenshots/08-results-dark.png) |
| داكن بالإنجليزية / Results, dark, English | الهاتف / Phone |
| ![Results in dark mode, English UI](docs/screenshots/09-results-dark-en.png) | ![Phone-width layout with search first](docs/screenshots/10-phone-results.png) |

توليد اللقطات آلياً / Regenerate with: `flutter build web --release --no-wasm-dry-run` then `python scripts/capture_screenshots.py`, or run the manual **Screenshots** GitHub Actions workflow and download the artifact.

## البنية / Architecture

```
flutter_app/            التطبيق الرئيسي: Flutter، عربي RTL أولاً، جوال وويب من نفس الكود
src/rca/                محرك البحث (Python): استخراج PDF، OCR، فهرسة BM25، اقتباس، توثيق
  api.py                خادم HTTP (FastAPI) يصل التطبيق به
app.py                  واجهة Streamlit التجريبية (ثانوية، للعرض السريع)
```

التطبيق يكلّم الخادم عبر HTTP؛ المحرك يبقى في Python لأن معالجة PDF العربي وOCR أقوى هناك.

The app talks to the engine over HTTP; the engine stays in Python because Arabic PDF handling and OCR are strongest there. Retrieval is lexical BM25 with exact sparse features and a whole-word gate; an optional gated semantic reranker (`RCA_RERANK=1`) only fires when the lexical leader is not clearly ahead.

## أرقام الأداء / Benchmark numbers

المنهجية والجولات الكاملة في [BENCHMARKS.md](BENCHMARKS.md). أبرز الأرقام (كلها حرفية، بلا تقريب):

Full methodology and all rounds in [BENCHMARKS.md](BENCHMARKS.md). Highlights (all literal, no rounding):

- **6 كتب، 1343 صفحة** (إنجليزي وفرنسي وألماني وعربي)، 48 سؤالاً: **top1 = 1.0، top3 = 1.0**، رفض الأسئلة العشوائية 3/3، بناء الفهرس 5.9 ثانية، ذروة ذاكرة 240MB.
- **ممسوح إنجليزي** (30 صفحة صاخبة): top1 8/8، top3 8/8. **ممسوح عربي** (12 صفحة): top1 6/8، top3 8/8 — والإخفاقات الباقية كلمات أفسدها OCR بأكثر من حرف.
- **أسئلة مُعاد صياغتها** (بلا كلمات مشتركة): المعجمي top1 2/15 مقابل الدمج الدلالي المبوّب 4/15 — لكن الدمج يكلف ~4.2 ثانية للسؤال و~1.5GB ذاكرة، لذلك هو اختياري ومُبوّب.

- 6 books, 1343 pages (EN/FR/DE/AR), 48 questions: top1 1.0, top3 1.0, junk rejected 3/3, index build 5.9s, peak 240MB.
- Noisy English scan (30 pages): top1 8/8. Noisy Arabic scan (12 pages): top1 6/8, top3 8/8; remaining misses are words corrupted by more than one character.
- Paraphrase questions: lexical top1 2/15 vs gated hybrid 4/15 (EN/FR/DE), but hybrid costs ~4.2s/query and ~1.5GB RAM, so it is opt-in.

## التشغيل / Run

الخادم / Backend:

```bash
pip install -e . -r requirements-api.txt
uvicorn rca.api:app --host 0.0.0.0 --port 8000
```

التطبيق / Flutter app (mobile + web):

```bash
cd flutter_app
flutter pub get
flutter run -d chrome --dart-define=API_BASE_URL=http://localhost:8000   # web
flutter run --dart-define=API_BASE_URL=http://<host>:8000                # android device/emulator
```

بدائل سريعة / Quick alternatives:

```bash
PYTHONPATH=src python -m rca.cli demo          # عرض من سطر الأوامر بدون تنزيلات
pip install -r requirements-app.txt && streamlit run app.py   # واجهة الويب التجريبية
```

### البحث الدلالي الكامل / Full semantic search

الوضع الافتراضي بدون إنترنت يعمل بمحرك معجمي. لتفعيل البحث الدلالي بنموذج متعدد اللغات:

```bash
pip install -r requirements-ml.txt   # sentence-transformers, model downloads on first use
```

By default the app runs fully offline with the lexical engine. Install `requirements-ml.txt` to enable the multilingual embedding model (`intfloat/multilingual-e5-small`); `RCA_RERANK=1` turns on the gated hybrid reranker. `/health` reports what is active.

### المستندات الممسوحة ضوئياً / Scanned documents

```bash
# Debian/Ubuntu
sudo apt install tesseract-ocr tesseract-ocr-ara
```

When a page has no embedded text, it is rendered at 200 dpi and read with Tesseract (language auto-detected). Quotes from OCR pages are flagged so you can check them against the page image.

## كيف يعمل / How it works

1. **الاستخراج**: نص كل صفحة من كتل التخطيط (رقم الكتلة = رقم الفقرة)، وصفحات الصور تمر على OCR.
2. **التقطيع**: فقرات الصفحة تُجمّع في مقاطع ~350 كلمة بتداخل 50 كلمة، وكل مقطع يحتفظ بملفه وصفحته ونطاق فقراته.
3. **الفهرسة**: BM25 بميزات متناثرة دقيقة مع بوابة تطابق كامل الكلمة، وتسامح اختياري مع خطأ حرف واحد.
4. **الإجابة**: تُسترجع أقرب المقاطع وتُعرض حرفياً مع التوثيق، ويُبنى الشرح آلياً من جمل المقاطع نفسها في قسم موسوم.

## حدود صريحة / Honest limits

- الاقتباسات حرفية على مستوى الكلمات؛ فواصل الأسطر داخل الفقرة تُسوّى إلى مسافات (سلوك قارئات PDF المعتاد).
- أرقام الفقرات تتبع كتل تخطيط الـPDF؛ في بعض الملفات العربية كل سطر ملفوف يظهر كتلة مستقلة، فيُقتبس بنطاق مثل «فقرة 1-7» بدل فقرة واحدة.
- OCR العربية أضعف جزء: top1 6/8 على عينة ممسوحة اصطناعية؛ اقتباسات صفحات OCR موسومة وتُنصح مراجعتها مع صورة الصفحة.
- المحرك المعجمي لا يفهم المرادفات: top1 2/15 على أسئلة معاد صياغتها؛ الوضع الدلالي المبوّب أفضل قليلاً (4/15) لكنه يحتاج ~1.5GB ذاكرة ونموذجاً يُنزّل عند أول استخدام.
- المرجع بصيغة APA مبسطة: مؤلف وعنوان وسنة من بيانات PDF الوصفية؛ بيانات الناشر غير متوفرة عادة في PDF.
- لم تُختبر نسخة الجوال (APK) على جهاز حقيقي بعد، ولا OCR العربية على مسح ضوئي حقيقي غير اصطناعي.

Quotes are verbatim at the word level (line breaks inside a paragraph are normalized to spaces). Paragraph numbers follow PDF layout blocks; in some Arabic PDFs each wrapped line is its own block, so a quote may cite a range like 'paragraph 1-7'. Arabic OCR is the weakest part (top1 6/8 on the synthetic scan), so OCR quotes are flagged. The lexical engine does not know synonyms (top1 2/15 on paraphrases; the opt-in semantic mode reaches 4/15). APA references are simplified (author, title, year from PDF metadata). The Android APK has not been tested on a real device yet, and Arabic OCR has not been validated on real-world scans.

## التطوير / Development

```bash
pip install -r requirements-dev.txt
python -m pytest tests -q                 # 78 tests, offline and deterministic
cd flutter_app && flutter analyze && flutter test
```

GitHub Actions (`.github/workflows/ci.yml`) runs the backend tests, Flutter analyze/widget tests, and the APK + web builds on every push. The manual `screenshots.yml` workflow regenerates the screenshots above.

## البنية التفصيلية / Layout

```
flutter_app/            التطبيق الرئيسي (Flutter): عربي RTL، جوال + ويب، اختبارات ودجت
app.py                  واجهة Streamlit التجريبية (ثانوية)
src/rca/
  api.py                خادم HTTP (FastAPI) للتطبيق
  pdf_ingest.py         per-page extraction, OCR fallback, polite errors
  chunking.py           paragraphs -> overlapping chunks with citation metadata
  embeddings.py         lexical engine (exact sparse features) + optional sentence-transformers
  index.py              LexicalIndex (BM25) + dense VectorIndex, save/load
  citations.py          APA reference from PDF metadata with fallbacks
  textfix.py            recover logical Arabic from visual-order presentation forms
  summarize.py          extractive explanation (copied sentences only)
  pipeline.py           Assistant API: add_document(), ask()
  errors.py             bilingual apologetic errors with suggested fixes
  sample.py             synthetic sample PDF generator (EN + Arabic via Amiri)
  cli.py                demo / ask commands
tests/                  offline pytest suite (78 tests)
scripts/benchmark.py    corpus builder + page-hit-rate benchmark (see BENCHMARKS.md)
scripts/capture_screenshots.py   Playwright harness that produces docs/screenshots/
assets/fonts/           Amiri-Regular.ttf (OFL), used for the Arabic sample page
```

الخط / Font: [Amiri](https://github.com/aliftype/amiri), SIL Open Font License.

## الإعدادات البيئية / Environment

`RCA_DATA_DIR` (library location), `RCA_PREFER_ML=0|1`, `RCA_OCR=0|1`, `RCA_RERANK=1`, `RCA_MAX_UPLOAD_MB` (default 200; larger files get a polite 413 with suggestions).

## واجهة الخادم / API

`GET /health`, `GET /documents`, `POST /documents` (synchronous), `POST /documents/jobs` (background ingest, returns `job_id`), `GET /documents/jobs/{id}` (`status`: queued, running, done, error; `page`/`total` progress; polite `error` payload), `DELETE /documents/{file}`, `POST /ask`. The app uses the job endpoints so large scanned books show a progress bar and questions keep working while a book is processed.
