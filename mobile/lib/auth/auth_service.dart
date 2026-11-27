import 'package:flutter/foundation.dart';
import 'package:shared_preferences/shared_preferences.dart';

/// Signed-in identity as far as the app needs to know.
class AuthUser {
  const AuthUser({required this.uid, this.email, this.displayName});

  final String uid;
  final String? email;
  final String? displayName;
}

/// Sign-in abstraction. The backend only ever sees the bearer token from [idToken].
abstract class AuthService extends ChangeNotifier {
  AuthUser? get currentUser;

  /// Restores a previous session, if any.
  Future<void> init();

  /// Bearer token for API calls (refreshed by the implementation when needed).
  Future<String?> idToken();

  Future<void> signOut();

  bool get supportsGoogle => false;
  bool get supportsApple => false;
  bool get supportsEmail => false;
  bool get isDev => false;

  Future<void> signInWithGoogle() => throw UnsupportedError('Google sign-in');
  Future<void> signInWithApple() => throw UnsupportedError('Apple sign-in');
  Future<void> signInWithEmail(String email, String password) => throw UnsupportedError('email sign-in');
  Future<void> signInDev(String name) => throw UnsupportedError('dev sign-in');
}

/// Test identity accepted only by a backend running with AUTH_MODE=dev.
class DevAuthService extends AuthService {
  static const _key = 'dev_uid';
  AuthUser? _user;

  @override
  bool get isDev => true;

  @override
  AuthUser? get currentUser => _user;

  @override
  Future<void> init() async {
    final prefs = await SharedPreferences.getInstance();
    final uid = prefs.getString(_key);
    if (uid != null) _user = AuthUser(uid: uid, email: '$uid@example.com', displayName: uid);
    notifyListeners();
  }

  @override
  Future<void> signInDev(String name) async {
    final uid = name.trim().toLowerCase().replaceAll(RegExp(r'[^a-z0-9_-]'), '-');
    if (uid.isEmpty) return;
    (await SharedPreferences.getInstance()).setString(_key, uid);
    _user = AuthUser(uid: uid, email: '$uid@example.com', displayName: name.trim());
    notifyListeners();
  }

  @override
  Future<String?> idToken() async => _user == null ? null : 'dev:${_user!.uid}:${_user!.email}';

  @override
  Future<void> signOut() async {
    (await SharedPreferences.getInstance()).remove(_key);
    _user = null;
    notifyListeners();
  }
}
