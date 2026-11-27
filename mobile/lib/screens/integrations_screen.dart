import 'package:flutter/material.dart';
import 'package:url_launcher/url_launcher.dart';

import '../api/models.dart';
import '../l10n/gen/app_localizations.dart';
import '../state/app_state.dart';
import '../theme.dart';
import '../widgets/common.dart';
import 'paywall_screen.dart';

/// DPR Screen 4: integration cards with connect / disconnect.
class IntegrationsList extends StatefulWidget {
  const IntegrationsList({super.key});

  @override
  State<IntegrationsList> createState() => _IntegrationsListState();
}

class _IntegrationsListState extends State<IntegrationsList> with WidgetsBindingObserver {
  List<IntegrationCard>? _cards;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
    _load();
  }

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    super.dispose();
  }

  // Coming back from the Google consent page in the browser: refresh the status.
  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    if (state == AppLifecycleState.resumed) _load();
  }

  Future<void> _load() async {
    try {
      final cards = await AppScope.read(context).api.integrations();
      if (mounted) setState(() => _cards = cards);
    } catch (e) {
      if (mounted) showError(context, e);
    }
  }

  Future<void> _connect(IntegrationCard c) async {
    final api = AppScope.read(context).api;
    if (!c.availableOnPlan) {
      await Navigator.of(context).push(MaterialPageRoute(builder: (_) => const PaywallScreen()));
      return _load();
    }
    try {
      final url = await api.connectGoogle(c.feature);
      await launchUrl(url, mode: LaunchMode.inAppBrowserView);
    } catch (e) {
      if (mounted) showError(context, e);
    }
  }

  Future<void> _disconnect() async {
    try {
      await AppScope.read(context).api.disconnectGoogle();
    } catch (e) {
      if (mounted) showError(context, e);
    }
    await _load();
  }

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    final cards = _cards;
    if (cards == null) return const Padding(padding: EdgeInsets.all(24), child: LinearProgressIndicator());
    return Card(
      child: Column(
        children: [
          for (final c in cards)
            ListTile(
              key: ValueKey('integration-${c.id}'),
              leading: Icon(switch (c.feature) {
                'calendar' => Icons.event_outlined,
                'email' => Icons.mail_outline,
                _ => Icons.share_outlined,
              }),
              title: Text(c.name),
              subtitle: Text(switch (c.status) {
                'connected' => '${t.connected}${c.accountEmail == null ? '' : ' · ${c.accountEmail}'}',
                'demo' => t.demoData,
                'on_device' => t.onDevice,
                _ => c.availableOnPlan ? t.notConnected : t.needsPlan(c.minPlan),
              }),
              trailing: switch (c.status) {
                'connected' => ConstrainedBox(
                  constraints: const BoxConstraints(maxWidth: 128),
                  child: TextButton(
                    onPressed: _disconnect,
                    child: Text(t.disconnect, overflow: TextOverflow.ellipsis),
                  ),
                ),
                'on_device' => const Icon(Icons.check, color: AppColors.success),
                // Bounded so long translations can't push the tile off-screen.
                _ => ConstrainedBox(
                  constraints: const BoxConstraints(maxWidth: 128),
                  child: FilledButton.tonal(
                    onPressed: () => _connect(c),
                    child: Text(c.availableOnPlan ? t.connect : t.upgrade, overflow: TextOverflow.ellipsis),
                  ),
                ),
              },
            ),
        ],
      ),
    );
  }
}
