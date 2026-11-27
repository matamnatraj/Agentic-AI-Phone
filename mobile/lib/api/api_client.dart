import 'dart:convert';
import 'dart:math';

import 'package:http/http.dart' as http;

import 'models.dart';

/// Error body from the backend: {"error": {"code", "message", "request_id"}}.
class ApiException implements Exception {
  ApiException(this.status, this.code, this.message);

  final int status;
  final String code;
  final String message;

  bool get isQuota => code == 'quota_exceeded';
  bool get needsUpgrade => code == 'plan_upgrade_required';
  bool get unauthorized => status == 401;

  @override
  String toString() => message;
}

typedef TokenProvider = Future<String?> Function();

/// Thin, typed client for the backend REST API.
class ApiClient {
  ApiClient({required this.baseUrl, required this.token, http.Client? httpClient})
    : _http = httpClient ?? http.Client();

  final String baseUrl;
  final TokenProvider token;
  final http.Client _http;
  final _rand = Random.secure();

  /// Unique per user action; the server uses it to make retries safe.
  String newIdempotencyKey() => List.generate(16, (_) => _rand.nextInt(256).toRadixString(16).padLeft(2, '0')).join();

  Future<dynamic> _send(
    String method,
    String path, {
    Object? body,
    Map<String, String>? query,
    bool idempotent = false,
  }) async {
    final uri = Uri.parse('$baseUrl$path').replace(queryParameters: query);
    final t = await token();
    final headers = <String, String>{
      'Accept': 'application/json',
      if (body != null) 'Content-Type': 'application/json',
      if (t != null) 'Authorization': 'Bearer $t',
      if (idempotent) 'Idempotency-Key': newIdempotencyKey(),
    };
    final req = http.Request(method, uri)..headers.addAll(headers);
    if (body != null) req.body = jsonEncode(body);
    final http.Response res;
    try {
      res = await http.Response.fromStream(await _http.send(req).timeout(const Duration(seconds: 45)));
    } on Exception {
      throw ApiException(0, 'network', 'Could not reach the server. Check your connection.');
    }
    if (res.statusCode == 204 || res.body.isEmpty) return null;
    final decoded = jsonDecode(utf8.decode(res.bodyBytes));
    if (res.statusCode >= 400) {
      final err = decoded is Map ? decoded['error'] as Map? : null;
      throw ApiException(
        res.statusCode,
        err?['code'] as String? ?? 'error',
        err?['message'] as String? ?? 'Request failed (${res.statusCode})',
      );
    }
    return decoded;
  }

  Map<String, dynamic> _obj(Object? v) => Map<String, dynamic>.from(v as Map);
  List<Map<String, dynamic>> _arr(Object? v) => (v as List).map((e) => Map<String, dynamic>.from(e as Map)).toList();

  // ---------------------------------------------------------------- profile
  Future<Profile> me() async => Profile.fromJson(_obj(await _send('GET', '/v1/users/me')));

  Future<Profile> updateMe(Map<String, Object?> patch) async =>
      Profile.fromJson(_obj(await _send('PATCH', '/v1/users/me', body: patch)));

  Future<Usage> usage() async => Usage.fromJson(_obj(await _send('GET', '/v1/usage')));

  // ---------------------------------------------------------------- chat
  Future<ChatMessage> sendMessage(String content, {String? conversationId, String? language}) async =>
      ChatMessage.fromJson(
        _obj(
          await _send(
            'POST',
            '/v1/chat/messages',
            idempotent: true,
            body: {'content': content, 'conversation_id': ?conversationId, 'language': ?language},
          ),
        ),
      );

  Future<List<ConversationSummary>> conversations() async =>
      _arr(await _send('GET', '/v1/conversations')).map(ConversationSummary.fromJson).toList();

  Future<Conversation> conversation(String id) async =>
      Conversation.fromJson(_obj(await _send('GET', '/v1/conversations/$id')));

  Future<void> deleteConversation(String id) => _send('DELETE', '/v1/conversations/$id');

  Future<void> clearHistory() => _send('DELETE', '/v1/conversations');

  // ---------------------------------------------------------------- agent runs & approvals
  Future<AgentRun> run(String id) async => AgentRun.fromJson(_obj(await _send('GET', '/v1/agents/runs/$id')));

  Future<List<RunSummary>> runs() async =>
      _arr(await _send('GET', '/v1/agents/runs')).map(RunSummary.fromJson).toList();

  Future<AgentRun> cancelRun(String id) async =>
      AgentRun.fromJson(_obj(await _send('POST', '/v1/agents/runs/$id/cancel')));

  Future<List<Approval>> pendingApprovals() async =>
      _arr(await _send('GET', '/v1/approvals')).map(Approval.fromJson).toList();

  Future<AgentRun> decide(String approvalId, {required bool approve}) async =>
      AgentRun.fromJson(_obj(await _send('POST', '/v1/approvals/$approvalId/${approve ? 'approve' : 'reject'}')));

  Future<List<Map<String, dynamic>>> tools() async => _arr(await _send('GET', '/v1/tools'));

  // ---------------------------------------------------------------- tasks & reminders
  Future<List<TaskItem>> tasks({String status = 'open'}) async =>
      _arr(await _send('GET', '/v1/tasks', query: {'status': status})).map(TaskItem.fromJson).toList();

  Future<TaskItem> createTask(String title, {DateTime? dueAt}) async => TaskItem.fromJson(
    _obj(
      await _send(
        'POST',
        '/v1/tasks',
        idempotent: true,
        body: {'title': title, if (dueAt != null) 'due_at': dueAt.toUtc().toIso8601String()},
      ),
    ),
  );

  Future<TaskItem> setTaskDone(String id, bool done) async =>
      TaskItem.fromJson(_obj(await _send('PATCH', '/v1/tasks/$id', body: {'status': done ? 'done' : 'open'})));

  Future<void> deleteTask(String id) => _send('DELETE', '/v1/tasks/$id');

  Future<List<Reminder>> reminders() async => _arr(await _send('GET', '/v1/reminders')).map(Reminder.fromJson).toList();

  Future<void> cancelReminder(String id) => _send('DELETE', '/v1/reminders/$id');

  // ---------------------------------------------------------------- memory
  Future<MemoryState> memory() async => MemoryState.fromJson(_obj(await _send('GET', '/v1/memory')));

  Future<MemoryItem> addMemory(String content) async => MemoryItem.fromJson(
    _obj(await _send('POST', '/v1/memory', body: {'content': content, 'memory_type': 'profile'})),
  );

  Future<MemoryItem> editMemory(String id, String content) async =>
      MemoryItem.fromJson(_obj(await _send('PATCH', '/v1/memory/$id', body: {'content': content})));

  Future<void> deleteMemory(String id) => _send('DELETE', '/v1/memory/$id');

  Future<void> clearMemory() => _send('DELETE', '/v1/memory');

  // ---------------------------------------------------------------- integrations
  Future<List<IntegrationCard>> integrations() async =>
      _arr(await _send('GET', '/v1/integrations')).map(IntegrationCard.fromJson).toList();

  Future<Uri> connectGoogle(String feature) async {
    final r = _obj(await _send('POST', '/v1/integrations/google/connect', query: {'feature': feature}));
    return Uri.parse(r['authorization_url'] as String);
  }

  Future<void> disconnectGoogle() => _send('DELETE', '/v1/integrations/google');

  // ---------------------------------------------------------------- billing
  Future<List<PlanInfo>> plans() async => _arr(await _send('GET', '/v1/plans')).map(PlanInfo.fromJson).toList();

  Future<SubscriptionInfo> subscription() async =>
      SubscriptionInfo.fromJson(_obj(await _send('GET', '/v1/subscriptions')));

  Future<SubscriptionInfo> verifyPurchase({
    required String platform,
    required String productId,
    required String token,
  }) async => SubscriptionInfo.fromJson(
    _obj(
      await _send(
        'POST',
        '/v1/subscriptions/verify',
        body: {'platform': platform, 'product_id': productId, 'token': token},
      ),
    ),
  );

  // ---------------------------------------------------------------- devices & account
  Future<void> registerDevice({required String platform, String? pushToken, String? appVersion}) =>
      _send('POST', '/v1/devices', body: {'platform': platform, 'push_token': ?pushToken, 'app_version': ?appVersion});

  Future<Map<String, dynamic>> exportData() async => _obj(await _send('GET', '/v1/account/export'));

  Future<void> deleteAccount() => _send('POST', '/v1/account/deletion', body: {'confirm': 'DELETE'});
}
