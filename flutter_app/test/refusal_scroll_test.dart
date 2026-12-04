import 'dart:convert';

import 'package:citation_assistant/api_client.dart';
import 'package:citation_assistant/main.dart';
import 'package:citation_assistant/models.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:material_ui/material_ui.dart';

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
        suggestionsAr: const ['جرّب كلمات أخرى.'],
      );
    }
    return AskResult(
      quotes: [
        for (var i = 0; i < 3; i++)
          QuoteModel(
            text: 'Sleep supports memory consolidation, passage $i.',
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

Map<String, dynamic> _refusalBody() => {
  'question': 'blockchain smart contract gas fees',
  'refused': true,
  'error': {
    'ar': 'نعتذر منك. لم نعثر على مقاطع.',
    'en': 'We are sorry. No passages found.',
    'suggestions_ar': ['أعد الصياغة.'],
    'suggestions_en': ['Rephrase.'],
  },
  'quotes': [],
  'explanation': null,
  'explanation_label': {'ar': '', 'en': ''},
  'references': [],
  'notices': [],
};

void main() {
  test('a 200 refusal payload becomes a polite ApiError', () async {
    final client = MockClient(
      (_) async => http.Response(
        jsonEncode(_refusalBody()),
        200,
        headers: {'content-type': 'application/json; charset=utf-8'},
      ),
    );
    final api = ApiClient(baseUrl: 'http://x', client: client);
    await expectLater(
      api.ask('blockchain smart contract gas fees'),
      throwsA(
        isA<ApiError>()
            .having((e) => e.en, 'en', contains('We are sorry'))
            .having((e) => e.suggestionsAr, 'suggestions', isNotEmpty),
      ),
    );
  });

  Future<void> tapChipAndCheckVisible(
    WidgetTester t, {
    required bool refuse,
    required String marker,
  }) async {
    t.view.physicalSize = const Size(800, 1000);
    t.view.devicePixelRatio = 1.5; // 533 x 667 logical: results start below the fold
    addTearDown(t.view.reset);
    await t.pumpWidget(CitationAssistantApp(api: _Api(refuse: refuse)));
    await t.pumpAndSettle();
    final chip = find.byKey(const Key('example-chip-0'));
    await t.ensureVisible(chip);
    await t.tap(chip);
    await t.pumpAndSettle(const Duration(milliseconds: 100));
    final target = find.textContaining(marker);
    expect(target, findsWidgets);
    final screen = Offset.zero & (t.view.physicalSize / t.view.devicePixelRatio);
    final c = t.getCenter(target.first);
    expect(screen.contains(c), isTrue, reason: '$marker is off screen at $c');
  }

  testWidgets('after a chip search the quotes are scrolled into view', (t) async {
    await tapChipAndCheckVisible(t, refuse: false, marker: 'passage 0');
  });

  testWidgets('after a refusal the apology card is scrolled into view', (t) async {
    await tapChipAndCheckVisible(t, refuse: true, marker: 'نعتذر');
  });
}
