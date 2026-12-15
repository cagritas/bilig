import 'dart:async';
import 'dart:convert';
import 'dart:io';

import 'bilig_api.dart';

class SynapseEvent {
  final String sessionId;
  final String eventType;
  final Map<String, dynamic> payload;

  const SynapseEvent({
    required this.sessionId,
    required this.eventType,
    required this.payload,
  });

  factory SynapseEvent.fromJson(Map<String, dynamic> json) {
    return SynapseEvent(
      sessionId: (json['session_id'] ?? 'global').toString(),
      eventType: (json['event_type'] ?? json['type'] ?? '').toString(),
      payload: (json['payload'] as Map<String, dynamic>?) ?? const {},
    );
  }
}

class SynapseSocket {
  WebSocket? _ws;
  Timer? _reconnectTimer;
  bool _disposed = false;
  int _backoffSec = 1;
  String? _baseUrl;
  String? _token;
  String? _boundSessionId;
  bool _connected = false;

  final _eventsCtrl = StreamController<SynapseEvent>.broadcast();
  final _stateCtrl = StreamController<bool>.broadcast();

  Stream<SynapseEvent> get events => _eventsCtrl.stream;
  Stream<bool> get connectionState => _stateCtrl.stream;
  bool get isConnected => _connected;

  void connect(String baseUrl, String token, {String? sessionId}) {
    _disposed = false;
    _baseUrl = BiligApi.normalizeServerUrl(baseUrl);
    _token = token;
    if (sessionId != null && sessionId.isNotEmpty) {
      _boundSessionId = sessionId;
    }
    _backoffSec = 1;
    _closeActiveSocket();
    _dial();
  }

  void disconnect() {
    _disposed = true;
    _reconnectTimer?.cancel();
    _closeActiveSocket();
    _setConnected(false);
  }

  void _setConnected(bool val) {
    _connected = val;
    if (!_stateCtrl.isClosed) {
      _stateCtrl.add(val);
    }
  }

  void _closeActiveSocket() {
    try {
      _ws?.close();
    } catch (_) {}
    _ws = null;
  }

  Future<void> _dial() async {
    if (_disposed || _baseUrl == null || _token == null) return;
    final parsed = Uri.parse(_baseUrl!);
    final wsScheme = parsed.scheme == 'https' ? 'wss' : 'ws';
    final params = <String, String>{
      'mode': 'session',
      'token': _token!,
    };
    if (_boundSessionId != null && _boundSessionId!.isNotEmpty) {
      params['session_id'] = _boundSessionId!;
    }
    final wsUri = parsed.replace(
      scheme: wsScheme,
      path: '/ws/synapse',
      queryParameters: params,
    );

    try {
      final ws = await WebSocket.connect(
        wsUri.toString(),
        headers: {'X-Bilig-Token': _token!},
      ).timeout(const Duration(seconds: 12));
      if (_disposed) {
        await ws.close();
        return;
      }
      _ws = ws;
      _backoffSec = 1;
      _setConnected(true);
      if (_boundSessionId != null && _boundSessionId!.isNotEmpty) {
        bindSession(_boundSessionId!);
      }
      ws.listen(
        (raw) {
          if (raw is String && raw.isNotEmpty) {
            try {
              final decoded = jsonDecode(raw);
              if (decoded is Map<String, dynamic>) {
                _eventsCtrl.add(SynapseEvent.fromJson(decoded));
              }
            } catch (_) {}
          }
        },
        onDone: _scheduleReconnect,
        onError: (_) => _scheduleReconnect(),
        cancelOnError: true,
      );
    } catch (_) {
      _scheduleReconnect();
    }
  }

  void _scheduleReconnect() {
    _setConnected(false);
    if (_disposed) return;
    _reconnectTimer?.cancel();
    final delay = Duration(seconds: _backoffSec);
    _backoffSec = (_backoffSec * 2).clamp(1, 16);
    _reconnectTimer = Timer(delay, _dial);
  }

  bool bindSession(String sessionId) {
    _boundSessionId = sessionId;
    if (_ws == null || !_connected) return false;
    try {
      _ws!.add(buildBindSessionFrame(sessionId));
      return true;
    } catch (_) {
      return false;
    }
  }

  bool sendChat({
    required String sessionId,
    required String message,
    required String mode,
  }) {
    _boundSessionId = sessionId;
    if (_ws == null || !_connected) return false;
    try {
      _ws!.add(buildUserInputFrame(
        sessionId: sessionId,
        message: message,
        mode: mode,
      ));
      return true;
    } catch (_) {
      return false;
    }
  }

  static String buildBindSessionFrame(String sessionId) => jsonEncode({
        'type': 'session.bind',
        'payload': {'session_id': sessionId},
      });

  static String buildUserInputFrame({
    required String sessionId,
    required String message,
    required String mode,
  }) =>
      jsonEncode({
        'type': 'user.input',
        'payload': {
          'session_id': sessionId,
          'message': message,
          'mode': mode == 'deep' ? 'deep_research' : mode,
          'channel': 'mobile',
          'allow_antigravity': true,
        },
      });

  void dispose() {
    disconnect();
    _eventsCtrl.close();
    _stateCtrl.close();
  }
}
