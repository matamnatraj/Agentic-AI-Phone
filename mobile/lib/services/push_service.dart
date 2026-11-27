import 'dart:async';
import 'dart:io' show Platform;

import 'package:firebase_messaging/firebase_messaging.dart';

import '../api/api_client.dart';

/// Registers this device for approval and reminder notifications (FCM; APNs on iOS via Firebase).
class PushService {
  PushService(this.api);

  final ApiClient api;
  StreamSubscription<String>? _sub;

  String get _platform => Platform.isIOS ? 'ios' : 'android';

  Future<void> register({String? appVersion}) async {
    final messaging = FirebaseMessaging.instance;
    final settings = await messaging.requestPermission();
    final allowed =
        settings.authorizationStatus == AuthorizationStatus.authorized ||
        settings.authorizationStatus == AuthorizationStatus.provisional;
    if (!allowed) {
      await api.registerDevice(platform: _platform, appVersion: appVersion);
      return;
    }
    // Every new or rotated token is sent to the backend.
    _sub ??= messaging.onRegistered.listen(
      (token) => api.registerDevice(platform: _platform, pushToken: token, appVersion: appVersion).ignore(),
    );
    await messaging.register();
  }

  void dispose() => _sub?.cancel();
}
