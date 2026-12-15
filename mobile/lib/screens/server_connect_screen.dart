import 'package:flutter/material.dart';

import '../l10n/strings.dart';
import '../state/app_controller.dart';
import '../theme/bilig_themes.dart';

class ServerConnectScreen extends StatefulWidget {
  final AppController controller;
  const ServerConnectScreen({super.key, required this.controller});

  @override
  State<ServerConnectScreen> createState() => _ServerConnectScreenState();
}

class _ServerConnectScreenState extends State<ServerConnectScreen> {
  late final TextEditingController _urlCtrl;
  late final TextEditingController _labelCtrl;
  late final TextEditingController _inviteCtrl;

  @override
  void initState() {
    super.initState();
    _urlCtrl = TextEditingController(text: widget.controller.prefillUrl);
    _labelCtrl = TextEditingController();
    _inviteCtrl = TextEditingController(text: widget.controller.prefillInvite);
  }

  @override
  void dispose() {
    _urlCtrl.dispose();
    _labelCtrl.dispose();
    _inviteCtrl.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final s = BiligStrings.of(widget.controller.lang);
    final palette = Theme.of(context).extension<BiligPalette>()!;
    final realSaved = widget.controller.savedServers.where((e) => !e.isDemo).toList();

    return Scaffold(
      body: SafeArea(
        child: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.all(24),
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 460),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  Row(
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: [
                      Row(
                        children: [
                          Container(
                            width: 36,
                            height: 36,
                            decoration: BoxDecoration(
                              shape: BoxShape.circle,
                              gradient: RadialGradient(
                                colors: [Colors.white, palette.accent],
                              ),
                              boxShadow: [
                                BoxShadow(color: palette.accent.withValues(alpha: 0.45), blurRadius: 16),
                              ],
                            ),
                          ),
                          const SizedBox(width: 12),
                          const Text(
                            'BİLİĞ',
                            style: TextStyle(fontSize: 24, fontWeight: FontWeight.w800, letterSpacing: 2.2),
                          ),
                        ],
                      ),
                      TextButton(
                        onPressed: () {
                          final next = widget.controller.lang == 'tr' ? 'en' : 'tr';
                          widget.controller.updatePreferences(newLang: next);
                        },
                        child: Text(widget.controller.lang == 'tr' ? 'EN' : 'TR'),
                      ),
                    ],
                  ),
                  const SizedBox(height: 10),
                  Text(s.appSubtitle, style: TextStyle(color: palette.textMuted, fontSize: 13)),
                  const SizedBox(height: 24),
                  Card(
                    child: Padding(
                      padding: const EdgeInsets.all(20),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.stretch,
                        children: [
                          TextField(
                            controller: _urlCtrl,
                            keyboardType: TextInputType.url,
                            autocorrect: false,
                            decoration: InputDecoration(
                              labelText: s.serverUrlLabel,
                              hintText: s.serverUrlHint,
                              prefixIcon: const Icon(Icons.dns_outlined),
                            ),
                          ),
                          const SizedBox(height: 12),
                          TextField(
                            controller: _inviteCtrl,
                            autocorrect: false,
                            decoration: InputDecoration(
                              labelText: s.inviteKeyLabel,
                              hintText: s.inviteKeyHint,
                              prefixIcon: const Icon(Icons.vpn_key_outlined),
                            ),
                          ),
                          const SizedBox(height: 12),
                          TextField(
                            controller: _labelCtrl,
                            decoration: InputDecoration(
                              labelText: s.serverNameLabel,
                              prefixIcon: const Icon(Icons.label_outline),
                            ),
                          ),
                          if (widget.controller.errorMessage != null) ...[
                            const SizedBox(height: 12),
                            Text(
                              widget.controller.errorMessage!,
                              style: TextStyle(color: Theme.of(context).colorScheme.error, fontSize: 13),
                            ),
                          ],
                          const SizedBox(height: 18),
                          FilledButton.icon(
                            onPressed: widget.controller.isBusy
                                ? null
                                : () {
                                    widget.controller.probeAndSelectServer(
                                      rawUrl: _urlCtrl.text,
                                      label: _labelCtrl.text,
                                      inviteCode: _inviteCtrl.text,
                                    );
                                  },
                            icon: widget.controller.isBusy
                                ? const SizedBox(
                                    width: 16,
                                    height: 16,
                                    child: CircularProgressIndicator(strokeWidth: 2),
                                  )
                                : const Icon(Icons.bolt_rounded),
                            label: Text(s.connectBtn),
                          ),
                          const SizedBox(height: 10),
                          OutlinedButton.icon(
                            onPressed: widget.controller.isBusy ? null : () => widget.controller.enterDemoMode(),
                            icon: const Icon(Icons.play_circle_outline),
                            label: Text(s.tryDemoBtn),
                          ),
                        ],
                      ),
                    ),
                  ),
                  if (realSaved.isNotEmpty) ...[
                    const SizedBox(height: 22),
                    Text(
                      s.savedServersTitle,
                      style: TextStyle(color: palette.textMuted, fontSize: 12, fontWeight: FontWeight.w700),
                    ),
                    const SizedBox(height: 8),
                    ...realSaved.map((srv) => Padding(
                          padding: const EdgeInsets.only(bottom: 8),
                          child: Card(
                            child: ListTile(
                              leading: Icon(Icons.cloud_done_outlined, color: palette.accentSecondary),
                              title: Text(srv.name, style: const TextStyle(fontWeight: FontWeight.w600)),
                              subtitle: Text(srv.baseUrl, maxLines: 1, overflow: TextOverflow.ellipsis),
                              trailing: const Icon(Icons.chevron_right),
                              onTap: () => widget.controller.probeAndSelectServer(
                                rawUrl: srv.baseUrl,
                                label: srv.name,
                                inviteCode: srv.inviteCode,
                              ),
                            ),
                          ),
                        )),
                  ],
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}
