import 'package:citation_assistant/api_client.dart';
import 'package:citation_assistant/main.dart';
import 'package:citation_assistant/identity/identity.dart';
import 'package:citation_assistant/models.dart';

import 'dart:ui' show AccessibilityFeatures;

import 'package:material_ui/material_ui.dart';
import 'package:flutter_test/flutter_test.dart';

class FakeApi implements Api {
  AskResult? askResult;
  ApiError? askError;
  SummaryResult? summaryResult;
  ApiError? summaryError;
  List<DocumentInfo> docs;

  FakeApi({
    this.askResult,
    this.askError,
    this.summaryResult,
    this.summaryError,
    this.docs = const [],
  });

  @override
  Future<String> health() async => 'keyword-v3';

  @override
  Future<List<DocumentInfo>> listDocuments() async => docs;

  final List<UploadJob> jobScript = [];

  @override
  Future<String> startUpload(String filename, List<int> bytes) async => 'job1';

  @override
  Future<UploadJob> uploadStatus(String jobId) async => jobScript.removeAt(0);

  @override
  Future<AskResult> ask(String question, {bool wholeBook = false}) async {
    if (askError != null) throw askError!;
    return askResult!;
  }

  @override
  Future<SummaryResult> summarize({String? file}) async {
    if (summaryError != null) throw summaryError!;
    return summaryResult!;
  }

  @override
  Future<void> deleteDocument(String file) async {}
}

AskResult cannedResult() => AskResult(
  quotes: [
    QuoteModel(
      text: 'Sleep plays a central role in memory consolidation during the night.',
      file: 'sample.pdf',
      page: 1,
      paragraph: '1-2',
      score: 0.44,
      method: 'text',
      title: 'Sample Research Collection',
    ),
  ],
  // verbatim sentence from the quote, like the real extractive explainer
  explanation:
      'Sleep plays a central role in memory consolidation during the night.',
  explanationLabelAr: 'شرح آلي مستخرج من المقاطع أعلاه، وليس نصاً من المرجع.',
  references: const ['R. Searcher (2024). Sample Research Collection.'],
  notices: const [],
);

SummaryResult cannedSummary() => SummaryResult(
  file: 'sample.pdf',
  title: 'Sample Research Collection',
  pages: 8,
  structure: 'outline',
  sections: [
    SummarySection(
      index: 1,
      title: 'Sleep and memory',
      pageStart: 1,
      pageEnd: 4,
      passages: [
        SummaryPassage(
          text: 'Sleep plays a central role in memory consolidation during the night.',
          page: 1,
          paragraph: '1',
          method: 'text',
        ),
        SummaryPassage(
          text: 'Experiments show that a night of sleep after learning improves recall.',
          page: 3,
          paragraph: '2',
          method: 'text',
        ),
      ],
    ),
    SummarySection(
      index: 2,
      title: 'Note-taking',
      pageStart: 5,
      pageEnd: 8,
      passages: [
        SummaryPassage(
          text: 'Taking notes by hand appears to support learning differently from typing.',
          page: 6,
          paragraph: '1',
          method: 'text',
        ),
      ],
    ),
  ],
  reference: 'R. Searcher (2024). Sample Research Collection.',
  notices: [
    Notice(
      ar: 'طريقة البنية: فهرس المستند (الإشارات المرجعية).',
      en: 'Structure: document outline (bookmarks).',
    ),
  ],
);

void main() {
  testWidgets('shows title, upload and ask controls', (tester) async {
    tester.view.physicalSize = const Size(800, 1800);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    await tester.pumpWidget(CitationAssistantApp(api: FakeApi()));
    await tester.pumpAndSettle();
    expect(find.text('مساعد توثيق الباحث'), findsOneWidget);
    expect(find.text('رفع PDF'), findsOneWidget);
    expect(find.text('ابحث'), findsOneWidget);
    expect(find.text('المحرك: keyword-v3'), findsOneWidget);
  });

  testWidgets('asking shows quotes, explanation and references', (
    tester,
  ) async {
    tester.view.physicalSize = const Size(800, 1800);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    await tester.pumpWidget(
      CitationAssistantApp(api: FakeApi(askResult: cannedResult())),
    );
    await tester.pumpAndSettle();
    await tester.enterText(find.byType(TextField), 'sleep and memory');
    await tester.tap(find.text('ابحث'));
    await tester.pumpAndSettle();
    expect(find.textContaining('Sleep plays a central role'), findsWidgets);
    expect(find.textContaining('صفحة 1'), findsOneWidget);
    expect(find.textContaining('شرح آلي'), findsWidgets);
    expect(find.textContaining('R. Searcher (2024)'), findsOneWidget);
  });

  testWidgets('server errors render as a polite apology with suggestions', (
    tester,
  ) async {
    final api = FakeApi(
      askError: ApiError(
        ar: 'نعتذر منك. لم نعثر على مقاطع متعلقة بسؤالك.',
        en: 'We are sorry. No related passages were found.',
        suggestionsAr: const ['أعد صياغة السؤال بكلمات مختلفة.'],
      ),
    );
    tester.view.physicalSize = const Size(800, 1800);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    await tester.pumpWidget(CitationAssistantApp(api: api));
    await tester.pumpAndSettle();
    await tester.enterText(find.byType(TextField), 'zzqq');
    await tester.tap(find.text('ابحث'));
    await tester.pumpAndSettle();
    expect(find.textContaining('نعتذر'), findsOneWidget);
    expect(find.textContaining('أعد صياغة السؤال'), findsOneWidget);
  });

  test('uploadAndWait reports progress and returns the report', () async {
    final api = FakeApi();
    api.jobScript.addAll([
      UploadJob(status: 'queued', page: 0, total: 0),
      UploadJob(status: 'running', page: 3, total: 10),
      UploadJob(
        status: 'done',
        page: 10,
        total: 10,
        report: DocumentInfo(file: 'a.pdf', pages: 10, chunks: 9, ocrPages: 10),
      ),
    ]);
    final seen = <String>[];
    final doc = await uploadAndWait(
      api,
      'a.pdf',
      [1],
      pollInterval: Duration.zero,
      onProgress: (p, t) => seen.add('$p/$t'),
    );
    expect(doc.file, 'a.pdf');
    expect(seen, ['0/0', '3/10']);
  });

  test('uploadAndWait throws the polite server error', () async {
    final api = FakeApi();
    api.jobScript.add(
      UploadJob(
        status: 'error',
        page: 0,
        total: 0,
        error: ApiError(
          ar: 'نعتذر منك. ملف تالف.',
          en: 'bad',
          suggestionsAr: const ['أعد التنزيل.'],
        ),
      ),
    );
    expect(
      () => uploadAndWait(api, 'b.pdf', [1], pollInterval: Duration.zero),
      throwsA(isA<ApiError>()),
    );
  });

  testWidgets('language toggle switches to English and mirrors the layout', (
    tester,
  ) async {
    tester.view.physicalSize = const Size(800, 1800);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    await tester.pumpWidget(CitationAssistantApp(api: FakeApi()));
    await tester.pumpAndSettle();
    expect(
      Directionality.of(tester.element(find.text('ابحث'))),
      TextDirection.rtl,
    );
    await tester.tap(find.text('English'));
    await tester.pumpAndSettle();
    expect(find.text('Search'), findsOneWidget);
    expect(find.text('Upload PDF'), findsOneWidget);
    expect(
      Directionality.of(tester.element(find.text('Search'))),
      TextDirection.ltr,
    );
  });

  testWidgets('dark mode toggle applies the dark identity tokens', (
    tester,
  ) async {
    tester.view.physicalSize = const Size(800, 1800);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    await tester.pumpWidget(CitationAssistantApp(api: FakeApi()));
    await tester.pumpAndSettle();
    expect(
      IdTokens.of(tester.element(find.text('ابحث'))).canvas,
      IdTokens.light.canvas,
    );
    await tester.tap(_action('الوضع الداكن'));
    await tester.pumpAndSettle();
    expect(
      IdTokens.of(tester.element(find.text('ابحث'))).canvas,
      IdTokens.dark.canvas,
    );
  });

  testWidgets('opening a quote pushes the quote page with copy actions', (
    tester,
  ) async {
    tester.view.physicalSize = const Size(800, 1800);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    await tester.pumpWidget(
      CitationAssistantApp(api: FakeApi(askResult: cannedResult())),
    );
    await tester.pumpAndSettle();
    await tester.enterText(find.byType(TextField), 'sleep');
    await tester.tap(find.text('ابحث'));
    await tester.pumpAndSettle();
    await tester.ensureVisible(find.text('فتح الاقتباس'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('فتح الاقتباس'));
    await tester.pumpAndSettle();
    expect(find.text('نسخ الاقتباس مع المرجع'), findsOneWidget);
    await tester.tap(_action('رجوع'));
    await tester.pumpAndSettle();
    expect(find.text('ابحث'), findsOneWidget);
  });

  testWidgets('wide screens use the sidebar layout', (tester) async {
    tester.view.physicalSize = const Size(1400, 900);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    tester.view.physicalSize = const Size(800, 1800);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    await tester.pumpWidget(CitationAssistantApp(api: FakeApi()));
    await tester.pumpAndSettle();
    expect(find.text('المكتبة'), findsOneWidget);
    expect(find.text('مساعد توثيق الباحث'), findsOneWidget);
    expect(find.text('رفع PDF'), findsOneWidget);
  });

  testWidgets('reduced motion shows revealed content immediately', (
    tester,
  ) async {
    tester.platformDispatcher.accessibilityFeaturesTestValue =
        const _NoMotion();
    addTearDown(tester.platformDispatcher.clearAccessibilityFeaturesTestValue);
    tester.view.physicalSize = const Size(800, 1800);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    await tester.pumpWidget(
      CitationAssistantApp(api: FakeApi(askResult: cannedResult())),
    );
    await tester.pump();
    await tester.enterText(find.byType(TextField), 'sleep');
    await tester.tap(find.text('ابحث'));
    await tester.pump();
    await tester.pump();
    final opacity = tester
        .widgetList<Opacity>(
          find.ancestor(
            of: find.textContaining('Sleep plays'),
            matching: find.byType(Opacity),
          ),
        )
        .map((o) => o.opacity)
        .toList();
    expect(opacity, isNotEmpty);
    expect(opacity.every((o) => o == 1), isTrue);
  });

  testWidgets('summary mode summarizes and shows sections with citations', (
    tester,
  ) async {
    tester.view.physicalSize = const Size(800, 1800);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    await tester.pumpWidget(
      CitationAssistantApp(
        api: FakeApi(
          summaryResult: cannedSummary(),
          docs: [
            DocumentInfo(file: 'sample.pdf', pages: 8, chunks: 12, ocrPages: 0),
          ],
        ),
      ),
    );
    await tester.pumpAndSettle();
    // the citation search field is visible in the default mode
    expect(find.text('ابحث'), findsOneWidget);
    // switch to summary mode
    await tester.tap(find.text('التلخيص'));
    await tester.pumpAndSettle();
    expect(find.text('ابحث'), findsNothing);
    expect(find.text('لخّص المستند'), findsOneWidget);
    await tester.tap(find.text('لخّص المستند'));
    await tester.pumpAndSettle();
    expect(find.text('ملخص المستند'), findsOneWidget);
    expect(find.textContaining('1. Sleep and memory'), findsOneWidget);
    expect(find.textContaining('صفحات 1–4'), findsOneWidget);
    expect(find.textContaining('2. Note-taking'), findsOneWidget);
    expect(find.textContaining('Sleep plays a central role'), findsWidgets);
    expect(find.textContaining('صفحة 3'), findsOneWidget);
    expect(find.text('تنزيل Word'), findsOneWidget);
    // the structure notice is shown
    expect(find.textContaining('طريقة البنية'), findsOneWidget);
    // switching back restores the citation screen
    await tester.tap(find.text('التوثيق والاقتباسات'));
    await tester.pumpAndSettle();
    expect(find.text('ابحث'), findsOneWidget);
  });

  testWidgets('summary errors render as a polite apology', (tester) async {
    tester.view.physicalSize = const Size(800, 1800);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    await tester.pumpWidget(
      CitationAssistantApp(
        api: FakeApi(
          summaryError: ApiError(
            ar: 'نعتذر منك. لا توجد مستندات لتلخيصها.',
            en: 'We are sorry. No documents to summarize.',
            suggestionsAr: const ['ارفع مستنداً أولاً.'],
          ),
          docs: [
            DocumentInfo(file: 'sample.pdf', pages: 8, chunks: 12, ocrPages: 0),
          ],
        ),
      ),
    );
    await tester.pumpAndSettle();
    await tester.tap(find.text('التلخيص'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('لخّص المستند'));
    await tester.pumpAndSettle();
    expect(find.textContaining('نعتذر'), findsOneWidget);
    expect(find.textContaining('ارفع مستنداً'), findsOneWidget);
  });

  testWidgets('every identity icon paints without errors', (tester) async {
    tester.view.physicalSize = const Size(800, 1800);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    await tester.pumpWidget(
      MaterialApp(
        home: Wrap(
          children: [
            for (final i in IdIcon.values) IdIconView(i, size: 24),
            const BrandMark(),
            const PagesIllustration(),
          ],
        ),
      ),
    );
    expect(tester.takeException(), isNull);
    expect(find.byType(IdIconView), findsNWidgets(IdIcon.values.length));
  });
}

Finder _action(String label) =>
    find.byWidgetPredicate((w) => w is IconAction && w.label == label);

class _NoMotion implements AccessibilityFeatures {
  const _NoMotion();
  @override
  bool get disableAnimations => true;
  @override
  dynamic noSuchMethod(Invocation invocation) => false;
}
