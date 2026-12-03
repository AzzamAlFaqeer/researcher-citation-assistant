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

  testWidgets('screens in ar/en and light/dark', (t) async {
    if (screencap != 'adb') await binding.convertFlutterSurfaceToImage();
    await t.pumpWidget(CitationAssistantApp(api: ApiClient()));
    await settle(t, 5);
    await t.pump(const Duration(seconds: 2));

    // The workspace list's Scrollable. On wide layouts the sidebar is also a
    // ListView and sorts FIRST in the tree, so ".first" would target the
    // sidebar: toTop() would leave the workspace scrolled down and the search
    // box, kept mounted only by the cache extent, counts as offstage for
    // finders ("Bad state: No element" in enterText). The workspace list is
    // always the LAST ListView on the home screen. Resolved on each call
    // because routes change the tree.
    Finder mainScroll() => find
        .descendant(
          of: find.byType(ListView).last,
          matching: find.byType(Scrollable),
        )
        .first;

    Future<void> toTop() async {
      await t.drag(mainScroll(), const Offset(0, 4000));
      await settle(t);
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
          'TextField=${find.byType(TextField, skipOffstage: false).evaluate().length}'
          '(onstage ${find.byType(TextField).evaluate().length}) '
          'texts=$texts');
    }

    /// Type a question and tap the ask button, then confirm the ask actually
    /// started: a found button is not necessarily painted (the list keeps
    /// items mounted in its cache extent, where a tap only reaches the list),
    /// which leaves the typed question unsubmitted and the old results on
    /// screen. While an ask runs, the ask button is disabled, so a disabled
    /// button after the tap proves the submission. Scrolls to the top and
    /// waits for the search box first; returns false with a DIAG line when
    /// the box, the button or the submission never happens, instead of
    /// throwing, so the rest of the screens still get captured and the run
    /// fails at the end.
    Future<bool> askQuestion(String q) async {
      await toTop();
      final field = find.byType(TextField);
      for (var i = 0; i < 20 && field.evaluate().isEmpty; i++) {
        await t.pump(const Duration(milliseconds: 250));
      }
      if (field.evaluate().isEmpty) {
        dump('question field missing');
        return false;
      }
      // The ask button by its label. On wide layouts the first FilledButton
      // is the upload button, which opens the native file picker.
      final ask = find.ancestor(
        of: find.text(isArabic(t) ? 'ابحث' : 'Search'),
        matching: find.byType(FilledButton),
      );
      if (ask.evaluate().isEmpty) {
        dump('ask button missing');
        return false;
      }
      for (var attempt = 0; attempt < 3; attempt++) {
        await t.ensureVisible(field.first);
        await t.pump(const Duration(milliseconds: 200));
        await t.enterText(field.first, q);
        FocusManager.instance.primaryFocus?.unfocus();
        await t.pump(const Duration(milliseconds: 200));
        var entered = t.widget<TextField>(field.first).controller?.text ?? '';
        if (entered != q) {
          // The IME did not take the test-entered text (seen on the Android
          // emulator: the old question stayed and was re-asked). Set the
          // controller directly, which is deterministic.
          t.widget<TextField>(field.first).controller?.value =
              TextEditingValue(
            text: q,
            selection: TextSelection.collapsed(offset: q.length),
          );
          await t.pump(const Duration(milliseconds: 200));
          entered = t.widget<TextField>(field.first).controller?.text ?? '';
        }
        if (entered != q) {
          dump('entered text did not stick (attempt ${attempt + 1})');
          continue;
        }
        if (ask.evaluate().isEmpty) {
          dump('ask button gone');
          return false;
        }
        // Wait for the keyboard to be fully gone before aiming the tap. Its
        // close animation shifts the layout for several hundred ms; a tap
        // issued mid-shift can land where the button was a frame earlier (or
        // be swallowed), which leaves the question unsubmitted. Seen as the
        // flaky 'ask did not start' branch on the emulator.
        for (var i = 0; i < 40 && t.view.viewInsets.bottom > 0; i++) {
          await t.pump(const Duration(milliseconds: 100));
        }
        // Bring the button into the painted viewport before tapping it.
        await t.ensureVisible(ask.first);
        await t.pump(const Duration(milliseconds: 400));
        // If the layout settled away from the button after the keyboard
        // closed, scroll it back into view before tapping.
        final screen =
            Offset.zero & (t.view.physicalSize / t.view.devicePixelRatio);
        if (!screen.contains(t.getCenter(ask.first))) {
          await t.ensureVisible(ask.first);
          await t.pump(const Duration(milliseconds: 400));
        }
        await t.tap(ask.first);
        // Busy disables the button; check right after the tap and then in
        // steps so even a fast backend is caught mid-ask.
        await t.pump(const Duration(milliseconds: 50));
        for (var i = 0; i < 10; i++) {
          if (ask.evaluate().isNotEmpty &&
              t.widget<FilledButton>(ask.first).onPressed == null) {
            return true;
          }
          await t.pump(const Duration(milliseconds: 100));
        }
        dump('ask did not start (attempt ${attempt + 1})');
      }
      return false;
    }

    /// Scroll down in steps until [target] exists; false if it never shows.
    Future<bool> scrollTo(Finder target) async {
      for (var i = 0; i < 40; i++) {
        if (target.evaluate().isNotEmpty) return true;
        await t.drag(mainScroll(), const Offset(0, -400));
        await t.pump(const Duration(milliseconds: 100));
      }
      return target.evaluate().isNotEmpty;
    }

    final missing = <String>[];

    /// Switch language and VERIFY it switched: a missed toggle tap (button
    /// outside the painted viewport) silently leaves the app in the other
    /// language, and every later label probe then looks for the wrong text.
    Future<void> setLang({required bool arabic, required String tag}) async {
      for (var attempt = 0; attempt < 3 && isArabic(t) != arabic; attempt++) {
        await toTop();
        final toggle = find.ancestor(
          of: find.text(isArabic(t) ? 'English' : 'العربية'),
          matching: find.byType(OutlinedButton),
        );
        if (toggle.evaluate().isEmpty) {
          dump('language toggle missing ($tag)');
          break;
        }
        await t.ensureVisible(toggle.first);
        await t.pump(const Duration(milliseconds: 200));
        await t.tap(toggle.first);
        await settle(t);
      }
      if (isArabic(t) != arabic) {
        dump('language switch failed ($tag)');
        missing.add('lang-$tag');
      }
    }

    Future<void> setTheme({required bool dark, required String tag}) async {
      for (var attempt = 0; attempt < 3 && isDark(t) != dark; attempt++) {
        await toTop();
        // By label, never "first": on wide layouts the first IconAction is
        // a library delete button.
        final label = isArabic(t)
            ? (dark ? 'الوضع الداكن' : 'الوضع الفاتح')
            : (dark ? 'Dark mode' : 'Light mode');
        final toggle =
            find.byWidgetPredicate((w) => w is IconAction && w.label == label);
        if (toggle.evaluate().isEmpty) {
          dump('theme toggle missing ($tag)');
          break;
        }
        await t.ensureVisible(toggle.first);
        await t.pump(const Duration(milliseconds: 200));
        await t.tap(toggle.first);
        await settle(t);
      }
      if (isDark(t) != dark) {
        dump('theme switch failed ($tag)');
        missing.add('theme-$tag');
      }
    }
    for (final arabic in [true, false]) {
      for (final dark in [false, true]) {
        final tag = '${arabic ? 'ar' : 'en'}-${dark ? 'dark' : 'light'}';
        await setLang(arabic: arabic, tag: tag);
        await setTheme(dark: dark, tag: tag);

        // Home: library loaded, no question asked yet.
        await toTop();
        await shot(t, '1-home-$tag');

        // Results: ask the sample question.
        final asked = await askQuestion(
          'How does sleep affect memory consolidation?',
        );
        if (!asked) missing.add('ask-$tag');
        await t.pump(const Duration(milliseconds: 50));
        await t.pump(const Duration(milliseconds: 150));
        await shot(t, '2-loading-or-results-$tag');
        final openLabel = arabic ? 'فتح الاقتباس' : 'Open quote';
        final open = find.text(openLabel);
        final openAny = find.text(openLabel, skipOffstage: false);
        // Wait for the results and scroll them into view: a mounted but
        // unpainted button (keyboard-shrunken viewport, cache extent) is
        // offstage for finders, so a passive wait can miss it.
        var openShown = false;
        for (var i = 0; i < 30 && !openShown; i++) {
          await t.pump(const Duration(milliseconds: 300));
          if (open.evaluate().isNotEmpty) {
            openShown = true;
          } else if (openAny.evaluate().isNotEmpty) {
            await t.ensureVisible(openAny.first);
            await t.pump(const Duration(milliseconds: 300));
            openShown = open.evaluate().isNotEmpty;
          } else {
            await t.drag(mainScroll(), const Offset(0, -350));
          }
        }
        await toTop();
        await shot(t, '3-results-$tag');

        // Quote page. A missing button is recorded, not fatal, so the other
        // screens still get captured; the check below fails the test at the
        // end instead.
        if (!asked) {
          dump('sample question was not asked ($tag)');
        } else if (openShown || await scrollTo(open)) {
          // The list builds items far beyond the screen, so "exists" is not
          // "on screen". Bring the button into view before tapping it.
          await t.ensureVisible(openAny.first);
          await t.pump(const Duration(milliseconds: 300));
          await t.tap(openAny.first);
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

        // Error card: a question nothing matches. Both backends answer with
        // an apology, so wait for the error panel by its text and scroll it
        // into view before the shot. A passive wait is not enough: a mounted
        // panel outside the painted viewport (e.g. while the soft keyboard
        // shrinks the screen) is offstage for finders, so the wait scrolls
        // and uses the skipOffstage:false finder to bring it into view.
        await toTop();
        if (await askQuestion('zzzzqqqq xxxyyyy')) {
          FocusManager.instance.primaryFocus?.unfocus();
          await t.pump(const Duration(milliseconds: 300));
          final apology = find.textContaining(
            arabic ? 'نعتذر' : 'We are sorry',
          );
          final apologyAny = find.textContaining(
            arabic ? 'نعتذر' : 'We are sorry',
            skipOffstage: false,
          );
          var shown = false;
          for (var i = 0; i < 24 && !shown; i++) {
            if (apology.evaluate().isNotEmpty) {
              shown = true;
              break;
            }
            if (apologyAny.evaluate().isNotEmpty) {
              // Mounted but not painted: scroll it into the viewport.
              await t.ensureVisible(apologyAny.first);
            } else {
              await t.drag(mainScroll(), const Offset(0, -350));
            }
            await t.pump(const Duration(milliseconds: 300));
          }
          if (!shown) {
            dump('refusal error card missing ($tag)');
            missing.add('refusal-$tag');
          }
          await toTop();
          if (shown) {
            await t.ensureVisible(apologyAny.first);
            await settle(t);
          }
          await shot(t, '5-refusal-$tag');
        } else {
          missing.add('refusal-ask-$tag');
        }
      }
    }
    expect(missing, isEmpty, reason: 'screens not captured: \$missing');
  });
}
