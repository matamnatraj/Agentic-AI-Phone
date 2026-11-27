import 'package:assistant/app.dart';
import 'package:assistant/auth/auth_service.dart';
import 'package:assistant/services/billing_service.dart';
import 'package:assistant/state/app_state.dart';
import 'package:assistant/widgets/orb.dart';
import 'package:assistant/screens/home_screen.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'fake_backend.dart';

Future<(FakeBackend, AppState)> pumpApp(WidgetTester tester, {String language = 'en', bool signedIn = true}) async {
  SharedPreferences.setMockInitialValues(signedIn ? {'dev_uid': 'alice'} : {});
  tester.view.physicalSize = const Size(1170, 2532);
  tester.view.devicePixelRatio = 3;
  addTearDown(tester.view.reset);
  // Reduce motion: the assistant orb stops its idle animation, so the UI can settle.
  tester.platformDispatcher.accessibilityFeaturesTestValue = const FakeAccessibilityFeatures(disableAnimations: true);
  addTearDown(tester.platformDispatcher.clearAccessibilityFeaturesTestValue);
  final backend = FakeBackend(language: language);
  final auth = DevAuthService();
  await auth.init();
  final state = AppState(api: backend.api(auth.idToken), auth: auth, voice: FakeVoice(), billing: DevBillingService());
  await tester.pumpWidget(AssistantApp(state: state));
  await tester.pumpAndSettle();
  return (backend, state);
}

void main() {
  testWidgets('dev sign-in leads to home with greeting and suggestions', (tester) async {
    final (backend, _) = await pumpApp(tester, signedIn: false);
    expect(find.text('Development sign-in'), findsOneWidget);
    await tester.enterText(find.byKey(const ValueKey('dev-name')), 'Alice');
    await tester.tap(find.byKey(const ValueKey('dev-sign-in')));
    await tester.pumpAndSettle();
    expect(find.text('Hi Alice, how can I help?'), findsOneWidget);
    expect(find.widgetWithText(SuggestionChip, 'Prepare my day for tomorrow'), findsOneWidget);
    expect(find.text('Home'), findsOneWidget);
    // Every API call carried the dev identity.
    expect(backend.requests.every((r) => r.headers['Authorization'] == 'Bearer dev:alice:alice@example.com'), isTrue);
  });

  testWidgets('prepare my day: approval cards, approve all, verified result in chat', (tester) async {
    final (backend, _) = await pumpApp(tester);
    await tester.tap(find.widgetWithText(SuggestionChip, 'Prepare my day for tomorrow'));
    await tester.pumpAndSettle();

    expect(find.textContaining("I've prepared 3 action(s)"), findsOneWidget);
    expect(find.text('Send email reply'), findsOneWidget);
    expect(find.text('High risk – review carefully'), findsOneWidget);
    expect(find.text('priya@acme.example'), findsWidgets); // recipient from the backend preview
    expect(find.byKey(const ValueKey('approve-all')), findsOneWidget);
    // Chat sends carry an idempotency key so retries are safe.
    expect(
      backend.requests.firstWhere((r) => r.url.path == '/v1/chat/messages').headers['Idempotency-Key'],
      isNotEmpty,
    );

    await tester.tap(find.byKey(const ValueKey('approve-all')));
    await tester.pumpAndSettle();
    expect(backend.count('POST', '/v1/approvals/'), 3);
    expect(find.byKey(const ValueKey('approve-all')), findsNothing);
    expect(find.text('Approve'), findsNothing); // no approval cards left
    await tester.scrollUntilVisible(
      find.textContaining('Done: email reply to priya@acme.example'),
      300,
      scrollable: find.byType(Scrollable).first,
    );
    expect(find.textContaining('Done: email reply to priya@acme.example'), findsOneWidget);
  });

  testWidgets('declining one action only sends that decision', (tester) async {
    final (backend, _) = await pumpApp(tester);
    await tester.tap(find.widgetWithText(SuggestionChip, 'Prepare my day for tomorrow'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Decline').first);
    await tester.pumpAndSettle();
    final decisions = backend.requests.where((r) => r.url.path.startsWith('/v1/approvals/')).toList();
    expect(decisions, hasLength(1));
    expect(decisions.single.url.path, endsWith('/reject'));
    expect(find.byType(FilledButton).evaluate().length, greaterThan(0));
  });

  testWidgets('quota error offers upgrade', (tester) async {
    final (backend, _) = await pumpApp(tester);
    backend.chatQuotaExceeded = true;
    await tester.enterText(find.byKey(const ValueKey('home-input')), 'hello');
    await tester.testTextInput.receiveAction(TextInputAction.send);
    await tester.pumpAndSettle();
    expect(find.text("You've reached this month's limit for your plan."), findsOneWidget);
    expect(find.widgetWithText(SnackBarAction, 'Upgrade'), findsOneWidget);
  });

  testWidgets('Arabic profile switches the whole app to right-to-left', (tester) async {
    await pumpApp(tester, language: 'ar');
    expect(find.text('الرئيسية'), findsOneWidget); // "Home"
    final dir = Directionality.of(tester.element(find.text('الرئيسية')));
    expect(dir, TextDirection.rtl);
  });

  for (final lang in ['hi', 'te', 'es', 'fr']) {
    testWidgets('launch language $lang renders every tab without layout errors', (tester) async {
      await pumpApp(tester, language: lang);
      for (var i = 0; i < 4; i++) {
        await tester.tap(find.byType(NavigationDestination).at(i));
        await tester.pumpAndSettle();
        expect(tester.takeException(), isNull, reason: '$lang tab $i');
      }
    });
  }

  testWidgets('changing language in profile updates the UI', (tester) async {
    final (backend, _) = await pumpApp(tester);
    await tester.tap(find.text('Profile'));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const ValueKey('language-tile')));
    await tester.pumpAndSettle();
    await tester.tap(find.text('हिन्दी'));
    await tester.pumpAndSettle();
    expect(backend.language, 'hi');
    expect(find.text('प्रोफ़ाइल'), findsWidgets); // "Profile" in Hindi
  });

  testWidgets('memory: list and clear', (tester) async {
    final (backend, _) = await pumpApp(tester);
    await tester.tap(find.text('Profile'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Memory'));
    await tester.pumpAndSettle();
    expect(find.text('Vegetarian'), findsOneWidget);
    expect(find.text('Added by you'), findsOneWidget);
    await tester.tap(find.text('Delete all memory'));
    await tester.pumpAndSettle();
    expect(backend.count('DELETE', '/v1/memory'), 1);
    expect(find.text('Nothing saved yet'), findsOneWidget);
  });

  testWidgets('paywall lists plans and buying refreshes the plan', (tester) async {
    final (backend, state) = await pumpApp(tester);
    backend.plan = 'free';
    await state.refreshProfile();
    await tester.tap(find.text('Profile'));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const ValueKey('open-paywall')));
    await tester.pumpAndSettle();
    for (final name in ['Free', 'Starter', 'Pro', 'Premium']) {
      expect(find.text(name), findsOneWidget);
    }
    expect(find.text('₹499/month'), findsOneWidget);
    await tester.scrollUntilVisible(
      find.byKey(const ValueKey('buy-pro')),
      200,
      scrollable: find.byType(Scrollable).last,
    );
    await tester.tap(find.byKey(const ValueKey('buy-pro')));
    await tester.pumpAndSettle();
    expect(backend.count('POST', '/v1/subscriptions/verify'), 1);
    expect(state.plan, 'pro');
  });

  testWidgets('agents tab shows capabilities and connected services', (tester) async {
    await pumpApp(tester);
    await tester.tap(find.text('Agents'));
    await tester.pumpAndSettle();
    expect(find.text('Create calendar event'), findsOneWidget);
    expect(find.text('Transfer money'), findsNothing); // critical tools are never offered
    await tester.scrollUntilVisible(find.text('Gmail'), 300, scrollable: find.byType(Scrollable).first);
    expect(find.text('Using demo data'), findsWidgets);
  });

  testWidgets('activities tab shows tasks, reminders and history', (tester) async {
    await pumpApp(tester);
    await tester.tap(find.text('Activities'));
    await tester.pumpAndSettle();
    expect(find.text('Submit GST return'), findsOneWidget);
    await tester.tap(find.text('Reminders'));
    await tester.pumpAndSettle();
    expect(find.text('call mom'), findsOneWidget);
    await tester.tap(find.text('History'));
    await tester.pumpAndSettle();
    expect(find.text('Prepare my day for tomorrow'), findsWidgets);
  });

  testWidgets('voice screen returns the transcript into a chat', (tester) async {
    final (backend, _) = await pumpApp(tester);
    await tester.tap(find.byType(AssistantOrb).first);
    await tester.pumpAndSettle();
    // FakeVoice recognises "Prepare my day for tomorrow" and finishes automatically.
    expect(backend.count('POST', '/v1/chat/messages'), 1);
    expect(find.textContaining("I've prepared 3 action(s)"), findsOneWidget);
  });

  testWidgets('large accessibility text (200%) renders every tab without layout errors', (tester) async {
    tester.platformDispatcher.textScaleFactorTestValue = 2.0;
    addTearDown(tester.platformDispatcher.clearTextScaleFactorTestValue);
    await pumpApp(tester);
    for (var i = 0; i < 4; i++) {
      await tester.tap(find.byType(NavigationDestination).at(i));
      await tester.pumpAndSettle();
      expect(tester.takeException(), isNull, reason: 'tab $i');
    }
  });
}
