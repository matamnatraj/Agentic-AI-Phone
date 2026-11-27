import 'package:flutter/material.dart';

import '../api/models.dart';
import '../l10n/gen/app_localizations.dart';
import 'common.dart';

/// One proposed action awaiting the user's decision. Shows the backend's view of the
/// action (e.g. the real recipient), the risk level and the agent's reason.
class ApprovalCard extends StatelessWidget {
  const ApprovalCard({super.key, required this.approval, required this.onDecide, this.busy = false});

  final Approval approval;
  final Future<void> Function(bool approve) onDecide;
  final bool busy;

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final color = riskColor(approval.risk);
    return Card(
      key: ValueKey('approval-${approval.id}'),
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                CircleAvatar(
                  radius: 18,
                  backgroundColor: color.withValues(alpha: .14),
                  child: Icon(toolIcon(approval.tool), color: color, size: 20),
                ),
                const SizedBox(width: 12),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        toolLabel(approval.tool),
                        style: theme.textTheme.titleSmall?.copyWith(fontWeight: FontWeight.w700),
                      ),
                      Text(riskLabel(t, approval.risk), style: theme.textTheme.labelSmall?.copyWith(color: color)),
                    ],
                  ),
                ),
              ],
            ),
            const SizedBox(height: 12),
            ...approval.details.entries.map((e) => _Field(name: e.key, value: e.value)),
            if (approval.rationale.isNotEmpty) ...[
              const SizedBox(height: 8),
              Text(
                '${t.whyThis}: ${approval.rationale}',
                style: theme.textTheme.bodySmall?.copyWith(color: theme.colorScheme.outline),
              ),
            ],
            const SizedBox(height: 14),
            Row(
              children: [
                Expanded(
                  child: OutlinedButton(onPressed: busy ? null : () => onDecide(false), child: Text(t.reject)),
                ),
                const SizedBox(width: 12),
                Expanded(
                  child: FilledButton(
                    key: ValueKey('approve-${approval.id}'),
                    onPressed: busy ? null : () => onDecide(true),
                    child: busy
                        ? const SizedBox(height: 18, width: 18, child: CircularProgressIndicator(strokeWidth: 2))
                        : Text(t.approve),
                  ),
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }
}

class _Field extends StatelessWidget {
  const _Field({required this.name, required this.value});

  final String name;
  final Object? value;

  static const _labels = {
    'to': 'To',
    'subject': 'Subject',
    'body': 'Message',
    'title': 'Title',
    'start': 'Starts',
    'end': 'Ends',
    'attendees': 'Guests',
    'due_at': 'Due',
    'notes': 'Notes',
    'text': 'Reminder',
    'remind_at': 'When',
    'content': 'Remember',
  };

  static String format(BuildContext context, Object? v) {
    if (v is List) return v.join(', ');
    if (v is String && RegExp(r'^\d{4}-\d{2}-\d{2}T').hasMatch(v)) return formatWallTime(context, v);
    return '$v';
  }

  @override
  Widget build(BuildContext context) {
    if (const {'in_reply_to', 'memory_type', 'key'}.contains(name)) return const SizedBox.shrink();
    final theme = Theme.of(context);
    return Padding(
      padding: const EdgeInsets.only(bottom: 6),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          SizedBox(
            width: 84,
            child: Text(
              _labels[name] ?? name,
              style: theme.textTheme.bodySmall?.copyWith(color: theme.colorScheme.outline),
            ),
          ),
          Expanded(child: SelectableText(format(context, value), style: theme.textTheme.bodyMedium)),
        ],
      ),
    );
  }
}

/// Formats an ISO-8601 time in the offset the backend sent it with (the account's time zone),
/// so the card shows the same wall-clock time as the email or reminder text it accompanies.
String formatWallTime(BuildContext context, String iso) {
  final utc = DateTime.parse(iso).toUtc();
  final m = RegExp(r'([+-])(\d{2}):?(\d{2})$').firstMatch(iso);
  var offset = Duration.zero;
  if (m != null) {
    offset = Duration(hours: int.parse(m.group(2)!), minutes: int.parse(m.group(3)!));
    if (m.group(1) == '-') offset = -offset;
  } else if (!iso.endsWith('Z')) {
    return iso;
  }
  final wall = utc.add(offset); // still a UTC DateTime, but holding the wall-clock fields
  final l = MaterialLocalizations.of(context);
  final time = l.formatTimeOfDay(TimeOfDay(hour: wall.hour, minute: wall.minute));
  return '${l.formatMediumDate(DateTime(wall.year, wall.month, wall.day))} $time';
}
