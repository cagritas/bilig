import 'package:flutter/services.dart';

class DeepLinkPayload {
  final String? serverUrl;
  final String? inviteCode;

  const DeepLinkPayload({this.serverUrl, this.inviteCode});
}

class KeystoreService {
  static const MethodChannel _channel = MethodChannel('run.cagri.bilig/keystore');
  final Map<String, String> _memoryFallback = {};

  Future<void> write(String key, String value) async {
    _memoryFallback[key] = value;
    try {
      await _channel.invokeMethod('write', {'key': key, 'value': value});
    } on MissingPluginException {
      // Test / unsupported desktop target uses memory fallback.
    } catch (_) {}
  }

  Future<String?> read(String key) async {
    try {
      final res = await _channel.invokeMethod<String>('read', {'key': key});
      if (res != null) {
        _memoryFallback[key] = res;
        return res;
      }
    } on MissingPluginException {
      return _memoryFallback[key];
    } catch (_) {}
    return _memoryFallback[key];
  }

  Future<void> delete(String key) async {
    _memoryFallback.remove(key);
    try {
      await _channel.invokeMethod('delete', {'key': key});
    } on MissingPluginException {
      // Ignored in tests.
    } catch (_) {}
  }

  Future<DeepLinkPayload?> consumePendingDeepLink() async {
    try {
      final raw = await _channel.invokeMethod<String>('getPendingDeepLink');
      if (raw == null || raw.trim().isEmpty) return null;
      return parseConnectDeepLink(raw);
    } on MissingPluginException {
      return null;
    } catch (_) {
      return null;
    }
  }

  static DeepLinkPayload? parseConnectDeepLink(String raw) {
    final uri = Uri.tryParse(raw.trim());
    if (uri == null || uri.scheme != 'bilig') return null;
    final url = uri.queryParameters['url'];
    final invite = uri.queryParameters['invite'];
    if ((url == null || url.isEmpty) && (invite == null || invite.isEmpty)) {
      return null;
    }
    return DeepLinkPayload(
      serverUrl: url?.trim(),
      inviteCode: invite?.trim(),
    );
  }
}
