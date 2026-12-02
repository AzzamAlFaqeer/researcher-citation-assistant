import 'package:material_ui/material_ui.dart';

/// Design tokens for the "Ink and Manuscript" identity: deep teal ink,
/// warm gold accent, parchment (light) or night ink (dark) surfaces.
///
/// This folder (lib/identity) does not import anything from the app, so it
/// can be copied or published as a package and reused by other products.
@immutable
class IdTokens extends ThemeExtension<IdTokens> {
  final Color canvas;
  final Color panel;
  final Color panelRaised;
  final Color line;
  final Color ink;
  final Color inkMuted;
  final Color primary;
  final Color onPrimary;
  final Color gold;
  final Color goldSoft;
  final Color machine;
  final Color machineSoft;
  final Color danger;
  final Color dangerSoft;

  const IdTokens({
    required this.canvas,
    required this.panel,
    required this.panelRaised,
    required this.line,
    required this.ink,
    required this.inkMuted,
    required this.primary,
    required this.onPrimary,
    required this.gold,
    required this.goldSoft,
    required this.machine,
    required this.machineSoft,
    required this.danger,
    required this.dangerSoft,
  });

  static const light = IdTokens(
    canvas: Color(0xFFF5F0E6),
    panel: Color(0xFFFBF8F1),
    panelRaised: Color(0xFFFFFFFF),
    line: Color(0xFFE2D8C3),
    ink: Color(0xFF14212B),
    inkMuted: Color(0xFF5E675F),
    primary: Color(0xFF0E5A4F),
    onPrimary: Color(0xFFFFFFFF),
    gold: Color(0xFFB07F1E),
    goldSoft: Color(0xFFF3E7C8),
    machine: Color(0xFF3B4F8F),
    machineSoft: Color(0xFFE6EAF6),
    danger: Color(0xFF9B2C2C),
    dangerSoft: Color(0xFFF6E1DD),
  );

  static const dark = IdTokens(
    canvas: Color(0xFF0C1317),
    panel: Color(0xFF131E24),
    panelRaised: Color(0xFF192830),
    line: Color(0xFF26373F),
    ink: Color(0xFFEAE4D6),
    inkMuted: Color(0xFF9AA79F),
    primary: Color(0xFF44BBA2),
    onPrimary: Color(0xFF06231D),
    gold: Color(0xFFDDA843),
    goldSoft: Color(0xFF2E2713),
    machine: Color(0xFF9DB0F0),
    machineSoft: Color(0xFF1C2542),
    danger: Color(0xFFF0A59B),
    dangerSoft: Color(0xFF3A1D1B),
  );

  static IdTokens of(BuildContext context) =>
      Theme.of(context).extension<IdTokens>() ?? light;

  @override
  IdTokens copyWith({Color? canvas}) => IdTokens(
    canvas: canvas ?? this.canvas,
    panel: panel,
    panelRaised: panelRaised,
    line: line,
    ink: ink,
    inkMuted: inkMuted,
    primary: primary,
    onPrimary: onPrimary,
    gold: gold,
    goldSoft: goldSoft,
    machine: machine,
    machineSoft: machineSoft,
    danger: danger,
    dangerSoft: dangerSoft,
  );

  @override
  IdTokens lerp(ThemeExtension<IdTokens>? other, double t) {
    if (other is! IdTokens) return this;
    Color l(Color a, Color b) => Color.lerp(a, b, t)!;
    return IdTokens(
      canvas: l(canvas, other.canvas),
      panel: l(panel, other.panel),
      panelRaised: l(panelRaised, other.panelRaised),
      line: l(line, other.line),
      ink: l(ink, other.ink),
      inkMuted: l(inkMuted, other.inkMuted),
      primary: l(primary, other.primary),
      onPrimary: l(onPrimary, other.onPrimary),
      gold: l(gold, other.gold),
      goldSoft: l(goldSoft, other.goldSoft),
      machine: l(machine, other.machine),
      machineSoft: l(machineSoft, other.machineSoft),
      danger: l(danger, other.danger),
      dangerSoft: l(dangerSoft, other.dangerSoft),
    );
  }
}

/// Spacing, radii and durations shared by every screen.
class IdMetrics {
  /// One spacing scale: 4, 8, 12, 16, 24, 32. Use these and nothing else.
  static const double s1 = 4, s2 = 8, s3 = 12, s4 = 16, s5 = 24, s6 = 32;

  /// Minimum size of anything the user taps.
  static const double touchTarget = 48;

  /// Layout classes by window width: compact phones (under 600), medium
  /// tablets in portrait (600 to 899), expanded tablets in landscape and
  /// small desktops (900 to 1199), large desktops (1200 and up).
  static const double mediumBreakpoint = 600;
  static const double largeBreakpoint = 1200;
  static const double narrowHeaderWidth = 440;

  static double sidebarWidth(double w) => w >= largeBreakpoint ? 340 : 296;
  static double pagePadding(double w) => w < 400
      ? s4
      : (w < mediumBreakpoint ? s5 : (w < wideBreakpoint ? 32 : 40));

  static const double radius = 14;
  static const double radiusSmall = 9;
  static const double gap = 16;
  static const double gapSmall = 8;
  static const double gapLarge = 28;
  static const double maxContentWidth = 860;
  static const double wideBreakpoint = 900;
  static const Duration quick = Duration(milliseconds: 180);
  static const Duration base = Duration(milliseconds: 320);
  static const Duration slow = Duration(milliseconds: 520);
  static const Curve curve = Curves.easeOutCubic;
}
