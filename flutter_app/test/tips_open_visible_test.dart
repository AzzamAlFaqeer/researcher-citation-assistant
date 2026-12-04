import 'package:citation_assistant/api_client.dart';
import 'package:citation_assistant/main.dart';
import 'package:citation_assistant/models.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

const _longText =
    'Sleep supports the consolidation of declarative memory across the '
    'lifespan, and reviews of the evidence report that slow-wave sleep and '
    'spindles are implicated in the reactivation and stabilisation of newly '
    'encoded information, with weaker and less consistent effects reported '
    'for procedural memory in children and a clear decline in older adults. ';

class _Api extends Fake implements Api {
  _Api({required this.refuse});
  final bool refuse;
  @override
  Future<String> health() async => 'ok';
  @override
  Future<List<DocumentInfo>> listDocuments() async => [
    DocumentInfo(file: 'etls.pdf', pages: 13, chunks: 40, ocrPages: 0),
  ];
  @override
  Future<AskResult> ask(String question, {bool wholeBook = false}) async {
    await Future<void>.delayed(const Duration(milliseconds: 100));
    if (refuse) {
      throw ApiError(
        ar: 'نعتذر منك. لا مقاطع.',
        en: 'We are sorry. Nothing found.',
        suggestionsAr: const ['نصيحة عربية أولى'],
        suggestionsEn: const ['English tip one'],
      );
    }
    return AskResult(
      quotes: [
        for (var i = 0; i < 3; i++)
          QuoteModel(
            text: _longText * 3,
            file: 'etls.pdf',
            page: i + 1,
            paragraph: '1',
            score: 0.9,
            method: 'text',
            title: 'Sample',
          ),
      ],
      explanation: 'Machine explanation.',
      explanationLabelAr: 'شرح آلي.',
      references: const ['Author (2023). Title. Journal.'],
      notices: const [],
    );
  }
}

void main() {
  test('ApiError.fromJson reads suggestions_en', () {
    final e = ApiError.fromJson({
      'ar': 'نعتذر منك.',
      'en': 'We are sorry.',
      'suggestions_ar': ['أ'],
      'suggestions_en': ['a'],
    });
    expect(e.suggestionsAr, ['أ']);
    expect(e.suggestionsEn, ['a']);
  });

  Future<void> pumpAndAsk(WidgetTester t, {required bool refuse}) async {
    t.view.physicalSize = const Size(800, 1480);
    t.view.devicePixelRatio = 2.2;
    addTearDown(t.view.reset);
    await t.pumpWidget(CitationAssistantApp(api: _Api(refuse: refuse)));
    await t.pumpAndSettle();
  }

  Future<void> tapChip(WidgetTester t) async {
    final chip = find.byKey(const Key('example-chip-0'));
    await t.ensureVisible(chip);
    await t.tap(chip);
    await t.pumpAndSettle(const Duration(milliseconds: 100));
  }

  testWidgets('English UI shows the English tips, not the Arabic ones', (t) async {
    await pumpAndAsk(t, refuse: true);
    await t.tap(find.text('English'));
    await t.pumpAndSettle();
    await tapChip(t);
    expect(find.textContaining('English tip one'), findsOneWidget);
    expect(find.textContaining('نصيحة عربية'), findsNothing);
  });

  testWidgets('Arabic UI shows the Arabic tips', (t) async {
    await pumpAndAsk(t, refuse: true);
    await tapChip(t);
    expect(find.textContaining('نصيحة عربية أولى'), findsOneWidget);
    expect(find.textContaining('English tip one'), findsNothing);
  });

  testWidgets('first quote card Open quote button is on screen after a search', (
    t,
  ) async {
    await pumpAndAsk(t, refuse: false);
    await tapChip(t);
    final open = find.text('فتح الاقتباس');
    expect(open, findsWidgets);
    final screen = Offset.zero & (t.view.physicalSize / t.view.devicePixelRatio);
    final box = t.getRect(open.first);
    expect(screen.contains(box.center), isTrue, reason: 'Open quote at $box, screen $screen');
    expect(screen.bottom - box.bottom >= 0, isTrue);
  });
}
