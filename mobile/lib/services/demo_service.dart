import 'dart:async';

import '../models/bilig_models.dart';

class DemoService {
  static ServerProfile createDemoProfile({String lang = 'tr'}) {
    return ServerProfile(
      id: 'demo-local-bilig',
      name: 'BILIG Demo Node',
      baseUrl: 'demo://offline.bilig.local',
      inviteCode: 'blg-demo-preview',
      token: 'demo-session-token',
      isDemo: true,
      user: BiligUser(
        id: 'demo-user-1',
        username: 'demo_ceo',
        displayName: 'Demo Operator',
        role: 'admin',
        lang: lang,
        theme: 'stark-crimson',
      ),
    );
  }

  static List<ChatSession> initialSessions(String lang) => [
        ChatSession(
          id: 'demo-sess-1',
          title: lang == 'en' ? 'BILIG Architecture Overview' : 'BİLİĞ Mimari Özeti',
          channel: 'mobile',
          messageCount: 2,
          updatedAt: DateTime.now().toIso8601String(),
        ),
      ];

  static List<ChatMessage> initialMessages(String lang) => [
        ChatMessage(
          id: 'demo-msg-1',
          role: 'assistant',
          gear: 1,
          mode: 'auto',
          ttftMs: 142,
          content: lang == 'en'
              ? 'Welcome to **BILIG Offline Demo Mode**.\n\nEverything works locally right here for preview:\n- Switch between **Gear 1 (Fast 1.7B)** and **Deep Research (30B)**\n- Inspect **Thinking Trace** & Markdown code blocks\n- Open the **Operator (Komuta)** tab to test the 7 specialist AI agents\n\nWhen ready, connect your own self-hosted server from Settings → Switch Server.'
              : '**BİLİĞ Çevrimdışı Demo Moduna** hoş geldin.\n\nÖnizleme için tüm deneyim cihaz içinde çalışır:\n- **Vites 1 (Hızlı 1.7B)** ve **Derin Araştırma (30B)** modlarını dene\n- **Düşünce Zinciri** akışını ve kopyalanabilir kod bloklarını gör\n- Üst sekmeden **Komuta (Operator)** ekranına geçip 7 Öztürkçe ajanı incele\n\nHazır olduğunda Ayarlar üzerinden kendi sunucuna bağlanabilirsin.',
        ),
      ];

  static List<SpecialistAgent> demoAgents() => const [
        SpecialistAgent(id: 'kurgu', callsign: 'KURGU', title: 'Baş Mimar', specialty: 'System Architecture', status: 'idle'),
        SpecialistAgent(id: 'etkin', callsign: 'ETKIN', title: 'Backend Coder', specialty: 'FastAPI & Services', status: 'active', currentTask: 'Auditing API routes'),
        SpecialistAgent(id: 'ocak', callsign: 'OCAK', title: 'Systems & RAG', specialty: 'pgvector & Infra', status: 'idle'),
        SpecialistAgent(id: 'keskin', callsign: 'KESKIN', title: 'QA & Test', specialty: 'Automated Healing', status: 'idle'),
        SpecialistAgent(id: 'kalkan', callsign: 'KALKAN', title: 'Security Lead', specialty: 'Zero-Trust Audits', status: 'idle'),
        SpecialistAgent(id: 'ulak', callsign: 'ULAK', title: 'Deep Research', specialty: 'SearXNG & Docs', status: 'idle'),
        SpecialistAgent(id: 'altan', callsign: 'ALTAN', title: 'Nightly R&D', specialty: 'Autonomous PRs', status: 'idle'),
      ];

  static Future<void> streamDemoReply({
    required String prompt,
    required String mode,
    required String lang,
    required void Function(int gear, ThoughtStep step) onThought,
    required void Function(String chunk) onToken,
    required void Function(int gear, int ttftMs) onDone,
  }) async {
    final useDeep = mode == 'deep' || prompt.length > 60;
    final gear = useDeep ? 2 : 1;
    onThought(
      gear,
      ThoughtStep(
        step: useDeep ? 'cortex_gear_2' : 'cortex_gear_1',
        detail: useDeep
            ? (lang == 'en' ? 'Routing to Qwen3-Coder 30B + Hippocampus Demo' : 'Qwen3-Coder 30B Vites 2 seçildi')
            : (lang == 'en' ? 'Routing to Qwen3-1.7B Fast Gear' : 'Qwen3-1.7B Hızlı Vites seçildi'),
        gear: gear,
      ),
    );
    await Future.delayed(const Duration(milliseconds: 220));
    final reply = lang == 'en'
        ? 'Here is a simulated **Gear $gear** response in Offline Demo Mode for:\n> "$prompt"\n\n```dart\n// Self-host BILIG on Linux / Mac & pair via BYOS:\nfinal endpoint = "https://your-bilig-server.example.com";\n```\n\nConnect a live `BILIG Brain v8.0.0` node to unlock real local 30B inference.'
        : 'Çevrimdışı Demo Modunda **Vites $gear** ile üretilen örnek yanıt:\n> "$prompt"\n\n```bash\n# Kendi sunucuna BILIG kurup uygulamayı bağlamak için:\n./infra/brain_stack/setup_cloudflare_tunnel.sh bilig.example.com\n```\n\nGerçek yerel 30B / 1.7B çıkarım için kendi **BİLİĞ v8.0.0** sunucunu bağlayabilirsin.';

    final words = reply.split(' ');
    for (var i = 0; i < words.length; i++) {
      await Future.delayed(const Duration(milliseconds: 28));
      onToken((i == 0 ? '' : ' ') + words[i]);
    }
    onDone(gear, useDeep ? 420 : 135);
  }
}
