// Builds a real .docx (Word) file from an AskResult, with no dependencies:
// a .docx is a ZIP of XML parts, and this writes a minimal valid one with
// STORED (uncompressed) entries and a hand-rolled CRC32. Kept pure Dart (no
// Flutter imports) so it can also run headless from tool/ scripts and tests.
import 'dart:convert';
import 'dart:typed_data';

import 'models.dart';

/// True when the text starts with Arabic/Hebrew script (mirrors the helper in
/// quote_page.dart; duplicated here to keep this file Flutter-free).
bool _isRtl(String text) {
  for (final r in text.runes) {
    if ((r >= 0x0590 && r <= 0x08FF) || (r >= 0xFB1D && r <= 0xFEFC)) {
      return true;
    }
    if ((r >= 0x41 && r <= 0x5A) || (r >= 0x61 && r <= 0x7A)) return false;
  }
  return false;
}

String _esc(String s) => s
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;');

/// One paragraph. [sz] is in half-points (24 = 12pt).
String _pXml(
  String text, {
  bool bold = false,
  bool italic = false,
  int sz = 24,
  String? color,
  int spaceBefore = 0,
  int spaceAfter = 120,
  bool rule = false,
}) {
  final rtl = _isRtl(text);
  final ppr = StringBuffer()
    ..write('<w:pPr>')
    ..write(
      '<w:spacing w:before="$spaceBefore" w:after="$spaceAfter"/>',
    );
  if (rule) {
    // thin horizontal rule under the paragraph (a separator line)
    ppr.write(
      '<w:pBdr><w:bottom w:val="single" w:sz="6" w:space="1" '
      'w:color="C9C4B8"/></w:pBdr>',
    );
  }
  if (rtl) ppr.write('<w:bidi/>');
  ppr.write('</w:pPr>');
  final rpr = StringBuffer('<w:rPr>');
  if (bold) rpr.write('<w:b/><w:bCs/>');
  if (italic) rpr.write('<w:i/><w:iCs/>');
  rpr.write('<w:sz w:val="$sz"/><w:szCs w:val="$sz"/>');
  if (color != null) rpr.write('<w:color w:val="$color"/>');
  if (rtl) rpr.write('<w:rtl/>');
  rpr.write('</w:rPr>');
  return '<w:p>$ppr<w:r>$rpr<w:t xml:space="preserve">${_esc(text)}</w:t></w:r></w:p>';
}

/// Split a digest into sentences, keeping the terminator with each one.
List<String> _sentences(String text) {
  final re = RegExp(r'[.!?؟]\s+');
  final out = <String>[];
  var start = 0;
  for (final m in re.allMatches(text)) {
    out.add(text.substring(start, m.end).trim());
    start = m.end;
  }
  final tail = text.substring(start).trim();
  if (tail.isNotEmpty) out.add(tail);
  return out.where((s) => s.isNotEmpty).toList();
}

String _flat(String s) => s.replaceAll(RegExp(r'\s+'), ' ').trim();

/// The quote a digest sentence was copied from, found by verbatim match
/// (the explanation is extractive, so this is exact, not a guess).
QuoteModel? _sourceOf(String sentence, List<QuoteModel> quotes) {
  final flat = _flat(sentence);
  for (final q in quotes) {
    if (_flat(q.text).contains(flat)) return q;
  }
  return null;
}

/// All user-visible labels, so this file stays free of Flutter Strings.
class DocxText {
  final String appTitle;
  final String questionLabel;
  final String quotesLabel;
  final String explanationLabel;
  final String referencesLabel;
  final String noticesLabel;
  final String machineNote;
  final String ocrTag;
  final String footerNote;
  final String Function(String file, int page, String paragraph) cite;

  /// Heading used above the summary's sections.
  final String summaryTitle;

  /// Fallback name for a section with no detected title.
  final String untitledSection;

  /// Page-range label for a section heading, e.g. "pages 3–17".
  final String Function(int start, int end) pageRange;
  const DocxText({
    required this.appTitle,
    required this.questionLabel,
    required this.quotesLabel,
    required this.explanationLabel,
    required this.referencesLabel,
    required this.noticesLabel,
    required this.machineNote,
    required this.ocrTag,
    required this.footerNote,
    required this.cite,
    required this.summaryTitle,
    required this.untitledSection,
    required this.pageRange,
  });
}

/// Builds the .docx bytes for a document summary: title, APA reference,
/// then every topic in the book's own order — its heading (title + page
/// range) and its key passages, each quoted verbatim with page and
/// paragraph and separated by a thin rule. Notices and footer at the end.
Uint8List buildSummaryDocx({
  required SummaryResult result,
  required bool arabic,
  required DocxText labels,
}) {
  final body = StringBuffer();
  body.write(_pXml(labels.appTitle, bold: true, sz: 32, spaceAfter: 120));
  body.write(_pXml(labels.summaryTitle, bold: true, sz: 26, spaceAfter: 60));
  body.write(
    _pXml(
      '\u2068${result.title ?? result.file}\u2069 — ${result.reference}',
      color: '666666',
      sz: 20,
      spaceAfter: 240,
    ),
  );

  for (final section in result.sections) {
    final name = section.title == null
        ? '${labels.untitledSection} ${section.index}'
        : '${section.index}. ${section.title}';
    body.write(
      _pXml(
        '$name — ${labels.pageRange(section.pageStart, section.pageEnd)}',
        bold: true,
        sz: 26,
        spaceBefore: 160,
        spaceAfter: 120,
      ),
    );
    for (final passage in section.passages) {
      body.write(_pXml('«${passage.text}»', spaceAfter: 60));
      var cite = labels.cite(
        result.title ?? result.file,
        passage.page,
        passage.paragraph,
      );
      if (passage.fromOcr) cite = '$cite · ${labels.ocrTag}';
      body.write(_pXml(cite, color: '666666', sz: 20, spaceAfter: 80));
      // separator line between passage blocks
      body.write(_pXml('', rule: true, sz: 4, spaceAfter: 200));
    }
  }

  body.write(
    _pXml(labels.referencesLabel, bold: true, sz: 26, spaceAfter: 120),
  );
  body.write(_pXml('• ${result.reference}', spaceAfter: 60));

  if (result.notices.isNotEmpty) {
    body.write(
      _pXml(labels.noticesLabel, bold: true, sz: 26,
          spaceBefore: 240, spaceAfter: 120),
    );
    for (final n in result.notices) {
      body.write(_pXml('• ${arabic ? n.ar : n.en}', spaceAfter: 60));
    }
  }

  body.write(
    _pXml(labels.footerNote, color: '666666', sz: 18,
        spaceBefore: 360, spaceAfter: 0),
  );

  const contentTypes = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
      '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
      '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
      '<Default Extension="xml" ContentType="application/xml"/>'
      '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
      '</Types>';
  const rels = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
      '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
      '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
      '</Relationships>';
  final document = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
      '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
      '<w:body>$body<w:sectPr/></w:body></w:document>';

  return _zip({
    '[Content_Types].xml': utf8.encode(contentTypes),
    '_rels/.rels': utf8.encode(rels),
    'word/document.xml': utf8.encode(document),
  });
}

/// Builds the .docx bytes for one ask: the question, every quote with its
/// citation (file, page, paragraph), the machine explanation (clearly
/// labelled), the notices, and the APA reference list.
Uint8List buildCitationsDocx({
  required String question,
  required AskResult result,
  required bool arabic,
  required DocxText labels,
}) {
  final body = StringBuffer();
  body.write(_pXml(labels.appTitle, bold: true, sz: 32, spaceAfter: 240));
  body.write(_pXml(labels.questionLabel, bold: true, sz: 26, spaceAfter: 60));
  body.write(_pXml(question, spaceAfter: 240));

  body.write(_pXml(labels.quotesLabel, bold: true, sz: 26, spaceAfter: 120));
  for (var i = 0; i < result.quotes.length; i++) {
    final q = result.quotes[i];
    body.write(_pXml('«${q.text}»', spaceAfter: 60));
    var cite =
        '${i + 1}. ${labels.cite(q.title ?? q.file, q.page, q.paragraph)}';
    if (q.fromOcr) cite = '$cite · ${labels.ocrTag}';
    body.write(_pXml(cite, color: '666666', sz: 20, spaceAfter: 80));
    // separator line between quote blocks
    body.write(_pXml('', rule: true, sz: 4, spaceAfter: 200));
  }

  if (result.explanation != null) {
    body.write(
      _pXml(labels.explanationLabel, bold: true, sz: 26, spaceAfter: 60),
    );
    body.write(
      _pXml(labels.machineNote, italic: true, color: '666666', sz: 20,
          spaceAfter: 120),
    );
    // Every machine-picked sentence gets its own source marker: the
    // explanation is extractive, so each sentence maps back to the quote
    // (and page) it was copied from.
    for (final sentence in _sentences(result.explanation!)) {
      final src = _sourceOf(sentence, result.quotes);
      body.write(_pXml(sentence, spaceAfter: src != null ? 20 : 140));
      if (src != null) {
        body.write(
          _pXml(
            '(${labels.cite(src.title ?? src.file, src.page, src.paragraph)})',
            color: '666666',
            sz: 18,
            spaceAfter: 140,
          ),
        );
      }
    }
    body.write(_pXml('', sz: 8, spaceAfter: 120));
  }

  if (result.references.isNotEmpty) {
    body.write(
      _pXml(labels.referencesLabel, bold: true, sz: 26, spaceAfter: 120),
    );
    for (final ref in result.references) {
      body.write(_pXml('• $ref', spaceAfter: 60));
    }
  }

  if (result.notices.isNotEmpty) {
    body.write(
      _pXml(labels.noticesLabel, bold: true, sz: 26,
          spaceBefore: 240, spaceAfter: 120),
    );
    for (final n in result.notices) {
      body.write(_pXml('• ${arabic ? n.ar : n.en}', spaceAfter: 60));
    }
  }

  body.write(
    _pXml(labels.footerNote, color: '666666', sz: 18,
        spaceBefore: 360, spaceAfter: 0),
  );

  const contentTypes = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
      '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
      '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
      '<Default Extension="xml" ContentType="application/xml"/>'
      '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
      '</Types>';
  const rels = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
      '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
      '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
      '</Relationships>';
  final document = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
      '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
      '<w:body>$body<w:sectPr/></w:body></w:document>';

  return _zip({
    '[Content_Types].xml': utf8.encode(contentTypes),
    '_rels/.rels': utf8.encode(rels),
    'word/document.xml': utf8.encode(document),
  });
}

// ---- minimal ZIP (STORED entries) ----

final _crcTable = _buildCrcTable();

List<int> _buildCrcTable() {
  final table = List<int>.filled(256, 0);
  for (var n = 0; n < 256; n++) {
    var c = n;
    for (var k = 0; k < 8; k++) {
      c = (c & 1) != 0 ? (0xEDB88320 ^ (c >> 1)) : (c >> 1);
    }
    table[n] = c;
  }
  return table;
}

int _crc32(List<int> data) {
  var crc = 0xFFFFFFFF;
  for (final b in data) {
    crc = _crcTable[(crc ^ b) & 0xFF] ^ (crc >> 8);
  }
  return crc ^ 0xFFFFFFFF;
}

Uint8List _zip(Map<String, List<int>> entries) {
  final out = BytesBuilder();
  final central = BytesBuilder();
  var offset = 0;
  final centralLen = <int>[];
  entries.forEach((name, data) {
    final nameBytes = utf8.encode(name);
    final crc = _crc32(data);
    final lh = ByteData(30);
    lh.setUint32(0, 0x04034B50, Endian.little);
    lh.setUint16(4, 20, Endian.little);
    lh.setUint16(6, 0x0800, Endian.little); // UTF-8 names
    lh.setUint32(14, crc, Endian.little);
    lh.setUint32(18, data.length, Endian.little);
    lh.setUint32(22, data.length, Endian.little);
    lh.setUint16(26, nameBytes.length, Endian.little);
    out.add(lh.buffer.asUint8List());
    out.add(nameBytes);
    out.add(data);

    final ch = ByteData(46);
    ch.setUint32(0, 0x02014B50, Endian.little);
    ch.setUint16(4, 20, Endian.little);
    ch.setUint16(6, 20, Endian.little);
    ch.setUint16(8, 0x0800, Endian.little);
    ch.setUint32(16, crc, Endian.little);
    ch.setUint32(20, data.length, Endian.little);
    ch.setUint32(24, data.length, Endian.little);
    ch.setUint16(28, nameBytes.length, Endian.little);
    ch.setUint32(42, offset, Endian.little);
    central.add(ch.buffer.asUint8List());
    central.add(nameBytes);
    centralLen.add(46 + nameBytes.length);

    offset += 30 + nameBytes.length + data.length;
  });
  final centralStart = offset;
  var centralSize = 0;
  for (final l in centralLen) {
    centralSize += l;
  }
  out.add(central.toBytes());
  final end = ByteData(22);
  end.setUint32(0, 0x06054B50, Endian.little);
  end.setUint16(8, entries.length, Endian.little);
  end.setUint16(10, entries.length, Endian.little);
  end.setUint32(12, centralSize, Endian.little);
  end.setUint32(16, centralStart, Endian.little);
  out.add(end.buffer.asUint8List());
  return out.toBytes();
}
