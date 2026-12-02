# مساعد توثيق الباحث / Researcher Citation Assistant

تطبيق Flutter (جوال وويب من نفس الكود) + خادم Python للبحث الذكي. ترفع كتاباً أو بحثاً (PDF عربي أو إنجليزي أو لغات أخرى، نصي أو ممسوح ضوئياً)، تكتب موضوع بحثك أو سؤالك، ويُرجع لك:

A Flutter app (mobile + web, one codebase) backed by a Python search engine. Upload a book or paper (PDF, Arabic/English/other, text or scanned), type your research topic or question, and get:

- **اقتباسات حرفية** من المستند، كل اقتباس مع اسم الملف ورقم الصفحة ورقم الفقرة.
- **مرجعاً بصيغة APA** مبنياً من بيانات الملف الوصفية (مع بدائل عند غيابها).
- **شرحاً آلياً** موسوماً بوضوح بأنه ليس نصاً من المرجع.

مصمم لطالب الماجستير والدكتوراه: لا ننقل بالمعنى دون توضيح، والشرح يظهر في قسم منفصل موسوم.

**verbatim quotes** with file, page and paragraph, an **APA reference**, and a **clearly marked machine explanation**. Built for graduate researchers: paraphrase is never mixed into quotes, and the explanation lives in its own labeled section.

## البنية / Architecture

```
flutter_app/            التطبيق الرئيسي: Flutter، عربي RTL أولاً، جوال وويب من نفس الكود
src/rca/                محرك البحث (Python): استخراج PDF، OCR، فهرسة، اقتباس، توثيق
  api.py                خادم HTTP (FastAPI) يصل التطبيق به
app.py                  واجهة Streamlit التجريبية (ثانوية، للعرض السريع على الويب)
```

التطبيق يكلّم الخادم عبر HTTP؛ المحرك يبقى في Python لأن معالجة PDF العربي وOCR أقوى هناك.

The app talks to the engine over HTTP; the engine stays in Python because Arabic PDF handling and OCR are strongest there.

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

الوضع الافتراضي بدون إنترنت يعمل بمحرك معجمي (تطابق كلمات ومقاطع). لتفعيل البحث الدلالي بنموذج متعدد اللغات:

```bash
pip install -r requirements-ml.txt   # sentence-transformers, model downloads on first use
```

By default the app runs fully offline with a lexical engine (word and character n-gram matching). Install `requirements-ml.txt` to switch to a multilingual embedding model (`intfloat/multilingual-e5-small`) for real semantic search; the app picks it up automatically and tells you which engine is active.

### تحمل أخطاء OCR / OCR-error tolerance

المحرك المعجمي يتسامح تلقائياً مع خطأ حرف واحد في كلمة البحث (نموذج أخطاء الماسح الضوئي) بوزن مخفّض، ويرفض الأسئلة العشوائية كما هو. لا يحتاج أي إعداد.

The lexical engine automatically tolerates one-character OCR errors in query words (down-weighted), while junk rejection stays exact. No configuration needed.

### وضع الدمج / Hybrid mode (optional)

`RCA_RERANK=1` re-sorts the lexical candidates with the multilingual model (needs `requirements-ml.txt`, about 1.4GB RAM). Off by default. `/health` reports the reranker.

### المستندات الممسوحة ضوئياً / Scanned documents

```bash
# Debian/Ubuntu
sudo apt install tesseract-ocr tesseract-ocr-ara
```

When a page has no embedded text, it is rendered at 200 dpi and read with Tesseract (`ara+eng`). Quotes from OCR pages are flagged so you can check them against the page image.

## كيف يعمل / How it works

1. **الاستخراج**: نص كل صفحة من كتل التخطيط (رقم الكتلة = رقم الفقرة)، وصفحات الصور تمر على OCR.
2. **التقطيع**: فقرات الصفحة تُجمّع في مقاطع ~350 كلمة بتداخل 50 كلمة، وكل مقطع يحتفظ بملفه وصفحته ونطاق فقراته.
3. **الفهرسة**: كل مقطع يتحول إلى متجه (معجمي أو دلالي) ويُخزن في فهرس numpy بسيط.
4. **الإجابة**: السؤال يُحوّل بنفس الطريقة، تُسترجع أقرب المقاطع، تُعرض حرفياً مع التوثيق، ويُبنى الشرح آلياً من جمل المقاطع نفسها في قسم موسوم.

## حدود صريحة / Honest limits

- الاقتباسات حرفية على مستوى الكلمات؛ فواصل الأسطر داخل الفقرة تُسوّى إلى مسافات (سلوك قارئات PDF المعتاد).
- بعض ملفات PDF العربية مخزنة كحروف مركّبة بترتيب بصري معكوس؛ الأداة تكتشف ذلك وتستعيد النص المنطقي تلقائياً (textfix.py)، مع الاكتفاء بتصحيح الحروف في الأسطر المختلطة باللاتينية.
- أرقام الفقرات تتبع كتل تخطيط الـPDF؛ في بعض الملفات العربية كل سطر ملفوف يظهر كتلة مستقلة، فيُقتبس بنطاق مثل «فقرة 1-7» بدل فقرة واحدة.
- OCR العربية أضعف جزء: توقع أخطاء تعرّف، لذلك اقتباسات صفحات OCR موسومة وتُنصح مراجعتها مع صورة الصفحة.
- المحرك المعجمي لا يفهم المرادفات؛ البحث الدلالي (requirements-ml.txt) أقوى لكنه يحتاج تنزيل نموذج عند أول استخدام.
- المرجع بصيغة APA مبسطة: مؤلف وعنوان وسنة من بيانات PDF الوصفية؛ بيانات الناشر غير متوفرة عادة في PDF.
- لا توجد واجهة اختيارات: الأداة تفترض الأفضل (OCR مفعّل، أفضل محرك متاح) وتخبرك بما استخدمته.

Quotes are verbatim at the word level (line breaks inside a paragraph are normalized to spaces, matching how PDF readers copy text). Some Arabic PDFs store text as shaped visual-order glyphs; ingestion detects that and recovers logical text (textfix.py), falling back to codepoint-only fixes on mixed-script lines. Paragraph numbers follow PDF layout blocks; in some Arabic PDFs each wrapped line is its own block, so a quote may cite a range like 'paragraph 1-7' instead of a single paragraph. Arabic OCR is the weakest part, so OCR quotes are flagged. The lexical engine does not know synonyms. APA references are simplified (author, title, year from PDF metadata; publisher data is rarely present in PDFs). There are no settings screens: the app assumes sensible defaults and tells you what it used.

## التطوير / Development

```bash
pip install -r requirements-dev.txt
python -m pytest tests -q
PYTHONPATH=src python -m rca.cli demo   # smoke test
```

GitHub Actions (`.github/workflows/ci.yml`) runs the tests and the CLI demo on every push. All tests are offline and deterministic: no model downloads, no network.

## البنية / Layout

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
tests/                  offline pytest suite (52 tests)
scripts/benchmark.py    corpus builder + page-hit-rate benchmark (see BENCHMARKS.md)
assets/fonts/           Amiri-Regular.ttf (OFL), used for the Arabic sample page
```

الخط / Font: [Amiri](https://github.com/aliftype/amiri), SIL Open Font License.
