// Generates a real .docx from synthetic sample data, for manual inspection:
//   dart run tool/make_sample_docx.dart
// Writes /tmp/sample-citations-ar.docx and /tmp/sample-citations-en.docx.
// All text is short synthetic filler written for this demo, not from any book.
//
// With a JSON argument, builds the .docx from a real backend response:
//   dart run tool/make_sample_docx.dart /tmp/answer.json /tmp/out.docx
// A /summarize response (has "sections") builds a summary .docx instead.
import 'dart:convert';
import 'dart:io';

import 'package:citation_assistant/export_docx.dart';
import 'package:citation_assistant/models.dart';
import 'package:citation_assistant/strings.dart';

DocxText labelsFor(Strings s, {String? machineNote}) => DocxText(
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

void main(List<String> args) {
  if (args.isNotEmpty) {
    // real backend answer -> docx
    final body =
        jsonDecode(File(args[0]).readAsStringSync()) as Map<String, dynamic>;
    if (body.containsKey('sections')) {
      // real backend summary -> summary docx
      final summary = SummaryResult.fromJson(body);
      final firstText = summary.sections.isEmpty ||
              summary.sections.first.passages.isEmpty
          ? summary.reference
          : summary.sections.first.passages.first.text;
      final arabic = RegExp(r'[\u0600-\u06FF]').hasMatch(firstText);
      final bytes = buildSummaryDocx(
        result: summary,
        arabic: arabic,
        labels: labelsFor(Strings(arabic)),
      );
      final out = args.length > 1 ? args[1] : '/tmp/summary.docx';
      File(out).writeAsBytesSync(bytes);
      stdout.writeln(
        '$out (${bytes.length} bytes, ${summary.sections.length} sections)',
      );
      return;
    }
    final result = AskResult.fromJson(body);
    final question = body['question'] as String? ?? '';
    final arabic = RegExp(r'[\u0600-\u06FF]').hasMatch(
        result.quotes.isEmpty ? question : result.quotes.first.text);
    final s = Strings(arabic);
    final bytes = buildCitationsDocx(
      question: question,
      result: result,
      arabic: arabic,
      labels: labelsFor(
        s,
        machineNote: arabic ? result.explanationLabelAr : s.machineLabelEn,
      ),
    );
    final out = args.length > 1 ? args[1] : '/tmp/answer.docx';
    File(out).writeAsBytesSync(bytes);
    stdout.writeln('$out (${bytes.length} bytes, ${result.quotes.length} quotes)');
    return;
  }
  final result = AskResult(
    quotes: [
      QuoteModel(
        text: 'Sleep plays a central role in memory consolidation. During '
            'slow-wave sleep, the hippocampus replays newly encoded '
            'experiences, and these reactivations drive the gradual transfer '
            'of memories to neocortical networks.',
        file: 'sample-sleep.pdf',
        page: 1,
        paragraph: '1',
        score: 0.44,
        method: 'text',
        title: 'Sample Research Collection',
      ),
      QuoteModel(
        text: 'Experiments show that a night of sleep after learning '
            'improves recall more than an equal period of wakefulness.',
        file: 'sample-sleep.pdf',
        page: 1,
        paragraph: '2',
        score: 0.31,
        method: 'text',
        title: 'Sample Research Collection',
      ),
      QuoteModel(
        text: 'تؤدي الترجمة دوراً محورياً في نقل المعرفة بين الحضارات، فقد '
            'نقلت حركة الترجمة أعمال الفلسفة والطب والفلك إلى العربية.',
        file: 'sample-arabic.pdf',
        page: 1,
        paragraph: '1',
        score: 0.22,
        method: 'ocr',
        title: 'مجموعة أبحاث تجريبية',
      ),
    ],
    explanation: 'Sleep plays a central role in memory consolidation. '
        'Experiments show that a night of sleep after learning improves '
        'recall more than an equal period of wakefulness.',
    explanationLabelAr:
        'شرح آلي مستخرج من المقاطع أعلاه، وليس نصاً من المرجع.',
    references: const [
      'R. Searcher (2024). Sample Research Collection. Demo Press.',
      'م. مترجم (2023). مجموعة أبحاث تجريبية. دار العرض.',
    ],
    notices: [
      Notice(
        ar: 'نص مقروء بالتعرف الضوئي. راجع صورة الصفحة قبل الاستشهاد.',
        en: 'Text read by OCR. Check the page image before citing.',
      ),
    ],
  );

  final summary = SummaryResult(
    file: 'sample-sleep.pdf',
    title: 'Sample Research Collection',
    pages: 4,
    structure: 'headings',
    sections: [
      SummarySection(
        index: 1,
        title: 'Sleep and memory',
        pageStart: 1,
        pageEnd: 2,
        passages: [
          SummaryPassage(
            text: 'Sleep plays a central role in memory consolidation. '
                'During slow-wave sleep, the hippocampus replays newly '
                'encoded experiences, and these reactivations drive the '
                'gradual transfer of memories to neocortical networks.',
            page: 1,
            paragraph: '1',
            method: 'text',
          ),
          SummaryPassage(
            text: 'Experiments show that a night of sleep after learning '
                'improves recall more than an equal period of wakefulness.',
            page: 1,
            paragraph: '2',
            method: 'text',
          ),
        ],
      ),
      SummarySection(
        index: 2,
        title: 'Note-taking and learning',
        pageStart: 3,
        pageEnd: 4,
        passages: [
          SummaryPassage(
            text: 'Taking notes by hand appears to support learning '
                'differently from typing. Because handwriting is slower, '
                'students tend to summarize and reframe ideas, which '
                'encourages deeper processing.',
            page: 2,
            paragraph: '1',
            method: 'text',
          ),
        ],
      ),
    ],
    reference: 'R. Searcher (2024). Sample Research Collection. Demo Press.',
    notices: [
      Notice(
        ar: 'طريقة البنية: عناوين مكتشفة آلياً. راجع المستند الأصلي للتأكد من حدود الموضوعات.',
        en: 'Structure: detected headings. Check the original document for exact topic bounds.',
      ),
      Notice(
        ar: 'التلخيص انتقاء آلي لمقاطع من النص الأصلي حرفياً، وليس إعادة صياغة شاملة للمستند.',
        en: 'The summary is a machine selection of verbatim passages, not a rewritten digest of the whole document.',
      ),
    ],
  );

  for (final ar in [true, false]) {
    final s = Strings(ar);
    final bytes = buildCitationsDocx(
      question: ar ? 'أثر النوم على ترسيخ الذاكرة' : 'sleep and memory',
      result: result,
      arabic: ar,
      labels: labelsFor(
        s,
        machineNote: ar ? result.explanationLabelAr : s.machineLabelEn,
      ),
    );
    final path = '/tmp/sample-citations-${ar ? 'ar' : 'en'}.docx';
    File(path).writeAsBytesSync(bytes);
    stdout.writeln('$path (${bytes.length} bytes)');

    final summaryBytes = buildSummaryDocx(
      result: summary,
      arabic: ar,
      labels: labelsFor(s),
    );
    final summaryPath = '/tmp/sample-summary-${ar ? 'ar' : 'en'}.docx';
    File(summaryPath).writeAsBytesSync(summaryBytes);
    stdout.writeln('$summaryPath (${summaryBytes.length} bytes)');
  }
}
