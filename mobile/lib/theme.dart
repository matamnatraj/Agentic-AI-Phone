import 'package:flutter/material.dart';

/// DPR section 17: premium dark/light, deep navy, electric violet accent, rounded 12–20 px.
class AppColors {
  static const navy = Color(0xFF0B1630);
  static const navyLight = Color(0xFF1A2747);
  static const violet = Color(0xFF7C5CFF);
  static const blue = Color(0xFF3D8BFF);
  static const charcoal = Color(0xFF0E1117);
  static const surfaceDark = Color(0xFF161B26);
  static const success = Color(0xFF2EB67D);
  static const warning = Color(0xFFF2A93B);
  static const danger = Color(0xFFE5484D);
}

ThemeData buildTheme(Brightness brightness) {
  final dark = brightness == Brightness.dark;
  final scheme = ColorScheme.fromSeed(
    seedColor: AppColors.violet,
    brightness: brightness,
    primary: dark ? const Color(0xFF9D85FF) : AppColors.violet,
    secondary: AppColors.blue,
    surface: dark ? AppColors.charcoal : Colors.white,
    error: AppColors.danger,
  );
  final shape = RoundedRectangleBorder(borderRadius: BorderRadius.circular(16));
  return ThemeData(
    useMaterial3: true,
    colorScheme: scheme,
    scaffoldBackgroundColor: dark ? AppColors.charcoal : const Color(0xFFF6F7FB),
    appBarTheme: AppBarTheme(
      backgroundColor: Colors.transparent,
      elevation: 0,
      scrolledUnderElevation: 0,
      foregroundColor: scheme.onSurface,
      centerTitle: false,
    ),
    cardTheme: CardThemeData(
      color: dark ? AppColors.surfaceDark : Colors.white,
      elevation: 0,
      margin: EdgeInsets.zero,
      shape: shape.copyWith(
        side: BorderSide(color: dark ? Colors.white.withValues(alpha: 0.06) : const Color(0xFFE6E8F0)),
      ),
    ),
    inputDecorationTheme: InputDecorationTheme(
      filled: true,
      fillColor: dark ? AppColors.surfaceDark : Colors.white,
      contentPadding: const EdgeInsets.symmetric(horizontal: 18, vertical: 14),
      border: OutlineInputBorder(borderRadius: BorderRadius.circular(20), borderSide: BorderSide.none),
    ),
    filledButtonTheme: FilledButtonThemeData(
      style: FilledButton.styleFrom(
        minimumSize: const Size(48, 48),
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
      ),
    ),
    outlinedButtonTheme: OutlinedButtonThemeData(
      style: OutlinedButton.styleFrom(
        minimumSize: const Size(48, 48),
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
      ),
    ),
    navigationBarTheme: NavigationBarThemeData(
      backgroundColor: dark ? AppColors.surfaceDark : Colors.white,
      indicatorColor: scheme.primary.withValues(alpha: 0.16),
    ),
  );
}
