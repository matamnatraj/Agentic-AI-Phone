import 'package:firebase_core/firebase_core.dart';
import 'package:flutter/material.dart';

import 'api/api_client.dart';
import 'app.dart';
import 'auth/auth_service.dart';
import 'auth/firebase_auth_service.dart';
import 'config.dart';
import 'services/billing_service.dart';
import 'services/push_service.dart';
import 'services/voice_service.dart';
import 'state/app_state.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  final config = AppConfig.fromEnvironment();

  final AuthService auth;
  final BillingService billing;
  if (config.useFirebase) {
    await Firebase.initializeApp();     // reads google-services.json / GoogleService-Info.plist
    auth = FirebaseAuthService(googleServerClientId: config.googleServerClientId);
    billing = StoreBillingService();
  } else {
    auth = DevAuthService();
    billing = DevBillingService();
  }
  await auth.init();

  final api = ApiClient(baseUrl: config.apiBaseUrl, token: auth.idToken);
  final state = AppState(api: api, auth: auth, voice: DeviceVoiceService(), billing: billing);

  if (config.useFirebase) {
    // Register for approval/reminder push once signed in.
    auth.addListener(() {
      if (auth.currentUser != null) PushService(api).register().ignore();
    });
    if (auth.currentUser != null) PushService(api).register().ignore();
  }

  runApp(AssistantApp(state: state));
}
