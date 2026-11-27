import 'package:flutter/material.dart';

import '../api/api_client.dart';
import '../api/models.dart';
import '../l10n/gen/app_localizations.dart';
import '../screens/paywall_screen.dart';
import '../theme.dart';

IconData toolIcon(String tool) => switch (tool.split('.').first) {
      'calendar' => Icons.event_outlined,
      'email' => Icons.mail_outline,
      'tasks' => Icons.check_circle_outline,
      'reminders' => Icons.alarm_outlined,
      'memory' => Icons.psychology_outlined,
      'payments' => Icons.payments_outlined,
      _ => Icons.extension_outlined,
    };

String toolLabel(String tool) => const {
      'calendar.list_events': 'Read calendar',
      'calendar.find_free_slots': 'Find free time',
      'calendar.create_event': 'Create calendar event',
      'email.search': 'Read email',
      'email.send_reply': 'Send email reply',
      'tasks.list': 'Read tasks',
      'tasks.create': 'Create task',
      'reminders.create': 'Set reminder',
      'memory.save': 'Remember',
      'payments.transfer': 'Transfer money',
    }[tool] ??
    tool;

String runStatusLabel(AppLocalizations t, String status) => switch (status) {
      'planning' => t.statusPlanning,
      'awaiting_approval' => t.statusAwaiting,
      'executing' => t.statusExecuting,
      'completed' => t.statusCompleted,
      'failed' => t.statusFailed,
      'cancelled' => t.statusCancelled,
      _ => status,
    };

Color statusColor(BuildContext context, String status) => switch (status) {
      'succeeded' || 'completed' => AppColors.success,
      'awaiting_approval' || 'approved' || 'planning' || 'executing' || 'running' => AppColors.warning,
      'failed' || 'blocked' => AppColors.danger,
      _ => Theme.of(context).colorScheme.outline,
    };

String riskLabel(AppLocalizations t, Risk r) => switch (r) {
      Risk.low => t.riskLow,
      Risk.medium => t.riskMedium,
      Risk.high => t.riskHigh,
      Risk.critical => t.riskCritical,
    };

Color riskColor(Risk r) => switch (r) {
      Risk.low => AppColors.success,
      Risk.medium => AppColors.warning,
      Risk.high => AppColors.danger,
      Risk.critical => AppColors.danger,
    };

/// Shows an API error; quota and plan errors offer the upgrade screen.
void showError(BuildContext context, Object error) {
  final t = AppLocalizations.of(context);
  final api = error is ApiException ? error : null;
  final upgrade = api != null && (api.isQuota || api.needsUpgrade);
  ScaffoldMessenger.of(context).showSnackBar(SnackBar(
    content: Text(api?.isQuota == true ? t.quotaReached : '$error'),
    action: upgrade
        ? SnackBarAction(
            label: t.upgrade,
            onPressed: () =>
                Navigator.of(context).push(MaterialPageRoute(builder: (_) => const PaywallScreen())))
        : null,
  ));
}

/// Loads data with a spinner, an error state with retry, and pull-to-refresh.
class AsyncView<T> extends StatefulWidget {
  const AsyncView({super.key, required this.load, required this.builder});

  final Future<T> Function() load;
  final Widget Function(BuildContext context, T data, Future<void> Function() reload) builder;

  @override
  State<AsyncView<T>> createState() => _AsyncViewState<T>();
}

class _AsyncViewState<T> extends State<AsyncView<T>> {
  late Future<T> _future = widget.load();

  Future<void> _reload() async {
    final f = widget.load();
    setState(() => _future = f);
    await f.then((_) {}, onError: (_) {});
  }

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    return FutureBuilder<T>(
      future: _future,
      builder: (context, snap) {
        if (snap.hasError) {
          return Center(
            child: Padding(
              padding: const EdgeInsets.all(24),
              child: Column(mainAxisSize: MainAxisSize.min, children: [
                Text(t.somethingWrong, style: Theme.of(context).textTheme.titleMedium),
                const SizedBox(height: 6),
                Text('${snap.error}', textAlign: TextAlign.center),
                const SizedBox(height: 12),
                OutlinedButton(onPressed: _reload, child: Text(t.retry)),
              ]),
            ),
          );
        }
        if (!snap.hasData) return const Center(child: CircularProgressIndicator());
        return RefreshIndicator(onRefresh: _reload, child: widget.builder(context, snap.data as T, _reload));
      },
    );
  }
}

class SectionTitle extends StatelessWidget {
  const SectionTitle(this.text, {super.key, this.trailing});

  final String text;
  final Widget? trailing;

  @override
  Widget build(BuildContext context) => Padding(
        padding: const EdgeInsets.fromLTRB(4, 20, 4, 8),
        child: Row(children: [
          Expanded(
            child: Text(text,
                style: Theme.of(context).textTheme.titleSmall?.copyWith(fontWeight: FontWeight.w700, letterSpacing: .2)),
          ),
          ?trailing,
        ]),
      );
}

class EmptyState extends StatelessWidget {
  const EmptyState(this.text, {super.key, this.icon = Icons.inbox_outlined});

  final String text;
  final IconData icon;

  @override
  Widget build(BuildContext context) => Padding(
        padding: const EdgeInsets.symmetric(vertical: 32),
        child: Column(children: [
          Icon(icon, size: 36, color: Theme.of(context).colorScheme.outline),
          const SizedBox(height: 8),
          Text(text, style: TextStyle(color: Theme.of(context).colorScheme.outline)),
        ]),
      );
}
