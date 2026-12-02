import 'package:citation_assistant/api_client.dart';
import 'package:citation_assistant/main.dart';
import 'package:citation_assistant/models.dart';
import 'package:material_ui/material_ui.dart';
import 'package:flutter_test/flutter_test.dart';

class FakeApi implements Api {
  AskResult? askResult;
  ApiError? askError;
  List<DocumentInfo> docs;

  FakeApi({this.askResult, this.askError, this.docs = const []});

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
  Future<AskResult> ask(String question) async {
    if (askError != null) throw askError!;
    return askResult!;
  }

  @override
  Future<void> deleteDocument(String file) async {}
}

AskResult cannedResult() => AskResult(
      quotes: [
        QuoteModel(
          text:
              'Sleep plays a central role in memory consolidation during the night.',
          file: 'sample.pdf',
          page: 1,
          paragraph: '1-2',
          score: 0.44,
          method: 'text',
        ),
      ],
      explanation: 'Sleep improves memory consolidation.',
      explanationLabelAr: 'شرح آلي مستخرج من المقاطع أعلاه، وليس نصاً من المرجع.',
      references: const ['R. Searcher (2024). Sample Research Collection.'],
      notices: const [],
    );

void main() {
  testWidgets('shows title, upload and ask controls', (tester) async {
    await tester.pumpWidget(CitationAssistantApp(api: FakeApi()));
    await tester.pumpAndSettle();
    expect(find.text('مساعد توثيق الباحث'), findsOneWidget);
    expect(find.text('رفع PDF'), findsOneWidget);
    expect(find.text('ابحث'), findsOneWidget);
    expect(find.text('المحرك: keyword-v3'), findsOneWidget);
  });

  testWidgets('asking shows quotes, explanation and references',
      (tester) async {
    await tester
        .pumpWidget(CitationAssistantApp(api: FakeApi(askResult: cannedResult())));
    await tester.pumpAndSettle();
    await tester.enterText(find.byType(TextField), 'sleep and memory');
    await tester.tap(find.text('ابحث'));
    await tester.pumpAndSettle();
    expect(find.textContaining('Sleep plays a central role'), findsOneWidget);
    expect(find.textContaining('صفحة 1'), findsOneWidget);
    expect(find.textContaining('شرح آلي'), findsWidgets);
    expect(find.textContaining('R. Searcher (2024)'), findsOneWidget);
  });

  testWidgets('server errors render as a polite apology with suggestions',
      (tester) async {
    final api = FakeApi(
      askError: ApiError(
        ar: 'نعتذر منك. لم نعثر على مقاطع متعلقة بسؤالك.',
        en: 'We are sorry. No related passages were found.',
        suggestionsAr: const ['أعد صياغة السؤال بكلمات مختلفة.'],
      ),
    );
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
          report: DocumentInfo(file: 'a.pdf', pages: 10, chunks: 9, ocrPages: 10)),
    ]);
    final seen = <String>[];
    final doc = await uploadAndWait(api, 'a.pdf', [1],
        pollInterval: Duration.zero,
        onProgress: (p, t) => seen.add('$p/$t'));
    expect(doc.file, 'a.pdf');
    expect(seen, ['0/0', '3/10']);
  });

  test('uploadAndWait throws the polite server error', () async {
    final api = FakeApi();
    api.jobScript.add(UploadJob(
      status: 'error',
      page: 0,
      total: 0,
      error: ApiError(ar: 'نعتذر منك. ملف تالف.', en: 'bad', suggestionsAr: const ['أعد التنزيل.']),
    ));
    expect(
      () => uploadAndWait(api, 'b.pdf', [1], pollInterval: Duration.zero),
      throwsA(isA<ApiError>()),
    );
  });
}
