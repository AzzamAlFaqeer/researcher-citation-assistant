import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';

import 'identity/identity.dart';
import 'models.dart';
import 'strings.dart';

bool isRtlText(String text) {
  for (final r in text.runes) {
    if ((r >= 0x0590 && r <= 0x08FF) || (r >= 0xFB1D && r <= 0xFEFC)) {
      return true;
    }
    if ((r >= 0x41 && r <= 0x5A) || (r >= 0x61 && r <= 0x7A)) return false;
  }
  return false;
}

void copyText(BuildContext context, Strings s, String text) {
  Clipboard.setData(ClipboardData(text: text));
  final messenger = ScaffoldMessenger.maybeOf(context);
  messenger?.hideCurrentSnackBar();
  messenger?.showSnackBar(
    SnackBar(content: Text(s.copied), duration: const Duration(seconds: 2)),
  );
}

/// Full-screen view of one quote with copy actions.
class QuotePage extends StatelessWidget {
  final QuoteModel quote;
  final Strings strings;
  const QuotePage({super.key, required this.quote, required this.strings});

  @override
  Widget build(BuildContext context) {
    final t = IdTokens.of(context);
    final theme = Theme.of(context);
    final s = strings;
    final cite = s.citation(quote.title ?? quote.file, quote.page, quote.paragraph);
    final rtl = isRtlText(quote.text);
    return Scaffold(
      body: SafeArea(
        child: Center(
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 760),
            child: ListView(
              padding: const EdgeInsets.all(16),
              children: [
                Row(
                  children: [
                    IconAction(
                      icon: IdIcon.back,
                      label: s.back,
                      onPressed: () => Navigator.of(context).maybePop(),
                      color: t.ink,
                    ),
                    const SizedBox(width: 8),
                    Text(s.quote, style: theme.textTheme.titleLarge),
                  ],
                ),
                const SizedBox(height: 16),
                Reveal(
                  child: Panel(
                    accentStart: true,
                    padding: const EdgeInsets.fromLTRB(24, 24, 24, 24),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.stretch,
                      children: [
                        Directionality(
                          textDirection: rtl
                              ? TextDirection.rtl
                              : TextDirection.ltr,
                          child: SelectableText(
                            quote.text,
                            style: TextStyle(
                              fontFamily: 'Tajawal',
                              fontSize: 24,
                              height: 1.9,
                              color: t.ink,
                            ),
                          ),
                        ),
                        const SizedBox(height: 16),
                        Wrap(
                          spacing: 8,
                          runSpacing: 8,
                          children: [
                            Pill(
                              text: cite,
                              background: t.goldSoft,
                              foreground: t.gold,
                              icon: IdIcon.page,
                            ),
                            if (quote.fromOcr)
                              Pill(
                                text: s.ocrTag,
                                background: t.machineSoft,
                                foreground: t.machine,
                                icon: IdIcon.scan,
                              ),
                          ],
                        ),
                      ],
                    ),
                  ),
                ),
                if (quote.fromOcr) ...[
                  const SizedBox(height: 12),
                  Reveal(
                    index: 1,
                    child: Panel(
                      color: t.machineSoft,
                      borderColor: t.machineSoft,
                      padding: const EdgeInsets.all(16),
                      child: Row(
                        children: [
                          IdIconView(IdIcon.scan, color: t.machine),
                          const SizedBox(width: 12),
                          Expanded(
                            child: Text(
                              s.ocrNote,
                              style: theme.textTheme.bodyMedium,
                            ),
                          ),
                        ],
                      ),
                    ),
                  ),
                ],
                const SizedBox(height: 16),
                Reveal(
                  index: 2,
                  child: Wrap(
                    spacing: 10,
                    runSpacing: 10,
                    children: [
                      FilledButton.icon(
                        onPressed: () =>
                            copyText(context, s, '«${quote.text}» ($cite)'),
                        icon: IdIconView(
                          IdIcon.copy,
                          size: 18,
                          color: t.onPrimary,
                        ),
                        label: Text(s.copyWithCitation),
                      ),
                      OutlinedButton.icon(
                        onPressed: () => copyText(context, s, quote.text),
                        icon: IdIconView(IdIcon.quote, size: 18, color: t.ink),
                        label: Text(s.copyQuote),
                      ),
                    ],
                  ),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}
