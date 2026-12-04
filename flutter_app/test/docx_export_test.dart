import 'dart:convert';
import 'dart:typed_data';

import 'package:citation_assistant/export_docx.dart';
import 'package:citation_assistant/main.dart';
import 'package:citation_assistant/models.dart';
import 'package:citation_assistant/strings.dart';

import 'package:file_picker/file_picker.dart';
import 'package:material_ui/material_ui.dart';
import 'package:flutter_test/flutter_test.dart';

import 'widget_test.dart' show FakeApi, cannedResult, cannedSummary;

DocxText testLabels(Strings s, {String? machineNote}) => DocxText(
  appTitle: s.appTitle,
  questionLabel: s.questionLabel,
  quotesLabel: s.quotes,
  explanationLabel: s.explanation,
  referencesLabel: s.references,
  noticesLabel: s.docNotices,
  machineNote: machineNote ?? s.machineLabelEn,
  ocrTag: s.ocrTag,
  footerNote: s.docxFooter,
  cite: s.citation,
  summaryTitle: s.summaryTitle,
  untitledSection: s.untitledSection,
  pageRange: s.summarySectionRange,
);

class FakeFilePicker extends FilePicker {
  Uint8List? savedBytes;
  String? savedName;
  bool cancel = false;

  @override
  Future<String?> saveFile({
    String? dialogTitle,
    String? fileName,
    String? initialDirectory,
    FileType type = FileType.any,
    List<String>? allowedExtensions,
    Uint8List? bytes,
    bool lockParentWindow = false,
  }) async {
    if (cancel) return null;
    savedBytes = bytes;
    savedName = fileName;
    return '/tmp/$fileName';
  }
}

void main() {
  FilePicker? originalPicker;
  setUp(() {
    // Uninitialized in pure Dart tests; registered under the widget binding.
    try {
      originalPicker = FilePicker.platform;
    } catch (_) {
      originalPicker = null;
    }
  });
  tearDown(() {
    final original = originalPicker;
    if (original != null) FilePicker.platform = original;
  });

  test('buildCitationsDocx produces a docx containing quote and reference', () {
    final s = const Strings(false);
    final result = cannedResult();
    final bytes = buildCitationsDocx(
      question: 'sleep and memory',
      result: result,
      arabic: false,
      labels: testLabels(s),
    );
    // A .docx is a ZIP: local file header signature "PK\x03\x04".
    expect(bytes[0], 0x50); // P
    expect(bytes[1], 0x4B); // K
    // Entries are STORED (uncompressed), so the XML is visible verbatim.
    final xml = utf8.decode(bytes, allowMalformed: true);
    expect(xml, contains('Sleep plays a central role'));
    // citations prefer the real title over the file name
    expect(xml, contains('Sample Research Collection'));
    expect(xml, isNot(contains('sample.pdf — p.')));
    expect(xml, contains('R. Searcher (2024)'));
    expect(xml, contains('Machine-generated summary'));
    // the verbatim digest sentence carries its own source marker
    expect(
      xml,
      contains('(Sample Research Collection — p. 1, para. 1-2)'),
    );
  });

  test('buildSummaryDocx orders sections and cites every passage', () {
    final s = const Strings(false);
    final bytes = buildSummaryDocx(
      result: cannedSummary(),
      arabic: false,
      labels: testLabels(s),
    );
    expect(bytes[0], 0x50); // P
    expect(bytes[1], 0x4B); // K
    final xml = utf8.decode(bytes, allowMalformed: true);
    expect(xml, contains('Document summary'));
    // sections appear in the book's own order
    final first = xml.indexOf('1. Sleep and memory');
    final second = xml.indexOf('2. Note-taking');
    expect(first, greaterThan(-1));
    expect(second, greaterThan(first));
    expect(xml, contains('pages 1–4'));
    expect(xml, contains('pages 5–8'));
    // passages are quoted verbatim and cited with the real title
    expect(xml, contains('Sleep plays a central role'));
    expect(xml, contains('Sample Research Collection — p. 3, para. 2'));
    expect(xml, contains('R. Searcher (2024)'));
    // separator rules between passage blocks
    expect(xml, contains('w:pBdr'));
    // the structure-method notice made it into the file
    expect(xml, contains('Structure: document outline'));
  });

  testWidgets('summary mode Download Word saves a summary docx', (
    tester,
  ) async {
    final picker = FakeFilePicker();
    FilePicker.platform = picker;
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
    await tester.tap(find.text('التلخيص'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('لخّص المستند'));
    await tester.pumpAndSettle();
    await tester.ensureVisible(find.text('تنزيل Word'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('تنزيل Word'));
    await tester.pumpAndSettle();
    expect(picker.savedName, 'summary.docx');
    expect(picker.savedBytes, isNotNull);
    final xml = utf8.decode(picker.savedBytes!, allowMalformed: true);
    expect(xml, contains('ملخص المستند'));
    expect(xml, contains('Sleep plays a central role'));
    expect(find.text('تم حفظ ملف Word'), findsOneWidget);
  });

  testWidgets('Download Word button saves a docx and confirms', (tester) async {
    final picker = FakeFilePicker();
    FilePicker.platform = picker;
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

    await tester.ensureVisible(find.text('تنزيل Word'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('تنزيل Word'));
    await tester.pumpAndSettle();

    expect(picker.savedName, 'citations.docx');
    expect(picker.savedBytes, isNotNull);
    expect(picker.savedBytes![0], 0x50);
    expect(picker.savedBytes![1], 0x4B);
    final xml = utf8.decode(picker.savedBytes!, allowMalformed: true);
    expect(xml, contains('Sleep plays a central role'));
    expect(xml, contains('R. Searcher (2024)'));
    expect(find.text('تم حفظ ملف Word'), findsOneWidget);
  });
}
