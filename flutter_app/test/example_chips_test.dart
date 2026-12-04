import 'package:citation_assistant/api_client.dart';
import 'package:citation_assistant/main.dart';
import 'package:citation_assistant/models.dart';
import 'package:material_ui/material_ui.dart';
import 'package:flutter_test/flutter_test.dart';

class _Api extends Fake implements Api {
  @override
  Future<String> health() async => 'ok';
  final asked = <String>[];
  @override
  Future<List<DocumentInfo>> listDocuments() async => [
    DocumentInfo(file: 'etls.pdf', pages: 13, chunks: 40, ocrPages: 0),
  ];
  @override
  Future<AskResult> ask(String question, {bool wholeBook = false}) async {
    asked.add(question);
    throw ApiError(ar: 'لا نتائج', en: 'none', suggestionsAr: const []);
  }
}

void main() {
  testWidgets('example chips fill the field and run the search', (t) async {
    t.view.physicalSize = const Size(1200, 2400);
    t.view.devicePixelRatio = 2;
    addTearDown(t.view.reset);
    final api = _Api();
    await t.pumpWidget(CitationAssistantApp(api: api));
    await t.pumpAndSettle();
    for (var i = 0; i < 3; i++) {
      final chip = find.byKey(Key('example-chip-$i'));
      expect(chip, findsOneWidget);
      await t.ensureVisible(chip);
      await t.tap(chip);
      await t.pumpAndSettle();
    }
    expect(api.asked, [
      'older adults sleep memory decline',
      'effect of sleep on motor memory',
      'blockchain smart contract gas fees',
    ]);
    final field = t.widget<TextField>(find.byKey(const Key('question-field')));
    expect(field.controller!.text, 'blockchain smart contract gas fees');
  });
}
