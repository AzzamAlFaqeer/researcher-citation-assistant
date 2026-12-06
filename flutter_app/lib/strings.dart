/// All user-facing text, Arabic first and English second.
class Strings {
  final bool ar;
  const Strings(this.ar);

  String _p(String a, String e) => ar ? a : e;

  String get appTitle =>
      _p('مساعد توثيق الباحث', 'Researcher Citation Assistant');
  String get tagline => _p(
    'اقتباسات موثّقة بالصفحة والفقرة',
    'Verified quotes, by page and paragraph',
  );
  String get upload => _p('رفع PDF', 'Upload PDF');
  String get ask => _p('ابحث', 'Search');
  String get questionLabel =>
      _p('موضوع بحثك أو سؤالك', 'Your topic or question');
  String get questionHint => _p(
    'مثال: أثر النوم على ترسيخ الذاكرة',
    'Example: how sleep affects memory',
  );
  String get examplesLabel =>
      _p('أمثلة جاهزة، اضغط على سؤال', 'Try an example, tap one');

  /// Example chips for the sample paper (Weighall and Kellar, 2023, sleep and
  /// memory). The label follows the UI language; the text put in the search
  /// field is always the English query, because the sample paper is English.
  /// The third one has no match in the paper and shows the polite refusal.
  List<(String label, String query)> get exampleQuestions => [
    (
      _p(
        'كبار السن: النوم وتراجع الذاكرة',
        'Older adults: sleep and memory decline',
      ),
      'older adults sleep memory decline',
    ),
    (
      _p('النوم والذاكرة الحركية', 'Sleep and motor memory'),
      'effect of sleep on motor memory',
    ),
    (
      _p(
        'رسوم الغاز في العقود الذكية (خارج موضوع البحث)',
        'Smart contract gas fees (not in this paper)',
      ),
      'blockchain smart contract gas fees',
    ),
  ];
  String engine(String name) => _p('المحرك: $name', 'Engine: $name');
  String get noDocs => _p(
    'لا مستندات بعد. ارفع كتاباً أو بحثاً.',
    'No documents yet. Upload a book or paper.',
  );
  String docsCount(int n) =>
      _p('$n مستند', n == 1 ? '1 document' : '$n documents');
  String get library => _p('المكتبة', 'Library');
  String get remove => _p('حذف المستند', 'Remove document');
  String pagesShort(int n) => _p('$n ص', '$n p.');
  String get quotes => _p('الاقتباسات', 'Quotes');
  String get explanation => _p('الشرح', 'Explanation');
  String get machineTag => _p('آلي', 'Machine');
  String get machineLabelEn =>
      'Machine-generated summary of the passages above, not text from the source.';
  String get references => _p('المراجع (APA)', 'References (APA)');
  String get copy => _p('نسخ', 'Copy');
  String get copied => _p('تم النسخ', 'Copied');
  String get copyAll => _p('نسخ المراجع', 'Copy references');
  String get downloadWord => _p('تنزيل Word', 'Download Word');
  String get modeCitations => _p('التوثيق والاقتباسات', 'Citations');
  String get modeSummary => _p('التلخيص', 'Summary');
  String get summarizeAction => _p('لخّص المستند', 'Summarize the document');
  String get summarizing =>
      _p('جارٍ تلخيص المستند...', 'Summarizing the document...');
  String get summaryTitle => _p('ملخص المستند', 'Document summary');
  String get summaryExplainer => _p(
    'يلخّص التطبيق المستند موضوعاً موضوعاً بحسب بنيته (الفهرس أو العناوين)، ويعرض لكل موضوع بضعة مقاطع أساسية منقولة حرفياً مع الصفحة والفقرة. التلخيص انتقاءٌ لنص الكتاب نفسه، وليس إعادة صياغة.',
    'The app summarizes the document topic by topic following its own structure (contents page or headings), showing a few key passages per topic, quoted verbatim with page and paragraph. The summary selects the book\'s own text; it does not rewrite it.',
  );
  String summarySectionRange(int start, int end) =>
      _p('صفحات $start–$end', 'pages $start–$end');
  String get untitledSection => _p('قسم', 'Section');
  String processingEta(int page, int total, String eta) => _p(
    'جاري الدراسة... صفحة $page من $total، تبقى تقريباً $eta.',
    'Studying... page $page of $total, about $eta left.',
  );
  String get docxSaved => _p('تم حفظ ملف Word', 'Word file saved');
  String get summaryDocName => _p('summary.docx', 'summary.docx');
  String get docxFailed => _p(
    'نعتذر منك. تعذّر حفظ ملف Word.',
    'We are sorry. The Word file could not be saved.',
  );
  String get docNotices => _p('تنبيهات', 'Notices');
  String get docxFooter => _p(
    'أُنشئ هذا الملف في التطبيق. تحقّق من الاقتباسات والمراجع مقابل المصدر الأصلي قبل الاستخدام.',
    'Created in the app. Verify quotes and references against the original source before use.',
  );
  String get copyWithCitation =>
      _p('نسخ الاقتباس مع المرجع', 'Copy quote with citation');
  String get copyQuote => _p('نسخ الاقتباس فقط', 'Copy quote only');
  String get openQuote => _p('فتح الاقتباس', 'Open quote');
  String get quote => _p('الاقتباس', 'Quote');
  String get back => _p('رجوع', 'Back');
  String get ocrTag => _p('OCR', 'OCR');
  String get ocrNote => _p(
    'نص مقروء بالتعرف الضوئي. راجع صورة الصفحة قبل الاستشهاد.',
    'Text read by OCR. Check the page image before citing.',
  );

  /// Isolates keep the file name and the paragraph range (for example 1-2)
  /// from being reordered by the bidirectional algorithm in Arabic text.
  String citation(String file, int page, String para) => _p(
    '\u2068$file\u2069 — صفحة $page، فقرة \u2066$para\u2069',
    '$file — p. $page, para. $para',
  );
  String get heroTitle =>
      _p('من كتابك إلى اقتباس موثّق', 'From your book to a verified quote');
  String get heroBody => _p(
    'ارفع كتاباً أو بحثاً بصيغة PDF، ثم اكتب موضوعك. نعيد لك النص حرفياً مع الصفحة والفقرة ومرجع APA.',
    'Upload a book or paper as a PDF, then type your topic. You get the exact text with page, paragraph and an APA reference.',
  );
  String get step1 => _p('ارفع مستنداً', 'Upload a document');
  String get step2 => _p('اكتب موضوعك', 'Type your topic');
  String get step3 => _p('خذ الاقتباس والمرجع', 'Take the quote and reference');
  String get readyTitle => _p('اسأل مستنداتك', 'Ask your documents');
  String get readyBody => _p(
    'اكتب موضوعاً أو سؤالاً بكلماتك. لا حاجة لإعدادات.',
    'Write a topic or a question in your own words. No settings needed.',
  );
  String get sampleOnly => _p(
    'نسخة تجريبية عامة للعينة فقط: يمكنك تجربة البحث في المستند التجريبي المدمج. لا يُقبل رفع الملفات هنا. لاستخدام ملفاتك شغّل التطبيق على جهازك الخاص.',
    'Public sample-only demo: try searching the built-in sample document. Uploads are not accepted here. To use your own files, run the app privately on your own computer.',
  );
  String get waking => _p(
    'الخادم المجاني كان نائماً وهو يستيقظ الآن. قد يستغرق ذلك نحو دقيقة، شكراً لصبرك.',
    'The free server was asleep and is waking up. This can take about a minute, thank you for your patience.',
  );
  String get searching =>
      _p('جارٍ البحث في مستنداتك...', 'Searching your documents...');
  String processing(int page, int total) => _p(
    'جارٍ معالجة الملف: صفحة $page من $total. يمكنك البحث في المستندات الحالية أثناء ذلك.',
    'Processing: page $page of $total. You can search your current documents meanwhile.',
  );
  String get preparing => _p('جارٍ تجهيز الملف...', 'Preparing the file...');
  String get darkMode => _p('الوضع الداكن', 'Dark mode');
  String get lightMode => _p('الوضع الفاتح', 'Light mode');
  String get otherLanguage => ar ? 'English' : 'العربية';
  String get languageLabel => _p('تغيير اللغة', 'Change language');
  String get unreadableFile => _p(
    'نعتذر منك. تعذّرت قراءة الملف من جهازك.',
    'We are sorry. The file could not be read from your device.',
  );
  String get unreadableFix => _p(
    'أعد اختيار الملف، أو جرّب ملفاً آخر.',
    'Pick the file again, or try another one.',
  );
}
