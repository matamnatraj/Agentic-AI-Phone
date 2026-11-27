import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../api/models.dart';
import '../config.dart';
import '../l10n/gen/app_localizations.dart';
import '../state/app_state.dart';
import '../widgets/common.dart';
import 'memory_screen.dart';
import 'paywall_screen.dart';

/// "Profile" tab: settings, plan & usage, memory, privacy controls, sign out.
class ProfileScreen extends StatefulWidget {
  const ProfileScreen({super.key});

  @override
  State<ProfileScreen> createState() => _ProfileScreenState();
}

class _ProfileScreenState extends State<ProfileScreen> {
  Key _usageKey = UniqueKey();

  Future<void> _guard(Future<void> Function() f) async {
    try {
      await f();
    } catch (e) {
      if (mounted) showError(context, e);
    }
  }

  Future<void> _editName(AppState s) async {
    final t = AppLocalizations.of(context);
    final c = TextEditingController(text: s.profile?.displayName);
    final name = await showDialog<String>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: Text(t.displayName),
        content: TextField(controller: c, autofocus: true, maxLength: 120),
        actions: [
          TextButton(onPressed: () => Navigator.pop(ctx), child: Text(t.cancel)),
          FilledButton(onPressed: () => Navigator.pop(ctx, c.text.trim()), child: Text(t.save)),
        ],
      ),
    );
    if (name != null && name.isNotEmpty) await _guard(() => s.updateProfile({'display_name': name}));
  }

  Future<void> _pickLanguage(AppState s) async {
    final code = await showModalBottomSheet<String>(
      context: context,
      builder: (ctx) => SafeArea(
        child: ListView(
          shrinkWrap: true,
          children: [
            for (final e in supportedLanguages.entries)
              ListTile(
                title: Text(e.value),
                trailing: e.key == s.language ? const Icon(Icons.check) : null,
                onTap: () => Navigator.pop(ctx, e.key),
              ),
          ],
        ),
      ),
    );
    if (code != null) await _guard(() => s.updateProfile({'language': code}));
  }

  Future<void> _export(AppState s) async {
    final t = AppLocalizations.of(context);
    await _guard(() async {
      final data = await s.api.exportData();
      await Clipboard.setData(ClipboardData(text: const JsonEncoder.withIndent('  ').convert(data)));
      if (mounted) ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(t.exportCopied)));
    });
  }

  Future<void> _deleteAccount(AppState s) async {
    final t = AppLocalizations.of(context);
    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: Text(t.deleteAccount),
        content: Text(t.deleteAccountConfirm),
        actions: [
          TextButton(onPressed: () => Navigator.pop(ctx, false), child: Text(t.cancel)),
          FilledButton(
            style: FilledButton.styleFrom(backgroundColor: Theme.of(ctx).colorScheme.error),
            onPressed: () => Navigator.pop(ctx, true),
            child: Text(t.delete),
          ),
        ],
      ),
    );
    if (ok == true) {
      await _guard(() async {
        await s.api.deleteAccount();
        await s.signOut();
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    final s = AppScope.of(context);
    final p = s.profile!;
    final theme = Theme.of(context);
    return SafeArea(
      child: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          Row(
            children: [
              CircleAvatar(
                radius: 28,
                child: Text(
                  p.displayName.isEmpty ? '?' : p.displayName.characters.first.toUpperCase(),
                  style: theme.textTheme.titleLarge,
                ),
              ),
              const SizedBox(width: 14),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(p.displayName, style: theme.textTheme.titleLarge?.copyWith(fontWeight: FontWeight.w800)),
                    if (p.email != null) Text(p.email!, style: TextStyle(color: theme.colorScheme.outline)),
                  ],
                ),
              ),
            ],
          ),
          SectionTitle(t.subscription),
          Card(
            child: Column(
              children: [
                ListTile(
                  leading: const Icon(Icons.workspace_premium_outlined),
                  title: Text('${t.currentPlan}: ${p.plan[0].toUpperCase()}${p.plan.substring(1)}'),
                ),
                Padding(
                  padding: const EdgeInsets.fromLTRB(16, 0, 16, 12),
                  child: SizedBox(
                    width: double.infinity,
                    child: FilledButton.tonal(
                      key: const ValueKey('open-paywall'),
                      onPressed: () =>
                          Navigator.of(context)
                              .push(MaterialPageRoute(builder: (_) => const PaywallScreen()))
                              .then((_) => setState(() => _usageKey = UniqueKey())),
                      child: Text(t.upgrade),
                    ),
                  ),
                ),
                AsyncView<Usage>(
                  key: _usageKey,
                  load: s.api.usage,
                  builder: (context, u, _) => Padding(
                    padding: const EdgeInsets.fromLTRB(16, 0, 16, 16),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(t.usageThisMonth, style: theme.textTheme.labelLarge),
                        const SizedBox(height: 8),
                        Text(t.messagesUsed(u.chatUsed, u.chatLimit)),
                        LinearProgressIndicator(value: u.chatLimit == 0 ? 0 : u.chatUsed / u.chatLimit),
                        const SizedBox(height: 8),
                        Text(t.runsUsed(u.runsUsed, u.runsLimit)),
                        LinearProgressIndicator(value: u.runsLimit == 0 ? 0 : u.runsUsed / u.runsLimit),
                      ],
                    ),
                  ),
                ),
              ],
            ),
          ),
          SectionTitle(t.settings),
          Card(
            child: Column(
              children: [
                ListTile(
                  leading: const Icon(Icons.badge_outlined),
                  title: Text(t.displayName),
                  subtitle: Text(p.displayName),
                  onTap: () => _editName(s),
                ),
                ListTile(
                  key: const ValueKey('language-tile'),
                  leading: const Icon(Icons.translate),
                  title: Text(t.language),
                  subtitle: Text(supportedLanguages[p.language] ?? p.language),
                  onTap: () => _pickLanguage(s),
                ),
                ListTile(leading: const Icon(Icons.schedule), title: Text(t.timezone), subtitle: Text(p.timezone)),
                ListTile(
                  leading: const Icon(Icons.psychology_outlined),
                  title: Text(t.memory),
                  trailing: const Icon(Icons.chevron_right),
                  onTap: () => Navigator.of(context).push(MaterialPageRoute(builder: (_) => const MemoryScreen())),
                ),
              ],
            ),
          ),
          SectionTitle(t.privacy),
          Card(
            child: Column(
              children: [
                ListTile(
                  leading: const Icon(Icons.download_outlined),
                  title: Text(t.exportData),
                  onTap: () => _export(s),
                ),
                ListTile(
                  leading: const Icon(Icons.delete_sweep_outlined),
                  title: Text(t.clearHistory),
                  onTap: () => _guard(() async {
                    await s.api.clearHistory();
                    await s.refresh();
                  }),
                ),
                ListTile(
                  leading: Icon(Icons.delete_forever_outlined, color: theme.colorScheme.error),
                  title: Text(t.deleteAccount, style: TextStyle(color: theme.colorScheme.error)),
                  onTap: () => _deleteAccount(s),
                ),
              ],
            ),
          ),
          const SizedBox(height: 16),
          OutlinedButton.icon(onPressed: s.signOut, icon: const Icon(Icons.logout), label: Text(t.signOut)),
        ],
      ),
    );
  }
}
