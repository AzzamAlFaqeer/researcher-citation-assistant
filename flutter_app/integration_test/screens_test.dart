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
      await Future<void>.delayed(const Duration(milliseconds: 2500));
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
      await t.tap(find.byType(IconAction).first);
      await settle(t);
    }
  }

  Future<void> setLang(WidgetTester t, {required bool arabic}) async {
    if (isArabic(t) != arabic) {
      await t.tap(find.byType(OutlinedButton).first);
      await settle(t);
    }
  }

  testWidgets('screens in ar/en and light/dark', (t) async {
    if (screencap != 'adb') await binding.convertFlutterSurfaceToImage();
    await t.pumpWidget(CitationAssistantApp(api: ApiClient()));
    await settle(t, 5);
    await t.pump(const Duration(seconds: 2));

    final scroll = find.byType(Scrollable).first;

    for (final arabic in [true, false]) {
      for (final dark in [false, true]) {
        final tag = '${arabic ? 'ar' : 'en'}-${dark ? 'dark' : 'light'}';
        await setLang(t, arabic: arabic);
        await setTheme(t, dark: dark);

        // Home: library loaded, no question asked yet.
        await t.drag(scroll, const Offset(0, 3000));
        await shot(t, '1-home-$tag');

        // Results: ask the sample question.
        await t.enterText(
          find.byType(TextField).first,
          'How does sleep affect memory consolidation?',
        );
        await t.tap(find.byType(FilledButton).first);
        await t.pump(const Duration(milliseconds: 50));
        await t.pump(const Duration(milliseconds: 150));
        await shot(t, '2-loading-or-results-$tag');
        await t.pump(const Duration(seconds: 3));
        await t.drag(scroll, const Offset(0, 3000));
        await shot(t, '3-results-$tag');

        // Quote page.
        final open = find.byType(TextButton);
        await t.scrollUntilVisible(open.first, 300, scrollable: scroll);
        await t.tap(open.first);
        await settle(t);
        await shot(t, '4-quote-$tag');
        t.state<NavigatorState>(find.byType(Navigator).first).pop();
        await settle(t);

        // Error card: ask with an empty-result question the engine refuses.
        await t.drag(scroll, const Offset(0, 3000));
        await t.enterText(find.byType(TextField).first, 'zzzzqqqq xxxxyyyy');
        await t.tap(find.byType(FilledButton).first);
        await t.pump(const Duration(seconds: 3));
        await t.drag(scroll, const Offset(0, 3000));
        await shot(t, '5-refusal-$tag');
      }
    }
  });
}
