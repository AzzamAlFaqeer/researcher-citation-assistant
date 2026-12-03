import 'package:material_ui/material_ui.dart';

import 'motion.dart';
import 'tokens.dart';

/// Builds the full Material theme from the identity tokens.
ThemeData buildIdentityTheme(Brightness brightness) {
  final t = brightness == Brightness.dark ? IdTokens.dark : IdTokens.light;
  final scheme = ColorScheme(
    brightness: brightness,
    primary: t.primary,
    onPrimary: t.onPrimary,
    secondary: t.gold,
    onSecondary: brightness == Brightness.dark
        ? const Color(0xFF241B05)
        : const Color(0xFFFFFFFF),
    error: t.danger,
    onError: t.panel,
    surface: t.panel,
    onSurface: t.ink,
    errorContainer: t.dangerSoft,
    onErrorContainer: t.danger,
    surfaceContainerHighest: t.panelRaised,
    outline: t.line,
  );
  final base = ThemeData(brightness: brightness, useMaterial3: true);
  const serif = 'Tajawal';
  TextStyle ts(double size, FontWeight w, {String? family, double? h}) =>
      TextStyle(
        fontSize: size,
        fontWeight: w,
        color: t.ink,
        fontFamily: family,
        height: h,
      );

  return base.copyWith(
    colorScheme: scheme,
    scaffoldBackgroundColor: t.canvas,
    canvasColor: t.canvas,
    extensions: [t],
    dividerColor: t.line,
    textTheme: base.textTheme.copyWith(
      headlineMedium: ts(30, FontWeight.w700, family: serif, h: 1.3),
      titleLarge: ts(22, FontWeight.w700, family: serif, h: 1.3),
      titleMedium: ts(17, FontWeight.w700, h: 1.4),
      bodyLarge: ts(16, FontWeight.w400, h: 1.6),
      bodyMedium: ts(14.5, FontWeight.w400, h: 1.55),
      bodySmall: TextStyle(fontSize: 12.5, color: t.inkMuted, height: 1.5),
      labelLarge: ts(15, FontWeight.w700),
    ),
    pageTransitionsTheme: const PageTransitionsTheme(
      builders: {
        TargetPlatform.android: IdPageTransitions(),
        TargetPlatform.iOS: IdPageTransitions(),
        TargetPlatform.linux: IdPageTransitions(),
        TargetPlatform.macOS: IdPageTransitions(),
        TargetPlatform.windows: IdPageTransitions(),
        TargetPlatform.fuchsia: IdPageTransitions(),
      },
    ),
    filledButtonTheme: FilledButtonThemeData(
      style: FilledButton.styleFrom(
        backgroundColor: t.primary,
        foregroundColor: t.onPrimary,
        minimumSize: const Size(48, 50),
        padding: const EdgeInsets.symmetric(horizontal: 22),
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(IdMetrics.radius),
        ),
        textStyle: const TextStyle(fontSize: 15, fontWeight: FontWeight.w700),
      ),
    ),
    outlinedButtonTheme: OutlinedButtonThemeData(
      style: OutlinedButton.styleFrom(
        foregroundColor: t.ink,
        minimumSize: const Size(48, 44),
        side: BorderSide(color: t.line),
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(IdMetrics.radius),
        ),
      ),
    ),
    inputDecorationTheme: InputDecorationTheme(
      filled: true,
      fillColor: t.panelRaised,
      contentPadding: const EdgeInsets.symmetric(horizontal: 18, vertical: 16),
      labelStyle: TextStyle(color: t.inkMuted),
      hintStyle: TextStyle(color: t.inkMuted.withValues(alpha: 0.7)),
      border: OutlineInputBorder(
        borderRadius: BorderRadius.circular(IdMetrics.radius),
        borderSide: BorderSide(color: t.line),
      ),
      enabledBorder: OutlineInputBorder(
        borderRadius: BorderRadius.circular(IdMetrics.radius),
        borderSide: BorderSide(color: t.line),
      ),
      focusedBorder: OutlineInputBorder(
        borderRadius: BorderRadius.circular(IdMetrics.radius),
        borderSide: BorderSide(color: t.primary, width: 2),
      ),
    ),
    tooltipTheme: TooltipThemeData(
      decoration: BoxDecoration(
        color: t.ink,
        borderRadius: BorderRadius.circular(8),
      ),
      textStyle: TextStyle(color: t.canvas, fontSize: 12),
    ),
    snackBarTheme: SnackBarThemeData(
      backgroundColor: t.ink,
      contentTextStyle: TextStyle(color: t.canvas),
      behavior: SnackBarBehavior.floating,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(IdMetrics.radiusSmall),
      ),
    ),
  );
}
