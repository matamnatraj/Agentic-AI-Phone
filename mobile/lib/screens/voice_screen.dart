import 'package:flutter/material.dart';

import '../l10n/gen/app_localizations.dart';
import '../services/voice_service.dart';
import '../state/app_state.dart';
import '../widgets/orb.dart';

/// DPR Screen 2. Listens only while open and only after the user taps; returns the transcript.
class VoiceScreen extends StatefulWidget {
  const VoiceScreen({super.key});

  @override
  State<VoiceScreen> createState() => _VoiceScreenState();
}

class _VoiceScreenState extends State<VoiceScreen> {
  String _text = '';
  bool _listening = false;
  bool? _available;
  late VoiceService _voice;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    _voice = AppScope.read(context).voice;
  }

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) async {
      final ok = await AppScope.read(context).voice.init();
      if (!mounted) return;
      setState(() => _available = ok);
      if (ok) _start();
    });
  }

  Future<void> _start() async {
    final s = AppScope.read(context);
    setState(() {
      _listening = true;
      _text = '';
    });
    await s.voice.listen(
      languageCode: s.language,
      onResult: (text, isFinal) {
        if (!mounted) return;
        setState(() => _text = text);
        if (isFinal) _finish();
      },
    );
  }

  Future<void> _stop() async {
    await AppScope.read(context).voice.stopListening();
    if (mounted) setState(() => _listening = false);
  }

  Future<void> _finish() async {
    await _stop();
    if (mounted && _text.trim().isNotEmpty) Navigator.of(context).pop(_text.trim());
  }

  @override
  void dispose() {
    if (_listening) _voice.stopListening();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    final theme = Theme.of(context);
    return Scaffold(
      appBar: AppBar(leading: const CloseButton()),
      body: SafeArea(
        child: Padding(
          padding: const EdgeInsets.all(24),
          child: Column(
            children: [
              const Spacer(),
              AssistantOrb(
                size: 140,
                active: _listening,
                level: _text.isEmpty ? 0 : .6,
                onTap: _listening ? _finish : _start,
              ),
              const SizedBox(height: 24),
              Text(
                _available == false ? t.voiceUnavailable : (_listening ? t.listening : t.tapToSpeak),
                style: theme.textTheme.titleMedium,
              ),
              const SizedBox(height: 16),
              Text(_text, textAlign: TextAlign.center, style: theme.textTheme.headlineSmall),
              const Spacer(),
              Text(
                t.micPermission,
                textAlign: TextAlign.center,
                style: theme.textTheme.bodySmall?.copyWith(color: theme.colorScheme.outline),
              ),
              const SizedBox(height: 16),
              Row(
                children: [
                  Expanded(
                    child: OutlinedButton(onPressed: () => Navigator.of(context).pop(), child: Text(t.cancel)),
                  ),
                  const SizedBox(width: 12),
                  Expanded(
                    child: FilledButton(onPressed: _text.trim().isEmpty ? null : _finish, child: Text(t.send)),
                  ),
                ],
              ),
            ],
          ),
        ),
      ),
    );
  }
}
