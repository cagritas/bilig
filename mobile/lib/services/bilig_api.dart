import 'dart:convert';
import 'dart:io';

import '../models/bilig_models.dart';

class BiligApiException implements Exception {
  final int statusCode;
  final String detail;

  const BiligApiException(this.statusCode, this.detail);

  @override
  String toString() => 'HTTP $statusCode: $detail';
}

class BiligApi {
  static String normalizeServerUrl(String raw) {
    var v = raw.trim().replaceAll(RegExp(r'/+$'), '');
    if (v.isEmpty) return '';
    if (!v.startsWith('http://') && !v.startsWith('https://')) {
      final isLocal = v.startsWith('localhost') ||
          v.startsWith('127.') ||
          v.startsWith('192.168.') ||
          v.startsWith('10.') ||
          v.startsWith('172.');
      v = '${isLocal ? 'http' : 'https'}://$v';
    }
    return v;
  }

  final HttpClient _client;

  BiligApi() : _client = HttpClient()..connectionTimeout = const Duration(seconds: 12);

  Future<Map<String, dynamic>> _request(
    String baseUrl,
    String method,
    String path, {
    String? token,
    Map<String, dynamic>? body,
    Duration timeout = const Duration(seconds: 30),
  }) async {
    final uri = Uri.parse('${normalizeServerUrl(baseUrl)}$path');
    final req = await _client.openUrl(method, uri).timeout(timeout);
    req.headers.set(HttpHeaders.acceptHeader, 'application/json');
    if (token != null && token.trim().isNotEmpty) {
      req.headers.set('X-Bilig-Token', token.trim());
      req.headers.set(HttpHeaders.authorizationHeader, 'Bearer ${token.trim()}');
    }
    if (body != null) {
      req.headers.contentType = ContentType.json;
      req.add(utf8.encode(jsonEncode(body)));
    }
    final resp = await req.close().timeout(timeout);
    final raw = await resp.transform(utf8.decoder).join().timeout(timeout);
    Map<String, dynamic> parsed = {};
    if (raw.trim().isNotEmpty) {
      final decoded = jsonDecode(raw);
      if (decoded is Map<String, dynamic>) {
        parsed = decoded;
      }
    }
    if (resp.statusCode >= 400) {
      final detail = (parsed['detail'] ?? parsed['error'] ?? resp.reasonPhrase ?? 'Error').toString();
      throw BiligApiException(resp.statusCode, detail);
    }
    return parsed;
  }

  Future<DiscoveryInfo> fetchDiscovery(String baseUrl) async {
    final data = await _request(baseUrl, 'GET', '/v1/discovery');
    return DiscoveryInfo.fromJson(data);
  }

  Future<AuthStatusInfo> fetchAuthStatus(String baseUrl) async {
    final data = await _request(baseUrl, 'GET', '/v1/auth/status');
    return AuthStatusInfo.fromJson(data);
  }

  Future<Map<String, dynamic>> login({
    required String baseUrl,
    required String username,
    required String password,
    String inviteCode = '',
  }) {
    return _request(
      baseUrl,
      'POST',
      '/v1/auth/login',
      body: {
        'username': username.trim(),
        'password': password,
        'invite_code': inviteCode.trim(),
      },
    );
  }

  Future<Map<String, dynamic>> register({
    required String baseUrl,
    required String username,
    required String password,
    required String displayName,
    String inviteCode = '',
  }) {
    return _request(
      baseUrl,
      'POST',
      '/v1/auth/register',
      body: {
        'username': username.trim(),
        'password': password,
        'display_name': displayName.trim(),
        'invite_code': inviteCode.trim(),
      },
    );
  }

  Future<BiligUser> fetchMe(String baseUrl, String token) async {
    final data = await _request(baseUrl, 'GET', '/v1/auth/me', token: token);
    return BiligUser.fromJson((data['user'] as Map<String, dynamic>?) ?? data);
  }

  Future<BiligUser> updatePreferences(
    String baseUrl,
    String token, {
    String? lang,
    String? theme,
    String? scale,
  }) async {
    final body = <String, dynamic>{};
    if (lang != null) body['lang'] = lang;
    if (theme != null) body['theme'] = theme;
    if (scale != null) body['scale'] = scale;
    final data = await _request(
      baseUrl,
      'PATCH',
      '/v1/auth/me/preferences',
      token: token,
      body: body,
    );
    return BiligUser.fromJson((data['user'] as Map<String, dynamic>?) ?? data);
  }

  Future<String?> changePassword(
    String baseUrl,
    String token,
    String currentPassword,
    String newPassword,
  ) async {
    final data = await _request(
      baseUrl,
      'POST',
      '/v1/auth/me/password',
      token: token,
      body: {
        'current_password': currentPassword,
        'new_password': newPassword,
      },
    );
    return data['token']?.toString();
  }

  Future<void> logout(String baseUrl, String token) async {
    await _request(baseUrl, 'POST', '/v1/auth/logout', token: token);
  }

  Future<void> deleteMe(String baseUrl, String token) async {
    await _request(baseUrl, 'DELETE', '/v1/auth/me', token: token);
  }

  Future<List<ChatSession>> listSessions(
    String baseUrl,
    String token, {
    String query = '',
  }) async {
    final q = query.trim().isNotEmpty ? '&q=${Uri.encodeQueryComponent(query.trim())}' : '';
    final data = await _request(baseUrl, 'GET', '/v1/sessions?limit=50$q', token: token);
    final raw = (data['sessions'] as List?) ?? const [];
    return raw.whereType<Map<String, dynamic>>().map(ChatSession.fromJson).toList();
  }

  Future<ChatSession> createSession(String baseUrl, String token, {String title = ''}) async {
    final data = await _request(
      baseUrl,
      'POST',
      '/v1/sessions',
      token: token,
      body: {'channel': 'mobile', 'title': title},
    );
    return ChatSession.fromJson((data['session'] as Map<String, dynamic>?) ?? data);
  }

  Future<List<ChatMessage>> getSessionMessages(
    String baseUrl,
    String token,
    String sessionId,
  ) async {
    final data = await _request(
      baseUrl,
      'GET',
      '/v1/sessions/$sessionId/messages?limit=150',
      token: token,
    );
    final raw = (data['messages'] as List?) ?? const [];
    return raw.whereType<Map<String, dynamic>>().map(ChatMessage.fromJson).toList();
  }

  Future<void> deleteSession(String baseUrl, String token, String sessionId) async {
    await _request(baseUrl, 'DELETE', '/v1/sessions/$sessionId', token: token);
  }

  Future<Map<String, dynamic>> sendChat({
    required String baseUrl,
    required String token,
    required String sessionId,
    required String message,
    required String mode,
  }) {
    return _request(
      baseUrl,
      'POST',
      '/v1/chat',
      token: token,
      body: {
        'session_id': sessionId,
        'message': message,
        'mode': mode,
        'channel': 'mobile',
      },
      timeout: const Duration(seconds: 180),
    );
  }

  // --- Admin / Operator endpoints ---

  Future<Map<String, dynamic>> fetchHealth(String baseUrl, String token) {
    return _request(baseUrl, 'GET', '/health', token: token);
  }

  Future<List<SpecialistAgent>> listAgents(String baseUrl, String token) async {
    final data = await _request(baseUrl, 'GET', '/v1/company/agents', token: token);
    final raw = (data['agents'] as List?) ?? const [];
    return raw.whereType<Map<String, dynamic>>().map(SpecialistAgent.fromJson).toList();
  }

  Future<String> consultAgent(
    String baseUrl,
    String token,
    String agentId,
    String message,
  ) async {
    final data = await _request(
      baseUrl,
      'POST',
      '/v1/company/agents/$agentId/consult',
      token: token,
      body: {'message': message},
      timeout: const Duration(seconds: 120),
    );
    return (data['reply'] ?? data['response'] ?? '').toString();
  }

  Future<List<CompanyMission>> listMissions(String baseUrl, String token) async {
    final data = await _request(baseUrl, 'GET', '/v1/company/missions', token: token);
    final raw = (data['missions'] as List?) ?? const [];
    return raw.whereType<Map<String, dynamic>>().map(CompanyMission.fromJson).toList();
  }

  Future<void> approveMission(
    String baseUrl,
    String token,
    String missionId, {
    required bool approved,
  }) async {
    await _request(
      baseUrl,
      'POST',
      '/v1/company/missions/$missionId/approve',
      token: token,
      body: {'approved': approved, 'note': approved ? 'Mobile CEO approval' : 'Rejected on mobile'},
    );
  }

  Future<List<AdminUserAnalytics>> listUsersAnalytics(String baseUrl, String token) async {
    final data = await _request(baseUrl, 'GET', '/v1/admin/users', token: token);
    final raw = (data['users'] as List?) ?? const [];
    return raw.whereType<Map<String, dynamic>>().map(AdminUserAnalytics.fromJson).toList();
  }

  Future<Map<String, dynamic>> fetchInvite(String baseUrl, String token) {
    return _request(baseUrl, 'GET', '/v1/admin/invite', token: token);
  }

  Future<Map<String, dynamic>> rotateInvite(String baseUrl, String token) {
    return _request(baseUrl, 'POST', '/v1/admin/invite/rotate', token: token);
  }

  Future<Map<String, dynamic>> fetchGeminiAdmin(String baseUrl, String token) {
    return _request(baseUrl, 'GET', '/v1/admin/gemini', token: token);
  }

  Future<Map<String, dynamic>> saveGeminiAdmin(
    String baseUrl,
    String token, {
    String? apiKey,
    bool clearKey = false,
    String? model,
    bool? prioritizeUsers,
  }) {
    final body = <String, dynamic>{'clear_key': clearKey};
    if (apiKey != null && apiKey.trim().isNotEmpty) body['api_key'] = apiKey.trim();
    if (model != null && model.trim().isNotEmpty) body['gemini_api_model'] = model.trim();
    if (prioritizeUsers != null) body['prioritize_gemini_for_users'] = prioritizeUsers;
    return _request(baseUrl, 'PUT', '/v1/admin/gemini', token: token, body: body);
  }

  Future<Map<String, dynamic>> testGeminiAdmin(
    String baseUrl,
    String token, {
    String? apiKey,
    String? model,
  }) {
    final body = <String, dynamic>{};
    if (apiKey != null && apiKey.trim().isNotEmpty) body['api_key'] = apiKey.trim();
    if (model != null && model.trim().isNotEmpty) body['model'] = model.trim();
    return _request(baseUrl, 'POST', '/v1/admin/gemini/test', token: token, body: body);
  }
}
