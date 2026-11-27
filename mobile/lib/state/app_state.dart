import 'package:flutter/widgets.dart';

import '../api/api_client.dart';
import '../api/models.dart';
import '../auth/auth_service.dart';
import '../services/billing_service.dart';
import '../services/voice_service.dart';

/// Session-wide state: the signed-in profile, pending approvals and recent conversations.
class AppState extends ChangeNotifier {
  AppState({required this.api, required this.auth, required this.voice, required this.billing});

  final ApiClient api;
  final AuthService auth;
  final VoiceService voice;
  final BillingService billing;

  Profile? profile;
  int pendingApprovals = 0;
  List<ConversationSummary> conversations = const [];
  Object? loadError;
  bool loading = false;

  String get language => profile?.language ?? 'en';
  String get plan => profile?.plan ?? 'free';

  Future<void> load() async {
    loading = true;
    loadError = null;
    notifyListeners();
    try {
      final tz = DateTime.now().timeZoneName;
      var p = await api.me();
      if (p.timezone == 'UTC' && tz != 'UTC') {
        // First run: best effort; the user can pick the exact IANA zone in settings.
        final guess = _ianaGuess(DateTime.now().timeZoneOffset);
        if (guess != null) p = await api.updateMe({'timezone': guess});
      }
      profile = p;
      await billing.init(api, (plan) => refreshProfile());
      await refresh();
    } catch (e) {
      loadError = e;
    } finally {
      loading = false;
      notifyListeners();
    }
  }

  Future<void> refresh() async {
    final results = await Future.wait([api.pendingApprovals(), api.conversations()]);
    pendingApprovals = (results[0] as List).length;
    conversations = results[1] as List<ConversationSummary>;
    notifyListeners();
  }

  Future<void> refreshProfile() async {
    profile = await api.me();
    notifyListeners();
  }

  Future<void> updateProfile(Map<String, Object?> patch) async {
    profile = await api.updateMe(patch);
    notifyListeners();
  }

  Future<void> signOut() async {
    await auth.signOut();
    profile = null;
    pendingApprovals = 0;
    conversations = const [];
    notifyListeners();
  }

  static String? _ianaGuess(Duration offset) => const {
        330: 'Asia/Kolkata',
        0: 'Europe/London',
        60: 'Europe/Paris',
        240: 'Asia/Dubai',
        180: 'Asia/Riyadh',
        -300: 'America/New_York',
        -480: 'America/Los_Angeles',
        480: 'Asia/Singapore',
      }[offset.inMinutes];
}

/// Makes [AppState] available to the widget tree and rebuilds dependents when it changes.
class AppScope extends InheritedNotifier<AppState> {
  const AppScope({super.key, required AppState state, required super.child}) : super(notifier: state);

  static AppState of(BuildContext context) => context.dependOnInheritedWidgetOfExactType<AppScope>()!.notifier!;

  static AppState read(BuildContext context) => context.getInheritedWidgetOfExactType<AppScope>()!.notifier!;
}
