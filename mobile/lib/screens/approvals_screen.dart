import 'package:flutter/material.dart';

import '../api/models.dart';
import '../l10n/gen/app_localizations.dart';
import '../state/app_state.dart';
import '../widgets/approval_card.dart';
import '../widgets/common.dart';

/// Every action waiting for the user, across runs (opened from Home or a push notification).
class ApprovalsScreen extends StatefulWidget {
  const ApprovalsScreen({super.key});

  @override
  State<ApprovalsScreen> createState() => _ApprovalsScreenState();
}

class _ApprovalsScreenState extends State<ApprovalsScreen> {
  List<Approval>? _items;
  String? _busy;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    try {
      final items = await AppScope.read(context).api.pendingApprovals();
      if (mounted) setState(() => _items = items);
    } catch (e) {
      if (mounted) showError(context, e);
    }
  }

  Future<void> _decide(Approval a, bool ok) async {
    setState(() => _busy = a.id);
    try {
      await AppScope.read(context).api.decide(a.id, approve: ok);
    } catch (e) {
      if (mounted) showError(context, e);
    }
    await _load();
    if (mounted) setState(() => _busy = null);
  }

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    final items = _items;
    return Scaffold(
      appBar: AppBar(title: Text(t.review)),
      body: items == null
          ? const Center(child: CircularProgressIndicator())
          : RefreshIndicator(
              onRefresh: _load,
              child: ListView(
                padding: const EdgeInsets.all(16),
                children: [
                  if (items.isEmpty) EmptyState(t.statusCompleted, icon: Icons.verified_user_outlined),
                  for (final a in items)
                    Padding(
                      padding: const EdgeInsets.only(bottom: 12),
                      child: ApprovalCard(approval: a, busy: _busy == a.id, onDecide: (ok) => _decide(a, ok)),
                    ),
                ],
              ),
            ),
    );
  }
}
