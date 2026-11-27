// The app's models must parse what the backend really returns (recorded fixtures).
import 'package:assistant/api/models.dart';
import 'package:flutter_test/flutter_test.dart';

import 'fake_backend.dart';

void main() {
  final fx = loadFixtures();
  Map<String, dynamic> obj(String k) => Map<String, dynamic>.from(fx[k] as Map);
  List<Map<String, dynamic>> arr(String k) => (fx[k] as List).map((e) => Map<String, dynamic>.from(e as Map)).toList();

  test('profile', () {
    final p = Profile.fromJson(obj('me'));
    expect(p.displayName, 'Alice');
    expect(p.timezone, 'Asia/Kolkata');
    expect(p.plan, 'pro');
  });

  test('agent reply links to a run awaiting approval', () {
    final m = ChatMessage.fromJson(obj('chat_agent_reply'));
    expect(m.runId, isNotNull);
    final run = AgentRun.fromJson(obj('run_awaiting'));
    expect(run.status, 'awaiting_approval');
    expect(run.pendingApprovals.map((a) => a.tool).toSet(), {
      'calendar.create_event',
      'email.send_reply',
      'tasks.create',
    });
    final email = run.pendingApprovals.firstWhere((a) => a.tool == 'email.send_reply');
    expect(email.risk, Risk.high);
    expect(email.details['to'], 'priya@acme.example'); // backend-computed preview wins over raw args
    expect(run.steps.where((s) => s.round == 0).every((s) => s.status == 'succeeded'), isTrue);
  });

  test('completed run and conversation', () {
    final run = AgentRun.fromJson(obj('run_after_decision'));
    expect(run.isFinished, isTrue);
    expect(run.pendingApprovals, isEmpty);
    expect(run.summary, contains('Done: email reply to priya@acme.example'));
    final c = Conversation.fromJson(obj('conversation'));
    expect(c.messages.map((m) => m.role), ['user', 'assistant', 'assistant']);
  });

  test('lists', () {
    expect(arr('conversations').map(ConversationSummary.fromJson), isNotEmpty);
    expect(arr('runs').map(RunSummary.fromJson).first.goal, isNotEmpty);
    expect(arr('tasks').map(TaskItem.fromJson).map((t) => t.title), contains('Submit GST return'));
    expect(arr('reminders').map(Reminder.fromJson).single.text, 'call mom');
    expect(MemoryState.fromJson(obj('memory')).items.single.content, 'Vegetarian');
    final cards = arr('integrations').map(IntegrationCard.fromJson).toList();
    expect(cards.map((c) => c.feature), containsAll(['calendar', 'email', 'share']));
    final plans = arr('plans').map(PlanInfo.fromJson).toList();
    expect(plans.map((p) => p.priceInr), [0, 199, 499, 999]);
    final usage = Usage.fromJson(obj('usage'));
    expect(usage.runsUsed, 2);
    expect(SubscriptionInfo.fromJson(obj('subscription')).plan, 'pro');
  });

  test('error body shape', () {
    final err = obj('error_not_found')['error'] as Map;
    expect(err['code'], 'not_found');
    expect(err['message'], isA<String>());
  });
}
