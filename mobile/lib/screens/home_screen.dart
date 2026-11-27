import 'package:flutter/material.dart';

import '../l10n/gen/app_localizations.dart';
import '../state/app_state.dart';
import '../widgets/common.dart';
import '../widgets/orb.dart';
import 'approvals_screen.dart';
import 'chat_screen.dart';
import 'voice_screen.dart';

/// DPR Screen 1: greeting, voice button, text input, suggestions, recent conversations, pending approvals.
class HomeScreen extends StatefulWidget {
  const HomeScreen({super.key});

  @override
  State<HomeScreen> createState() => _HomeScreenState();
}

class _HomeScreenState extends State<HomeScreen> {
  final _input = TextEditingController();

  void _openChat({String? message, String? conversationId}) {
    _input.clear();
    Navigator.of(context)
        .push(
          MaterialPageRoute(
            builder: (_) => ChatScreen(initialMessage: message, conversationId: conversationId),
          ),
        )
        .then((_) {
          if (mounted) AppScope.read(context).refresh().ignore();
        });
  }

  Future<void> _voice() async {
    final text = await Navigator.of(context).push<String>(MaterialPageRoute(builder: (_) => const VoiceScreen()));
    if (text != null && text.trim().isNotEmpty) _openChat(message: text);
  }

  @override
  void dispose() {
    _input.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    final s = AppScope.of(context);
    final theme = Theme.of(context);
    final name = (s.profile?.displayName.isNotEmpty ?? false) ? s.profile!.displayName.split(' ').first : '';
    return SafeArea(
      child: RefreshIndicator(
        onRefresh: s.refresh,
        child: ListView(
          padding: const EdgeInsets.fromLTRB(16, 16, 16, 24),
          children: [
            Text(
              t.greeting(name).replaceAll(' ,', ','),
              style: theme.textTheme.headlineSmall?.copyWith(fontWeight: FontWeight.w800),
            ),
            const SizedBox(height: 8),
            Center(child: AssistantOrb(size: 112, onTap: _voice)),
            Center(
              child: Text(t.tapToSpeak, style: theme.textTheme.bodySmall?.copyWith(color: theme.colorScheme.outline)),
            ),
            const SizedBox(height: 16),
            if (s.pendingApprovals > 0)
              Card(
                color: theme.colorScheme.primary.withValues(alpha: .1),
                child: ListTile(
                  key: const ValueKey('pending-banner'),
                  leading: Icon(Icons.verified_user_outlined, color: theme.colorScheme.primary),
                  title: Text(t.pendingApprovals(s.pendingApprovals)),
                  trailing: Text(
                    t.review,
                    style: TextStyle(color: theme.colorScheme.primary, fontWeight: FontWeight.w700),
                  ),
                  onTap: () =>
                      Navigator.of(context)
                          .push(MaterialPageRoute(builder: (_) => const ApprovalsScreen()))
                          .then((_) => s.refresh()),
                ),
              ),
            const SizedBox(height: 12),
            TextField(
              key: const ValueKey('home-input'),
              controller: _input,
              minLines: 1,
              maxLines: 4,
              textInputAction: TextInputAction.send,
              onSubmitted: (v) => v.trim().isEmpty ? null : _openChat(message: v.trim()),
              decoration: InputDecoration(
                hintText: t.askAnything,
                suffixIcon: IconButton(
                  tooltip: t.send,
                  icon: const Icon(Icons.arrow_upward),
                  onPressed: () => _input.text.trim().isEmpty ? null : _openChat(message: _input.text.trim()),
                ),
              ),
            ),
            SectionTitle(t.suggestions),
            Wrap(
              spacing: 8,
              runSpacing: 8,
              children: [
                for (final p in [t.suggestPrepareDay, t.suggestReminder, t.suggestRemember])
                  SuggestionChip(
                    label: p,
                    onTap: () => _openChat(message: p),
                  ),
              ],
            ),
            SectionTitle(t.recentConversations),
            if (s.conversations.isEmpty)
              EmptyState(t.noConversations, icon: Icons.chat_bubble_outline)
            else
              Card(
                child: Column(
                  children: [
                    for (final c in s.conversations.take(8))
                      ListTile(
                        leading: const Icon(Icons.chat_bubble_outline),
                        title: Text(c.title, maxLines: 1, overflow: TextOverflow.ellipsis),
                        subtitle: Text(MaterialLocalizations.of(context).formatMediumDate(c.updatedAt)),
                        onTap: () => _openChat(conversationId: c.id),
                      ),
                  ],
                ),
              ),
          ],
        ),
      ),
    );
  }
}

/// A tappable suggestion whose text wraps (chips clip long phrases and long translations).
class SuggestionChip extends StatelessWidget {
  const SuggestionChip({super.key, required this.label, required this.onTap});

  final String label;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Material(
      color: theme.cardTheme.color,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(12),
        side: BorderSide(color: theme.colorScheme.outlineVariant),
      ),
      child: InkWell(
        borderRadius: BorderRadius.circular(12),
        onTap: onTap,
        child: Padding(
          padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
          child: Text(label, style: theme.textTheme.labelLarge),
        ),
      ),
    );
  }
}
