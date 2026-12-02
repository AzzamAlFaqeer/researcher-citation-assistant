import 'package:material_ui/material_ui.dart';

import 'icons.dart';
import 'motion.dart';
import 'tokens.dart';

/// App mark: a teal tile holding an open book and a gold quotation mark.
class BrandMark extends StatelessWidget {
  final double size;
  const BrandMark({super.key, this.size = 44});

  @override
  Widget build(BuildContext context) {
    final t = IdTokens.of(context);
    return ExcludeSemantics(
      child: SizedBox(
        width: size,
        height: size,
        child: CustomPaint(
          painter: _MarkPainter(t.primary, t.gold, t.onPrimary),
        ),
      ),
    );
  }
}

class _MarkPainter extends CustomPainter {
  final Color tile, gold, paper;
  _MarkPainter(this.tile, this.gold, this.paper);

  @override
  void paint(Canvas canvas, Size size) {
    final s = size.width / 48;
    canvas.scale(s);
    final rect = RRect.fromLTRBR(0, 0, 48, 48, const Radius.circular(13));
    canvas.drawRRect(
      rect,
      Paint()
        ..shader = LinearGradient(
          begin: Alignment.topLeft,
          end: Alignment.bottomRight,
          colors: [tile, Color.lerp(tile, const Color(0xFF000000), 0.35)!],
        ).createShader(const Rect.fromLTWH(0, 0, 48, 48)),
    );
    final page = Paint()..color = paper.withValues(alpha: 0.95);
    // Open book: two pages meeting at a spine.
    final left = Path()
      ..moveTo(24, 36)
      ..lineTo(24, 20)
      ..quadraticBezierTo(18, 16.5, 9, 18)
      ..lineTo(9, 33.5)
      ..quadraticBezierTo(18, 32, 24, 36)
      ..close();
    final right = Path()
      ..moveTo(24, 36)
      ..lineTo(24, 20)
      ..quadraticBezierTo(30, 16.5, 39, 18)
      ..lineTo(39, 33.5)
      ..quadraticBezierTo(30, 32, 24, 36)
      ..close();
    canvas.drawPath(left, page);
    canvas.drawPath(right, page..color = paper.withValues(alpha: 0.78));
    // Gold quotation mark rising above the spine.
    final g = Paint()..color = gold;
    for (final dx in [0.0, 8.0]) {
      final q = Path()
        ..moveTo(14.5 + dx, 14.5)
        ..quadraticBezierTo(14.5 + dx, 9, 19.2 + dx, 8)
        ..lineTo(19.7 + dx, 9.6)
        ..quadraticBezierTo(17 + dx, 10.4, 17.2 + dx, 12.2)
        ..lineTo(19.7 + dx, 12.2)
        ..lineTo(19.7 + dx, 16.5)
        ..lineTo(14.5 + dx, 16.5)
        ..close();
      canvas.drawPath(q, g);
    }
  }

  @override
  bool shouldRepaint(_MarkPainter old) =>
      old.tile != tile || old.gold != gold || old.paper != paper;
}

/// A bordered surface used for every card and panel.
class Panel extends StatelessWidget {
  final Widget child;
  final EdgeInsetsGeometry padding;
  final Color? color;
  final Color? borderColor;
  final BorderRadius? radius;
  final bool accentStart;
  final Color? accent;
  final VoidCallback? onTap;

  const Panel({
    super.key,
    required this.child,
    this.padding = const EdgeInsets.all(16),
    this.color,
    this.borderColor,
    this.radius,
    this.accentStart = false,
    this.accent,
    this.onTap,
  });

  @override
  Widget build(BuildContext context) {
    final t = IdTokens.of(context);
    final r = radius ?? BorderRadius.circular(IdMetrics.radius);
    final dark = Theme.of(context).brightness == Brightness.dark;
    Widget body = Padding(padding: padding, child: child);
    if (accentStart) {
      body = Stack(
        children: [
          Padding(padding: padding, child: child),
          PositionedDirectional(
            start: 0,
            top: 14,
            bottom: 14,
            child: Container(
              width: 3.5,
              decoration: BoxDecoration(
                color: accent ?? t.gold,
                borderRadius: const BorderRadiusDirectional.horizontal(
                  end: Radius.circular(4),
                ),
              ),
            ),
          ),
        ],
      );
    }
    return Container(
      decoration: BoxDecoration(
        color: color ?? t.panelRaised,
        borderRadius: r,
        border: Border.all(color: borderColor ?? t.line),
        boxShadow: dark
            ? null
            : [
                BoxShadow(
                  color: const Color(0xFF3B2F12).withValues(alpha: 0.06),
                  blurRadius: 18,
                  offset: const Offset(0, 6),
                ),
              ],
      ),
      child: Material(
        type: MaterialType.transparency,
        borderRadius: r,
        clipBehavior: Clip.antiAlias,
        child: onTap == null
            ? body
            : InkWell(onTap: onTap, borderRadius: r, child: body),
      ),
    );
  }
}

/// Small rounded label (page number, OCR flag, "machine" tag).
class Pill extends StatelessWidget {
  final String text;
  final Color background;
  final Color foreground;
  final IdIcon? icon;
  const Pill({
    super.key,
    required this.text,
    required this.background,
    required this.foreground,
    this.icon,
  });

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 4),
      decoration: BoxDecoration(
        color: background,
        borderRadius: BorderRadius.circular(20),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          if (icon != null) ...[
            IdIconView(icon!, size: 14, color: foreground, stroke: 1.8),
            const SizedBox(width: 4),
          ],
          Flexible(
            child: Text(
              text,
              style: TextStyle(
                fontSize: 12,
                fontWeight: FontWeight.w700,
                color: foreground,
              ),
            ),
          ),
        ],
      ),
    );
  }
}

/// Round icon button with a tooltip and a proper accessible name.
class IconAction extends StatelessWidget {
  final IdIcon icon;
  final String label;
  final VoidCallback? onPressed;
  final Color? color;
  final double size;
  const IconAction({
    super.key,
    required this.icon,
    required this.label,
    required this.onPressed,
    this.color,
    this.size = 20,
  });

  @override
  Widget build(BuildContext context) {
    final t = IdTokens.of(context);
    return Tooltip(
      message: label,
      excludeFromSemantics: true,
      child: Semantics(
        button: true,
        label: label,
        enabled: onPressed != null,
        child: ExcludeSemantics(
          child: InkResponse(
            onTap: onPressed,
            radius: 24,
            child: Container(
              width: IdMetrics.touchTarget,
              height: IdMetrics.touchTarget,
              alignment: Alignment.center,
              child: IdIconView(
                icon,
                size: size,
                color: onPressed == null
                    ? t.inkMuted.withValues(alpha: 0.4)
                    : (color ?? t.inkMuted),
              ),
            ),
          ),
        ),
      ),
    );
  }
}

/// Section title with an icon and an optional trailing widget.
class SectionTitle extends StatelessWidget {
  final IdIcon icon;
  final String title;
  final Widget? trailing;
  final Color? color;
  const SectionTitle({
    super.key,
    required this.icon,
    required this.title,
    this.trailing,
    this.color,
  });

  @override
  Widget build(BuildContext context) {
    final t = IdTokens.of(context);
    final theme = Theme.of(context);
    return Row(
      children: [
        IdIconView(icon, size: 20, color: color ?? t.primary),
        const SizedBox(width: 12),
        Expanded(child: Text(title, style: theme.textTheme.titleMedium)),
        ?trailing,
      ],
    );
  }
}

/// Upload progress: gradient fill that animates between page updates.
class IdProgressBar extends StatelessWidget {
  final double? value; // null = indeterminate
  const IdProgressBar({super.key, this.value});

  @override
  Widget build(BuildContext context) {
    final t = IdTokens.of(context);
    final reduce = reducedMotion(context);
    return ClipRRect(
      borderRadius: BorderRadius.circular(6),
      child: SizedBox(
        height: 8,
        child: value == null
            ? Pulse(child: Container(color: t.primary.withValues(alpha: 0.5)))
            : Stack(
                children: [
                  Container(color: t.line),
                  TweenAnimationBuilder<double>(
                    tween: Tween(begin: 0, end: value!.clamp(0, 1)),
                    duration: reduce ? Duration.zero : IdMetrics.base,
                    curve: IdMetrics.curve,
                    builder: (context, v, _) => FractionallySizedBox(
                      alignment: AlignmentDirectional.centerStart,
                      widthFactor: v,
                      child: Container(
                        decoration: BoxDecoration(
                          gradient: LinearGradient(colors: [t.primary, t.gold]),
                        ),
                      ),
                    ),
                  ),
                ],
              ),
      ),
    );
  }
}

/// Empty-state illustration: a stack of pages with a highlighted line.
class PagesIllustration extends StatelessWidget {
  final double size;
  const PagesIllustration({super.key, this.size = 150});

  @override
  Widget build(BuildContext context) {
    final t = IdTokens.of(context);
    return ExcludeSemantics(
      child: SizedBox(
        width: size,
        height: size,
        child: CustomPaint(painter: _PagesPainter(t)),
      ),
    );
  }
}

class _PagesPainter extends CustomPainter {
  final IdTokens t;
  _PagesPainter(this.t);

  @override
  void paint(Canvas canvas, Size size) {
    canvas.scale(size.width / 150);
    final halo = Paint()..color = t.goldSoft;
    canvas.drawCircle(const Offset(75, 75), 68, halo);
    void sheet(double dx, double dy, double angle, Color fill) {
      canvas.save();
      canvas.translate(75 + dx, 78 + dy);
      canvas.rotate(angle);
      final r = RRect.fromLTRBR(-34, -46, 34, 46, const Radius.circular(7));
      canvas.drawRRect(
        r.shift(const Offset(0, 3)),
        Paint()..color = const Color(0xFF000000).withValues(alpha: 0.08),
      );
      canvas.drawRRect(r, Paint()..color = fill);
      canvas.drawRRect(
        r,
        Paint()
          ..color = t.line
          ..style = PaintingStyle.stroke
          ..strokeWidth = 1.5,
      );
      canvas.restore();
    }

    sheet(-18, 4, -0.16, t.panel);
    sheet(16, 2, 0.12, t.panel);
    sheet(0, 0, 0, t.panelRaised);
    final ink = Paint()
      ..color = t.inkMuted.withValues(alpha: 0.35)
      ..strokeWidth = 3.2
      ..strokeCap = StrokeCap.round;
    for (final y in [48.0, 78.0, 90.0, 102.0]) {
      canvas.drawLine(Offset(52, y), Offset(98 - (y == 102 ? 20 : 0), y), ink);
    }
    // The highlighted, quotable line.
    canvas.drawRRect(
      RRect.fromLTRBR(48, 59, 102, 71, const Radius.circular(4)),
      Paint()..color = t.gold.withValues(alpha: 0.35),
    );
    canvas.drawLine(
      const Offset(52, 65),
      const Offset(96, 65),
      Paint()
        ..color = t.gold
        ..strokeWidth = 3.2
        ..strokeCap = StrokeCap.round,
    );
    canvas.drawCircle(const Offset(104, 44), 9, Paint()..color = t.primary);
    final tick = Path()
      ..moveTo(100, 44)
      ..lineTo(103, 47)
      ..lineTo(108.5, 40.5);
    canvas.drawPath(
      tick,
      Paint()
        ..color = t.onPrimary
        ..style = PaintingStyle.stroke
        ..strokeWidth = 2.2
        ..strokeCap = StrokeCap.round
        ..strokeJoin = StrokeJoin.round,
    );
  }

  @override
  bool shouldRepaint(_PagesPainter old) => old.t != t;
}
