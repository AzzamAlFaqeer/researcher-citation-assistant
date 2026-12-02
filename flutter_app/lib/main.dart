import 'package:file_picker/file_picker.dart';
import 'package:material_ui/material_ui.dart';

import 'api_client.dart';
import 'models.dart';

void main() {
  runApp(CitationAssistantApp(api: ApiClient()));
}

class CitationAssistantApp extends StatelessWidget {
  final Api api;
  const CitationAssistantApp({super.key, required this.api});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'مساعد توثيق الباحث',
      locale: const Locale('ar'),
      supportedLocales: const [Locale('ar'), Locale('en')],
      localizationsDelegates: GlobalMaterialLocalizations.delegates,
      theme: ThemeData(
        colorScheme: ColorScheme.fromSeed(seedColor: const Color(0xFF0F6B5C)),
        useMaterial3: true,
      ),
      home: HomePage(api: api),
    );
  }
}

class HomePage extends StatefulWidget {
  final Api api;
  const HomePage({super.key, required this.api});

  @override
  State<HomePage> createState() => _HomePageState();
}

class _HomePageState extends State<HomePage> {
  final TextEditingController _question = TextEditingController();
  List<DocumentInfo> _documents = [];
  AskResult? _result;
  ApiError? _error;
  bool _busy = false;
  bool _uploading = false;
  int _page = 0;
  int _total = 0;
  String _engine = '';

  @override
  void initState() {
    super.initState();
    _refresh();
  }

  Future<void> _refresh() async {
    try {
      final docs = await widget.api.listDocuments();
      final engine = await widget.api.health();
      setState(() {
        _documents = docs;
        _engine = engine;
        _error = null;
      });
    } on ApiError catch (e) {
      setState(() => _error = e);
    }
  }

  Future<void> _upload() async {
    final picked = await FilePicker.platform.pickFiles(
      type: FileType.custom,
      allowedExtensions: const ['pdf'],
      withData: true,
    );
    if (picked == null || picked.files.isEmpty) return;
    final file = picked.files.single;
    final bytes = file.bytes;
    if (bytes == null) {
      setState(() => _error = ApiError(
            ar: 'نعتذر منك. تعذّرت قراءة الملف من جهازك.',
            en: 'We are sorry. The file could not be read from your device.',
            suggestionsAr: const ['أعد اختيار الملف، أو جرّب ملفاً آخر.'],
          ));
      return;
    }
    setState(() {
      _uploading = true;
      _page = 0;
      _total = 0;
      _error = null;
    });
    try {
      await uploadAndWait(
        widget.api,
        file.name,
        bytes,
        onProgress: (page, total) {
          if (mounted) {
            setState(() {
              _page = page;
              _total = total;
            });
          }
        },
      );
      await _refresh();
    } on ApiError catch (e) {
      if (mounted) setState(() => _error = e);
    } finally {
      if (mounted) setState(() => _uploading = false);
    }
  }

  Future<void> _ask() async {
    setState(() {
      _busy = true;
      _error = null;
      _result = null;
    });
    try {
      final result = await widget.api.ask(_question.text);
      setState(() => _result = result);
    } on ApiError catch (e) {
      setState(() => _error = e);
    } finally {
      setState(() => _busy = false);
    }
  }

  Future<void> _delete(DocumentInfo doc) async {
    try {
      await widget.api.deleteDocument(doc.file);
      await _refresh();
    } on ApiError catch (e) {
      setState(() => _error = e);
    }
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Scaffold(
      appBar: AppBar(
        title: const Text('مساعد توثيق الباحث'),
        actions: [
          if (_engine.isNotEmpty)
            Padding(
              padding: const EdgeInsets.symmetric(horizontal: 12),
              child: Center(
                child: Text('المحرك: $_engine',
                    style: theme.textTheme.bodySmall),
              ),
            ),
        ],
      ),
      body: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Row(
              children: [
                FilledButton.icon(
                  onPressed: (_busy || _uploading) ? null : _upload,
                  icon: const Icon(Icons.upload_file),
                  label: const Text('رفع PDF'),
                ),
                const SizedBox(width: 12),
                Expanded(
                  child: Text(
                    _documents.isEmpty
                        ? 'لا مستندات بعد. ارفع كتاباً أو بحثاً.'
                        : '${_documents.length} مستند',
                    style: theme.textTheme.bodyMedium,
                  ),
                ),
              ],
            ),
            if (_uploading)
              Padding(
                padding: const EdgeInsets.only(top: 8),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    LinearProgressIndicator(
                        value: _total > 0 ? _page / _total : null),
                    const SizedBox(height: 4),
                    Text(
                      _total > 0
                          ? 'جارٍ معالجة الملف: صفحة $_page من $_total. يمكنك البحث في المستندات الحالية أثناء ذلك.'
                          : 'جارٍ تجهيز الملف...',
                      style: theme.textTheme.bodySmall,
                    ),
                  ],
                ),
              ),
            if (_documents.isNotEmpty)
              Padding(
                padding: const EdgeInsets.only(top: 8),
                child: Wrap(
                  spacing: 8,
                  runSpacing: 4,
                  children: [
                    for (final doc in _documents)
                      InputChip(
                        label: Text(
                            '${doc.file} (${doc.pages} ص)'),
                        onDeleted: (_busy || _uploading) ? null : () => _delete(doc),
                      ),
                  ],
                ),
              ),
            const SizedBox(height: 12),
            TextField(
              controller: _question,
              maxLines: 2,
              minLines: 1,
              decoration: const InputDecoration(
                border: OutlineInputBorder(),
                labelText: 'موضوع بحثك أو سؤالك',
                hintText: 'مثال: أثر النوم على ترسيخ الذاكرة',
              ),
              onSubmitted: _busy ? null : (_) => _ask(),
            ),
            const SizedBox(height: 12),
            FilledButton.icon(
              onPressed: _busy ? null : _ask,
              icon: _busy
                  ? const SizedBox(
                      width: 18,
                      height: 18,
                      child: CircularProgressIndicator(strokeWidth: 2))
                  : const Icon(Icons.search),
              label: const Text('ابحث'),
            ),
            const SizedBox(height: 12),
            if (_error != null) _ErrorCard(error: _error!),
            Expanded(
              child: _result == null
                  ? const SizedBox.shrink()
                  : _ResultView(result: _result!),
            ),
          ],
        ),
      ),
    );
  }
}

class _ErrorCard extends StatelessWidget {
  final ApiError error;
  const _ErrorCard({required this.error});

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    return Card(
      color: scheme.errorContainer,
      child: Padding(
        padding: const EdgeInsets.all(12),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(error.ar, style: TextStyle(color: scheme.onErrorContainer)),
            if (error.suggestionsAr.isNotEmpty) ...[
              const SizedBox(height: 8),
              for (var i = 0; i < error.suggestionsAr.length; i++)
                Text('${i + 1}. ${error.suggestionsAr[i]}',
                    style: TextStyle(
                        color: scheme.onErrorContainer, fontSize: 13)),
            ],
          ],
        ),
      ),
    );
  }
}

class _ResultView extends StatelessWidget {
  final AskResult result;
  const _ResultView({required this.result});

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return ListView(
      children: [
        Text('الاقتباسات', style: theme.textTheme.titleMedium),
        const SizedBox(height: 8),
        for (final quote in result.quotes)
          Card(
            child: Padding(
              padding: const EdgeInsets.all(12),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  SelectableText(quote.text),
                  const SizedBox(height: 8),
                  Text(
                    quote.fromOcr
                        ? '${quote.citation} (OCR، راجع صورة الصفحة)'
                        : quote.citation,
                    style: theme.textTheme.bodySmall,
                  ),
                ],
              ),
            ),
          ),
        if (result.explanation != null) ...[
          const SizedBox(height: 12),
          Text('الشرح', style: theme.textTheme.titleMedium),
          Text(result.explanationLabelAr, style: theme.textTheme.bodySmall),
          const SizedBox(height: 4),
          Card(
            color: theme.colorScheme.surfaceContainerHighest,
            child: Padding(
              padding: const EdgeInsets.all(12),
              child: SelectableText(result.explanation!),
            ),
          ),
        ],
        if (result.references.isNotEmpty) ...[
          const SizedBox(height: 12),
          Text('المراجع (APA)', style: theme.textTheme.titleMedium),
          for (final ref in result.references)
            Padding(
              padding: const EdgeInsets.only(top: 4),
              child: SelectableText('• $ref'),
            ),
        ],
        for (final notice in result.notices)
          Padding(
            padding: const EdgeInsets.only(top: 8),
            child: Text(notice.ar, style: theme.textTheme.bodySmall),
          ),
      ],
    );
  }
}
