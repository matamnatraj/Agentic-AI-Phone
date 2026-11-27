import 'package:flutter/material.dart';

import '../l10n/gen/app_localizations.dart';
import '../state/app_state.dart';
import '../widgets/common.dart';
import 'integrations_screen.dart';
import 'paywall_screen.dart';

/// "Agents" tab: what the assistant can do on the user's plan, and connected services.
class AgentsScreen extends StatelessWidget {
  const AgentsScreen({super.key});

  static const _planOrder = ['free', 'starter', 'pro', 'premium'];

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    final s = AppScope.of(context);
    return SafeArea(
      child: AsyncView<List<Map<String, dynamic>>>(
        load: s.api.tools,
        builder: (context, tools, reload) {
          final mine = _planOrder.indexOf(s.plan);
          final visible = tools.where((x) => x['risk_level'] != 'critical').toList();
          return ListView(
            padding: const EdgeInsets.all(16),
            children: [
              Text(
                t.tabAgents,
                style: Theme.of(context).textTheme.headlineSmall?.copyWith(fontWeight: FontWeight.w800),
              ),
              SectionTitle(t.capabilities),
              Card(
                child: Column(
                  children: [
                    for (final tool in visible)
                      Builder(
                        builder: (context) {
                          final minPlan = tool['min_plan'] as String? ?? 'free';
                          final locked = _planOrder.indexOf(minPlan) > mine;
                          final name = tool['name'] as String;
                          return ListTile(
                            leading: Icon(toolIcon(name)),
                            title: Text(toolLabel(name)),
                            subtitle: Text(tool['description'] as String? ?? ''),
                            trailing: locked
                                ? ActionChip(
                                    label: Text(t.needsPlan(minPlan[0].toUpperCase() + minPlan.substring(1))),
                                    onPressed: () =>
                                        Navigator.of(context)
                                            .push(MaterialPageRoute(builder: (_) => const PaywallScreen())),
                                  )
                                : (tool['requires_confirmation'] == true
                                      ? Tooltip(
                                          message: t.riskMedium,
                                          child: const Icon(Icons.verified_user_outlined, size: 20),
                                        )
                                      : null),
                          );
                        },
                      ),
                  ],
                ),
              ),
              SectionTitle(t.integrations),
              const IntegrationsList(),
            ],
          );
        },
      ),
    );
  }
}
