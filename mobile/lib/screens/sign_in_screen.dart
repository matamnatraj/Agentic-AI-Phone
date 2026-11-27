import 'package:flutter/material.dart';

import '../l10n/gen/app_localizations.dart';
import '../state/app_state.dart';
import '../widgets/orb.dart';

class SignInScreen extends StatefulWidget {
  const SignInScreen({super.key});

  @override
  State<SignInScreen> createState() => _SignInScreenState();
}

class _SignInScreenState extends State<SignInScreen> {
  final _name = TextEditingController();
  final _email = TextEditingController();
  final _password = TextEditingController();
  bool _busy = false;
  bool _showEmail = false;

  Future<void> _run(Future<void> Function() action) async {
    setState(() => _busy = true);
    try {
      await action();
    } catch (e) {
      if (mounted) ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('$e')));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  void dispose() {
    _name.dispose();
    _email.dispose();
    _password.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    final auth = AppScope.of(context).auth;
    final theme = Theme.of(context);
    return Scaffold(
      body: SafeArea(
        child: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.all(24),
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 420),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  const Center(child: AssistantOrb(size: 96)),
                  const SizedBox(height: 16),
                  Text(
                    t.appName,
                    textAlign: TextAlign.center,
                    style: theme.textTheme.headlineMedium?.copyWith(fontWeight: FontWeight.w800),
                  ),
                  const SizedBox(height: 6),
                  Text(
                    t.tagline,
                    textAlign: TextAlign.center,
                    style: theme.textTheme.bodyLarge?.copyWith(color: theme.colorScheme.outline),
                  ),
                  const SizedBox(height: 32),
                  if (auth.isDev) ...[
                    Text(t.devSignIn, style: theme.textTheme.titleSmall),
                    const SizedBox(height: 4),
                    Text(t.devSignInHint, style: theme.textTheme.bodySmall),
                    const SizedBox(height: 12),
                    TextField(
                      key: const ValueKey('dev-name'),
                      controller: _name,
                      decoration: InputDecoration(hintText: t.displayName),
                      textInputAction: TextInputAction.go,
                      onSubmitted: (_) => _run(() => auth.signInDev(_name.text)),
                    ),
                    const SizedBox(height: 12),
                    FilledButton(
                      key: const ValueKey('dev-sign-in'),
                      onPressed: _busy ? null : () => _run(() => auth.signInDev(_name.text)),
                      child: Text(t.signIn),
                    ),
                  ],
                  if (auth.supportsGoogle)
                    FilledButton.icon(
                      onPressed: _busy ? null : () => _run(auth.signInWithGoogle),
                      icon: const Icon(Icons.g_mobiledata, size: 28),
                      label: Text(t.signInGoogle),
                    ),
                  if (auth.supportsApple) ...[
                    const SizedBox(height: 12),
                    FilledButton.icon(
                      style: FilledButton.styleFrom(backgroundColor: Colors.black, foregroundColor: Colors.white),
                      onPressed: _busy ? null : () => _run(auth.signInWithApple),
                      icon: const Icon(Icons.apple),
                      label: Text(t.signInApple),
                    ),
                  ],
                  if (auth.supportsEmail) ...[
                    const SizedBox(height: 12),
                    if (!_showEmail)
                      OutlinedButton.icon(
                        onPressed: () => setState(() => _showEmail = true),
                        icon: const Icon(Icons.mail_outline),
                        label: Text(t.signInEmail),
                      )
                    else ...[
                      TextField(
                        controller: _email,
                        keyboardType: TextInputType.emailAddress,
                        decoration: InputDecoration(hintText: t.email),
                      ),
                      const SizedBox(height: 8),
                      TextField(
                        controller: _password,
                        obscureText: true,
                        decoration: InputDecoration(hintText: t.password),
                      ),
                      const SizedBox(height: 12),
                      FilledButton(
                        onPressed: _busy
                            ? null
                            : () => _run(() => auth.signInWithEmail(_email.text.trim(), _password.text)),
                        child: Text(t.signIn),
                      ),
                    ],
                  ],
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}
