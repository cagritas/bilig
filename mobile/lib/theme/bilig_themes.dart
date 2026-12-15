import 'package:flutter/material.dart';

class BiligPalette extends ThemeExtension<BiligPalette> {
  final Color bgCanvas;
  final Color bgSurface;
  final Color bgCard;
  final Color userBubble;
  final Color accent;
  final Color accentSecondary;
  final Color border;
  final Color textPrimary;
  final Color textMuted;

  const BiligPalette({
    required this.bgCanvas,
    required this.bgSurface,
    required this.bgCard,
    required this.userBubble,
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
    Color? userBubble,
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
      userBubble: userBubble ?? this.userBubble,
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
      userBubble: Color.lerp(userBubble, other.userBubble, t)!,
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
        return 'Emerald';
      case 'amber-gold':
        return 'Amber';
      case 'clean-light':
        return 'Clean Light';
      default:
        return 'Obsidian Crimson';
    }
  }

  static Color swatchFor(String id) {
    switch (id) {
      case 'cyber-cyan':
        return const Color(0xFF06B6D4);
      case 'emerald-matrix':
        return const Color(0xFF10B981);
      case 'amber-gold':
        return const Color(0xFFF59E0B);
      case 'clean-light':
        return const Color(0xFFDC2626);
      default:
        return const Color(0xFFE53945);
    }
  }

  static BiligPalette paletteFor(String themeId) {
    return switch (themeId) {
      'cyber-cyan' => const BiligPalette(
          bgCanvas: Color(0xFF090B10),
          bgSurface: Color(0xFF0E1118),
          bgCard: Color(0xFF151923),
          userBubble: Color(0xFF1A2230),
          accent: Color(0xFF06B6D4),
          accentSecondary: Color(0xFF38BDF8),
          border: Color(0xFF232836),
          textPrimary: Color(0xFFF4F5F8),
          textMuted: Color(0xFF8C94A6),
        ),
      'emerald-matrix' => const BiligPalette(
          bgCanvas: Color(0xFF080C0A),
          bgSurface: Color(0xFF0D1310),
          bgCard: Color(0xFF131C18),
          userBubble: Color(0xFF192620),
          accent: Color(0xFF10B981),
          accentSecondary: Color(0xFF34D399),
          border: Color(0xFF202D27),
          textPrimary: Color(0xFFF2F6F4),
          textMuted: Color(0xFF889C92),
        ),
      'amber-gold' => const BiligPalette(
          bgCanvas: Color(0xFF0B0A08),
          bgSurface: Color(0xFF12100D),
          bgCard: Color(0xFF191612),
          userBubble: Color(0xFF241F18),
          accent: Color(0xFFF59E0B),
          accentSecondary: Color(0xFFFBBF24),
          border: Color(0xFF2B261E),
          textPrimary: Color(0xFFF7F5F0),
          textMuted: Color(0xFF9C9488),
        ),
      'clean-light' => const BiligPalette(
          bgCanvas: Color(0xFFFFFFFF),
          bgSurface: Color(0xFFF7F7F8),
          bgCard: Color(0xFFF2F3F5),
          userBubble: Color(0xFFECEEF2),
          accent: Color(0xFFDC2626),
          accentSecondary: Color(0xFF0284C7),
          border: Color(0xFFE4E4E7),
          textPrimary: Color(0xFF09090B),
          textMuted: Color(0xFF71717A),
        ),
      _ => const BiligPalette(
          bgCanvas: Color(0xFF09090B),
          bgSurface: Color(0xFF0F0F12),
          bgCard: Color(0xFF16161A),
          userBubble: Color(0xFF1F1F26),
          accent: Color(0xFFE53945),
          accentSecondary: Color(0xFF38BDF8),
          border: Color(0xFF26262E),
          textPrimary: Color(0xFFF4F4F6),
          textMuted: Color(0xFF8E8E98),
        ),
    };
  }

  static ThemeData build(String themeId) {
    final bool isLight = themeId == 'clean-light';
    final p = paletteFor(themeId);
    final brightness = isLight ? Brightness.light : Brightness.dark;

    final scheme = ColorScheme(
      brightness: brightness,
      primary: p.accent,
      onPrimary: Colors.white,
      secondary: p.accentSecondary,
      onSecondary: isLight ? Colors.white : const Color(0xFF09090B),
      error: const Color(0xFFEF4444),
      onError: Colors.white,
      surface: p.bgSurface,
      onSurface: p.textPrimary,
      surfaceContainerHighest: p.bgCard,
      outline: p.border,
    );

    return ThemeData(
      useMaterial3: true,
      brightness: brightness,
      scaffoldBackgroundColor: p.bgCanvas,
      dividerColor: p.border,
      colorScheme: scheme,
      appBarTheme: AppBarTheme(
        backgroundColor: p.bgCanvas,
        foregroundColor: p.textPrimary,
        surfaceTintColor: Colors.transparent,
        elevation: 0,
        scrolledUnderElevation: 0,
      ),
      drawerTheme: DrawerThemeData(
        backgroundColor: p.bgSurface,
        surfaceTintColor: Colors.transparent,
      ),
      dialogTheme: DialogThemeData(
        backgroundColor: p.bgSurface,
        surfaceTintColor: Colors.transparent,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(18),
          side: BorderSide(color: p.border),
        ),
      ),
      bottomSheetTheme: BottomSheetThemeData(
        backgroundColor: p.bgSurface,
        surfaceTintColor: Colors.transparent,
        shape: const RoundedRectangleBorder(
          borderRadius: BorderRadius.vertical(top: Radius.circular(20)),
        ),
      ),
      cardTheme: CardThemeData(
        color: p.bgCard,
        elevation: 0,
        surfaceTintColor: Colors.transparent,
        margin: EdgeInsets.zero,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(14),
          side: BorderSide(color: p.border),
        ),
      ),
      filledButtonTheme: FilledButtonThemeData(
        style: FilledButton.styleFrom(
          backgroundColor: p.accent,
          foregroundColor: Colors.white,
          elevation: 0,
          padding: const EdgeInsets.symmetric(horizontal: 18, vertical: 14),
          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
          textStyle: const TextStyle(fontWeight: FontWeight.w600, fontSize: 14),
        ),
      ),
      outlinedButtonTheme: OutlinedButtonThemeData(
        style: OutlinedButton.styleFrom(
          foregroundColor: p.textPrimary,
          side: BorderSide(color: p.border),
          padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 13),
          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
          textStyle: const TextStyle(fontWeight: FontWeight.w500, fontSize: 13),
        ),
      ),
      inputDecorationTheme: InputDecorationTheme(
        filled: true,
        fillColor: p.bgCard,
        hintStyle: TextStyle(color: p.textMuted, fontSize: 14),
        labelStyle: TextStyle(color: p.textMuted, fontSize: 13),
        contentPadding: const EdgeInsets.symmetric(horizontal: 14, vertical: 13),
        border: OutlineInputBorder(
          borderRadius: BorderRadius.circular(12),
          borderSide: BorderSide(color: p.border),
        ),
        enabledBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(12),
          borderSide: BorderSide(color: p.border),
        ),
        focusedBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(12),
          borderSide: BorderSide(color: p.accent, width: 1.4),
        ),
      ),
      extensions: [p],
    );
  }
}
