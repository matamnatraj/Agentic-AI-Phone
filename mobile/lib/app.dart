import 'package:flutter/material.dart';
import 'package:flutter_localizations/flutter_localizations.dart';

import 'l10n/gen/app_localizations.dart';
import 'screens/home_shell.dart';
import 'screens/sign_in_screen.dart';
import 'state/app_state.dart';
import 'theme.dart';

class AssistantApp extends StatelessWidget {
  const AssistantApp({super.key, required this.state});

  final AppState state;

  @override
  Widget build(BuildContext context) {
    return AppScope(
      state: state,
      child: ListenableBuilder(
        listenable: Listenable.merge([state, state.auth]),
        builder: (context, _) => MaterialApp(
          onGenerateTitle: (c) => AppLocalizations.of(c).appName,
          debugShowCheckedModeBanner: false,
          theme: buildTheme(Brightness.light),
          darkTheme: buildTheme(Brightness.dark),
          themeMode: ThemeMode.system,
          // The account language drives the UI (Arabic switches the whole layout to right-to-left).
          locale: state.profile == null ? null : Locale(state.language),
          supportedLocales: AppLocalizations.supportedLocales,
          localizationsDelegates: const [
            AppLocalizations.delegate,
            GlobalMaterialLocalizations.delegate,
            GlobalWidgetsLocalizations.delegate,
            GlobalCupertinoLocalizations.delegate,
          ],
          home: state.auth.currentUser == null ? const SignInScreen() : const _Session(),
        ),
      ),
    );
  }
}

/// Loads the profile once signed in, then shows the main navigation.
class _Session extends StatefulWidget {
  const _Session();

  @override
  State<_Session> createState() => _SessionState();
}

class _SessionState extends State<_Session> {
  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) => AppScope.read(context).load());
  }

  @override
  Widget build(BuildContext context) {
    final s = AppScope.of(context);
    final t = AppLocalizations.of(context);
    if (s.profile == null) {
      return Scaffold(
        body: Center(
          child: s.loadError == null
              ? const CircularProgressIndicator()
              : Padding(
                  padding: const EdgeInsets.all(24),
                  child: Column(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      Text(t.somethingWrong, style: Theme.of(context).textTheme.titleMedium),
                      const SizedBox(height: 8),
                      Text('${s.loadError}', textAlign: TextAlign.center),
                      const SizedBox(height: 16),
                      FilledButton(onPressed: s.load, child: Text(t.retry)),
                      TextButton(onPressed: s.signOut, child: Text(t.signOut)),
                    ],
                  ),
                ),
        ),
      );
    }
    return const HomeShell();
  }
}
