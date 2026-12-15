import 'dart:convert';

class ServerProfile {
  final String id;
  final String name;
  final String baseUrl;
  final String inviteCode;
  final String? token;
  final BiligUser? user;
  final bool isDemo;
  final String lastConnectedIso;

  const ServerProfile({
    required this.id,
    required this.name,
    required this.baseUrl,
    this.inviteCode = '',
    this.token,
    this.user,
    this.isDemo = false,
    this.lastConnectedIso = '',
  });

  ServerProfile copyWith({
    String? id,
    String? name,
    String? baseUrl,
    String? inviteCode,
    String? token,
    bool clearToken = false,
    BiligUser? user,
    bool clearUser = false,
    bool? isDemo,
    String? lastConnectedIso,
  }) {
    return ServerProfile(
      id: id ?? this.id,
      name: name ?? this.name,
      baseUrl: baseUrl ?? this.baseUrl,
      inviteCode: inviteCode ?? this.inviteCode,
      token: clearToken ? null : (token ?? this.token),
      user: clearUser ? null : (user ?? this.user),
      isDemo: isDemo ?? this.isDemo,
      lastConnectedIso: lastConnectedIso ?? this.lastConnectedIso,
    );
  }

  Map<String, dynamic> toJson() => {
        'id': id,
        'name': name,
        'baseUrl': baseUrl,
        'inviteCode': inviteCode,
        'token': token,
        'user': user?.toJson(),
        'isDemo': isDemo,
        'lastConnectedIso': lastConnectedIso,
      };

  factory ServerProfile.fromJson(Map<String, dynamic> json) {
    return ServerProfile(
      id: (json['id'] ?? '').toString(),
      name: (json['name'] ?? 'BILIG').toString(),
      baseUrl: (json['baseUrl'] ?? '').toString(),
      inviteCode: (json['inviteCode'] ?? '').toString(),
      token: json['token']?.toString(),
      user: json['user'] is Map<String, dynamic>
          ? BiligUser.fromJson(json['user'] as Map<String, dynamic>)
          : null,
      isDemo: json['isDemo'] == true,
      lastConnectedIso: (json['lastConnectedIso'] ?? '').toString(),
    );
  }

  static String encodeList(List<ServerProfile> items) =>
      jsonEncode(items.map((e) => e.toJson()).toList());

  static List<ServerProfile> decodeList(String raw) {
    if (raw.trim().isEmpty) return [];
    final decoded = jsonDecode(raw);
    if (decoded is! List) return [];
    return decoded
        .whereType<Map<String, dynamic>>()
        .map(ServerProfile.fromJson)
        .toList();
  }
}

class DiscoveryInfo {
  final String brand;
  final String instanceName;
  final String version;
  final List<String> capabilities;
  final bool allowRegistration;
  final bool inviteRequired;
  final bool tunnelInviteRequired;

  const DiscoveryInfo({
    required this.brand,
    required this.instanceName,
    required this.version,
    required this.capabilities,
    required this.allowRegistration,
    required this.inviteRequired,
    required this.tunnelInviteRequired,
  });

  factory DiscoveryInfo.fromJson(Map<String, dynamic> json) {
    final auth = (json['auth'] as Map<String, dynamic>?) ?? const {};
    return DiscoveryInfo(
      brand: (json['brand'] ?? 'BILIG').toString(),
      instanceName: (json['instance_name'] ?? 'BILIG Sovereign AI').toString(),
      version: (json['version'] ?? '8.1.0').toString(),
      capabilities: ((json['capabilities'] as List?) ?? const [])
          .map((e) => e.toString())
          .toList(),
      allowRegistration: auth['allow_registration'] != false,
      inviteRequired: auth['invite_required'] == true,
      tunnelInviteRequired: auth['tunnel_invite_required'] == true,
    );
  }
}

class AuthStatusInfo {
  final bool hasAdmin;
  final bool allowRegistration;
  final bool inviteRequiredForRegistration;
  final bool tunnelInviteRequired;
  final String instanceName;
  final String version;

  const AuthStatusInfo({
    required this.hasAdmin,
    required this.allowRegistration,
    required this.inviteRequiredForRegistration,
    required this.tunnelInviteRequired,
    required this.instanceName,
    required this.version,
  });

  factory AuthStatusInfo.fromJson(Map<String, dynamic> json) {
    return AuthStatusInfo(
      hasAdmin: json['has_admin'] == true,
      allowRegistration: json['allow_registration'] != false,
      inviteRequiredForRegistration: json['invite_required_for_registration'] == true,
      tunnelInviteRequired: json['tunnel_invite_required'] == true,
      instanceName: (json['instance_name'] ?? 'BILIG Sovereign AI').toString(),
      version: (json['version'] ?? '8.1.0').toString(),
    );
  }
}

class BiligUser {
  final String id;
  final String username;
  final String displayName;
  final String role;
  final bool isActive;
  final String lang;
  final String theme;
  final String scale;

  const BiligUser({
    required this.id,
    required this.username,
    required this.displayName,
    required this.role,
    this.isActive = true,
    this.lang = 'tr',
    this.theme = 'stark-crimson',
    this.scale = 'normal',
  });

  bool get isAdmin => role == 'admin';

  String get initials {
    final clean = displayName.trim().isNotEmpty ? displayName.trim() : username.trim();
    if (clean.isEmpty) return 'U';
    final parts = clean.split(RegExp(r'\s+')).where((e) => e.isNotEmpty).toList();
    if (parts.length >= 2) {
      return '${parts[0][0]}${parts[1][0]}'.toUpperCase();
    }
    return clean.substring(0, clean.length >= 2 ? 2 : 1).toUpperCase();
  }

  Map<String, dynamic> toJson() => {
        'id': id,
        'username': username,
        'display_name': displayName,
        'role': role,
        'is_active': isActive,
        'preferences': {'lang': lang, 'theme': theme, 'scale': scale},
      };

  factory BiligUser.fromJson(Map<String, dynamic> json) {
    final prefs = (json['preferences'] as Map<String, dynamic>?) ?? const {};
    return BiligUser(
      id: (json['id'] ?? '').toString(),
      username: (json['username'] ?? 'user').toString(),
      displayName: (json['display_name'] ?? json['username'] ?? 'User').toString(),
      role: (json['role'] ?? 'user').toString(),
      isActive: json['is_active'] != false,
      lang: (prefs['lang'] ?? 'tr').toString(),
      theme: (prefs['theme'] ?? 'stark-crimson').toString(),
      scale: (prefs['scale'] ?? 'normal').toString(),
    );
  }

  BiligUser copyWithPrefs({String? lang, String? theme, String? scale}) {
    return BiligUser(
      id: id,
      username: username,
      displayName: displayName,
      role: role,
      isActive: isActive,
      lang: lang ?? this.lang,
      theme: theme ?? this.theme,
      scale: scale ?? this.scale,
    );
  }
}

class ChatSession {
  final String id;
  final String title;
  final String channel;
  final int messageCount;
  final String updatedAt;

  const ChatSession({
    required this.id,
    required this.title,
    this.channel = 'mobile',
    this.messageCount = 0,
    this.updatedAt = '',
  });

  factory ChatSession.fromJson(Map<String, dynamic> json) {
    return ChatSession(
      id: (json['id'] ?? '').toString(),
      title: (json['title'] ?? 'Yeni Sohbet').toString(),
      channel: (json['channel'] ?? 'mobile').toString(),
      messageCount: (json['message_count'] as num?)?.toInt() ?? 0,
      updatedAt: (json['updated_at'] ?? '').toString(),
    );
  }
}

class ChatSource {
  final String title;
  final String url;

  const ChatSource({required this.title, required this.url});
}

class ChatMessage {
  final String id;
  final String role; // 'user' | 'assistant'
  final String content;
  final int? gear;
  final String? mode;
  final String? modelUsed;
  final int? ttftMs;
  final List<String> thoughtSteps;
  final List<ChatSource> sources;
  final bool isStreaming;
  final String? activeStatus;

  const ChatMessage({
    required this.id,
    required this.role,
    required this.content,
    this.gear,
    this.mode,
    this.modelUsed,
    this.ttftMs,
    this.thoughtSteps = const [],
    this.sources = const [],
    this.isStreaming = false,
    this.activeStatus,
  });

  ChatMessage copyWith({
    String? content,
    int? gear,
    String? mode,
    String? modelUsed,
    int? ttftMs,
    List<String>? thoughtSteps,
    List<ChatSource>? sources,
    bool? isStreaming,
    String? activeStatus,
    bool clearStatus = false,
  }) {
    return ChatMessage(
      id: id,
      role: role,
      content: content ?? this.content,
      gear: gear ?? this.gear,
      mode: mode ?? this.mode,
      modelUsed: modelUsed ?? this.modelUsed,
      ttftMs: ttftMs ?? this.ttftMs,
      thoughtSteps: thoughtSteps ?? this.thoughtSteps,
      sources: sources ?? this.sources,
      isStreaming: isStreaming ?? this.isStreaming,
      activeStatus: clearStatus ? null : (activeStatus ?? this.activeStatus),
    );
  }

  static List<String> _parseThoughts(dynamic raw) {
    if (raw is! List) return const [];
    return raw.map((item) {
      if (item is Map) {
        final step = (item['step'] ?? '').toString();
        final detail = (item['detail'] ?? item['text'] ?? '').toString();
        return detail.isNotEmpty ? detail : step;
      }
      return item.toString();
    }).where((s) => s.trim().isNotEmpty).toList();
  }

  factory ChatMessage.fromJson(Map<String, dynamic> json) {
    final rawMeta = json['metadata'];
    final meta = rawMeta is Map<String, dynamic> ? rawMeta : <String, dynamic>{};
    final rawSources = (meta['sources'] as List?) ?? const [];
    return ChatMessage(
      id: (json['id'] ?? DateTime.now().microsecondsSinceEpoch).toString(),
      role: (json['role'] ?? 'assistant').toString(),
      content: (json['content'] ?? '').toString(),
      gear: (meta['gear'] as num?)?.toInt(),
      mode: meta['mode']?.toString(),
      modelUsed: meta['model_used']?.toString(),
      ttftMs: (meta['ttft_ms'] as num?)?.toInt(),
      thoughtSteps: _parseThoughts(meta['thought_steps']),
      sources: rawSources
          .whereType<Map<String, dynamic>>()
          .map((s) => ChatSource(
                title: (s['title'] ?? s['url'] ?? '').toString(),
                url: (s['url'] ?? '').toString(),
              ))
          .toList(),
    );
  }
}

class SpecialistAgent {
  final String id;
  final String callsign;
  final String title;
  final String specialty;
  final String status;
  final String? currentTask;

  const SpecialistAgent({
    required this.id,
    required this.callsign,
    required this.title,
    required this.specialty,
    this.status = 'idle',
    this.currentTask,
  });

  factory SpecialistAgent.fromJson(Map<String, dynamic> json) {
    return SpecialistAgent(
      id: (json['id'] ?? '').toString(),
      callsign: (json['callsign'] ?? json['id'] ?? '').toString().toUpperCase(),
      title: (json['title'] ?? json['role'] ?? '').toString(),
      specialty: (json['specialty'] ?? json['persona'] ?? '').toString(),
      status: (json['status'] ?? 'idle').toString(),
      currentTask: json['current_task']?.toString(),
    );
  }
}

class CompanyMission {
  final String id;
  final String projectSlug;
  final String goal;
  final String stage;
  final int? reviewScore;
  final String? pendingApprovalId;

  const CompanyMission({
    required this.id,
    required this.projectSlug,
    required this.goal,
    required this.stage,
    this.reviewScore,
    this.pendingApprovalId,
  });

  bool get isAwaitingCeo =>
      stage == 'ceo_gate' || (pendingApprovalId != null && pendingApprovalId!.isNotEmpty);

  factory CompanyMission.fromJson(Map<String, dynamic> json) {
    return CompanyMission(
      id: (json['id'] ?? '').toString(),
      projectSlug: (json['project_slug'] ?? 'workspace').toString(),
      goal: (json['goal'] ?? '').toString(),
      stage: (json['stage'] ?? 'queued').toString(),
      reviewScore: (json['review_score'] as num?)?.toInt(),
      pendingApprovalId: json['pending_approval_id']?.toString(),
    );
  }
}

class AdminUserAnalytics {
  final String id;
  final String username;
  final String displayName;
  final String role;
  final bool isActive;
  final int sessionCount;
  final int turnCount;

  const AdminUserAnalytics({
    required this.id,
    required this.username,
    required this.displayName,
    required this.role,
    required this.isActive,
    required this.sessionCount,
    required this.turnCount,
  });

  factory AdminUserAnalytics.fromJson(Map<String, dynamic> json) {
    return AdminUserAnalytics(
      id: (json['id'] ?? '').toString(),
      username: (json['username'] ?? '').toString(),
      displayName: (json['display_name'] ?? json['username'] ?? '').toString(),
      role: (json['role'] ?? 'user').toString(),
      isActive: json['is_active'] != false,
      sessionCount: (json['session_count'] as num?)?.toInt() ?? 0,
      turnCount: (json['turn_count'] as num?)?.toInt() ?? 0,
    );
  }
}
