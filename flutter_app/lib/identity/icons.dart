import 'dart:math' as math;

import 'package:material_ui/material_ui.dart';

/// Custom line icons drawn on a 24x24 grid. They replace the stock Material
/// icons so the product has its own recognisable shapes.
enum IdIcon {
  upload,
  search,
  quote,
  page,
  reference,
  machine,
  copy,
  check,
  close,
  warning,
  library,
  sun,
  moon,
  back,
  scan,
  trash,
}

class IdIconView extends StatelessWidget {
  final IdIcon icon;
  final double size;
  final Color? color;
  final double stroke;

  const IdIconView(
    this.icon, {
    super.key,
    this.size = 22,
    this.color,
    this.stroke = 1.7,
  });

  @override
  Widget build(BuildContext context) {
    final c = color ?? IconTheme.of(context).color ?? const Color(0xFF000000);
    final dir = Directionality.of(context);
    Widget painted = CustomPaint(
      size: Size.square(size),
      painter: _IconPainter(icon, c, stroke),
    );
    // Directional icons flip in right-to-left layouts.
    if (icon == IdIcon.back && dir == TextDirection.rtl) {
      painted = Transform.scale(scaleX: -1, child: painted);
    }
    return SizedBox(width: size, height: size, child: painted);
  }
}

class _IconPainter extends CustomPainter {
  final IdIcon icon;
  final Color color;
  final double stroke;
  _IconPainter(this.icon, this.color, this.stroke);

  @override
  void paint(Canvas canvas, Size size) {
    final s = size.width / 24;
    canvas.scale(s);
    final line = Paint()
      ..color = color
      ..style = PaintingStyle.stroke
      ..strokeWidth = stroke
      ..strokeCap = StrokeCap.round
      ..strokeJoin = StrokeJoin.round;
    final fill = Paint()
      ..color = color
      ..style = PaintingStyle.fill;
    Path p() => Path();
    RRect rr(double l, double t, double r, double b, double rad) =>
        RRect.fromLTRBR(l, t, r, b, Radius.circular(rad));

    switch (icon) {
      case IdIcon.upload:
        canvas.drawPath(
          p()
            ..moveTo(14, 3)
            ..lineTo(7, 3)
            ..quadraticBezierTo(5, 3, 5, 5)
            ..lineTo(5, 19)
            ..quadraticBezierTo(5, 21, 7, 21)
            ..lineTo(17, 21)
            ..quadraticBezierTo(19, 21, 19, 19)
            ..lineTo(19, 8)
            ..close(),
          line,
        );
        canvas.drawPath(
          p()
            ..moveTo(14, 3)
            ..lineTo(14, 7)
            ..quadraticBezierTo(14, 8, 15, 8)
            ..lineTo(19, 8),
          line,
        );
        canvas.drawPath(
          p()
            ..moveTo(12, 17)
            ..lineTo(12, 11)
            ..moveTo(9.3, 13.4)
            ..lineTo(12, 10.8)
            ..lineTo(14.7, 13.4),
          line,
        );
        break;
      case IdIcon.search:
        canvas.drawCircle(const Offset(10.5, 10.5), 6.2, line);
        canvas.drawLine(const Offset(15.2, 15.2), const Offset(20, 20), line);
        canvas.drawLine(const Offset(8, 10.5), const Offset(13, 10.5), line);
        break;
      case IdIcon.quote:
        for (final dx in [0.0, 8.5]) {
          canvas.drawPath(
            p()
              ..moveTo(3.5 + dx, 17.5)
              ..lineTo(3.5 + dx, 11.5)
              ..quadraticBezierTo(3.5 + dx, 6.5, 8 + dx, 5.5)
              ..moveTo(3.5 + dx, 12.5)
              ..lineTo(8 + dx, 12.5)
              ..lineTo(8 + dx, 17.5)
              ..lineTo(3.5 + dx, 17.5),
            line,
          );
        }
        break;
      case IdIcon.page:
        canvas.drawRRect(rr(5, 3, 19, 21, 2.5), line);
        canvas.drawLine(const Offset(8.5, 8), const Offset(15.5, 8), line);
        canvas.drawLine(
          const Offset(8.5, 11.5),
          const Offset(15.5, 11.5),
          line,
        );
        canvas.drawPath(
          p()
            ..moveTo(8.5, 21)
            ..lineTo(8.5, 15)
            ..lineTo(10.5, 16.6)
            ..lineTo(12.5, 15)
            ..lineTo(12.5, 21),
          fill,
        );
        break;
      case IdIcon.reference:
        canvas.drawLine(const Offset(4, 6), const Offset(20, 6), line);
        canvas.drawLine(const Offset(9, 11), const Offset(20, 11), line);
        canvas.drawLine(const Offset(4, 16), const Offset(20, 16), line);
        canvas.drawLine(const Offset(9, 21), const Offset(17, 21), line);
        canvas.drawLine(const Offset(4, 11), const Offset(5.5, 11), line);
        break;
      case IdIcon.machine:
        canvas.drawPath(
          p()
            ..moveTo(10, 3)
            ..quadraticBezierTo(10.6, 9.4, 17, 10)
            ..quadraticBezierTo(10.6, 10.6, 10, 17)
            ..quadraticBezierTo(9.4, 10.6, 3, 10)
            ..quadraticBezierTo(9.4, 9.4, 10, 3)
            ..close(),
          line,
        );
        canvas.drawPath(
          p()
            ..moveTo(18, 14.5)
            ..quadraticBezierTo(18.3, 17.7, 21.5, 18)
            ..quadraticBezierTo(18.3, 18.3, 18, 21.5)
            ..quadraticBezierTo(17.7, 18.3, 14.5, 18)
            ..quadraticBezierTo(17.7, 17.7, 18, 14.5)
            ..close(),
          fill,
        );
        break;
      case IdIcon.copy:
        canvas.drawRRect(rr(8.5, 8.5, 20, 20, 2.5), line);
        canvas.drawPath(
          p()
            ..moveTo(15.5, 8.5)
            ..lineTo(15.5, 6)
            ..quadraticBezierTo(15.5, 4, 13.5, 4)
            ..lineTo(6, 4)
            ..quadraticBezierTo(4, 4, 4, 6)
            ..lineTo(4, 13.5)
            ..quadraticBezierTo(4, 15.5, 6, 15.5)
            ..lineTo(8.5, 15.5),
          line,
        );
        break;
      case IdIcon.check:
        canvas.drawPath(
          p()
            ..moveTo(5, 12.5)
            ..lineTo(10, 17.5)
            ..lineTo(19, 7),
          line,
        );
        break;
      case IdIcon.close:
        canvas.drawLine(const Offset(6, 6), const Offset(18, 18), line);
        canvas.drawLine(const Offset(18, 6), const Offset(6, 18), line);
        break;
      case IdIcon.warning:
        canvas.drawPath(
          p()
            ..moveTo(12, 4)
            ..lineTo(21, 19.5)
            ..lineTo(3, 19.5)
            ..close(),
          line,
        );
        canvas.drawLine(const Offset(12, 10), const Offset(12, 14.5), line);
        canvas.drawCircle(const Offset(12, 17), 0.4, line);
        break;
      case IdIcon.library:
        canvas.drawRRect(rr(4, 4, 8.5, 20, 1.2), line);
        canvas.drawRRect(rr(10, 4, 14.5, 20, 1.2), line);
        canvas.drawPath(
          p()
            ..moveTo(16.2, 6.2)
            ..lineTo(19.8, 5.2)
            ..lineTo(21, 18.3)
            ..lineTo(17.2, 19.5)
            ..close(),
          line,
        );
        break;
      case IdIcon.sun:
        canvas.drawCircle(const Offset(12, 12), 4, line);
        for (var i = 0; i < 8; i++) {
          final a = i * 0.785398;
          final dx = 7.3 * _cos(a), dy = 7.3 * _sin(a);
          final ex = 9.4 * _cos(a), ey = 9.4 * _sin(a);
          canvas.drawLine(
            Offset(12 + dx, 12 + dy),
            Offset(12 + ex, 12 + ey),
            line,
          );
        }
        break;
      case IdIcon.moon:
        canvas.drawPath(
          p()
            ..moveTo(19.5, 14.5)
            ..quadraticBezierTo(11.5, 18.5, 8, 11)
            ..quadraticBezierTo(6.5, 7.5, 9, 4)
            ..quadraticBezierTo(3, 5.5, 3.5, 12.5)
            ..quadraticBezierTo(4.5, 20, 12, 20.5)
            ..quadraticBezierTo(17.5, 20.5, 19.5, 14.5)
            ..close(),
          line,
        );
        break;
      case IdIcon.back:
        canvas.drawPath(
          p()
            ..moveTo(19, 12)
            ..lineTo(5, 12)
            ..moveTo(11, 6)
            ..lineTo(5, 12)
            ..lineTo(11, 18),
          line,
        );
        break;
      case IdIcon.scan:
        for (final m in [
          [4.0, 8.0, 4.0, 4.0, 8.0, 4.0],
          [16.0, 4.0, 20.0, 4.0, 20.0, 8.0],
          [4.0, 16.0, 4.0, 20.0, 8.0, 20.0],
          [20.0, 16.0, 20.0, 20.0, 16.0, 20.0],
        ]) {
          canvas.drawPath(
            p()
              ..moveTo(m[0], m[1])
              ..lineTo(m[2], m[3])
              ..lineTo(m[4], m[5]),
            line,
          );
        }
        canvas.drawLine(const Offset(7.5, 12), const Offset(16.5, 12), line);
        break;
      case IdIcon.trash:
        canvas.drawLine(const Offset(4.5, 7), const Offset(19.5, 7), line);
        canvas.drawPath(
          p()
            ..moveTo(9, 7)
            ..lineTo(9, 4.5)
            ..lineTo(15, 4.5)
            ..lineTo(15, 7)
            ..moveTo(6.5, 7)
            ..lineTo(7.5, 19.5)
            ..quadraticBezierTo(7.6, 20.5, 8.6, 20.5)
            ..lineTo(15.4, 20.5)
            ..quadraticBezierTo(16.4, 20.5, 16.5, 19.5)
            ..lineTo(17.5, 7),
          line,
        );
        break;
    }
  }

  static double _cos(double a) => math.cos(a);
  static double _sin(double a) => math.sin(a);

  @override
  bool shouldRepaint(_IconPainter old) =>
      old.icon != icon || old.color != color || old.stroke != stroke;
}
