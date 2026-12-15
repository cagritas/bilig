import 'dart:math' as math;

import 'package:flutter/material.dart';

import '../theme/bilig_themes.dart';

class BiligLogo extends StatelessWidget {
  final double size;
  final Color? accent;

  const BiligLogo({super.key, this.size = 32, this.accent});

  @override
  Widget build(BuildContext context) {
    final palette = Theme.of(context).extension<BiligPalette>();
    final color = accent ?? palette?.accent ?? const Color(0xFFE53945);
    final isLight = Theme.of(context).brightness == Brightness.light;
    return CustomPaint(
      size: Size.square(size),
      painter: _BiligLogoPainter(accent: color, isLight: isLight),
    );
  }
}

class _BiligLogoPainter extends CustomPainter {
  final Color accent;
  final bool isLight;

  const _BiligLogoPainter({required this.accent, required this.isLight});

  @override
  void paint(Canvas canvas, Size size) {
    final w = size.width;
    final h = size.height;
    final cx = w / 2;
    final cy = h / 2;

    // Rounded backdrop container
    final rect = RRect.fromRectAndRadius(
      Offset.zero & size,
      Radius.circular(w * 0.24),
    );
    canvas.drawRRect(
      rect,
      Paint()..color = isLight ? const Color(0xFF141418) : const Color(0xFF13131A),
    );
    canvas.drawRRect(
      rect,
      Paint()
        ..style = PaintingStyle.stroke
        ..strokeWidth = (w * 0.035).clamp(1.0, 2.5)
        ..color = accent.withValues(alpha: 0.45),
    );

    // Outer hexagonal ring
    final hexR = w * 0.34;
    final hexPath = Path();
    for (var i = 0; i < 6; i++) {
      final rad = (60 * i - 30) * math.pi / 180;
      final pt = Offset(cx + hexR * math.cos(rad), cy + hexR * math.sin(rad));
      if (i == 0) {
        hexPath.moveTo(pt.dx, pt.dy);
      } else {
        hexPath.lineTo(pt.dx, pt.dy);
      }
    }
    hexPath.close();
    canvas.drawPath(
      hexPath,
      Paint()
        ..style = PaintingStyle.stroke
        ..strokeWidth = (w * 0.068).clamp(1.4, 3.6)
        ..strokeJoin = StrokeJoin.round
        ..color = accent,
    );

    // Geometric B neural spine
    final r = w * 0.18;
    final top = Offset(cx - r * 0.12, cy - r * 1.08);
    final bot = Offset(cx - r * 0.12, cy + r * 1.08);
    final mid = Offset(cx - r * 0.12, cy);
    final rt = Offset(cx + r * 0.72, cy - r * 0.48);
    final rb = Offset(cx + r * 0.72, cy + r * 0.48);

    final spinePaint = Paint()
      ..style = PaintingStyle.stroke
      ..strokeWidth = (w * 0.062).clamp(1.3, 3.2)
      ..strokeCap = StrokeCap.round
      ..strokeJoin = StrokeJoin.round
      ..color = Colors.white;

    final bPath = Path()
      ..moveTo(bot.dx, bot.dy)
      ..lineTo(top.dx, top.dy)
      ..lineTo(rt.dx, rt.dy)
      ..lineTo(mid.dx, mid.dy)
      ..lineTo(rb.dx, rb.dy)
      ..lineTo(bot.dx, bot.dy);
    canvas.drawPath(bPath, spinePaint);

    // Core synaptic node
    canvas.drawCircle(
      mid,
      (w * 0.075).clamp(1.6, 4.0),
      Paint()..color = accent,
    );
  }

  @override
  bool shouldRepaint(covariant _BiligLogoPainter oldDelegate) =>
      oldDelegate.accent != accent || oldDelegate.isLight != isLight;
}
