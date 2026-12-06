import 'dart:async';
import 'dart:typed_data';

import 'package:file_picker/file_picker.dart';
import 'package:material_ui/material_ui.dart';

import 'api_client.dart';
import 'export_docx.dart';
import 'identity/identity.dart';
import 'models.dart';
import 'quote_page.dart';
import 'strings.dart';

void main() {
  runApp(CitationAssistantApp(api: ApiClient()));
}

/// Language and theme choices, shared by the whole app.
class AppSettings extends ChangeNotifier {
  bool _arabic = true;
  ThemeMode _mode = ThemeMode.system;

  bool get arabic => _arabic;
  ThemeMode get mode => _mode;
  Strings get strings => Strings(_arabic);

  void toggleLanguage() {
    _arabic = !_arabic;
    notifyListeners();
  }

  void setMode(ThemeMode m) {
    _mode = m;
    notifyListeners();
  }
}

class CitationAssistantApp extends StatefulWidget {
  final Api api;
  const CitationAssistantApp({super.key, required this.api});

  @override
  State<CitationAssistantApp> createState() => _CitationAssistantAppState();
}

class _CitationAssistantAppState extends State<CitationAssistantApp> {
  final AppSettings _settings = AppSettings();

  @override
  void dispose() {
    _settings.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return ListenableBuilder(
      listenable: _settings,
      builder: (context, _) => MaterialApp(
        title: 'مساعد توثيق الباحث',
        debugShowCheckedModeBanner: false,
        locale: Locale(_settings.arabic ? 'ar' : 'en'),
        supportedLocales: const [Locale('ar'), Locale('en')],
        localizationsDelegates: GlobalMaterialLocalizations.delegates,
        theme: buildIdentityTheme(Brightness.light),
        darkTheme: buildIdentityTheme(Brightness.dark),
        themeMode: _settings.mode,
        home: HomePage(api: widget.api, settings: _settings),
      ),
    );
  }
}

class HomePage extends StatefulWidget {
  final Api api;
  final AppSettings settings;
  const HomePage({super.key, required this.api, required this.settings});

  @override
  State<HomePage> createState() => _HomePageState();
}

/// Public sample-only demo: no upload and no delete in the UI. The hosted
/// backend refuses both too (HTTP 403); this only keeps the screen honest.
/// Build with --dart-define=PUBLIC_DEMO=true. Tests may flip it.
bool publicDemo = const bool.fromEnvironment('PUBLIC_DEMO');

class _HomePageState extends State<HomePage> {
  final TextEditingController _question = TextEditingController();
  List<DocumentInfo> _documents = [];
  AskResult? _result;
  int _resultSerial = 0;
  // 0 = citations, 1 = summary
  int _mode = 0;
  SummaryResult? _summary;
  int _summarySerial = 0;
  ApiError? _error;
  bool _busy = false;
  bool _waking = false;

  /// Shows the polite "server is waking up" note when a request is slow.
  Future<T> _watchSlow<T>(Future<T> Function() run) async {
    final timer = Timer(const Duration(seconds: 4), () {
      if (mounted) setState(() => _waking = true);
    });
    try {
      return await run();
    } finally {
      timer.cancel();
      if (mounted && _waking) setState(() => _waking = false);
    }
  }

  final GlobalKey _resultsAnchor = GlobalKey();
  final GlobalKey _firstOpenKey = GlobalKey();
  bool _uploading = false;
  int _page = 0;
  int _total = 0;
  DateTime? _progressStart;
  int _progressBase = 0;

  /// Approximate remaining time as m:ss, from the observed page rate.
  String? get _eta {
    final start = _progressStart;
    if (start == null || _total <= 0 || _page <= _progressBase) return null;
    final elapsed = DateTime.now().difference(start).inMilliseconds / 1000;
    if (elapsed <= 0) return null;
    final rate = (_page - _progressBase) / elapsed;
    if (rate <= 0) return null;
    final left = ((_total - _page) / rate).ceil();
    if (left <= 0) return null;
    return '${left ~/ 60}:${(left % 60).toString().padLeft(2, '0')}';
  }

  String _engine = '';

  Strings get s => widget.settings.strings;

  @override
  void initState() {
    super.initState();
    _refresh();
  }

  @override
  void dispose() {
    _question.dispose();
    super.dispose();
  }

  Future<void> _refresh() async {
    try {
      final docs = await _watchSlow(() => widget.api.listDocuments());
      final engine = await widget.api.health();
      if (!mounted) return;
      setState(() {
        _documents = docs;
        _engine = engine;
        _error = null;
      });
    } on ApiError catch (e) {
      if (mounted) setState(() => _error = e);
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
      setState(
        () => _error = ApiError(
          ar: 'نعتذر منك. تعذّرت قراءة الملف من جهازك.',
          en: 'We are sorry. The file could not be read from your device.',
          suggestionsAr: const ['أعد اختيار الملف، أو جرّب ملفاً آخر.'],
          suggestionsEn: const ['Pick the file again, or try another file.'],
        ),
      );
      return;
    }
    setState(() {
      _uploading = true;
      _page = 0;
      _total = 0;
      _progressStart = null;
      _progressBase = 0;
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
              if (_progressStart == null && page > 0) {
                _progressStart = DateTime.now();
                _progressBase = page;
              }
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

  Future<void> _summarize() async {
    setState(() {
      _busy = true;
      _error = null;
      _summary = null;
    });
    try {
      final summary = await _watchSlow(() => widget.api.summarize());
      if (mounted) {
        setState(() {
          _summary = summary;
          _summarySerial++;
        });
      }
    } on ApiError catch (e) {
      if (mounted) setState(() => _error = e);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  /// Example chip: fill the search field and run the search. No keyboard.
  Future<void> _askExample(String query) async {
    FocusManager.instance.primaryFocus?.unfocus();
    _question.text = query;
    await _ask();
  }

  Future<void> _ask({bool wholeBook = false}) async {
    setState(() {
      _busy = true;
      _error = null;
      _result = null;
    });
    try {
      final result = await _watchSlow(
        () => widget.api.ask(_question.text, wholeBook: wholeBook),
      );
      if (mounted) {
        setState(() {
          _result = result;
          _resultSerial++;
        });
      }
    } on ApiError catch (e) {
      if (mounted) setState(() => _error = e);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
    _scrollToResults();
  }

  /// After a search the results (or the refusal card) sit below the search
  /// box, often below the fold. Bring them into view once they are built.
  void _scrollToResults() {
    WidgetsBinding.instance.addPostFrameCallback((_) {
      final ctx = _resultsAnchor.currentContext;
      if (!mounted || ctx == null) return;
      // Default: results start near the top. Quote cards are tall, so when
      // the first card's "Open quote" row would fall below the fold from
      // there, align that row near the bottom instead: the action stays
      // visible and as much of the card as fits stays above it.
      var target = ctx;
      var alignment = 0.04;
      final open = _firstOpenKey.currentContext;
      final scrollable = Scrollable.maybeOf(ctx);
      final aBox = ctx.findRenderObject();
      final oBox = open?.findRenderObject();
      if (open != null &&
          scrollable != null &&
          aBox is RenderBox &&
          oBox is RenderBox &&
          aBox.attached &&
          oBox.attached) {
        final top = aBox.localToGlobal(Offset.zero).dy;
        final bottom = oBox.localToGlobal(Offset(0, oBox.size.height)).dy;
        if (bottom - top > scrollable.position.viewportDimension * 0.92) {
          target = open;
          alignment = 0.96;
        }
      }
      Scrollable.ensureVisible(
        target,
        alignment: alignment,
        duration: const Duration(milliseconds: 350),
        curve: Curves.easeOutCubic,
      );
    });
  }

  Future<void> _delete(DocumentInfo doc) async {
    try {
      await widget.api.deleteDocument(doc.file);
      await _refresh();
    } on ApiError catch (e) {
      if (mounted) setState(() => _error = e);
    }
  }

  void _openQuote(QuoteModel q) {
    Navigator.of(context).push(
      MaterialPageRoute<void>(
        builder: (_) => QuotePage(quote: q, strings: s),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return ListenableBuilder(
      listenable: widget.settings,
      builder: (context, _) {
        final wide =
            MediaQuery.sizeOf(context).width >= IdMetrics.wideBreakpoint;
        final t = IdTokens.of(context);
        return Scaffold(
          body: SafeArea(
            child: wide
                ? Row(
                    children: [
                      Container(
                        width: IdMetrics.sidebarWidth(
                          MediaQuery.sizeOf(context).width,
                        ),
                        decoration: BoxDecoration(
                          color: t.panel,
                          border: BorderDirectional(
                            end: BorderSide(color: t.line),
                          ),
                        ),
                        child: _sidebar(context),
                      ),
                      Expanded(child: _workspace(context, wide: true)),
                    ],
                  )
                : _workspace(context, wide: false),
          ),
        );
      },
    );
  }

  // ---------- pieces ----------

  Widget _brand(BuildContext context) {
    final theme = Theme.of(context);
    return Row(
      children: [
        const BrandMark(size: 46),
        const SizedBox(width: 12),
        Expanded(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(
                s.appTitle,
                style: theme.textTheme.titleLarge?.copyWith(height: 1.15),
              ),
              const SizedBox(height: 4),
              Text(s.tagline, style: theme.textTheme.bodySmall),
            ],
          ),
        ),
      ],
    );
  }

  Widget _toggles(BuildContext context) {
    final t = IdTokens.of(context);
    final dark = Theme.of(context).brightness == Brightness.dark;
    return Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        IconAction(
          icon: dark ? IdIcon.sun : IdIcon.moon,
          label: dark ? s.lightMode : s.darkMode,
          color: t.ink,
          onPressed: () =>
              widget.settings.setMode(dark ? ThemeMode.light : ThemeMode.dark),
        ),
        const SizedBox(width: 4),
        Semantics(
          button: true,
          label: s.languageLabel,
          child: OutlinedButton(
            onPressed: widget.settings.toggleLanguage,
            style: OutlinedButton.styleFrom(
              minimumSize: const Size(0, IdMetrics.touchTarget),
              padding: const EdgeInsets.symmetric(horizontal: 16),
            ),
            child: Text(
              s.otherLanguage,
              style: const TextStyle(fontWeight: FontWeight.w700),
            ),
          ),
        ),
      ],
    );
  }

  Widget _sidebar(BuildContext context) {
    return ListView(
      padding: const EdgeInsets.all(24),
      children: [
        _brand(context),
        const SizedBox(height: 24),
        _library(context),
        const SizedBox(height: 24),
        Align(
          alignment: AlignmentDirectional.centerStart,
          child: _toggles(context),
        ),
      ],
    );
  }

  Widget _library(BuildContext context) {
    final t = IdTokens.of(context);
    final theme = Theme.of(context);
    final busy = _busy || _uploading;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        SectionTitle(
          icon: IdIcon.library,
          title: s.library,
          trailing: _documents.isEmpty
              ? null
              : Text(
                  s.docsCount(_documents.length),
                  style: theme.textTheme.bodySmall,
                ),
        ),
        const SizedBox(height: 12),
        if (publicDemo)
          Panel(
            child: Text(
              s.sampleOnly,
              key: const Key('sample-only-note'),
              style: theme.textTheme.bodyMedium,
            ),
          )
        else
          FilledButton.icon(
            onPressed: busy ? null : _upload,
            icon: IdIconView(
              IdIcon.upload,
              size: 20,
              color: busy ? t.inkMuted : t.onPrimary,
            ),
            label: Text(s.upload),
          ),
        if (_documents.isEmpty && !_uploading)
          Padding(
            padding: const EdgeInsets.only(top: 12),
            child: Text(s.noDocs, style: theme.textTheme.bodySmall),
          ),
        // With animations disabled (reduced motion, CI emulators) AnimatedSize
        // runs a zero-length animation that re-dirties itself during layout
        // and throws. Skip the widget in that case.
        _uploadProgress(context, theme, animate: !reducedMotion(context)),
        if (_documents.isNotEmpty) const SizedBox(height: 12),
        for (final doc in _documents)
          Padding(
            padding: const EdgeInsets.only(bottom: 8),
            child: _DocTile(
              doc: doc,
              strings: s,
              onDelete: publicDemo || busy ? null : () => _delete(doc),
              hideDelete: publicDemo,
            ),
          ),
        if (_engine.isNotEmpty)
          Padding(
            padding: const EdgeInsets.only(top: 8),
            child: Text(s.engine(_engine), style: theme.textTheme.bodySmall),
          ),
      ],
    );
  }

  Widget _uploadProgress(
    BuildContext context,
    ThemeData theme, {
    required bool animate,
  }) {
    final Widget content = _uploading
        ? Padding(
            padding: const EdgeInsets.only(top: 16),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                Semantics(
                  label: s.preparing,
                  value: _total > 0 ? '$_page/$_total' : null,
                  child: IdProgressBar(
                    value: _total > 0 ? _page / _total : null,
                  ),
                ),
                const SizedBox(height: 8),
                Text(
                  _total > 0
                      ? (_eta != null
                            ? s.processingEta(_page, _total, _eta!)
                            : s.processing(_page, _total))
                      : s.preparing,
                  style: theme.textTheme.bodySmall,
                ),
              ],
            ),
          )
        : const SizedBox(width: double.infinity);
    if (!animate) return content;
    return AnimatedSize(
      duration: IdMetrics.base,
      curve: IdMetrics.curve,
      child: content,
    );
  }

  Widget _searchBox(BuildContext context) {
    final t = IdTokens.of(context);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        TextField(
          key: const Key('question-field'),
          controller: _question,
          maxLines: 3,
          minLines: 1,
          style: const TextStyle(fontSize: 16.5, height: 1.5),
          decoration: InputDecoration(
            labelText: s.questionLabel,
            hintText: s.questionHint,
          ),
          onSubmitted: _busy ? null : (_) => _ask(),
        ),
        const SizedBox(height: 12),
        Align(
          alignment: AlignmentDirectional.centerEnd,
          child: FilledButton.icon(
            key: const Key('ask-button'),
            onPressed: _busy ? null : () => _ask(),
            icon: IdIconView(
              IdIcon.search,
              size: 20,
              color: _busy ? t.inkMuted : t.onPrimary,
            ),
            label: Text(s.ask),
          ),
        ),
        const SizedBox(height: 12),
        Text(s.examplesLabel, style: Theme.of(context).textTheme.bodySmall),
        const SizedBox(height: 8),
        Wrap(
          spacing: 8,
          runSpacing: 8,
          children: [
            for (final (i, ex) in s.exampleQuestions.indexed)
              ActionChip(
                key: Key('example-chip-$i'),
                label: Text(ex.$1),
                onPressed: _busy ? null : () => _askExample(ex.$2),
              ),
          ],
        ),
      ],
    );
  }

  Widget _modeToggle(BuildContext context) {
    return SegmentedButton<int>(
      segments: [
        ButtonSegment<int>(value: 0, label: Text(s.modeCitations)),
        ButtonSegment<int>(value: 1, label: Text(s.modeSummary)),
      ],
      selected: {_mode},
      onSelectionChanged: _busy
          ? null
          : (selection) => setState(() => _mode = selection.first),
    );
  }

  Widget _summaryBox(BuildContext context) {
    final t = IdTokens.of(context);
    final theme = Theme.of(context);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Text(s.summaryExplainer, style: theme.textTheme.bodyMedium),
        const SizedBox(height: 12),
        Align(
          alignment: AlignmentDirectional.centerEnd,
          child: FilledButton.icon(
            onPressed: _busy || _documents.isEmpty ? null : _summarize,
            icon: IdIconView(
              IdIcon.library,
              size: 20,
              color: _busy ? t.inkMuted : t.onPrimary,
            ),
            label: Text(s.summarizeAction),
          ),
        ),
      ],
    );
  }

  Widget _workspace(BuildContext context, {required bool wide}) {
    final theme = Theme.of(context);
    final children = <Widget>[
      Align(
        alignment: AlignmentDirectional.centerStart,
        child: _modeToggle(context),
      ),
      const SizedBox(height: 16),
      if (_waking) ...[
        Panel(
          child: Text(
            s.waking,
            key: const Key('waking-note'),
            style: theme.textTheme.bodyMedium,
          ),
        ),
        const SizedBox(height: 16),
      ],
      if (!wide) ...[
        if (MediaQuery.sizeOf(context).width < IdMetrics.narrowHeaderWidth) ...[
          _brand(context),
          const SizedBox(height: 8),
          Align(
            alignment: AlignmentDirectional.centerEnd,
            child: _toggles(context),
          ),
        ] else
          Row(
            children: [
              Expanded(child: _brand(context)),
              _toggles(context),
            ],
          ),
        const SizedBox(height: 16),
        if (_mode == 0) ...[_searchBox(context), const SizedBox(height: 16)],
        Panel(child: _library(context)),
        const SizedBox(height: 16),
      ],
      if (wide &&
          _mode == 0 &&
          !(_documents.isEmpty &&
              _result == null &&
              _error == null &&
              !_busy)) ...[
        Text(s.readyTitle, style: theme.textTheme.headlineMedium),
        const SizedBox(height: 4),
        Text(s.readyBody, style: theme.textTheme.bodyMedium),
        const SizedBox(height: 16),
      ],
      if (wide && _mode == 0) ...[
        _searchBox(context),
        const SizedBox(height: 16),
      ],
      if (_mode == 1) ...[
        if (wide || _documents.isNotEmpty) ...[
          _summaryBox(context),
          const SizedBox(height: 16),
        ],
        if (_documents.isEmpty && _summary == null && _error == null && !_busy)
          Reveal(child: _hero(context)),
        if (_error != null)
          Reveal(
            child: _ErrorCard(error: _error!, strings: s),
          ),
        if (_busy || _waking)
          _Skeleton(label: _waking ? s.waking : s.summarizing),
        if (_summary != null) ..._summaryResults(context, _summary!),
      ] else ...[
        if (_result != null || _error != null)
          SizedBox(key: _resultsAnchor, height: 0),
        if (_documents.isEmpty && _result == null && _error == null && !_busy)
          Reveal(child: _hero(context)),
        if (_error != null)
          Reveal(
            child: _ErrorCard(error: _error!, strings: s),
          ),
        if (_busy || _waking)
          _Skeleton(label: _waking ? s.waking : s.searching),
        if (_result != null) ..._results(context, _result!),
      ],
    ];
    return Center(
      child: ConstrainedBox(
        constraints: const BoxConstraints(maxWidth: IdMetrics.maxContentWidth),
        child: ListView(
          scrollCacheExtent: const ScrollCacheExtent.pixels(6000),
          padding: EdgeInsets.symmetric(
            horizontal: IdMetrics.pagePadding(MediaQuery.sizeOf(context).width),
            vertical: wide ? 36 : 16,
          ),
          children: children,
        ),
      ),
    );
  }

  Widget _hero(BuildContext context) {
    final t = IdTokens.of(context);
    final theme = Theme.of(context);
    Widget step(int n, String text) => Expanded(
      child: Column(
        children: [
          Container(
            width: 34,
            height: 34,
            alignment: Alignment.center,
            decoration: BoxDecoration(
              color: t.goldSoft,
              shape: BoxShape.circle,
            ),
            child: Text(
              '$n',
              style: TextStyle(
                color: t.gold,
                fontWeight: FontWeight.w800,
                fontSize: 15,
              ),
            ),
          ),
          const SizedBox(height: 8),
          Text(
            text,
            textAlign: TextAlign.center,
            style: theme.textTheme.bodySmall,
          ),
        ],
      ),
    );
    return Padding(
      padding: const EdgeInsets.only(bottom: 24),
      child: Panel(
        padding: const EdgeInsets.fromLTRB(24, 24, 24, 24),
        child: Column(
          children: [
            const PagesIllustration(size: 150),
            const SizedBox(height: 16),
            Text(
              s.heroTitle,
              textAlign: TextAlign.center,
              style: theme.textTheme.headlineMedium,
            ),
            const SizedBox(height: 8),
            Text(
              s.heroBody,
              textAlign: TextAlign.center,
              style: theme.textTheme.bodyLarge,
            ),
            const SizedBox(height: 24),
            Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [step(1, s.step1), step(2, s.step2), step(3, s.step3)],
            ),
          ],
        ),
      ),
    );
  }

  DocxText _docxLabels({String? machineNote}) => DocxText(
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

  Future<void> _saveDocx(Uint8List bytes, String fileName) async {
    final messenger = ScaffoldMessenger.maybeOf(context);
    try {
      final saved = await FilePicker.platform.saveFile(
        dialogTitle: s.downloadWord,
        fileName: fileName,
        bytes: bytes,
      );
      if (saved == null) return; // user cancelled the save dialog
      messenger?.hideCurrentSnackBar();
      messenger?.showSnackBar(
        SnackBar(
          content: Text(s.docxSaved),
          duration: const Duration(seconds: 2),
        ),
      );
    } catch (_) {
      messenger?.hideCurrentSnackBar();
      messenger?.showSnackBar(
        SnackBar(
          content: Text(s.docxFailed),
          duration: const Duration(seconds: 3),
        ),
      );
    }
  }

  Future<void> _downloadDocx(AskResult r) async {
    final bytes = buildCitationsDocx(
      question: _question.text,
      result: r,
      arabic: s.ar,
      labels: _docxLabels(
        machineNote: s.ar ? r.explanationLabelAr : s.machineLabelEn,
      ),
    );
    await _saveDocx(bytes, 'citations.docx');
  }

  Future<void> _downloadSummaryDocx(SummaryResult r) async {
    final bytes = buildSummaryDocx(
      result: r,
      arabic: s.ar,
      labels: _docxLabels(),
    );
    await _saveDocx(bytes, s.summaryDocName);
  }

  List<Widget> _summaryResults(BuildContext context, SummaryResult r) {
    final t = IdTokens.of(context);
    final theme = Theme.of(context);
    var i = 0;
    return [
      KeyedSubtree(
        key: ValueKey('summary-$_summarySerial'),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Reveal(
              index: i++,
              child: SectionTitle(
                icon: IdIcon.library,
                title: s.summaryTitle,
                trailing: Pill(
                  text: '\u2068${r.title ?? r.file}\u2069',
                  background: t.goldSoft,
                  foreground: t.gold,
                ),
              ),
            ),
            const SizedBox(height: 12),
            for (final section in r.sections)
              Padding(
                padding: const EdgeInsets.only(bottom: 12),
                child: Reveal(
                  index: i++,
                  child: _SummarySectionCard(
                    section: section,
                    result: r,
                    strings: s,
                  ),
                ),
              ),
            Reveal(
              index: i++,
              child: Panel(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    SectionTitle(
                      icon: IdIcon.reference,
                      title: s.references,
                      trailing: IconAction(
                        icon: IdIcon.copy,
                        label: s.copyAll,
                        onPressed: () => copyText(context, s, r.reference),
                      ),
                    ),
                    const SizedBox(height: 8),
                    Directionality(
                      textDirection: isRtlText(r.reference)
                          ? TextDirection.rtl
                          : TextDirection.ltr,
                      child: SelectableText(
                        '• ${r.reference}',
                        style: theme.textTheme.bodyMedium,
                      ),
                    ),
                  ],
                ),
              ),
            ),
            const SizedBox(height: 16),
            Reveal(
              index: i++,
              child: Align(
                alignment: AlignmentDirectional.centerStart,
                child: FilledButton.icon(
                  onPressed: () => _downloadSummaryDocx(r),
                  icon: IdIconView(IdIcon.page, size: 20, color: t.onPrimary),
                  label: Text(s.downloadWord),
                ),
              ),
            ),
            for (final notice in r.notices)
              Padding(
                padding: const EdgeInsets.only(top: 12),
                child: Text(
                  s.ar ? notice.ar : notice.en,
                  style: theme.textTheme.bodySmall,
                ),
              ),
            const SizedBox(height: 24),
          ],
        ),
      ),
    ];
  }

  List<Widget> _results(BuildContext context, AskResult r) {
    final t = IdTokens.of(context);
    final theme = Theme.of(context);
    var i = 0;
    return [
      KeyedSubtree(
        key: ValueKey('result-$_resultSerial'),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Reveal(
              index: i++,
              child: SectionTitle(
                icon: IdIcon.quote,
                title: s.quotes,
                trailing: Pill(
                  text: '${r.quotes.length}',
                  background: t.goldSoft,
                  foreground: t.gold,
                ),
              ),
            ),
            const SizedBox(height: 12),
            for (var n = 0; n < r.quotes.length; n++)
              Padding(
                padding: const EdgeInsets.only(bottom: 12),
                child: Reveal(
                  index: i++,
                  child: _QuoteCard(
                    number: n + 1,
                    quote: r.quotes[n],
                    strings: s,
                    onOpen: () => _openQuote(r.quotes[n]),
                    openKey: n == 0 ? _firstOpenKey : null,
                  ),
                ),
              ),
            if (r.explanation != null) ...[
              const SizedBox(height: 12),
              Reveal(
                index: i++,
                child: Panel(
                  color: t.machineSoft,
                  borderColor: t.machine.withValues(alpha: 0.25),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      SectionTitle(
                        icon: IdIcon.machine,
                        title: s.explanation,
                        color: t.machine,
                        trailing: Pill(
                          text: s.machineTag,
                          background: t.machine.withValues(alpha: 0.16),
                          foreground: t.machine,
                        ),
                      ),
                      const SizedBox(height: 4),
                      Text(
                        s.ar ? r.explanationLabelAr : s.machineLabelEn,
                        style: theme.textTheme.bodySmall,
                      ),
                      const SizedBox(height: 12),
                      Directionality(
                        textDirection: isRtlText(r.explanation!)
                            ? TextDirection.rtl
                            : TextDirection.ltr,
                        child: SelectableText(
                          r.explanation!,
                          style: theme.textTheme.bodyLarge,
                        ),
                      ),
                    ],
                  ),
                ),
              ),
            ],
            if (r.references.isNotEmpty) ...[
              const SizedBox(height: 16),
              Reveal(
                index: i++,
                child: Panel(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      SectionTitle(
                        icon: IdIcon.reference,
                        title: s.references,
                        trailing: IconAction(
                          icon: IdIcon.copy,
                          label: s.copyAll,
                          onPressed: () =>
                              copyText(context, s, r.references.join('\n')),
                        ),
                      ),
                      const SizedBox(height: 8),
                      for (final ref in r.references)
                        Padding(
                          padding: const EdgeInsets.only(top: 8),
                          child: Directionality(
                            textDirection: isRtlText(ref)
                                ? TextDirection.rtl
                                : TextDirection.ltr,
                            child: SelectableText(
                              '• $ref',
                              style: theme.textTheme.bodyMedium,
                            ),
                          ),
                        ),
                    ],
                  ),
                ),
              ),
            ],
            const SizedBox(height: 16),
            Reveal(
              index: i++,
              child: Align(
                alignment: AlignmentDirectional.centerStart,
                child: FilledButton.icon(
                  onPressed: () => _downloadDocx(r),
                  icon: IdIconView(IdIcon.page, size: 20, color: t.onPrimary),
                  label: Text(s.downloadWord),
                ),
              ),
            ),
            for (final notice in r.notices)
              Padding(
                padding: const EdgeInsets.only(top: 12),
                child: Text(
                  s.ar ? notice.ar : notice.en,
                  style: theme.textTheme.bodySmall,
                ),
              ),
            const SizedBox(height: 24),
          ],
        ),
      ),
    ];
  }
}

class _SummarySectionCard extends StatelessWidget {
  final SummarySection section;
  final SummaryResult result;
  final Strings strings;
  const _SummarySectionCard({
    required this.section,
    required this.result,
    required this.strings,
  });

  @override
  Widget build(BuildContext context) {
    final t = IdTokens.of(context);
    final theme = Theme.of(context);
    final s = strings;
    final name = section.title == null
        ? '${s.untitledSection} ${section.index}'
        : '${section.index}. ${section.title}';
    return Panel(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Text(
            '\u2068$name\u2069',
            style: theme.textTheme.titleMedium?.copyWith(
              fontWeight: FontWeight.w700,
            ),
          ),
          const SizedBox(height: 2),
          Text(
            s.summarySectionRange(section.pageStart, section.pageEnd),
            style: theme.textTheme.bodySmall,
          ),
          const SizedBox(height: 12),
          for (var n = 0; n < section.passages.length; n++) ...[
            if (n > 0) Divider(color: t.line, height: 24),
            Builder(
              builder: (context) {
                final p = section.passages[n];
                final rtl = isRtlText(p.text);
                return Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    Directionality(
                      textDirection: rtl
                          ? TextDirection.rtl
                          : TextDirection.ltr,
                      child: SelectableText(
                        '\u00AB${p.text}\u00BB',
                        style: theme.textTheme.bodyLarge,
                      ),
                    ),
                    const SizedBox(height: 4),
                    Row(
                      children: [
                        Expanded(
                          child: Text(
                            s.citation(
                              result.title ?? result.file,
                              p.page,
                              p.paragraph,
                            ),
                            style: theme.textTheme.bodySmall,
                          ),
                        ),
                        if (p.fromOcr)
                          Pill(
                            text: s.ocrTag,
                            background: t.machine.withValues(alpha: 0.16),
                            foreground: t.machine,
                          ),
                      ],
                    ),
                  ],
                );
              },
            ),
          ],
        ],
      ),
    );
  }
}

class _DocTile extends StatelessWidget {
  final DocumentInfo doc;
  final Strings strings;
  final VoidCallback? onDelete;
  final bool hideDelete;
  const _DocTile({
    required this.doc,
    required this.strings,
    required this.onDelete,
    this.hideDelete = false,
  });

  @override
  Widget build(BuildContext context) {
    final t = IdTokens.of(context);
    final theme = Theme.of(context);
    return Container(
      padding: const EdgeInsetsDirectional.fromSTEB(12, 8, 4, 8),
      decoration: BoxDecoration(
        color: t.panelRaised,
        borderRadius: BorderRadius.circular(IdMetrics.radiusSmall + 2),
        border: Border.all(color: t.line),
      ),
      child: Row(
        children: [
          IdIconView(IdIcon.page, size: 20, color: t.primary),
          const SizedBox(width: 12),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  '\u2068${doc.file}\u2069',
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                  style: theme.textTheme.bodyMedium?.copyWith(
                    fontWeight: FontWeight.w600,
                  ),
                ),
                Text(
                  '${strings.pagesShort(doc.pages)}'
                  '${doc.ocrPages > 0 ? ' · OCR ${doc.ocrPages}' : ''}',
                  style: theme.textTheme.bodySmall,
                ),
              ],
            ),
          ),
          if (!hideDelete)
            IconAction(
              icon: IdIcon.trash,
              label: strings.remove,
              onPressed: onDelete,
              size: 18,
            ),
        ],
      ),
    );
  }
}

class _QuoteCard extends StatelessWidget {
  final int number;
  final QuoteModel quote;
  final Strings strings;
  final VoidCallback onOpen;
  final Key? openKey;
  const _QuoteCard({
    required this.number,
    required this.quote,
    required this.strings,
    required this.onOpen,
    this.openKey,
  });

  @override
  Widget build(BuildContext context) {
    final t = IdTokens.of(context);
    final theme = Theme.of(context);
    final s = strings;
    final rtl = isRtlText(quote.text);
    return Panel(
      accentStart: true,
      padding: const EdgeInsets.fromLTRB(24, 16, 12, 12),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Row(
            children: [
              Container(
                width: 26,
                height: 26,
                alignment: Alignment.center,
                decoration: BoxDecoration(
                  color: t.goldSoft,
                  shape: BoxShape.circle,
                ),
                child: Text(
                  '$number',
                  style: TextStyle(
                    color: t.gold,
                    fontWeight: FontWeight.w800,
                    fontSize: 12.5,
                  ),
                ),
              ),
              const SizedBox(width: 12),
              Expanded(
                child: Text(
                  s.citation(
                    quote.title ?? quote.file,
                    quote.page,
                    quote.paragraph,
                  ),
                  style: theme.textTheme.bodySmall?.copyWith(
                    fontWeight: FontWeight.w700,
                    color: t.ink,
                  ),
                ),
              ),
              if (quote.fromOcr) ...[
                Pill(
                  text: s.ocrTag,
                  background: t.machineSoft,
                  foreground: t.machine,
                  icon: IdIcon.scan,
                ),
                const SizedBox(width: 4),
              ],
              IconAction(
                icon: IdIcon.copy,
                label: s.copy,
                onPressed: () => copyText(
                  context,
                  s,
                  '«${quote.text}» (${s.citation(quote.title ?? quote.file, quote.page, quote.paragraph)})',
                ),
              ),
            ],
          ),
          const SizedBox(height: 8),
          Padding(
            padding: const EdgeInsetsDirectional.only(end: 12),
            child: Directionality(
              textDirection: rtl ? TextDirection.rtl : TextDirection.ltr,
              child: SelectableText(
                quote.text,
                style: TextStyle(
                  fontFamily: 'Tajawal',
                  fontSize: 19,
                  height: 1.85,
                  color: t.ink,
                ),
              ),
            ),
          ),
          Align(
            alignment: AlignmentDirectional.centerEnd,
            child: TextButton.icon(
              key: openKey,
              style: TextButton.styleFrom(
                minimumSize: const Size(
                  IdMetrics.touchTarget,
                  IdMetrics.touchTarget,
                ),
              ),
              onPressed: onOpen,
              icon: IdIconView(IdIcon.page, size: 16, color: t.primary),
              label: Text(
                s.openQuote,
                style: TextStyle(color: t.primary, fontWeight: FontWeight.w700),
              ),
            ),
          ),
        ],
      ),
    );
  }
}

class _ErrorCard extends StatelessWidget {
  final ApiError error;
  final Strings strings;
  const _ErrorCard({required this.error, required this.strings});

  @override
  Widget build(BuildContext context) {
    // Tips follow the UI language; Arabic tips are the fallback when the
    // source gave no English ones.
    final tips = !strings.ar && error.suggestionsEn.isNotEmpty
        ? error.suggestionsEn
        : error.suggestionsAr;
    final t = IdTokens.of(context);
    final theme = Theme.of(context);
    return Padding(
      padding: const EdgeInsets.only(bottom: 16),
      child: Panel(
        color: t.dangerSoft,
        borderColor: t.danger.withValues(alpha: 0.3),
        child: Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Padding(
              padding: const EdgeInsets.only(top: 4),
              child: IdIconView(IdIcon.warning, color: t.danger),
            ),
            const SizedBox(width: 12),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    strings.ar ? error.ar : error.en,
                    style: theme.textTheme.bodyLarge?.copyWith(
                      fontWeight: FontWeight.w600,
                    ),
                  ),
                  if (tips.isNotEmpty) ...[
                    const SizedBox(height: 8),
                    for (var i = 0; i < tips.length; i++)
                      Padding(
                        padding: const EdgeInsets.only(top: 4),
                        child: Text(
                          '${i + 1}. ${tips[i]}',
                          style: theme.textTheme.bodyMedium,
                        ),
                      ),
                  ],
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _Skeleton extends StatelessWidget {
  final String label;
  const _Skeleton({required this.label});

  @override
  Widget build(BuildContext context) {
    final t = IdTokens.of(context);
    Widget bar(double w) => Container(
      height: 12,
      width: w,
      decoration: BoxDecoration(
        color: t.line,
        borderRadius: BorderRadius.circular(6),
      ),
    );
    return Semantics(
      liveRegion: true,
      label: label,
      child: Pulse(
        child: Column(
          children: [
            for (var i = 0; i < 2; i++)
              Padding(
                padding: const EdgeInsets.only(bottom: 12),
                child: Panel(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      bar(120),
                      const SizedBox(height: 16),
                      bar(double.infinity),
                      const SizedBox(height: 12),
                      bar(double.infinity),
                      const SizedBox(height: 12),
                      bar(180),
                    ],
                  ),
                ),
              ),
          ],
        ),
      ),
    );
  }
}
