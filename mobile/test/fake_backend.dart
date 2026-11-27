import 'dart:convert';
import 'dart:io';

import 'package:assistant/api/api_client.dart';
import 'package:assistant/services/voice_service.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

/// Real backend responses recorded by backend/scripts/record_mobile_fixtures.py.
Map<String, dynamic> loadFixtures() =>
    jsonDecode(File('test/fixtures/backend_responses.json').readAsStringSync()) as Map<String, dynamic>;

/// A stateful stand-in for the backend, answering with recorded responses.
class FakeBackend {
  FakeBackend({this.language = 'en', this.plan = 'pro'}) {
    final run = _fx['run_awaiting'] as Map<String, dynamic>;
    pending = List<Map<String, dynamic>>.from(run['pending_approvals'] as List);
    memory = List<Map<String, dynamic>>.from((_fx['memory'] as Map)['items'] as List);
  }

  final Map<String, dynamic> _fx = loadFixtures();
  String language;
  String plan;
  late List<Map<String, dynamic>> pending;
  late List<Map<String, dynamic>> memory;
  bool chatQuotaExceeded = false;
  final List<http.Request> requests = [];

  int count(String method, String pathPrefix) =>
      requests.where((r) => r.method == method && r.url.path.startsWith(pathPrefix)).length;

  Map<String, dynamic> _me() => {...(_fx['me'] as Map<String, dynamic>), 'language': language, 'plan': plan};

  http.Response _json(Object? body, [int status = 200]) =>
      http.Response.bytes(utf8.encode(jsonEncode(body)), status, headers: {'content-type': 'application/json'});

  Map<String, dynamic> _runNow() {
    if (pending.isEmpty) return _fx['run_after_decision'] as Map<String, dynamic>;
    return {...(_fx['run_awaiting'] as Map<String, dynamic>), 'pending_approvals': pending};
  }

  http.Client get client => MockClient((req) async {
        requests.add(req);
        final path = req.url.path;
        if (req.headers['Authorization'] == null) return _json({'error': {'code': 'unauthorized', 'message': 'no'}}, 401);
        switch ((req.method, path)) {
          case ('GET', '/v1/users/me'):
            return _json(_me());
          case ('PATCH', '/v1/users/me'):
            final patch = jsonDecode(req.body) as Map<String, dynamic>;
            if (patch['language'] != null) language = patch['language'] as String;
            return _json({..._me(), ...patch});
          case ('GET', '/v1/approvals'):
            return _json(pending);
          case ('GET', '/v1/conversations'):
            return _json(_fx['conversations']);
          case ('POST', '/v1/chat/messages'):
            if (chatQuotaExceeded) {
              return _json({'error': {'code': 'quota_exceeded', 'message': 'limit', 'plan': 'free'}}, 429);
            }
            final content = (jsonDecode(req.body) as Map)['content'] as String;
            return _json(content.toLowerCase().contains('prepare my day')
                ? _fx['chat_agent_reply']
                : _fx['chat_plain_reply'], 201);
          case ('GET', '/v1/agents/runs'):
            return _json(_fx['runs']);
          case ('GET', '/v1/tools'):
            return _json(_fx['tools']);
          case ('GET', '/v1/integrations'):
            return _json(_fx['integrations']);
          case ('GET', '/v1/plans'):
            return _json(_fx['plans']);
          case ('GET', '/v1/usage'):
            return _json(_fx['usage']);
          case ('GET', '/v1/memory'):
            return _json({'enabled': true, 'items': memory});
          case ('DELETE', '/v1/memory'):
            memory.clear();
            return http.Response('', 204);
          case ('POST', '/v1/subscriptions/verify'):
            final productId = (jsonDecode(req.body) as Map)['product_id'] as String;
            plan = productId.split('_').first;
            return _json({'plan': plan, 'status': 'active'});
          case ('GET', '/v1/tasks'):
            return _json(_fx['tasks']);
          case ('GET', '/v1/reminders'):
            return _json(_fx['reminders']);
        }
        if (req.method == 'GET' && path.startsWith('/v1/agents/runs/')) return _json(_runNow());
        if (req.method == 'GET' && path.startsWith('/v1/conversations/')) {
          return _json(pending.isEmpty
              ? _fx['conversation']
              : {...(_fx['conversation'] as Map), 'messages': ((_fx['conversation'] as Map)['messages'] as List).take(2).toList()});
        }
        if (req.method == 'POST' && path.startsWith('/v1/approvals/')) {
          final id = path.split('/')[3];
          pending.removeWhere((a) => a['id'] == id);
          return _json(_runNow());
        }
        if (req.method == 'DELETE' && path.startsWith('/v1/memory/')) {
          memory.removeWhere((m) => m['id'] == path.split('/').last);
          return http.Response('', 204);
        }
        return _json({'error': {'code': 'not_found', 'message': 'no fake for ${req.method} $path'}}, 404);
      });

  ApiClient api(Future<String?> Function() token) =>
      ApiClient(baseUrl: 'http://fake', token: token, httpClient: client);
}

class FakeVoice implements VoiceService {
  final spoken = <String>[];

  @override
  bool get isListening => false;

  @override
  Future<bool> init() async => true;

  @override
  Future<void> listen({required String languageCode, required void Function(String text, bool isFinal) onResult}) async =>
      onResult('Prepare my day for tomorrow', true);

  @override
  Future<void> speak(String text, {required String languageCode}) async => spoken.add(text);

  @override
  Future<void> stopListening() async {}

  @override
  Future<void> stopSpeaking() async {}
}
