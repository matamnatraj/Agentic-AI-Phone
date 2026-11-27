// Typed views of the backend's JSON (see backend/docs/openapi.json).

DateTime? _date(Object? v) => v == null ? null : DateTime.parse(v as String).toLocal();
Map<String, dynamic> _map(Object? v) => v == null ? {} : Map<String, dynamic>.from(v as Map);
List<T> _list<T>(Object? v, T Function(Map<String, dynamic>) f) =>
    (v as List? ?? const []).map((e) => f(Map<String, dynamic>.from(e as Map))).toList();

class Profile {
  Profile({
    required this.id,
    required this.email,
    required this.displayName,
    required this.language,
    required this.timezone,
    required this.memoryEnabled,
    required this.autoApproveTools,
    required this.plan,
  });

  factory Profile.fromJson(Map<String, dynamic> j) => Profile(
        id: j['id'] as String,
        email: j['email'] as String?,
        displayName: j['display_name'] as String? ?? '',
        language: j['language'] as String? ?? 'en',
        timezone: j['timezone'] as String? ?? 'UTC',
        memoryEnabled: j['memory_enabled'] as bool? ?? true,
        autoApproveTools: List<String>.from(j['auto_approve_tools'] as List? ?? const []),
        plan: j['plan'] as String? ?? 'free',
      );

  final String id;
  final String? email;
  final String displayName;
  final String language;
  final String timezone;
  final bool memoryEnabled;
  final List<String> autoApproveTools;
  final String plan;
}

class ChatMessage {
  ChatMessage({
    required this.id,
    required this.conversationId,
    required this.role,
    required this.content,
    required this.createdAt,
    this.runId,
  });

  factory ChatMessage.fromJson(Map<String, dynamic> j) => ChatMessage(
        id: j['id'] as String,
        conversationId: j['conversation_id'] as String,
        role: j['role'] as String,
        content: j['content'] as String,
        runId: j['run_id'] as String?,
        createdAt: _date(j['created_at']) ?? DateTime.now(),
      );

  final String id;
  final String conversationId;
  final String role;
  final String content;
  final String? runId;
  final DateTime createdAt;

  bool get isUser => role == 'user';
}

class ConversationSummary {
  ConversationSummary({required this.id, required this.title, required this.updatedAt});

  factory ConversationSummary.fromJson(Map<String, dynamic> j) => ConversationSummary(
        id: j['id'] as String,
        title: j['title'] as String,
        updatedAt: _date(j['updated_at']) ?? DateTime.now(),
      );

  final String id;
  final String title;
  final DateTime updatedAt;
}

class Conversation {
  Conversation({required this.id, required this.title, required this.messages});

  factory Conversation.fromJson(Map<String, dynamic> j) => Conversation(
        id: j['id'] as String,
        title: j['title'] as String,
        messages: _list(j['messages'], ChatMessage.fromJson),
      );

  final String id;
  final String title;
  final List<ChatMessage> messages;
}

enum Risk { low, medium, high, critical }

Risk _risk(Object? v) => Risk.values.firstWhere((r) => r.name == v, orElse: () => Risk.low);

class Approval {
  Approval({
    required this.id,
    required this.runId,
    required this.stepId,
    required this.tool,
    required this.risk,
    required this.description,
    required this.reason,
    required this.rationale,
    required this.args,
    required this.preview,
    required this.status,
    required this.expiresAt,
  });

  factory Approval.fromJson(Map<String, dynamic> j) {
    final action = _map(j['proposed_action']);
    return Approval(
      id: j['id'] as String,
      runId: j['run_id'] as String,
      stepId: j['step_id'] as String,
      tool: j['tool'] as String,
      risk: _risk(j['risk_level']),
      description: action['description'] as String? ?? '',
      reason: action['reason'] as String? ?? '',
      rationale: action['rationale'] as String? ?? '',
      args: _map(action['args']),
      preview: _map(action['preview']),
      status: j['status'] as String,
      expiresAt: _date(j['expires_at']),
    );
  }

  final String id;
  final String runId;
  final String stepId;
  final String tool;
  final Risk risk;
  final String description;
  final String reason;
  final String rationale;
  final Map<String, dynamic> args;

  /// Backend-computed view of the action (e.g. the real email recipient). Prefer it over [args].
  final Map<String, dynamic> preview;
  final String status;
  final DateTime? expiresAt;

  Map<String, dynamic> get details => preview.isNotEmpty ? preview : args;
}

class RunStep {
  RunStep({
    required this.id,
    required this.round,
    required this.tool,
    required this.status,
    required this.rationale,
    required this.risk,
    required this.verified,
    this.error,
  });

  factory RunStep.fromJson(Map<String, dynamic> j) => RunStep(
        id: j['id'] as String,
        round: j['round'] as int,
        tool: j['tool'] as String,
        status: j['status'] as String,
        rationale: j['rationale'] as String? ?? '',
        risk: _risk(j['risk_level']),
        verified: j['verified'] as bool? ?? false,
        error: j['error'] as String?,
      );

  final String id;
  final int round;
  final String tool;
  final String status;
  final String rationale;
  final Risk risk;
  final bool verified;
  final String? error;
}

class AgentRun {
  AgentRun({
    required this.id,
    required this.status,
    required this.goal,
    required this.steps,
    required this.pendingApprovals,
    required this.createdAt,
    this.summary,
    this.error,
    this.conversationId,
  });

  factory AgentRun.fromJson(Map<String, dynamic> j) => AgentRun(
        id: j['run_id'] as String,
        status: j['status'] as String,
        goal: j['goal'] as String,
        conversationId: j['conversation_id'] as String?,
        steps: _list(j['steps'], RunStep.fromJson),
        pendingApprovals: _list(j['pending_approvals'], Approval.fromJson),
        summary: j['summary'] as String?,
        error: j['error'] as String?,
        createdAt: _date(j['created_at']) ?? DateTime.now(),
      );

  final String id;
  final String status;
  final String goal;
  final String? conversationId;
  final List<RunStep> steps;
  final List<Approval> pendingApprovals;
  final String? summary;
  final String? error;
  final DateTime createdAt;

  bool get isFinished => const {'completed', 'failed', 'cancelled'}.contains(status);
}

class RunSummary {
  RunSummary({required this.id, required this.goal, required this.status, required this.createdAt});

  factory RunSummary.fromJson(Map<String, dynamic> j) => RunSummary(
        id: j['run_id'] as String,
        goal: j['goal'] as String,
        status: j['status'] as String,
        createdAt: _date(j['created_at']) ?? DateTime.now(),
      );

  final String id;
  final String goal;
  final String status;
  final DateTime createdAt;
}

class TaskItem {
  TaskItem({required this.id, required this.title, required this.status, required this.source, this.dueAt});

  factory TaskItem.fromJson(Map<String, dynamic> j) => TaskItem(
        id: j['id'] as String,
        title: j['title'] as String,
        status: j['status'] as String,
        source: j['source'] as String? ?? 'user',
        dueAt: _date(j['due_at']),
      );

  final String id;
  final String title;
  final String status;
  final String source;
  final DateTime? dueAt;

  bool get done => status == 'done';
}

class Reminder {
  Reminder({required this.id, required this.text, required this.scheduledAt});

  factory Reminder.fromJson(Map<String, dynamic> j) => Reminder(
        id: j['id'] as String,
        text: j['text'] as String,
        scheduledAt: _date(j['scheduled_at'])!,
      );

  final String id;
  final String text;
  final DateTime scheduledAt;
}

class MemoryItem {
  MemoryItem({required this.id, required this.type, required this.content, required this.source, this.key});

  factory MemoryItem.fromJson(Map<String, dynamic> j) => MemoryItem(
        id: j['id'] as String,
        type: j['memory_type'] as String,
        key: j['key'] as String?,
        content: j['content'] as String,
        source: j['source'] as String,
      );

  final String id;
  final String type;
  final String? key;
  final String content;
  final String source;
}

class MemoryState {
  MemoryState({required this.enabled, required this.items});

  factory MemoryState.fromJson(Map<String, dynamic> j) =>
      MemoryState(enabled: j['enabled'] as bool, items: _list(j['items'], MemoryItem.fromJson));

  final bool enabled;
  final List<MemoryItem> items;
}

class IntegrationCard {
  IntegrationCard({
    required this.id,
    required this.name,
    required this.feature,
    required this.status,
    required this.availableOnPlan,
    required this.minPlan,
    this.accountEmail,
  });

  factory IntegrationCard.fromJson(Map<String, dynamic> j) => IntegrationCard(
        id: j['id'] as String,
        name: j['name'] as String,
        feature: j['feature'] as String,
        status: j['status'] as String,
        accountEmail: j['account_email'] as String?,
        availableOnPlan: j['available_on_plan'] as bool,
        minPlan: j['min_plan'] as String,
      );

  final String id;
  final String name;
  final String feature;
  final String status; // connected | demo | not_connected | error | on_device
  final String? accountEmail;
  final bool availableOnPlan;
  final String minPlan;
}

class PlanInfo {
  PlanInfo({
    required this.id,
    required this.name,
    required this.priceInr,
    required this.chatMessages,
    required this.agentRuns,
    required this.memoryItems,
    required this.features,
  });

  factory PlanInfo.fromJson(Map<String, dynamic> j) => PlanInfo(
        id: j['id'] as String,
        name: j['name'] as String,
        priceInr: j['price_inr_month'] as int,
        chatMessages: j['chat_messages_per_month'] as int,
        agentRuns: j['agent_runs_per_month'] as int,
        memoryItems: j['memory_items_max'] as int,
        features: List<String>.from(j['features'] as List),
      );

  final String id;
  final String name;
  final int priceInr;
  final int chatMessages;
  final int agentRuns;
  final int memoryItems;
  final List<String> features;
}

class Usage {
  Usage({required this.plan, required this.chatUsed, required this.chatLimit, required this.runsUsed, required this.runsLimit});

  factory Usage.fromJson(Map<String, dynamic> j) => Usage(
        plan: j['plan'] as String,
        chatUsed: _map(j['chat_messages'])['used'] as int,
        chatLimit: _map(j['chat_messages'])['limit'] as int,
        runsUsed: _map(j['agent_runs'])['used'] as int,
        runsLimit: _map(j['agent_runs'])['limit'] as int,
      );

  final String plan;
  final int chatUsed;
  final int chatLimit;
  final int runsUsed;
  final int runsLimit;
}

class SubscriptionInfo {
  SubscriptionInfo({required this.plan, required this.status, this.periodEnd, this.platform});

  factory SubscriptionInfo.fromJson(Map<String, dynamic> j) => SubscriptionInfo(
        plan: j['plan'] as String,
        status: j['status'] as String,
        platform: j['platform'] as String?,
        periodEnd: _date(j['current_period_end']),
      );

  final String plan;
  final String status;
  final String? platform;
  final DateTime? periodEnd;
}
