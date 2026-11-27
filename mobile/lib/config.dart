/// Build-time configuration, passed with --dart-define (see mobile/README.md).
class AppConfig {
  const AppConfig({required this.apiBaseUrl, required this.authMode, required this.googleServerClientId});

  factory AppConfig.fromEnvironment() => const AppConfig(
        // Android emulator reaches the host machine at 10.0.2.2.
        apiBaseUrl: String.fromEnvironment('API_BASE_URL', defaultValue: 'http://10.0.2.2:8000'),
        authMode: String.fromEnvironment('AUTH_MODE', defaultValue: 'dev'),
        googleServerClientId: String.fromEnvironment('GOOGLE_SERVER_CLIENT_ID'),
      );

  final String apiBaseUrl;

  /// "dev" (test identity, dev backend only) or "firebase" (Google / Apple / email sign-in).
  final String authMode;

  /// OAuth web client id from the Firebase project, needed by Google Sign-In on Android.
  final String googleServerClientId;

  bool get useFirebase => authMode == 'firebase';
}

/// Languages the app ships with (DPR section 4). Each needs native-speaker sign-off before launch.
const supportedLanguages = <String, String>{
  'en': 'English',
  'hi': 'हिन्दी',
  'te': 'తెలుగు',
  'es': 'Español',
  'fr': 'Français',
  'ar': 'العربية',
};
