import 'dart:async';
import 'dart:convert';
import 'dart:io' show Platform;
import 'dart:math';

import 'package:crypto/crypto.dart';
import 'package:firebase_auth/firebase_auth.dart' as fb;
import 'package:google_sign_in/google_sign_in.dart';
import 'package:sign_in_with_apple/sign_in_with_apple.dart';

import 'auth_service.dart';

/// Production sign-in: Google, Apple and email via Firebase Auth (DPR Module 1).
/// Requires Firebase to be configured for the app (google-services.json / GoogleService-Info.plist).
class FirebaseAuthService extends AuthService {
  FirebaseAuthService({required this.googleServerClientId});

  final String googleServerClientId;
  final _auth = fb.FirebaseAuth.instance;
  StreamSubscription<fb.User?>? _sub;
  bool _googleReady = false;

  @override
  bool get supportsGoogle => true;

  @override
  bool get supportsApple => Platform.isIOS;   // Apple's rules require it on iOS when other social logins exist

  @override
  bool get supportsEmail => true;

  @override
  AuthUser? get currentUser {
    final u = _auth.currentUser;
    return u == null ? null : AuthUser(uid: u.uid, email: u.email, displayName: u.displayName);
  }

  @override
  Future<void> init() async {
    _sub ??= _auth.authStateChanges().listen((_) => notifyListeners());
  }

  @override
  Future<String?> idToken() async => _auth.currentUser?.getIdToken();

  Future<void> _ensureGoogle() async {
    if (_googleReady) return;
    await GoogleSignIn.instance.initialize(
        serverClientId: googleServerClientId.isEmpty ? null : googleServerClientId);
    _googleReady = true;
  }

  @override
  Future<void> signInWithGoogle() async {
    await _ensureGoogle();
    final account = await GoogleSignIn.instance.authenticate();
    final idToken = account.authentication.idToken;
    await _auth.signInWithCredential(fb.GoogleAuthProvider.credential(idToken: idToken));
  }

  @override
  Future<void> signInWithApple() async {
    final rawNonce = _nonce();
    final apple = await SignInWithApple.getAppleIDCredential(
      scopes: [AppleIDAuthorizationScopes.email, AppleIDAuthorizationScopes.fullName],
      nonce: sha256.convert(utf8.encode(rawNonce)).toString(),
    );
    final credential = fb.OAuthProvider('apple.com').credential(idToken: apple.identityToken, rawNonce: rawNonce);
    await _auth.signInWithCredential(credential);
  }

  @override
  Future<void> signInWithEmail(String email, String password) async {
    try {
      await _auth.signInWithEmailAndPassword(email: email, password: password);
    } on fb.FirebaseAuthException catch (e) {
      if (e.code == 'user-not-found' || e.code == 'invalid-credential') {
        await _auth.createUserWithEmailAndPassword(email: email, password: password);
      } else {
        rethrow;
      }
    }
  }

  @override
  Future<void> signOut() async {
    if (_googleReady) await GoogleSignIn.instance.signOut();
    await _auth.signOut();
  }

  String _nonce([int length = 32]) {
    const chars = '0123456789ABCDEFGHIJKLMNOPQRSTUVXYZabcdefghijklmnopqrstuvwxyz-._';
    final r = Random.secure();
    return List.generate(length, (_) => chars[r.nextInt(chars.length)]).join();
  }

  @override
  void dispose() {
    _sub?.cancel();
    super.dispose();
  }
}
