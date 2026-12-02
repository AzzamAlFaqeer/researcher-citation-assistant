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

  QuoteModel({
    required this.text,
    required this.file,
    required this.page,
    required this.paragraph,
    required this.score,
    required this.method,
  });

  factory QuoteModel.fromJson(Map<String, dynamic> json) => QuoteModel(
        text: json['text'] as String,
        file: json['file'] as String,
        page: json['page'] as int,
        paragraph: json['paragraph'] as String,
        score: (json['score'] as num).toDouble(),
        method: json['method'] as String? ?? 'text',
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

/// Polite server-side error, shown to the user almost verbatim.
class ApiError implements Exception {
  final String ar;
  final String en;
  final List<String> suggestionsAr;

  ApiError({
    required this.ar,
    required this.en,
    required this.suggestionsAr,
  });

  factory ApiError.fromJson(Map<String, dynamic> json) => ApiError(
        ar: json['ar'] as String? ?? 'حدث خطأ غير متوقع.',
        en: json['en'] as String? ?? 'Unexpected error.',
        suggestionsAr:
            (json['suggestions_ar'] as List?)?.cast<String>() ?? const [],
      );

  /// Used when the server cannot be reached at all.
  factory ApiError.unreachable() => ApiError(
        ar: 'نعتذر منك. تعذّر الاتصال بالخادم.',
        en: 'We are sorry. Could not reach the server.',
        suggestionsAr: const [
          'تأكد أن خادم البحث يعمل (uvicorn rca.api:app).',
          'تحقق من عنوان الخادم في إعدادات التطبيق.',
          'تحقق من اتصالك بالشبكة.',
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
