import 'dart:async';

import 'package:flutter/foundation.dart';

import '../models/bilig_models.dart';
import '../services/bilig_api.dart';
import '../services/demo_service.dart';
import '../services/keystore_service.dart';
import '../services/synapse_socket.dart';

enum AppStage { loading, serverConnect, auth, home }

class AppController extends ChangeNotifier {
  static const _profilesKey = 'saved_server_profiles_v1';
  static const _activeProfileIdKey = 'active_server_profile_id_v1';

  final KeystoreService keystore;
  final BiligApi api;
  final SynapseSocket socket;

  AppStage stage = AppStage.loading;
  List<ServerProfile> savedServers = [];
  ServerProfile? activeServer;
  DiscoveryInfo? discovery;
  AuthStatusInfo? authStatus;

  String prefillUrl = '';
  String prefillInvite = '';

  String lang = 'tr';
  String themeId = 'stark-crimson';
  String scale = 'normal';
  String chatMode = 'auto'; // auto | fast | deep_research
  bool wsConnected = false;
  bool isBusy = false;
  String? errorMessage;

  List<ChatSession> sessions = [];
  String? activeSessionId;
  final Map<String, List<ChatMessage>> messagesBySession = {};
  final Set<String> _pendingStreamingSessions = {};

  // Operator state (admin only)
  Map<String, dynamic> health = {};
  List<SpecialistAgent> agents = [];
  List<CompanyMission> missions = [];
  List<AdminUserAnalytics> usersAnalytics = [];
  Map<String, dynamic> inviteInfo = {};
  Map<String, dynamic> geminiAdminInfo = {};

  StreamSubscription<SynapseEvent>? _wsSub;
  StreamSubscription<bool>? _wsStateSub;

  AppController({
    KeystoreService? keystore,
    BiligApi? api,
    SynapseSocket? socket,
  })  : keystore = keystore ?? KeystoreService(),
        api = api ?? BiligApi(),
        socket = socket ?? SynapseSocket() {
    _wsSub = this.socket.events.listen(processSynapseEvent);
    _wsStateSub = this.socket.connectionState.listen((connected) {
      wsConnected = connected;
      if (!connected && _pendingStreamingSessions.isNotEmpty) {
        _syncPendingSessionsFallback();
      }
      notifyListeners();
    });
  }

  bool get isDemo => activeServer?.isDemo == true;
  BiligUser? get currentUser => activeServer?.user;
  bool get isAdmin => currentUser?.isAdmin == true;

  List<ChatMessage> get activeMessages =>
      activeSessionId == null ? const [] : (messagesBySession[activeSessionId!] ?? const []);

  void setChatMode(String mode) {
    chatMode = mode == 'deep' ? 'deep_research' : mode;
    notifyListeners();
  }

  Future<void> bootstrap() async {
    try {
      final rawProfiles = await keystore.read(_profilesKey);
      if (rawProfiles != null) {
        savedServers = ServerProfile.decodeList(rawProfiles);
      }
      final activeId = await keystore.read(_activeProfileIdKey);
      final deepLink = await keystore.consumePendingDeepLink();
      if (deepLink != null) {
        prefillUrl = deepLink.serverUrl ?? '';
        prefillInvite = deepLink.inviteCode ?? '';
        stage = AppStage.serverConnect;
        notifyListeners();
        return;
      }

      if (activeId != null && savedServers.any((s) => s.id == activeId)) {
        final target = savedServers.firstWhere((s) => s.id == activeId);
        if (target.isDemo) {
          await enterDemoMode(save: false);
          return;
        }
        if (target.token != null && target.token!.isNotEmpty) {
          await _resumeSavedServer(target);
          return;
        }
        activeServer = target;
        prefillUrl = target.baseUrl;
        prefillInvite = target.inviteCode;
      }
      stage = AppStage.serverConnect;
    } catch (_) {
      stage = AppStage.serverConnect;
    }
    notifyListeners();
  }

  Future<void> _resumeSavedServer(ServerProfile profile) async {
    activeServer = profile;
    try {
      final me = await api.fetchMe(profile.baseUrl, profile.token!);
      final updated = profile.copyWith(user: me, lastConnectedIso: DateTime.now().toIso8601String());
      await _saveOrUpdateProfile(updated);
      _applyUserPrefs(me);
      stage = AppStage.home;
      notifyListeners();
      socket.connect(updated.baseUrl, updated.token!);
      await loadInitialData();
    } on BiligApiException catch (e) {
      if (e.statusCode == 401 || e.statusCode == 403) {
        final cleared = profile.copyWith(clearToken: true, clearUser: true);
        await _saveOrUpdateProfile(cleared);
        try {
          authStatus = await api.fetchAuthStatus(cleared.baseUrl);
        } catch (_) {}
        stage = AppStage.auth;
      } else {
        errorMessage = e.detail;
        stage = AppStage.serverConnect;
      }
      notifyListeners();
    } catch (_) {
      prefillUrl = profile.baseUrl;
      prefillInvite = profile.inviteCode;
      stage = AppStage.serverConnect;
      notifyListeners();
    }
  }

  Future<bool> probeAndSelectServer({
    required String rawUrl,
    String label = '',
    String inviteCode = '',
  }) async {
    errorMessage = null;
    isBusy = true;
    notifyListeners();
    final url = BiligApi.normalizeServerUrl(rawUrl);
    try {
      final disc = await api.fetchDiscovery(url);
      final status = await api.fetchAuthStatus(url);
      discovery = disc;
      authStatus = status;

      final existing = savedServers.cast<ServerProfile?>().firstWhere(
            (s) => s?.baseUrl == url,
            orElse: () => null,
          );
      final profile = ServerProfile(
        id: existing?.id ?? DateTime.now().millisecondsSinceEpoch.toString(),
        name: label.trim().isNotEmpty ? label.trim() : disc.instanceName,
        baseUrl: url,
        inviteCode: inviteCode.trim().isNotEmpty ? inviteCode.trim() : (existing?.inviteCode ?? ''),
        token: existing?.token,
        user: existing?.user,
      );
      await _saveOrUpdateProfile(profile);
      activeServer = profile;
      if (profile.token != null && profile.token!.isNotEmpty) {
        try {
          final me = await api.fetchMe(url, profile.token!);
          await _saveOrUpdateProfile(profile.copyWith(user: me));
          _applyUserPrefs(me);
          stage = AppStage.home;
          isBusy = false;
          notifyListeners();
          socket.connect(url, profile.token!);
          await loadInitialData();
          return true;
        } catch (_) {
          // Fall through to auth screen if token expired
        }
      }
      stage = AppStage.auth;
      isBusy = false;
      notifyListeners();
      return true;
    } on BiligApiException catch (e) {
      errorMessage = e.detail;
    } catch (e) {
      errorMessage = lang == 'en'
          ? 'Could not reach server ($url): $e'
          : 'Sunucuya erişilemedi ($url): $e';
    }
    isBusy = false;
    notifyListeners();
    return false;
  }

  Future<void> removeSavedServer(String serverId) async {
    savedServers = savedServers.where((s) => s.id != serverId).toList();
    await keystore.write(_profilesKey, ServerProfile.encodeList(savedServers));
    notifyListeners();
  }

  Future<void> enterDemoMode({bool save = true}) async {
    errorMessage = null;
    socket.disconnect();
    final demoProfile = DemoService.createDemoProfile(lang: lang);
    activeServer = demoProfile;
    if (save) {
      await _saveOrUpdateProfile(demoProfile);
    }
    sessions = DemoService.initialSessions(lang);
    activeSessionId = sessions.first.id;
    messagesBySession[activeSessionId!] = DemoService.initialMessages(lang);
    agents = DemoService.demoAgents();
    health = {
      'status': 'ok',
      'version': '8.1.0-demo',
      'dependencies': {'postgres': 'demo', 'llm': 'ok', 'embed': 'ok', 'searxng': 'ok'},
      'telemetry': {'cpu_pct': 18.4, 'temp_c': 44.2, 'mem_used_gb': 26.1, 'mem_total_gb': 128.0},
    };
    inviteInfo = {'invite_key': 'blg-demo-preview', 'pairing_uri': 'bilig://connect?invite=blg-demo-preview'};
    stage = AppStage.home;
    notifyListeners();
  }

  Future<bool> authenticate({
    required bool isRegister,
    required String username,
    required String password,
    String displayName = '',
    String inviteCode = '',
  }) async {
    final srv = activeServer;
    if (srv == null) return false;
    errorMessage = null;
    isBusy = true;
    notifyListeners();

    final effectiveInvite = inviteCode.trim().isNotEmpty ? inviteCode.trim() : srv.inviteCode;
    try {
      final res = isRegister
          ? await api.register(
              baseUrl: srv.baseUrl,
              username: username,
              password: password,
              displayName: displayName,
              inviteCode: effectiveInvite,
            )
          : await api.login(
              baseUrl: srv.baseUrl,
              username: username,
              password: password,
              inviteCode: effectiveInvite,
            );
      final token = (res['token'] ?? '').toString();
      final user = BiligUser.fromJson((res['user'] as Map<String, dynamic>?) ?? const {});
      final updated = srv.copyWith(
        token: token,
        user: user,
        inviteCode: effectiveInvite,
        lastConnectedIso: DateTime.now().toIso8601String(),
      );
      await _saveOrUpdateProfile(updated);
      _applyUserPrefs(user);
      stage = AppStage.home;
      isBusy = false;
      notifyListeners();
      socket.connect(updated.baseUrl, token);
      await loadInitialData();
      return true;
    } on BiligApiException catch (e) {
      errorMessage = e.detail;
    } catch (e) {
      errorMessage = e.toString();
    }
    isBusy = false;
    notifyListeners();
    return false;
  }

  Future<void> loadInitialData({String search = ''}) async {
    final srv = activeServer;
    if (srv == null || srv.isDemo || srv.token == null) return;
    try {
      sessions = await api.listSessions(srv.baseUrl, srv.token!, query: search);
      if (sessions.isEmpty) {
        final created = await api.createSession(srv.baseUrl, srv.token!);
        sessions = [created];
      }
      activeSessionId ??= sessions.first.id;
      if (!sessions.any((s) => s.id == activeSessionId)) {
        activeSessionId = sessions.first.id;
      }
      if (activeSessionId != null) {
        await selectSession(activeSessionId!);
      }
      if (isAdmin) {
        await refreshOperatorData();
      }
    } catch (e) {
      errorMessage = e.toString();
      notifyListeners();
    }
  }

  Future<void> selectSession(String sessionId) async {
    activeSessionId = sessionId;
    if (!isDemo) {
      socket.bindSession(sessionId);
    }
    notifyListeners();
    final srv = activeServer;
    if (srv == null || srv.isDemo || srv.token == null) return;
    try {
      messagesBySession[sessionId] = await api.getSessionMessages(srv.baseUrl, srv.token!, sessionId);
      notifyListeners();
    } catch (_) {}
  }

  Future<void> createNewChat() async {
    final srv = activeServer;
    if (srv == null) return;
    if (srv.isDemo) {
      final sid = 'demo-${DateTime.now().millisecondsSinceEpoch}';
      final sess = ChatSession(id: sid, title: lang == 'en' ? 'New Chat' : 'Yeni Sohbet');
      sessions = [sess, ...sessions];
      activeSessionId = sid;
      messagesBySession[sid] = [];
      notifyListeners();
      return;
    }
    if (srv.token == null) return;
    try {
      final sess = await api.createSession(srv.baseUrl, srv.token!);
      sessions = [sess, ...sessions];
      activeSessionId = sess.id;
      messagesBySession[sess.id] = [];
      socket.bindSession(sess.id);
      notifyListeners();
    } catch (e) {
      errorMessage = e.toString();
      notifyListeners();
    }
  }

  Future<void> deleteChatSession(String sessionId) async {
    final srv = activeServer;
    if (srv == null) return;
    sessions = sessions.where((s) => s.id != sessionId).toList();
    messagesBySession.remove(sessionId);
    if (activeSessionId == sessionId) {
      activeSessionId = sessions.isNotEmpty ? sessions.first.id : null;
      if (activeSessionId != null && !srv.isDemo) {
        socket.bindSession(activeSessionId!);
      }
    }
    notifyListeners();
    if (!srv.isDemo && srv.token != null) {
      try {
        await api.deleteSession(srv.baseUrl, srv.token!, sessionId);
      } catch (_) {}
    }
    if (sessions.isEmpty) {
      await createNewChat();
    }
  }

  Future<void> sendMessage(String text) async {
    final msgText = text.trim();
    if (msgText.isEmpty) return;
    if (activeSessionId == null) {
      await createNewChat();
    }
    final sid = activeSessionId;
    final srv = activeServer;
    if (sid == null || srv == null) return;

    final normalizedMode = chatMode == 'deep' ? 'deep_research' : chatMode;
    final list = List<ChatMessage>.from(messagesBySession[sid] ?? const []);
    final userMsg = ChatMessage(
      id: 'u-${DateTime.now().microsecondsSinceEpoch}',
      role: 'user',
      content: msgText,
    );
    final assistantId = 'a-${DateTime.now().microsecondsSinceEpoch}';
    final placeholder = ChatMessage(
      id: assistantId,
      role: 'assistant',
      content: '',
      mode: normalizedMode,
      isStreaming: true,
      activeStatus: lang == 'en' ? 'Thinking...' : 'Düşünüyor...',
    );
    list..add(userMsg)..add(placeholder);
    messagesBySession[sid] = list;
    notifyListeners();

    if (srv.isDemo) {
      await DemoService.streamDemoReply(
        prompt: msgText,
        mode: normalizedMode,
        lang: lang,
        onThought: (gear, step) => _appendThought(sid, gear, step),
        onToken: (chunk) => _appendDelta(sid, chunk),
        onDone: (gear, ttft) => _finalizeStream(sid, gear: gear, ttft: ttft),
      );
      return;
    }

    if (wsConnected && socket.sendChat(sessionId: sid, message: msgText, mode: normalizedMode)) {
      _pendingStreamingSessions.add(sid);
      return;
    }

    // REST /v1/chat fallback when WS is disconnected
    try {
      final res = await api.sendChat(
        baseUrl: srv.baseUrl,
        token: srv.token!,
        sessionId: sid,
        message: msgText,
        mode: normalizedMode,
      );
      final rawSteps = (res['thought_steps'] as List?) ?? const [];
      final rawSources = (res['sources'] as List?) ?? const [];
      _finalizeStream(
        sid,
        fullContent: (res['response'] ?? '').toString(),
        gear: (res['gear'] as num?)?.toInt(),
        modelUsed: res['model_used']?.toString(),
        ttft: (res['ttft_ms'] as num?)?.toInt(),
        steps: rawSteps.map((t) => t is Map ? (t['detail'] ?? t['step'] ?? '').toString() : t.toString()).toList(),
        sources: rawSources
            .whereType<Map<String, dynamic>>()
            .map((s) => ChatSource(title: (s['title'] ?? s['url'] ?? '').toString(), url: (s['url'] ?? '').toString()))
            .toList(),
      );
    } on BiligApiException catch (e) {
      _finalizeStream(sid, fullContent: '⚠️ ${e.detail}');
    } catch (e) {
      _finalizeStream(sid, fullContent: '⚠️ $e');
    }
  }

  Future<void> _syncPendingSessionsFallback() async {
    final srv = activeServer;
    if (srv == null || srv.isDemo || srv.token == null) return;
    for (final sid in _pendingStreamingSessions.toList()) {
      await Future.delayed(const Duration(seconds: 2));
      if (wsConnected) continue;
      try {
        final msgs = await api.getSessionMessages(srv.baseUrl, srv.token!, sid);
        if (msgs.isNotEmpty) {
          messagesBySession[sid] = msgs;
          _pendingStreamingSessions.remove(sid);
          notifyListeners();
        }
      } catch (_) {}
    }
  }

  void processSynapseEvent(SynapseEvent ev) {
    if (ev.eventType == 'sys.telemetry') {
      health['telemetry'] = ev.payload;
      notifyListeners();
      return;
    }
    if (ev.eventType == 'session.updated' && !isDemo && activeServer?.token != null) {
      final sid = (ev.payload['session_id'] ?? ev.sessionId).toString();
      final title = (ev.payload['title'] ?? '').toString();
      if (title.isNotEmpty) {
        sessions = sessions
            .map((s) => s.id == sid
                ? ChatSession(id: s.id, title: title, channel: s.channel, messageCount: s.messageCount, updatedAt: s.updatedAt)
                : s)
            .toList();
        notifyListeners();
      }
      api.listSessions(activeServer!.baseUrl, activeServer!.token!).then((list) {
        sessions = list;
        notifyListeners();
      }).catchError((_) {});
      return;
    }

    final sid = ev.sessionId;
    if (!messagesBySession.containsKey(sid) && sid != activeSessionId) {
      return;
    }

    if (ev.eventType == 'brain.gear_selected') {
      final gear = (ev.payload['gear'] as num?)?.toInt() ?? 1;
      final reason = (ev.payload['reason'] ?? 'Vites $gear seçildi').toString();
      final status = gear == 2
          ? (lang == 'en' ? 'Analyzing with 30B...' : '30B derin analiz yapıyor...')
          : (lang == 'en' ? 'Generating fast reply...' : '1.7B yanıtlıyor...');
      _appendThought(sid, gear, reason, status: status);
    } else if (ev.eventType == 'brain.thought_step') {
      final txt = (ev.payload['text'] ?? ev.payload['detail'] ?? '').toString().trim();
      if (txt.isNotEmpty) {
        _appendThought(sid, (ev.payload['gear'] as num?)?.toInt(), txt, status: txt);
      }
    } else if (ev.eventType == 'tool.started') {
      final tool = (ev.payload['tool_name'] ?? 'tool').toString();
      final label = lang == 'en' ? 'Running tool: $tool...' : 'Araç çalışıyor: $tool...';
      _appendThought(sid, null, label, status: label);
    } else if (ev.eventType == 'brain.token_delta') {
      final chunk = (ev.payload['delta'] ?? ev.payload['text'] ?? '').toString();
      if (chunk.isNotEmpty) _appendDelta(sid, chunk);
    } else if (ev.eventType == 'brain.final_response') {
      _pendingStreamingSessions.remove(sid);
      final rawSources = (ev.payload['sources'] as List?) ?? const [];
      final rawSteps = (ev.payload['thought_steps'] as List?) ?? const [];
      final parsedSteps = rawSteps
          .map((t) => t is Map ? (t['detail'] ?? t['text'] ?? t['step'] ?? '').toString() : t.toString())
          .where((s) => s.trim().isNotEmpty)
          .toList();
      _finalizeStream(
        sid,
        fullContent: (ev.payload['text'] ?? ev.payload['response'] ?? '').toString(),
        gear: (ev.payload['gear'] as num?)?.toInt(),
        modelUsed: ev.payload['model_used']?.toString(),
        ttft: (ev.payload['ttft_ms'] as num?)?.toInt(),
        steps: parsedSteps.isNotEmpty ? parsedSteps : null,
        sources: rawSources
            .whereType<Map<String, dynamic>>()
            .map((s) => ChatSource(title: (s['title'] ?? s['url'] ?? '').toString(), url: (s['url'] ?? '').toString()))
            .toList(),
      );
    } else if (ev.eventType == 'sys.error' || ev.eventType == 'error') {
      _pendingStreamingSessions.remove(sid);
      _finalizeStream(sid, fullContent: '⚠️ ${(ev.payload['error'] ?? 'Sunucu hatası')}');
    }
  }

  void _appendThought(String sid, int? gear, String step, {String? status}) {
    final list = List<ChatMessage>.from(messagesBySession[sid] ?? const []);
    if (list.isEmpty || list.last.role != 'assistant') return;
    final last = list.last;
    list[list.length - 1] = last.copyWith(
      gear: gear ?? last.gear,
      thoughtSteps: [...last.thoughtSteps, step],
      activeStatus: status ?? step,
    );
    messagesBySession[sid] = list;
    notifyListeners();
  }

  void _appendDelta(String sid, String chunk) {
    final list = List<ChatMessage>.from(messagesBySession[sid] ?? const []);
    if (list.isEmpty || list.last.role != 'assistant') return;
    final last = list.last;
    list[list.length - 1] = last.copyWith(
      content: '${last.content}$chunk',
      isStreaming: true,
      clearStatus: true,
    );
    messagesBySession[sid] = list;
    notifyListeners();
  }

  void _finalizeStream(
    String sid, {
    String? fullContent,
    int? gear,
    String? modelUsed,
    int? ttft,
    List<String>? steps,
    List<ChatSource>? sources,
  }) {
    final list = List<ChatMessage>.from(messagesBySession[sid] ?? const []);
    if (list.isEmpty || list.last.role != 'assistant') return;
    final last = list.last;
    list[list.length - 1] = last.copyWith(
      content: (fullContent != null && fullContent.isNotEmpty) ? fullContent : last.content,
      gear: gear ?? last.gear,
      modelUsed: modelUsed ?? last.modelUsed,
      ttftMs: ttft ?? last.ttftMs,
      thoughtSteps: steps ?? last.thoughtSteps,
      sources: sources ?? last.sources,
      isStreaming: false,
      clearStatus: true,
    );
    messagesBySession[sid] = list;
    notifyListeners();
  }

  Future<void> refreshOperatorData() async {
    final srv = activeServer;
    if (srv == null || srv.isDemo || srv.token == null || !isAdmin) return;
    try {
      final results = await Future.wait([
        api.fetchHealth(srv.baseUrl, srv.token!),
        api.listAgents(srv.baseUrl, srv.token!),
        api.listMissions(srv.baseUrl, srv.token!),
        api.listUsersAnalytics(srv.baseUrl, srv.token!),
        api.fetchInvite(srv.baseUrl, srv.token!),
        api.fetchGeminiAdmin(srv.baseUrl, srv.token!),
      ]);
      health = results[0] as Map<String, dynamic>;
      agents = results[1] as List<SpecialistAgent>;
      missions = results[2] as List<CompanyMission>;
      usersAnalytics = results[3] as List<AdminUserAnalytics>;
      inviteInfo = results[4] as Map<String, dynamic>;
      geminiAdminInfo = results[5] as Map<String, dynamic>;
      notifyListeners();
    } catch (_) {}
  }

  Future<Map<String, dynamic>> saveGeminiConfig({
    String? apiKey,
    bool clearKey = false,
    String? model,
    bool? prioritizeUsers,
  }) async {
    final srv = activeServer;
    if (srv == null || srv.isDemo || srv.token == null) return geminiAdminInfo;
    geminiAdminInfo = await api.saveGeminiAdmin(
      srv.baseUrl,
      srv.token!,
      apiKey: apiKey,
      clearKey: clearKey,
      model: model,
      prioritizeUsers: prioritizeUsers,
    );
    notifyListeners();
    return geminiAdminInfo;
  }

  Future<Map<String, dynamic>> testGeminiConfig({String? apiKey, String? model}) async {
    final srv = activeServer;
    if (srv == null || srv.isDemo || srv.token == null) {
      return {'ok': true, 'model': 'demo-gemini', 'latency_ms': 42};
    }
    return api.testGeminiAdmin(srv.baseUrl, srv.token!, apiKey: apiKey, model: model);
  }

  Future<String> consultAgent(String agentId, String prompt) async {
    final srv = activeServer;
    if (srv == null) return '';
    if (srv.isDemo) {
      return '[$agentId] Demo analiz tamamlandı: "$prompt"';
    }
    return api.consultAgent(srv.baseUrl, srv.token!, agentId, prompt);
  }

  Future<void> decideMission(String missionId, bool approved) async {
    final srv = activeServer;
    if (srv == null || srv.isDemo || srv.token == null) return;
    await api.approveMission(srv.baseUrl, srv.token!, missionId, approved: approved);
    await refreshOperatorData();
  }

  Future<void> rotateInviteKey() async {
    final srv = activeServer;
    if (srv == null || srv.isDemo || srv.token == null) return;
    inviteInfo = await api.rotateInvite(srv.baseUrl, srv.token!);
    notifyListeners();
  }

  Future<void> updatePreferences({String? newLang, String? newTheme, String? newScale}) async {
    if (newLang != null) lang = newLang;
    if (newTheme != null) themeId = newTheme;
    if (newScale != null) scale = newScale;
    final srv = activeServer;
    if (srv?.user != null) {
      activeServer = srv!.copyWith(user: srv.user!.copyWithPrefs(lang: lang, theme: themeId, scale: scale));
      await _saveOrUpdateProfile(activeServer!);
    }
    notifyListeners();
    if (srv != null && !srv.isDemo && srv.token != null) {
      try {
        await api.updatePreferences(srv.baseUrl, srv.token!, lang: newLang, theme: newTheme, scale: newScale);
      } catch (_) {}
    }
  }

  Future<void> switchServerFlow() async {
    socket.disconnect();
    prefillUrl = activeServer != null && !activeServer!.isDemo ? activeServer!.baseUrl : '';
    prefillInvite = activeServer != null && !activeServer!.isDemo ? activeServer!.inviteCode : '';
    stage = AppStage.serverConnect;
    notifyListeners();
  }

  Future<void> signOut() async {
    final srv = activeServer;
    socket.disconnect();
    if (srv != null && !srv.isDemo && srv.token != null) {
      try {
        await api.logout(srv.baseUrl, srv.token!);
      } catch (_) {}
      final cleared = srv.copyWith(clearToken: true, clearUser: true);
      await _saveOrUpdateProfile(cleared);
      activeServer = cleared;
      stage = AppStage.auth;
    } else {
      stage = AppStage.serverConnect;
    }
    sessions = [];
    messagesBySession.clear();
    notifyListeners();
  }

  Future<String?> deleteOwnAccount() async {
    final srv = activeServer;
    if (srv == null || srv.isDemo || srv.token == null) {
      await switchServerFlow();
      return null;
    }
    try {
      await api.deleteMe(srv.baseUrl, srv.token!);
      savedServers = savedServers.where((s) => s.id != srv.id).toList();
      await keystore.write(_profilesKey, ServerProfile.encodeList(savedServers));
      await keystore.delete(_activeProfileIdKey);
      socket.disconnect();
      activeServer = null;
      sessions = [];
      messagesBySession.clear();
      stage = AppStage.serverConnect;
      notifyListeners();
      return null;
    } on BiligApiException catch (e) {
      return e.detail;
    } catch (e) {
      return e.toString();
    }
  }

  void _applyUserPrefs(BiligUser user) {
    lang = user.lang;
    themeId = user.theme;
    scale = user.scale;
  }

  Future<void> _saveOrUpdateProfile(ServerProfile profile) async {
    final idx = savedServers.indexWhere((s) => s.id == profile.id || s.baseUrl == profile.baseUrl);
    if (idx >= 0) {
      savedServers[idx] = profile;
    } else {
      savedServers = [profile, ...savedServers];
    }
    activeServer = profile;
    await keystore.write(_profilesKey, ServerProfile.encodeList(savedServers));
    await keystore.write(_activeProfileIdKey, profile.id);
  }

  @override
  void dispose() {
    _wsSub?.cancel();
    _wsStateSub?.cancel();
    socket.dispose();
    super.dispose();
  }
}
