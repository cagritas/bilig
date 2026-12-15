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
  String chatMode = 'auto'; // auto | fast | deep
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

  StreamSubscription<SynapseEvent>? _wsSub;
  StreamSubscription<bool>? _wsStateSub;

  AppController({
    KeystoreService? keystore,
    BiligApi? api,
    SynapseSocket? socket,
  })  : keystore = keystore ?? KeystoreService(),
        api = api ?? BiligApi(),
        socket = socket ?? SynapseSocket() {
    _wsSub = this.socket.events.listen(_onSynapseEvent);
    _wsStateSub = this.socket.connectionState.listen((connected) {
      wsConnected = connected;
      notifyListeners();
    });
  }

  bool get isDemo => activeServer?.isDemo == true;
  BiligUser? get currentUser => activeServer?.user;
  bool get isAdmin => currentUser?.isAdmin == true;

  List<ChatMessage> get activeMessages =>
      activeSessionId == null ? const [] : (messagesBySession[activeSessionId!] ?? const []);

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
      errorMessage = 'Sunucuya erişilemedi ($url): $e';
    }
    isBusy = false;
    notifyListeners();
    return false;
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
      'version': '8.0.0-demo',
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
      mode: chatMode,
      isStreaming: true,
    );
    list..add(userMsg)..add(placeholder);
    messagesBySession[sid] = list;
    notifyListeners();

    if (srv.isDemo) {
      await DemoService.streamDemoReply(
        prompt: msgText,
        mode: chatMode,
        lang: lang,
        onThought: (gear, step) => _appendThought(sid, gear, step),
        onToken: (chunk) => _appendDelta(sid, chunk),
        onDone: (gear, ttft) => _finalizeStream(sid, gear: gear, ttft: ttft),
      );
      return;
    }

    if (wsConnected && socket.sendChat(sessionId: sid, message: msgText, mode: chatMode)) {
      _pendingStreamingSessions.add(sid);
      return;
    }

    // HTTP fallback if WS disconnected
    try {
      final res = await api.sendChat(
        baseUrl: srv.baseUrl,
        token: srv.token!,
        sessionId: sid,
        message: msgText,
        mode: chatMode,
      );
      final rawSteps = (res['thought_steps'] as List?) ?? const [];
      final rawSources = (res['sources'] as List?) ?? const [];
      _finalizeStream(
        sid,
        fullContent: (res['response'] ?? '').toString(),
        gear: (res['gear'] as num?)?.toInt(),
        ttft: (res['ttft_ms'] as num?)?.toInt(),
        steps: rawSteps
            .whereType<Map<String, dynamic>>()
            .map((t) => ThoughtStep(step: (t['step'] ?? '').toString(), detail: (t['detail'] ?? '').toString()))
            .toList(),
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

  void _onSynapseEvent(SynapseEvent ev) {
    if (ev.eventType == 'sys.telemetry') {
      health['telemetry'] = ev.payload;
      notifyListeners();
      return;
    }
    final sid = ev.sessionId;
    if (ev.eventType == 'brain.gear_selected') {
      final gear = (ev.payload['gear'] as num?)?.toInt();
      _appendThought(
        sid,
        gear,
        ThoughtStep(
          step: 'gear_${gear ?? 1}',
          detail: (ev.payload['reason'] ?? 'Gear $gear').toString(),
          gear: gear,
        ),
      );
    } else if (ev.eventType == 'brain.thought_step') {
      _appendThought(
        sid,
        (ev.payload['gear'] as num?)?.toInt(),
        ThoughtStep(
          step: (ev.payload['step'] ?? 'step').toString(),
          detail: (ev.payload['detail'] ?? '').toString(),
        ),
      );
    } else if (ev.eventType == 'brain.token_delta' || ev.eventType == 'brain.speech_chunk') {
      final chunk = (ev.payload['delta'] ?? ev.payload['text'] ?? ev.payload['chunk'] ?? '').toString();
      if (chunk.isNotEmpty) _appendDelta(sid, chunk);
    } else if (ev.eventType == 'brain.final_response') {
      _pendingStreamingSessions.remove(sid);
      final rawSources = (ev.payload['sources'] as List?) ?? const [];
      _finalizeStream(
        sid,
        fullContent: (ev.payload['response'] ?? ev.payload['text'] ?? '').toString(),
        gear: (ev.payload['gear'] as num?)?.toInt(),
        ttft: (ev.payload['ttft_ms'] as num?)?.toInt(),
        sources: rawSources
            .whereType<Map<String, dynamic>>()
            .map((s) => ChatSource(title: (s['title'] ?? s['url'] ?? '').toString(), url: (s['url'] ?? '').toString()))
            .toList(),
      );
    } else if (ev.eventType == 'error') {
      _pendingStreamingSessions.remove(sid);
      _finalizeStream(sid, fullContent: '⚠️ ${(ev.payload['error'] ?? 'Unknown error')}');
    } else if (ev.eventType == 'session.updated' && !isDemo && activeServer?.token != null) {
      api.listSessions(activeServer!.baseUrl, activeServer!.token!).then((list) {
        sessions = list;
        notifyListeners();
      }).catchError((_) {});
    }
  }

  void _appendThought(String sid, int? gear, ThoughtStep step) {
    final list = List<ChatMessage>.from(messagesBySession[sid] ?? const []);
    if (list.isEmpty || list.last.role != 'assistant') return;
    final last = list.last;
    list[list.length - 1] = last.copyWith(
      gear: gear ?? last.gear,
      thoughtSteps: [...last.thoughtSteps, step],
    );
    messagesBySession[sid] = list;
    notifyListeners();
  }

  void _appendDelta(String sid, String chunk) {
    final list = List<ChatMessage>.from(messagesBySession[sid] ?? const []);
    if (list.isEmpty || list.last.role != 'assistant') return;
    final last = list.last;
    list[list.length - 1] = last.copyWith(content: '${last.content}$chunk', isStreaming: true);
    messagesBySession[sid] = list;
    notifyListeners();
  }

  void _finalizeStream(
    String sid, {
    String? fullContent,
    int? gear,
    int? ttft,
    List<ThoughtStep>? steps,
    List<ChatSource>? sources,
  }) {
    final list = List<ChatMessage>.from(messagesBySession[sid] ?? const []);
    if (list.isEmpty || list.last.role != 'assistant') return;
    final last = list.last;
    list[list.length - 1] = last.copyWith(
      content: (fullContent != null && fullContent.isNotEmpty) ? fullContent : last.content,
      gear: gear ?? last.gear,
      ttftMs: ttft ?? last.ttftMs,
      thoughtSteps: steps ?? last.thoughtSteps,
      sources: sources ?? last.sources,
      isStreaming: false,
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
      ]);
      health = results[0] as Map<String, dynamic>;
      agents = results[1] as List<SpecialistAgent>;
      missions = results[2] as List<CompanyMission>;
      usersAnalytics = results[3] as List<AdminUserAnalytics>;
      inviteInfo = results[4] as Map<String, dynamic>;
      notifyListeners();
    } catch (_) {}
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
