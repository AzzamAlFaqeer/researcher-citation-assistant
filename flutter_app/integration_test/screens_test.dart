import 'package:citation_assistant/api_client.dart';
import 'package:citation_assistant/identity/identity.dart';
import 'package:citation_assistant/main.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:integration_test/integration_test.dart';
import 'package:material_ui/material_ui.dart';

/// Real-app screenshots on a device or emulator. The backend must already be
/// running with the sample document uploaded. Pass the device profile name
/// with --dart-define=PROFILE=phone (or tablet) and the backend address with
/// --dart-define=API_BASE_URL=http://10.0.2.2:8000 on an Android emulator.
const profile = String.fromEnvironment('PROFILE', defaultValue: 'device');

/// SCREENCAP=adb: the Android emulator runs headless (-no-window), where
/// takeScreenshot crashes (PixelCopy has no backing surface). The test prints
/// a marker and waits; scripts/run_emulator_drive.sh takes the picture with
/// `adb exec-out screencap -p`.
const screencap = String.fromEnvironment('SCREENCAP');
const shotWaitMs = int.fromEnvironment('SHOT_WAIT_MS', defaultValue: 2500);

void main() {
  final binding = IntegrationTestWidgetsFlutterBinding.ensureInitialized();

  Future<void> settle(WidgetTester t, [int seconds = 1]) async {
    await t.pump(const Duration(milliseconds: 100));
    await t.pumpAndSettle(
      const Duration(milliseconds: 100),
      EnginePhase.sendSemanticsUpdate,
      Duration(seconds: seconds + 20),
    );
  }

  Future<void> shot(WidgetTester t, String name) async {
    await settle(t);
    if (screencap == 'adb') {
      // ignore: avoid_print
      print('SHOTMARK:$profile-$name');
      await t.pump(const Duration(milliseconds: 100));
      await Future<void>.delayed(const Duration(milliseconds: shotWaitMs));
    } else {
      await binding.takeScreenshot('$profile-$name');
    }
  }

  bool isDark(WidgetTester t) =>
      Theme.of(t.element(find.byType(Scaffold).first)).brightness ==
      Brightness.dark;

  bool isArabic(WidgetTester t) =>
      Localizations.localeOf(t.element(find.byType(Scaffold).first))
          .languageCode ==
      'ar';

  Future<void> setTheme(WidgetTester t, {required bool dark}) async {
    if (isDark(t) != dark) {
      // By label, never "first": on wide layouts the first IconAction is a
      // library delete button.
      final label = isArabic(t)
          ? (dark ? 'الوضع الداكن' : 'الوضع الفاتح')
          : (dark ? 'Dark mode' : 'Light mode');
      await t.tap(
        find.byWidgetPredicate((w) => w is IconAction && w.label == label),
      );
      await settle(t);
    }
  }

  Future<void> setLang(WidgetTester t, {required bool arabic}) async {
    if (isArabic(t) != arabic) {
      await t.tap(
        find.ancestor(
          of: find.text(isArabic(t) ? 'English' : 'العربية'),
          matching: find.byType(OutlinedButton),
        ),
      );
      await settle(t);
    }
  }

  testWidgets('screens in ar/en and light/dark', (t) async {
    if (screencap != 'adb') await binding.convertFlutterSurfaceToImage();
    await t.pumpWidget(CitationAssistantApp(api: ApiClient()));
    await settle(t, 5);
    await t.pump(const Duration(seconds: 2));

    // The page list: the Scrollable inside the main ListView, not the one
    // inside the text field.
    final scroll = find
        .descendant(
          of: find.byType(ListView).first,
          matching: find.byType(Scrollable),
        )
        .first;

    Future<void> toTop() async {
      await t.drag(scroll, const Offset(0, 4000));
      await settle(t);
    }

    /// Type a question and tap the ask button, then wait for the answer or
    /// the error card to replace the loading skeleton.
    Future<void> askQuestion(String q) async {
      await t.enterText(find.byType(TextField).first, q);
      FocusManager.instance.primaryFocus?.unfocus();
      await t.pump(const Duration(milliseconds: 200));
      // The ask button by its label. On wide layouts the first FilledButton
      // is the upload button, which opens the native file picker.
      await t.tap(
        find.ancestor(
          of: find.text(isArabic(t) ? 'ابحث' : 'Search'),
          matching: find.byType(FilledButton),
        ),
      );
    }

    /// Print what is on screen so a failing run explains itself.
    void dump(String why) {
      final texts = find
          .byType(Text)
          .evaluate()
          .map((e) => (e.widget as Text).data ?? '')
          .where((x) => x.isNotEmpty)
          .take(25)
          .toList();
      // ignore: avoid_print
      print('DIAG $why: TextButton=${find.byType(TextButton).evaluate().length} '
          'texts=$texts');
    }

    /// Scroll down in steps until [target] exists; false if it never shows.
    Future<bool> scrollTo(Finder target) async {
      for (var i = 0; i < 40; i++) {
        if (target.evaluate().isNotEmpty) return true;
        await t.drag(scroll, const Offset(0, -400));
        await t.pump(const Duration(milliseconds: 100));
      }
      return target.evaluate().isNotEmpty;
    }

    final missing = <String>[];
    for (final arabic in [true, false]) {
      for (final dark in [false, true]) {
        final tag = '${arabic ? 'ar' : 'en'}-${dark ? 'dark' : 'light'}';
        await setLang(t, arabic: arabic);
        await setTheme(t, dark: dark);

        // Home: library loaded, no question asked yet.
        await toTop();
        await shot(t, '1-home-$tag');

        // Results: ask the sample question.
        await askQuestion('How does sleep affect memory consolidation?');
        await t.pump(const Duration(milliseconds: 50));
        await t.pump(const Duration(milliseconds: 150));
        await shot(t, '2-loading-or-results-$tag');
        final openLabel = arabic ? 'فتح الاقتباس' : 'Open quote';
        final open = find.text(openLabel);
        for (var i = 0; i < 40 && open.evaluate().isEmpty; i++) {
          await t.pump(const Duration(milliseconds: 250));
        }
        await toTop();
        await shot(t, '3-results-$tag');

        // Quote page. A missing button is recorded, not fatal, so the other
        // screens still get captured; the check below fails the test at the
        // end instead.
        if (await scrollTo(open)) {
          // The list builds items far beyond the screen, so "exists" is not
          // "on screen". Bring the button into view before tapping it.
          await t.ensureVisible(open.first);
          await t.pump(const Duration(milliseconds: 300));
          await t.tap(open.first);
          await settle(t);
          final backLabel = arabic ? 'رجوع' : 'Back';
          final back = find.byWidgetPredicate(
            (w) => w is IconAction && w.label == backLabel,
          );
          if (back.evaluate().isEmpty) {
            dump('quote page did not open ($tag)');
            missing.add('quote-$tag');
          } else {
            await shot(t, '4-quote-$tag');
            await t.tap(back.first);
            await settle(t);
            if (back.evaluate().isNotEmpty) {
              // Fallback: pop the route directly.
              dump('back button did not leave the quote page ($tag)');
              Navigator.of(t.element(find.byType(Scaffold).first)).maybePop();
              await settle(t);
            }
          }
        } else {
          dump('open-quote button missing ($tag)');
          missing.add(tag);
        }

        // Error card: a question nothing matches.
        await toTop();
        await askQuestion('zzzzqqqq xxxxyyyy');
        await t.pump(const Duration(seconds: 3));
        await toTop();
        await shot(t, '5-refusal-$tag');
      }
    }
    expect(missing, isEmpty, reason: 'open-quote button not found');
  });
}
