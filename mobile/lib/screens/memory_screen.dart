import 'package:flutter/material.dart';

import '../api/models.dart';
import '../l10n/gen/app_localizations.dart';
import '../state/app_state.dart';
import '../widgets/common.dart';

/// DPR Screen 5: view, edit, delete, disable memory; see where each item came from.
class MemoryScreen extends StatefulWidget {
  const MemoryScreen({super.key});

  @override
  State<MemoryScreen> createState() => _MemoryScreenState();
}

class _MemoryScreenState extends State<MemoryScreen> {
  MemoryState? _state;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    try {
      final st = await AppScope.read(context).api.memory();
      if (mounted) setState(() => _state = st);
    } catch (e) {
      if (mounted) showError(context, e);
    }
  }

  Future<void> _guard(Future<void> Function() f) async {
    try {
      await f();
    } catch (e) {
      if (mounted) showError(context, e);
    }
    await _load();
  }

  Future<String?> _ask(String title, {String initial = ''}) {
    final t = AppLocalizations.of(context);
    final c = TextEditingController(text: initial);
    return showDialog<String>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: Text(title),
        content: TextField(controller: c, autofocus: true, maxLength: 500, maxLines: 3, minLines: 1),
        actions: [
          TextButton(onPressed: () => Navigator.pop(ctx), child: Text(t.cancel)),
          FilledButton(onPressed: () => Navigator.pop(ctx, c.text.trim()), child: Text(t.save)),
        ],
      ),
    );
  }

  String _source(MemoryItem i) => switch (i.source) {
    'agent_approved' => 'Saved by the assistant with your approval',
    _ => 'Added by you',
  };

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    final s = AppScope.of(context);
    final st = _state;
    return Scaffold(
      appBar: AppBar(title: Text(t.memory)),
      floatingActionButton: FloatingActionButton.extended(
        onPressed: () async {
          final text = await _ask(t.addMemory);
          if (text != null && text.isNotEmpty) await _guard(() => s.api.addMemory(text));
        },
        icon: const Icon(Icons.add),
        label: Text(t.addMemory),
      ),
      body: st == null
          ? const Center(child: CircularProgressIndicator())
          : ListView(
              padding: const EdgeInsets.fromLTRB(16, 8, 16, 96),
              children: [
                Text(t.memoryHint, style: TextStyle(color: Theme.of(context).colorScheme.outline)),
                const SizedBox(height: 8),
                SwitchListTile(
                  key: const ValueKey('memory-toggle'),
                  contentPadding: EdgeInsets.zero,
                  title: Text(t.memoryEnabled),
                  value: st.enabled,
                  onChanged: (v) => _guard(() => s.updateProfile({'memory_enabled': v})),
                ),
                if (st.items.isEmpty) EmptyState(t.noMemory, icon: Icons.psychology_outlined),
                for (final i in st.items)
                  Card(
                    margin: const EdgeInsets.only(bottom: 8),
                    child: ListTile(
                      key: ValueKey('memory-${i.id}'),
                      title: Text(i.key == null ? i.content : '${i.key!.replaceAll('_', ' ')}: ${i.content}'),
                      subtitle: Text(_source(i)),
                      trailing: Row(
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          IconButton(
                            tooltip: t.edit,
                            icon: const Icon(Icons.edit_outlined),
                            onPressed: () async {
                              final text = await _ask(t.edit, initial: i.content);
                              if (text != null && text.isNotEmpty) await _guard(() => s.api.editMemory(i.id, text));
                            },
                          ),
                          IconButton(
                            key: ValueKey('memory-delete-${i.id}'),
                            tooltip: t.delete,
                            icon: const Icon(Icons.delete_outline),
                            onPressed: () => _guard(() => s.api.deleteMemory(i.id)),
                          ),
                        ],
                      ),
                    ),
                  ),
                if (st.items.isNotEmpty)
                  TextButton.icon(
                    onPressed: () => _guard(s.api.clearMemory),
                    icon: const Icon(Icons.delete_sweep_outlined),
                    label: Text(t.clearMemory),
                  ),
              ],
            ),
    );
  }
}
