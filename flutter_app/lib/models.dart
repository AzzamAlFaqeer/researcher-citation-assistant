// Data models mirroring the backend JSON schema.

class DocumentInfo {
  final String file;
  final int pages;
  final int chunks;
  final int ocrPages;

  DocumentInfo({
    required this.file,
    required this.pages,
    required this.chunks,
    required this.ocrPages,
  });

  factory DocumentInfo.fromJson(Map<String, dynamic> json) => DocumentInfo(
    file: json['file'] as String,
    pages: json['pages'] as int,
    chunks: json['chunks'] as int,
    ocrPages: (json['ocr_pages'] as int?) ?? 0,
  );
}

class QuoteModel {
  final String text;
  final String file;
  final int page;
  final String paragraph;
  final double score;
  final String method;
  final String? title; // real title from PDF metadata, when the backend has one

  QuoteModel({
    required this.text,
    required this.file,
    required this.page,
    required this.paragraph,
    required this.score,
    required this.method,
    this.title,
  });

  factory QuoteModel.fromJson(Map<String, dynamic> json) => QuoteModel(
    text: json['text'] as String,
    file: json['file'] as String,
    page: json['page'] as int,
    paragraph: json['paragraph'] as String,
    score: (json['score'] as num).toDouble(),
    method: json['method'] as String? ?? 'text',
    title: json['title'] as String?,
  );

  String get citation => '$file — صفحة $page، فقرة $paragraph';
  bool get fromOcr => method == 'ocr';
}

class Notice {
  final String ar;
  final String en;
  Notice({required this.ar, required this.en});
  factory Notice.fromJson(Map<String, dynamic> json) =>
      Notice(ar: json['ar'] as String, en: json['en'] as String);
}

class AskResult {
  final List<QuoteModel> quotes;
  final String? explanation;
  final String explanationLabelAr;
  final List<String> references;
  final List<Notice> notices;

  AskResult({
    required this.quotes,
    required this.explanation,
    required this.explanationLabelAr,
    required this.references,
    required this.notices,
  });

  factory AskResult.fromJson(Map<String, dynamic> json) => AskResult(
    quotes: (json['quotes'] as List)
        .map((q) => QuoteModel.fromJson(q as Map<String, dynamic>))
        .toList(),
    explanation: json['explanation'] as String?,
    explanationLabelAr:
        (json['explanation_label'] as Map<String, dynamic>)['ar'] as String,
    references: (json['references'] as List).cast<String>(),
    notices: (json['notices'] as List)
        .map((n) => Notice.fromJson(n as Map<String, dynamic>))
        .toList(),
  );
}

/// One verbatim passage inside a summary section.
class SummaryPassage {
  final String text;
  final int page;
  final String paragraph;
  final String method;

  SummaryPassage({
    required this.text,
    required this.page,
    required this.paragraph,
    required this.method,
  });

  factory SummaryPassage.fromJson(Map<String, dynamic> json) => SummaryPassage(
    text: json['text'] as String,
    page: json['page'] as int,
    paragraph: json['paragraph'] as String,
    method: json['method'] as String? ?? 'text',
  );

  bool get fromOcr => method == 'ocr';
}

/// One topic of a document summary: its own title (from the detected
/// structure) and a few key passages in the book's own order.
class SummarySection {
  final int index;
  final String? title;
  final int pageStart;
  final int pageEnd;
  final List<SummaryPassage> passages;

  SummarySection({
    required this.index,
    required this.title,
    required this.pageStart,
    required this.pageEnd,
    required this.passages,
  });

  factory SummarySection.fromJson(Map<String, dynamic> json) => SummarySection(
    index: json['index'] as int,
    title: json['title'] as String?,
    pageStart: json['page_start'] as int,
    pageEnd: json['page_end'] as int,
    passages: (json['passages'] as List)
        .map((p) => SummaryPassage.fromJson(p as Map<String, dynamic>))
        .toList(),
  );
}

/// A whole-document summary, structured by the book's own topics.
class SummaryResult {
  final String file;
  final String? title;
  final int pages;

  /// How the topics were detected: outline | toc | headings | pages.
  final String structure;
  final List<SummarySection> sections;
  final String reference;
  final List<Notice> notices;

  SummaryResult({
    required this.file,
    required this.title,
    required this.pages,
    required this.structure,
    required this.sections,
    required this.reference,
    required this.notices,
  });

  factory SummaryResult.fromJson(Map<String, dynamic> json) => SummaryResult(
    file: json['file'] as String,
    title: json['title'] as String?,
    pages: json['pages'] as int,
    structure: json['structure'] as String,
    sections: (json['sections'] as List)
        .map((s) => SummarySection.fromJson(s as Map<String, dynamic>))
        .toList(),
    reference: json['reference'] as String,
    notices: (json['notices'] as List)
        .map((n) => Notice.fromJson(n as Map<String, dynamic>))
        .toList(),
  );
}

/// Polite server-side error, shown to the user almost verbatim.
class ApiError implements Exception {
  final String ar;
  final String en;
  final List<String> suggestionsAr;

  /// English tips, shown when the UI is English. When a server or caller
  /// gives none, the Arabic tips are shown instead.
  final List<String> suggestionsEn;

  ApiError({
    required this.ar,
    required this.en,
    required this.suggestionsAr,
    this.suggestionsEn = const [],
  });

  factory ApiError.fromJson(Map<String, dynamic> json) => ApiError(
    ar: json['ar'] as String? ?? 'حدث خطأ غير متوقع.',
    en: json['en'] as String? ?? 'Unexpected error.',
    suggestionsAr:
        (json['suggestions_ar'] as List?)?.cast<String>() ?? const [],
    suggestionsEn:
        (json['suggestions_en'] as List?)?.cast<String>() ?? const [],
  );

  /// Used when the server cannot be reached at all.
  factory ApiError.unreachable() => ApiError(
    ar: 'نعتذر منك. تعذّر الاتصال بالخادم.',
    en: 'We are sorry. Could not reach the server.',
    suggestionsAr: const [
      'تأكد أن خادم البحث يعمل (uvicorn rca.api:app).',
      'تحقق من عنوان الخادم في إعدادات التطبيق.',
      'تحقق من اتصالك بالشبكة.',
      'قد يكون الخادم المجاني نائماً. انتظر دقيقة ثم حاول مرة أخرى.',
    ],
    suggestionsEn: const [
      'Check that the search server is running (uvicorn rca.api:app).',
      'Check the server address.',
      'Check your network connection.',
      'The free server may be asleep. Wait a minute and try again.',
    ],
  );
}

/// State of a background ingest job on the server.
class UploadJob {
  final String status; // queued | running | done | error
  final int page;
  final int total;
  final DocumentInfo? report;
  final ApiError? error;

  UploadJob({
    required this.status,
    required this.page,
    required this.total,
    this.report,
    this.error,
  });

  factory UploadJob.fromJson(Map<String, dynamic> json) => UploadJob(
    status: json['status'] as String,
    page: (json['page'] as int?) ?? 0,
    total: (json['total'] as int?) ?? 0,
    report: json['report'] == null
        ? null
        : DocumentInfo.fromJson(json['report'] as Map<String, dynamic>),
    error: json['error'] == null
        ? null
        : ApiError.fromJson(json['error'] as Map<String, dynamic>),
  );
}
