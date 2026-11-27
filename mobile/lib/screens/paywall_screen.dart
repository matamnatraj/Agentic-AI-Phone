import 'package:flutter/material.dart';

import '../api/models.dart';
import '../l10n/gen/app_localizations.dart';
import '../services/billing_service.dart';
import '../state/app_state.dart';
import '../theme.dart';
import '../widgets/common.dart';

/// Plans and purchase (DPR section 26). Store price strings are shown when available
/// (localised currency); otherwise the backend's India price.
class PaywallScreen extends StatefulWidget {
  const PaywallScreen({super.key});

  @override
  State<PaywallScreen> createState() => _PaywallScreenState();
}

class _PaywallScreenState extends State<PaywallScreen> {
  String? _buying;

  Future<(List<PlanInfo>, Map<String, String>)> _load() async {
    final s = AppScope.read(context);
    return (await s.api.plans(), await s.billing.prices());
  }

  Future<void> _buy(PlanInfo p) async {
    final s = AppScope.read(context);
    setState(() => _buying = p.id);
    try {
      await s.billing.buy(monthlyProducts[p.id]!);
      await s.refreshProfile();
    } catch (e) {
      if (mounted) showError(context, e);
    } finally {
      if (mounted) setState(() => _buying = null);
    }
  }

  static const _featureNames = {
    'tasks': 'Tasks',
    'reminders': 'Reminders',
    'calendar': 'Google Calendar',
    'email': 'Gmail',
    'priority': 'Priority processing',
  };

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    final s = AppScope.of(context);
    final theme = Theme.of(context);
    return Scaffold(
      appBar: AppBar(title: Text(t.upgrade)),
      body: AsyncView<(List<PlanInfo>, Map<String, String>)>(
        load: _load,
        builder: (context, data, reload) {
          final (plans, prices) = data;
          return ListView(
            padding: const EdgeInsets.all(16),
            children: [
              for (final p in plans)
                Padding(
                  padding: const EdgeInsets.only(bottom: 12),
                  child: Card(
                    key: ValueKey('plan-${p.id}'),
                    shape: p.id == s.plan
                        ? RoundedRectangleBorder(
                            borderRadius: BorderRadius.circular(16),
                            side: BorderSide(color: theme.colorScheme.primary, width: 2),
                          )
                        : null,
                    child: Padding(
                      padding: const EdgeInsets.all(16),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Row(
                            children: [
                              Expanded(
                                child: Text(
                                  p.name,
                                  style: theme.textTheme.titleLarge?.copyWith(fontWeight: FontWeight.w800),
                                ),
                              ),
                              Text(
                                prices[monthlyProducts[p.id]] ?? (p.priceInr == 0 ? '₹0' : t.perMonth(p.priceInr)),
                                style: theme.textTheme.titleMedium,
                              ),
                            ],
                          ),
                          const SizedBox(height: 8),
                          Wrap(
                            spacing: 14,
                            runSpacing: 4,
                            children: [
                              for (final (icon, value) in [
                                (Icons.chat_bubble_outline, p.chatMessages),
                                (Icons.auto_awesome_outlined, p.agentRuns),
                                (Icons.psychology_outlined, p.memoryItems),
                              ])
                                Row(
                                  mainAxisSize: MainAxisSize.min,
                                  children: [Icon(icon, size: 16), const SizedBox(width: 4), Text('$value')],
                                ),
                            ],
                          ),
                          const SizedBox(height: 8),
                          Wrap(
                            spacing: 6,
                            runSpacing: 6,
                            children: [
                              for (final f in p.features)
                                Chip(
                                  avatar: const Icon(Icons.check, size: 16, color: AppColors.success),
                                  label: Text(_featureNames[f] ?? f),
                                  visualDensity: VisualDensity.compact,
                                ),
                            ],
                          ),
                          if (p.id != 'free' && p.id != s.plan) ...[
                            const SizedBox(height: 12),
                            SizedBox(
                              width: double.infinity,
                              child: FilledButton(
                                key: ValueKey('buy-${p.id}'),
                                onPressed: _buying == null ? () => _buy(p) : null,
                                child: _buying == p.id
                                    ? const SizedBox(
                                        width: 18,
                                        height: 18,
                                        child: CircularProgressIndicator(strokeWidth: 2),
                                      )
                                    : Text('${t.upgrade} · ${p.name}'),
                              ),
                            ),
                          ],
                          if (p.id == s.plan)
                            Padding(
                              padding: const EdgeInsets.only(top: 8),
                              child: Text(t.currentPlan, style: TextStyle(color: theme.colorScheme.primary)),
                            ),
                        ],
                      ),
                    ),
                  ),
                ),
              TextButton(onPressed: s.billing.restore, child: Text(t.restorePurchases)),
              Text(
                'Subscriptions renew automatically until cancelled in your store account settings. '
                'Prices include applicable taxes.',
                style: theme.textTheme.bodySmall?.copyWith(color: theme.colorScheme.outline),
                textAlign: TextAlign.center,
              ),
            ],
          );
        },
      ),
    );
  }
}
