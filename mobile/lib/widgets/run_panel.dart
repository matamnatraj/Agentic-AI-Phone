import 'package:flutter/material.dart';

import '../api/models.dart';
import '../l10n/gen/app_localizations.dart';
import '../screens/run_screen.dart';
import '../state/app_state.dart';
import 'approval_card.dart';
import 'common.dart';

/// Agent run shown inline in a conversation: progress, pending approvals, and a link to details.
class RunPanel extends StatefulWidget {
  const RunPanel({super.key, required this.runId, this.onFinished});

  final String runId;

  /// Called once the run reaches a final state after the user's decisions.
  final VoidCallback? onFinished;

  @override
  State<RunPanel> createState() => _RunPanelState();
}

class _RunPanelState extends State<RunPanel> {
  AgentRun? _run;
  String? _busyId;
  bool _approvingAll = false;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    try {
      final run = await AppScope.read(context).api.run(widget.runId);
      if (mounted) setState(() => _run = run);
    } catch (e) {
      if (mounted) showError(context, e);
    }
  }

  Future<void> _decide(Approval a, bool approve) async {
    final s = AppScope.read(context);
    setState(() => _busyId = a.id);
    try {
      final wasFinished = _run?.isFinished ?? false;
      final run = await s.api.decide(a.id, approve: approve);
      if (!mounted) return;
      setState(() => _run = run);
      s.refresh().ignore();
      if (run.isFinished && !wasFinished) widget.onFinished?.call();
    } catch (e) {
      if (mounted) showError(context, e);
      await _load();
    } finally {
      if (mounted) setState(() => _busyId = null);
    }
  }

  Future<void> _approveAll() async {
    setState(() => _approvingAll = true);
    for (final a in List.of(_run!.pendingApprovals)) {
      if (!mounted) return;
      await _decide(a, true);
    }
    if (mounted) setState(() => _approvingAll = false);
  }

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    final run = _run;
    if (run == null) {
      return const Padding(padding: EdgeInsets.all(12), child: LinearProgressIndicator());
    }
    final theme = Theme.of(context);
    final actions = run.steps.where((s) => s.risk != Risk.low).toList();
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Row(
          children: [
            Icon(Icons.auto_awesome, size: 16, color: statusColor(context, run.status)),
            const SizedBox(width: 6),
            Text(
              runStatusLabel(t, run.status),
              style: theme.textTheme.labelLarge?.copyWith(color: statusColor(context, run.status)),
            ),
            const Spacer(),
            TextButton(
              onPressed: () =>
                  Navigator.of(context)
                      .push(MaterialPageRoute(builder: (_) => RunScreen(runId: run.id)))
                      .then((_) => _load()),
              child: Text(t.steps),
            ),
          ],
        ),
        if (run.pendingApprovals.length > 1)
          Padding(
            padding: const EdgeInsets.only(bottom: 8),
            child: FilledButton.tonal(
              key: const ValueKey('approve-all'),
              onPressed: _approvingAll || _busyId != null ? null : _approveAll,
              child: Text(t.approveAll),
            ),
          ),
        for (final a in run.pendingApprovals)
          Padding(
            padding: const EdgeInsets.only(bottom: 8),
            child: ApprovalCard(approval: a, busy: _busyId == a.id, onDecide: (ok) => _decide(a, ok)),
          ),
        if (run.pendingApprovals.isEmpty && actions.isNotEmpty)
          Wrap(
            spacing: 6,
            runSpacing: 6,
            children: [
              for (final s in actions)
                Chip(
                  avatar: Icon(toolIcon(s.tool), size: 16, color: statusColor(context, s.status)),
                  label: Text(toolLabel(s.tool)),
                  visualDensity: VisualDensity.compact,
                ),
            ],
          ),
      ],
    );
  }
}
