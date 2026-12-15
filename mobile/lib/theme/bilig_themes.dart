import 'package:flutter/material.dart';

class BiligPalette extends ThemeExtension<BiligPalette> {
  final Color bgCanvas;
  final Color bgSurface;
  final Color bgCard;
  final Color accent;
  final Color accentSecondary;
  final Color border;
  final Color textPrimary;
  final Color textMuted;

  const BiligPalette({
    required this.bgCanvas,
    required this.bgSurface,
    required this.bgCard,
    required this.accent,
    required this.accentSecondary,
    required this.border,
    required this.textPrimary,
    required this.textMuted,
  });

  @override
  BiligPalette copyWith({
    Color? bgCanvas,
    Color? bgSurface,
    Color? bgCard,
    Color? accent,
    Color? accentSecondary,
    Color? border,
    Color? textPrimary,
    Color? textMuted,
  }) {
    return BiligPalette(
      bgCanvas: bgCanvas ?? this.bgCanvas,
      bgSurface: bgSurface ?? this.bgSurface,
      bgCard: bgCard ?? this.bgCard,
      accent: accent ?? this.accent,
      accentSecondary: accentSecondary ?? this.accentSecondary,
      border: border ?? this.border,
      textPrimary: textPrimary ?? this.textPrimary,
      textMuted: textMuted ?? this.textMuted,
    );
  }

  @override
  BiligPalette lerp(ThemeExtension<BiligPalette>? other, double t) {
    if (other is! BiligPalette) return this;
    return BiligPalette(
      bgCanvas: Color.lerp(bgCanvas, other.bgCanvas, t)!,
      bgSurface: Color.lerp(bgSurface, other.bgSurface, t)!,
      bgCard: Color.lerp(bgCard, other.bgCard, t)!,
      accent: Color.lerp(accent, other.accent, t)!,
      accentSecondary: Color.lerp(accentSecondary, other.accentSecondary, t)!,
      border: Color.lerp(border, other.border, t)!,
      textPrimary: Color.lerp(textPrimary, other.textPrimary, t)!,
      textMuted: Color.lerp(textMuted, other.textMuted, t)!,
    );
  }
}

class BiligThemes {
  static const List<String> allIds = [
    'stark-crimson',
    'cyber-cyan',
    'emerald-matrix',
    'amber-gold',
    'clean-light',
  ];

  static String labelFor(String id) {
    switch (id) {
      case 'cyber-cyan':
        return 'Cyber Cyan';
      case 'emerald-matrix':
        return 'Emerald Matrix';
      case 'amber-gold':
        return 'Amber Gold';
      case 'clean-light':
        return 'Clean Light';
      default:
        return 'Stark Crimson';
    }
  }

  static ThemeData build(String themeId) {
    final bool isLight = themeId == 'clean-light';
    final BiligPalette palette = switch (themeId) {
      'cyber-cyan' => const BiligPalette(
          bgCanvas: Color(0xFF060B14),
          bgSurface: Color(0xFF0B1322),
          bgCard: Color(0xFF101B2E),
          accent: Color(0xFF22D3EE),
          accentSecondary: Color(0xFF818CF8),
          border: Color(0x1EFFFFFF),
          textPrimary: Color(0xFFEDF2F7),
          textMuted: Color(0xFF8FA4C0),
        ),
      'emerald-matrix' => const BiligPalette(
          bgCanvas: Color(0xFF050E0B),
          bgSurface: Color(0xFF0A1712),
          bgCard: Color(0xFF0F221A),
          accent: Color(0xFF10B981),
          accentSecondary: Color(0xFF34D399),
          border: Color(0x1EFFFFFF),
          textPrimary: Color(0xFFECFDF5),
          textMuted: Color(0xFF89B09E),
        ),
      'amber-gold' => const BiligPalette(
          bgCanvas: Color(0xFF0E0A05),
          bgSurface: Color(0xFF18110A),
          bgCard: Color(0xFF22180E),
          accent: Color(0xFFF59E0B),
          accentSecondary: Color(0xFFFB7185),
          border: Color(0x1EFFFFFF),
          textPrimary: Color(0xFFFFFBEB),
          textMuted: Color(0xFFBBA489),
        ),
      'clean-light' => const BiligPalette(
          bgCanvas: Color(0xFFF4F6FA),
          bgSurface: Color(0xFFFFFFFF),
          bgCard: Color(0xFFF8FAFC),
          accent: Color(0xFFD62839),
          accentSecondary: Color(0xFF0284C7),
          border: Color(0x1A0F172A),
          textPrimary: Color(0xFF0F172A),
          textMuted: Color(0xFF64748B),
        ),
      _ => const BiligPalette(
          bgCanvas: Color(0xFF07090F),
          bgSurface: Color(0xFF0C101B),
          bgCard: Color(0xFF121827),
          accent: Color(0xFFE63946),
          accentSecondary: Color(0xFF22D3EE),
          border: Color(0x1AFFFFFF),
          textPrimary: Color(0xFFEDF2F7),
          textMuted: Color(0xFF8B9BB4),
        ),
    };

    final brightness = isLight ? Brightness.light : Brightness.dark;
    return ThemeData(
      useMaterial3: true,
      brightness: brightness,
      scaffoldBackgroundColor: palette.bgCanvas,
      colorScheme: ColorScheme.fromSeed(
        seedColor: palette.accent,
        brightness: brightness,
        primary: palette.accent,
        secondary: palette.accentSecondary,
        surface: palette.bgSurface,
      ),
      cardTheme: CardThemeData(
        color: palette.bgCard,
        elevation: 0,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(16),
          side: BorderSide(color: palette.border),
        ),
      ),
      inputDecorationTheme: InputDecorationTheme(
        filled: true,
        fillColor: palette.bgCard,
        border: OutlineInputBorder(
          borderRadius: BorderRadius.circular(14),
          borderSide: BorderSide(color: palette.border),
        ),
        enabledBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(14),
          borderSide: BorderSide(color: palette.border),
        ),
        focusedBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(14),
          borderSide: BorderSide(color: palette.accent, width: 1.4),
        ),
      ),
      extensions: [palette],
    );
  }
}
