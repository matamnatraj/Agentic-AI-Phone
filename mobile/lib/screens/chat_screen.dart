import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:url_launcher/url_launcher.dart';

import '../api/models.dart';
import '../l10n/gen/app_localizations.dart';
import '../state/app_state.dart';
import '../widgets/common.dart';
import '../widgets/run_panel.dart';
import 'voice_screen.dart';

/// A conversation. Goals the agent understands come back with an inline run and approval cards.
class ChatScreen extends StatefulWidget {
  const ChatScreen({super.key, this.conversationId, this.initialMessage});

  final String? conversationId;
  final String? initialMessage;

  @override
  State<ChatScreen> createState() => _ChatScreenState();
}

class _ChatScreenState extends State<ChatScreen> {
  final _input = TextEditingController();
  final _scroll = ScrollController();
  final List<ChatMessage> _messages = [];
  String? _conversationId;
  String _title = '';
  bool _sending = false;
  bool _loading = false;

  @override
  void initState() {
    super.initState();
    _conversationId = widget.conversationId;
    WidgetsBinding.instance.addPostFrameCallback((_) async {
      if (_conversationId != null) await _reload();
      if (widget.initialMessage != null) await _send(widget.initialMessage!);
    });
  }

  @override
  void dispose() {
    _input.dispose();
    _scroll.dispose();
    super.dispose();
  }

  Future<void> _reload() async {
    if (_conversationId == null) return;
    setState(() => _loading = true);
    try {
      final c = await AppScope.read(context).api.conversation(_conversationId!);
      if (!mounted) return;
      setState(() {
        _title = c.title;
        _messages
          ..clear()
          ..addAll(c.messages);
      });
      _scrollToEnd();
    } catch (e) {
      if (mounted) showError(context, e);
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _send(String text) async {
    final s = AppScope.read(context);
    final content = text.trim();
    if (content.isEmpty || _sending) return;
    _input.clear();
    final pending = ChatMessage(
      id: 'local',
      conversationId: _conversationId ?? '',
      role: 'user',
      content: content,
      createdAt: DateTime.now(),
    );
    setState(() {
      _sending = true;
      _messages.add(pending);
    });
    _scrollToEnd();
    try {
      final reply = await s.api.sendMessage(content, conversationId: _conversationId, language: s.language);
      if (!mounted) return;
      setState(() {
        _conversationId = reply.conversationId;
        if (_title.isEmpty) _title = content;
        _messages.add(reply);
      });
      s.refresh().ignore();
    } catch (e) {
      if (!mounted) return;
      setState(() => _messages.remove(pending));
      _input.text = content;
      showError(context, e);
    } finally {
      if (mounted) setState(() => _sending = false);
      _scrollToEnd();
    }
  }

  void _scrollToEnd() => WidgetsBinding.instance.addPostFrameCallback((_) {
    if (_scroll.hasClients) {
      _scroll.animateTo(
        _scroll.position.maxScrollExtent,
        duration: const Duration(milliseconds: 250),
        curve: Curves.easeOut,
      );
    }
  });

  Future<void> _voice() async {
    final text = await Navigator.of(context).push<String>(MaterialPageRoute(builder: (_) => const VoiceScreen()));
    if (text != null) await _send(text);
  }

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    return Scaffold(
      appBar: AppBar(title: Text(_title.isEmpty ? t.appName : _title, maxLines: 1, overflow: TextOverflow.ellipsis)),
      body: Column(
        children: [
          if (_loading) const LinearProgressIndicator(),
          Expanded(
            child: ListView.builder(
              controller: _scroll,
              padding: const EdgeInsets.fromLTRB(12, 12, 12, 8),
              itemCount: _messages.length + (_sending ? 1 : 0),
              itemBuilder: (context, i) {
                if (i == _messages.length) return const _Typing();
                final m = _messages[i];
                return _Bubble(
                  key: ValueKey('msg-${m.id}-$i'),
                  message: m,
                  // Only the first assistant message for a run carries the live panel.
                  showRun: m.runId != null && _messages.indexWhere((x) => x.runId == m.runId && !x.isUser) == i,
                  onRunFinished: _reload,
                );
              },
            ),
          ),
          SafeArea(
            top: false,
            child: Padding(
              padding: const EdgeInsets.fromLTRB(12, 4, 12, 8),
              child: Row(
                children: [
                  IconButton.filledTonal(
                    tooltip: t.speak,
                    onPressed: _sending ? null : _voice,
                    icon: const Icon(Icons.mic_none),
                  ),
                  const SizedBox(width: 8),
                  Expanded(
                    child: TextField(
                      key: const ValueKey('chat-input'),
                      controller: _input,
                      minLines: 1,
                      maxLines: 5,
                      textInputAction: TextInputAction.send,
                      onSubmitted: _send,
                      decoration: InputDecoration(hintText: t.askAnything),
                    ),
                  ),
                  const SizedBox(width: 8),
                  IconButton.filled(
                    key: const ValueKey('chat-send'),
                    tooltip: t.send,
                    onPressed: _sending ? null : () => _send(_input.text),
                    icon: const Icon(Icons.arrow_upward),
                  ),
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }
}

class _Bubble extends StatelessWidget {
  const _Bubble({super.key, required this.message, required this.showRun, required this.onRunFinished});

  final ChatMessage message;
  final bool showRun;
  final VoidCallback onRunFinished;

  Future<void> _shareWhatsApp(BuildContext context) async {
    // WhatsApp's supported share link: the user picks the chat and presses send themselves (DPR Module 5).
    final uri = Uri.https('wa.me', '/', {'text': message.content});
    if (!await launchUrl(uri, mode: LaunchMode.externalApplication) && context.mounted) {
      showError(context, 'WhatsApp is not available');
    }
  }

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final user = message.isUser;
    final s = AppScope.of(context);
    final bubble = Container(
      constraints: BoxConstraints(maxWidth: MediaQuery.of(context).size.width * (user ? .78 : .92)),
      padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
      decoration: BoxDecoration(
        color: user ? theme.colorScheme.primary : theme.cardTheme.color,
        borderRadius: BorderRadiusDirectional.only(
          topStart: const Radius.circular(18),
          topEnd: const Radius.circular(18),
          bottomStart: Radius.circular(user ? 18 : 4),
          bottomEnd: Radius.circular(user ? 4 : 18),
        ),
        border: user ? null : Border.all(color: theme.dividerColor.withValues(alpha: .3)),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          SelectableText(
            message.content,
            style: theme.textTheme.bodyMedium?.copyWith(color: user ? theme.colorScheme.onPrimary : null, height: 1.35),
          ),
          if (showRun) ...[const SizedBox(height: 10), RunPanel(runId: message.runId!, onFinished: onRunFinished)],
        ],
      ),
    );
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 4),
      child: Column(
        crossAxisAlignment: user ? CrossAxisAlignment.end : CrossAxisAlignment.start,
        children: [
          bubble,
          if (!user && message.id != 'local')
            Row(
              mainAxisSize: MainAxisSize.min,
              children: [
                IconButton(
                  visualDensity: VisualDensity.compact,
                  tooltip: t.copy,
                  iconSize: 18,
                  icon: const Icon(Icons.copy_outlined),
                  onPressed: () => Clipboard.setData(ClipboardData(text: message.content)),
                ),
                IconButton(
                  visualDensity: VisualDensity.compact,
                  tooltip: t.speak,
                  iconSize: 18,
                  icon: const Icon(Icons.volume_up_outlined),
                  onPressed: () => s.voice.speak(message.content, languageCode: s.language),
                ),
                IconButton(
                  visualDensity: VisualDensity.compact,
                  tooltip: t.shareWhatsApp,
                  iconSize: 18,
                  icon: const Icon(Icons.share_outlined),
                  onPressed: () => _shareWhatsApp(context),
                ),
              ],
            ),
        ],
      ),
    );
  }
}

class _Typing extends StatelessWidget {
  const _Typing();

  @override
  Widget build(BuildContext context) => const Align(
    alignment: AlignmentDirectional.centerStart,
    child: Padding(
      padding: EdgeInsets.all(12),
      child: SizedBox(width: 40, child: LinearProgressIndicator(minHeight: 3)),
    ),
  );
}
