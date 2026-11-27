import 'package:flutter/material.dart';

import '../api/models.dart';
import '../l10n/gen/app_localizations.dart';
import '../state/app_state.dart';
import '../widgets/approval_card.dart';
import '../widgets/common.dart';

/// DPR Screen 3: the instruction, the plan, each step's status, pending approvals, cancel, result.
class RunScreen extends StatefulWidget {
  const RunScreen({super.key, required this.runId});

  final String runId;

  @override
  State<RunScreen> createState() => _RunScreenState();
}

class _RunScreenState extends State<RunScreen> {
  final _key = GlobalKey<State>();
  AgentRun? _run;
  String? _busy;

  Future<AgentRun> _load() async {
    final run = await AppScope.read(context).api.run(widget.runId);
    _run = run;
    return run;
  }

  Future<void> _act(Future<AgentRun> Function() call, String busyId) async {
    setState(() => _busy = busyId);
    try {
      final run = await call();
      if (mounted) setState(() => _run = run);
      if (mounted) AppScope.read(context).refresh().ignore();
    } catch (e) {
      if (mounted) showError(context, e);
    } finally {
      if (mounted) setState(() => _busy = null);
    }
  }

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    final api = AppScope.of(context).api;
    return Scaffold(
      appBar: AppBar(title: Text(t.plan)),
      body: AsyncView<AgentRun>(
        key: _key,
        load: _load,
        builder: (context, loaded, reload) {
          final run = _run ?? loaded;
          final theme = Theme.of(context);
          final rounds = <int, List<RunStep>>{};
          for (final s in run.steps) {
            rounds.putIfAbsent(s.round, () => []).add(s);
          }
          return ListView(
            padding: const EdgeInsets.all(16),
            children: [
              Text('“${run.goal}”', style: theme.textTheme.titleLarge?.copyWith(fontWeight: FontWeight.w700)),
              const SizedBox(height: 6),
              Row(
                children: [
                  Icon(Icons.circle, size: 10, color: statusColor(context, run.status)),
                  const SizedBox(width: 6),
                  Text(runStatusLabel(t, run.status)),
                ],
              ),
              for (final a in run.pendingApprovals) ...[
                const SizedBox(height: 12),
                ApprovalCard(
                  approval: a,
                  busy: _busy == a.id,
                  onDecide: (ok) => _act(() => api.decide(a.id, approve: ok), a.id),
                ),
              ],
              SectionTitle(t.steps),
              Card(
                child: Column(
                  children: [
                    for (final entry in rounds.entries)
                      for (final s in entry.value)
                        ListTile(
                          leading: Icon(toolIcon(s.tool), color: statusColor(context, s.status)),
                          title: Text(toolLabel(s.tool)),
                          subtitle: Text(
                            [if (s.rationale.isNotEmpty) s.rationale, if (s.error != null) s.error!].join('\n'),
                          ),
                          trailing: Row(
                            mainAxisSize: MainAxisSize.min,
                            children: [
                              if (s.verified) const Tooltip(message: 'Verified', child: Icon(Icons.verified, size: 18)),
                              const SizedBox(width: 4),
                              Text(
                                s.status.replaceAll('_', ' '),
                                style: theme.textTheme.labelSmall?.copyWith(color: statusColor(context, s.status)),
                              ),
                            ],
                          ),
                        ),
                  ],
                ),
              ),
              if (run.summary != null) ...[
                SectionTitle(t.result),
                Card(
                  child: Padding(padding: const EdgeInsets.all(16), child: SelectableText(run.summary!)),
                ),
              ],
              if (run.error != null) ...[
                SectionTitle(t.result),
                Text(run.error!, style: TextStyle(color: theme.colorScheme.error)),
              ],
              if (!run.isFinished) ...[
                const SizedBox(height: 20),
                OutlinedButton.icon(
                  onPressed: _busy != null ? null : () => _act(() => api.cancelRun(run.id), 'cancel'),
                  icon: const Icon(Icons.stop_circle_outlined),
                  label: Text(t.cancelTask),
                ),
              ],
            ],
          );
        },
      ),
    );
  }
}
