import 'dart:async';

import 'package:citation_assistant/identity/identity.dart';
import 'package:citation_assistant/main.dart';
import 'package:citation_assistant/models.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import 'widget_test.dart' show FakeApi;

const sizes = <String, Size>{
  'small-phone 360x640': Size(360, 640),
  'phone 390x844': Size(390, 844),
  'large-phone 430x932': Size(430, 932),
  'tablet-portrait 768x1024': Size(768, 1024),
  'tablet-landscape 1024x768': Size(1024, 768),
  'desktop 1440x900': Size(1440, 900),
};

final longArabic = List.filled(
  6,
  'ويقال إن العمران البشري ضروري للاجتماع الإنساني، وإن الدولة لا تقوم إلا بالعصبية والمال والرجال.',
).join(' ');
final longEnglish = List.filled(
  6,
  'Sleep plays a central role in memory consolidation during the night, and the hippocampus replays experiences.',
).join(' ');

AskResult bigResult() => AskResult(
  quotes: [
    QuoteModel(
      text: longEnglish,
      file: 'a-very-long-file-name-for-a-scanned-book-volume-two-final-edition.pdf',
      page: 1234,
      paragraph: '12-14',
      score: 0.5,
      method: 'ocr',
    ),
    QuoteModel(
      text: longArabic,
      file: 'مقدمة ابن خلدون.pdf',
      page: 61,
      paragraph: '3',
      score: 0.4,
      method: 'text',
    ),
  ],
  explanation: longEnglish,
  explanationLabelAr: 'شرح آلي مستخرج من المقاطع أعلاه، وليس نصاً من المرجع.',
  references: [
    'Ibn Khaldun (1377). Al-Muqaddimah. A very long reference title that must wrap onto several lines without overflowing.',
  ],
  notices: [
    Notice(ar: 'تنبيه: نص مأخوذ بالتعرف الضوئي.', en: 'Notice: OCR text.'),
  ],
);

class SlowApi extends FakeApi {
  final Completer<AskResult> gate = Completer<AskResult>();
  SlowApi()
    : super(
        docs: [DocumentInfo(file: 'x.pdf', pages: 3, chunks: 3, ocrPages: 0)],
      );
  @override
  Future<AskResult> ask(String question, {bool wholeBook = false}) =>
      gate.future;
}

final longDocs = [
  DocumentInfo(
    file:
        'a-very-long-file-name-for-a-scanned-book-volume-two-final-edition.pdf',
    pages: 421,
    chunks: 800,
    ocrPages: 412,
  ),
  DocumentInfo(
    file: 'مقدمة ابن خلدون الطبعة الأولى.pdf',
    pages: 12,
    chunks: 20,
    ocrPages: 0,
  ),
];

Future<void> setUp0(
  WidgetTester tester,
  Size size, {
  required bool dark,
  double scale = 1,
}) async {
  tester.view.physicalSize = size;
  tester.view.devicePixelRatio = 1;
  tester.platformDispatcher.platformBrightnessTestValue = dark
      ? Brightness.dark
      : Brightness.light;
  tester.platformDispatcher.textScaleFactorTestValue = scale;
  addTearDown(() {
    tester.view.reset();
    tester.platformDispatcher.clearAllTestValues();
  });
}

void checkTargets(WidgetTester tester, String where) {
  for (final type in [IconAction, FilledButton, OutlinedButton, TextButton]) {
    for (final e in find.byType(type).evaluate()) {
      final box = e.renderObject! as RenderBox;
      final sz = box.size;
      expect(
        sz.height >= 47.9 && sz.width >= 47.9,
        isTrue,
        reason: '$where: $type is ${sz.width}x${sz.height}',
      );
    }
  }
}

Future<void> reveal(WidgetTester tester, Finder f) async {
  await tester.scrollUntilVisible(
    f,
    200,
    scrollable: find.byType(Scrollable).last,
    maxScrolls: 80,
  );
}

Future<void> typeAndAsk(WidgetTester tester, bool english, String q) async {
  await reveal(tester, find.byType(TextField));
  await tester.enterText(find.byType(TextField), q);
  final btn = find.text(english ? 'Search' : 'ابحث');
  await reveal(tester, btn);
  await tester.tap(btn);
}

Future<void> settle(WidgetTester tester) async {
  await tester.pumpAndSettle();
}

void main() {
  for (final entry in sizes.entries) {
    for (final dark in [false, true]) {
      for (final english in [false, true]) {
        final scale = entry.value.width <= 430 ? 1.3 : 1.0;
        final name =
            '${entry.key} ${dark ? 'dark' : 'light'} '
            '${english ? 'en' : 'ar'} scale $scale';

        testWidgets('no overflow, 48px targets: $name', (tester) async {
          await setUp0(tester, entry.value, dark: dark, scale: scale);

          Future<void> boot(FakeApi api) async {
            await tester.pumpWidget(
              CitationAssistantApp(key: UniqueKey(), api: api),
            );
            await settle(tester);
            if (english) {
              await tester.tap(find.text('English'));
              await settle(tester);
            }
          }

          // 1. empty state
          await boot(FakeApi());
          expect(tester.takeException(), isNull, reason: 'empty $name');
          checkTargets(tester, 'empty $name');

          // 2. results with long quotes, long file names, OCR badge
          await boot(FakeApi(askResult: bigResult(), docs: longDocs));
          await typeAndAsk(tester, english, 'sleep');
          await settle(tester);
          expect(tester.takeException(), isNull, reason: 'results $name');
          checkTargets(tester, 'results $name');

          // 3. quote page
          final open = find
              .text(
                english ? 'Open quote' : 'فتح الاقتباس',
                skipOffstage: false,
              )
              .first;
          await tester.ensureVisible(open);
          await settle(tester);
          await tester.tap(open);
          await settle(tester);
          expect(tester.takeException(), isNull, reason: 'quote page $name');
          checkTargets(tester, 'quote page $name');
          await tester.tap(
            find.byWidgetPredicate(
              (w) =>
                  w is IconAction && (w.label == 'رجوع' || w.label == 'Back'),
            ),
          );
          await settle(tester);

          // 4. error card
          await boot(
            FakeApi(
              docs: longDocs,
              askError: ApiError(
                ar: 'نعتذر منك. لم نعثر على مقاطع متعلقة بسؤالك في المستندات المفهرسة.',
                en: 'We are sorry. No related passages were found in the indexed documents.',
                suggestionsAr: const [
                  'أعد صياغة السؤال بكلمات مختلفة أو مرادفات.',
                  'جرّب كلمات مفتاحية أعم من سؤالك الحالي.',
                ],
              ),
            ),
          );
          await typeAndAsk(tester, english, 'zz');
          await settle(tester);
          expect(tester.takeException(), isNull, reason: 'error $name');
          checkTargets(tester, 'error $name');

          // 5. loading skeleton
          final slow = SlowApi();
          await boot(slow);
          await typeAndAsk(tester, english, 'sleep');
          await tester.pump(const Duration(milliseconds: 400));
          expect(tester.takeException(), isNull, reason: 'skeleton $name');
          slow.gate.complete(bigResult());
          await settle(tester);
        });
      }
    }
  }

  testWidgets('upload progress bar renders at every size', (tester) async {
    for (final size in sizes.values) {
      tester.view.physicalSize = size;
      tester.view.devicePixelRatio = 1;
      await tester.pumpWidget(
        MaterialApp(
          theme: buildIdentityTheme(Brightness.light),
          home: const Scaffold(
            body: Padding(
              padding: EdgeInsets.all(16),
              child: Column(
                children: [
                  IdProgressBar(value: 0.4),
                  SizedBox(height: 8),
                  IdProgressBar(),
                ],
              ),
            ),
          ),
        ),
      );
      await tester.pump(const Duration(milliseconds: 100));
      expect(tester.takeException(), isNull);
    }
    addTearDown(tester.view.reset);
  });
}
