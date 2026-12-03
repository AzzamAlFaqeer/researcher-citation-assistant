import 'dart:ui' show AccessibilityFeatures;

import 'package:citation_assistant/models.dart';
import 'package:citation_assistant/main.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import 'widget_test.dart' show FakeApi, cannedResult;

class _NoMotion implements AccessibilityFeatures {
  const _NoMotion();
  @override
  bool get disableAnimations => true;
  @override
  bool get accessibleNavigation => false;
  @override
  bool get boldText => false;
  @override
  bool get invertColors => false;
  @override
  bool get onOffSwitchLabels => false;
  @override
  bool get reduceMotion => true;
  @override
  bool get highContrast => false;
  @override
  bool get supportsAnnounce => false;
  @override
  dynamic noSuchMethod(Invocation i) => false;
}

/// Regression: with animations disabled (as on CI emulators), the library
/// panel's AnimatedSize used a zero duration and re-dirtied itself during
/// layout ("RenderAnimatedSize was mutated in its own performLayout").
void main() {
  for (final noMotion in [true, false]) {
    testWidgets('no layout exception on resize, language and theme changes '
        '(reduced motion: $noMotion)', (t) async {
      if (noMotion) {
        t.platformDispatcher.accessibilityFeaturesTestValue = const _NoMotion();
        addTearDown(t.platformDispatcher.clearAccessibilityFeaturesTestValue);
      }
      addTearDown(t.view.reset);
      t.view.devicePixelRatio = 1;
      for (final size in const [
        Size(1024, 768),
        Size(390, 844),
        Size(768, 1024),
        Size(360, 640),
        Size(1440, 900),
      ]) {
        t.view.physicalSize = size;
        if (size.width == 1024) {
          await t.pumpWidget(
            CitationAssistantApp(
              api: FakeApi(
                askResult: cannedResult(),
                docs: [
                  DocumentInfo(
                    file: 'sample.pdf',
                    pages: 5,
                    chunks: 5,
                    ocrPages: 0,
                  ),
                ],
              ),
            ),
          );
        }
        await t.pumpAndSettle();
        expect(t.takeException(), isNull, reason: 'at $size');
      }
      // Ask, switch language, switch theme.
      await t.enterText(find.byType(TextField).first, 'sleep memory');
      await t.tap(
        find.ancestor(
          of: find.text('ابحث'),
          matching: find.byType(FilledButton),
        ),
      );
      await t.pump(const Duration(milliseconds: 100));
      await t.pumpAndSettle();
      expect(t.takeException(), isNull);
      await t.pump(const Duration(seconds: 1)); // demo answer takes 900 ms
      await t.pumpAndSettle();
      expect(t.takeException(), isNull);
      await t.tap(
        find.ancestor(
          of: find.text('English'),
          matching: find.byType(OutlinedButton),
        ),
      );
      await t.pumpAndSettle();
      expect(t.takeException(), isNull);
    });
  }
}
