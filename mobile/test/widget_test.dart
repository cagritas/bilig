import 'dart:convert';

import 'package:bilig_app/main.dart';
import 'package:bilig_app/models/bilig_models.dart';
import 'package:bilig_app/services/bilig_api.dart';
import 'package:bilig_app/services/keystore_service.dart';
import 'package:bilig_app/services/synapse_socket.dart';
import 'package:bilig_app/state/app_controller.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  const channel = MethodChannel('run.cagri.bilig/keystore');
  final Map<String, String> mockStore = {};

  setUp(() {
    mockStore.clear();
    TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger
        .setMockMethodCallHandler(channel, (MethodCall call) async {
      final args = (call.arguments as Map?)?.cast<String, dynamic>() ?? const {};
      switch (call.method) {
        case 'write':
          mockStore[args['key'] as String] = args['value'] as String;
          return true;
        case 'read':
          return mockStore[args['key'] as String];
        case 'delete':
          mockStore.remove(args['key'] as String);
          return true;
        case 'getPendingDeepLink':
          return null;
        default:
          return null;
      }
    });
  });

  tearDown(() {
    TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger
        .setMockMethodCallHandler(channel, null);
  });

  test('BiligApi normalizes local vs remote URLs', () {
    expect(BiligApi.normalizeServerUrl('bilig.example.com/'), 'https://bilig.example.com');
    expect(BiligApi.normalizeServerUrl('192.168.1.50:8000'), 'http://192.168.1.50:8000');
    expect(BiligApi.normalizeServerUrl('localhost:8000/'), 'http://localhost:8000');
  });

  test('Deep link bilig://connect parses url and invite code', () {
    final parsed = KeystoreService.parseConnectDeepLink(
      'bilig://connect?url=https%3A%2F%2Fbilig.example.com&invite=blg-test-999',
    );
    expect(parsed, isNotNull);
    expect(parsed!.serverUrl, 'https://bilig.example.com');
    expect(parsed.inviteCode, 'blg-test-999');
  });

  test('SynapseSocket builds canonical user.input and session.bind WebSocket frames', () {
    final bindFrame = jsonDecode(SynapseSocket.buildBindSessionFrame('sess-123')) as Map<String, dynamic>;
    expect(bindFrame['type'], 'session.bind');
    expect((bindFrame['payload'] as Map)['session_id'], 'sess-123');

    final chatFrame = jsonDecode(
      SynapseSocket.buildUserInputFrame(sessionId: 'sess-123', message: 'Merhaba', mode: 'deep'),
    ) as Map<String, dynamic>;
    expect(chatFrame['type'], 'user.input');
    final payload = chatFrame['payload'] as Map<String, dynamic>;
    expect(payload['session_id'], 'sess-123');
    expect(payload['message'], 'Merhaba');
    expect(payload['mode'], 'deep_research');
    expect(payload['channel'], 'mobile');
  });

  test('AppController streams brain.thought_step, brain.token_delta, and brain.final_response cleanly', () async {
    final controller = AppController();
    addTearDown(controller.dispose);
    await controller.enterDemoMode(save: false);

    final sid = controller.activeSessionId!;
    controller.messagesBySession[sid] = [
      const ChatMessage(id: 'u1', role: 'user', content: 'Test?'),
      const ChatMessage(id: 'a1', role: 'assistant', content: '', isStreaming: true),
    ];

    controller.processSynapseEvent(const SynapseEvent(
      sessionId: 'demo-sess-1',
      eventType: 'brain.gear_selected',
      payload: {'gear': 2, 'reason': 'Deep mode active'},
    ));
    controller.processSynapseEvent(const SynapseEvent(
      sessionId: 'demo-sess-1',
      eventType: 'brain.thought_step',
      payload: {'text': 'Checking sources'},
    ));
    controller.processSynapseEvent(const SynapseEvent(
      sessionId: 'demo-sess-1',
      eventType: 'brain.token_delta',
      payload: {'delta': 'Yanit '},
    ));
    controller.processSynapseEvent(const SynapseEvent(
      sessionId: 'demo-sess-1',
      eventType: 'brain.token_delta',
      payload: {'delta': 'hazir.'},
    ));
    // speech_chunk should NOT duplicate token_delta content
    controller.processSynapseEvent(const SynapseEvent(
      sessionId: 'demo-sess-1',
      eventType: 'brain.speech_chunk',
      payload: {'text': 'Yanit hazir.'},
    ));
    expect(controller.activeMessages.last.content, 'Yanit hazir.');

    controller.processSynapseEvent(const SynapseEvent(
      sessionId: 'demo-sess-1',
      eventType: 'brain.final_response',
      payload: {'text': 'Yanit hazir.', 'gear': 2, 'ttft_ms': 312},
    ));
    expect(controller.activeMessages.last.isStreaming, isFalse);
    expect(controller.activeMessages.last.gear, 2);
    expect(controller.activeMessages.last.ttftMs, 312);
    expect(controller.activeMessages.last.thoughtSteps, ['Deep mode active', 'Checking sources']);
  });

  testWidgets('Modern Onboarding launches Demo Mode with unified single header & 7-Specialist Operator',
      (WidgetTester tester) async {
    final controller = AppController();
    addTearDown(controller.dispose);
    controller.bootstrap();

    await tester.pumpWidget(BiligApp(controller: controller));
    await tester.pump(const Duration(milliseconds: 200));
    await tester.pump(const Duration(milliseconds: 200));

    expect(find.text('BILIG'), findsOneWidget);

    final demoBtn = find.byIcon(Icons.play_circle_outline);
    expect(demoBtn, findsOneWidget);
    await tester.ensureVisible(demoBtn);
    await tester.tap(demoBtn);
    await tester.pump(const Duration(milliseconds: 200));
    await tester.pump(const Duration(milliseconds: 200));

    expect(find.text('Komuta'), findsOneWidget);
    expect(find.byIcon(Icons.tune_rounded), findsOneWidget);

    await tester.tap(find.text('Komuta'));
    await tester.pump(const Duration(milliseconds: 200));
    await tester.drag(find.byType(ListView).last, const Offset(0, -320));
    await tester.pump(const Duration(milliseconds: 200));
    expect(find.text('KURGU'), findsOneWidget);
    expect(find.text('KALKAN'), findsOneWidget);
    expect(find.text('ALTAN'), findsOneWidget);
  });
}
