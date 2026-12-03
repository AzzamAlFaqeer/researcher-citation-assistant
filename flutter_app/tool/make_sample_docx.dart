// Generates a real .docx from synthetic sample data, for manual inspection:
//   dart run tool/make_sample_docx.dart
// Writes /tmp/sample-citations-ar.docx and /tmp/sample-citations-en.docx.
// All text is short synthetic filler written for this demo, not from any book.
import 'dart:io';

import 'package:citation_assistant/export_docx.dart';
import 'package:citation_assistant/models.dart';
import 'package:citation_assistant/strings.dart';

void main() {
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
      ),
      QuoteModel(
        text: 'Experiments show that a night of sleep after learning '
            'improves recall more than an equal period of wakefulness.',
        file: 'sample-sleep.pdf',
        page: 1,
        paragraph: '2',
        score: 0.31,
        method: 'text',
      ),
      QuoteModel(
        text: 'تؤدي الترجمة دوراً محورياً في نقل المعرفة بين الحضارات، فقد '
            'نقلت حركة الترجمة أعمال الفلسفة والطب والفلك إلى العربية.',
        file: 'sample-arabic.pdf',
        page: 1,
        paragraph: '1',
        score: 0.22,
        method: 'ocr',
      ),
    ],
    explanation: 'Sleep improves memory consolidation by replaying newly '
        'encoded experiences during slow-wave sleep, which stabilizes them '
        'as long-term representations.',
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

  for (final ar in [true, false]) {
    final s = Strings(ar);
    final bytes = buildCitationsDocx(
      question: ar ? 'أثر النوم على ترسيخ الذاكرة' : 'sleep and memory',
      result: result,
      arabic: ar,
      labels: DocxText(
        appTitle: s.appTitle,
        questionLabel: s.questionLabel,
        quotesLabel: s.quotes,
        explanationLabel: s.explanation,
        referencesLabel: s.references,
        noticesLabel: s.docNotices,
        machineNote: ar ? result.explanationLabelAr : s.machineLabelEn,
        ocrTag: s.ocrTag,
        footerNote: s.docxFooter,
        cite: s.citation,
      ),
    );
    final path = '/tmp/sample-citations-${ar ? 'ar' : 'en'}.docx';
    File(path).writeAsBytesSync(bytes);
    stdout.writeln('$path (${bytes.length} bytes)');
  }
}
