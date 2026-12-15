import 'package:flutter/material.dart';

import '../l10n/strings.dart';
import '../state/app_controller.dart';
import '../theme/bilig_themes.dart';
import '../widgets/bilig_logo.dart';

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

  void _connect() {
    widget.controller.probeAndSelectServer(
      rawUrl: _urlCtrl.text,
      label: _labelCtrl.text,
      inviteCode: _inviteCtrl.text,
    );
  }

  @override
  Widget build(BuildContext context) {
    final s = BiligStrings.of(widget.controller.lang);
    final palette = Theme.of(context).extension<BiligPalette>()!;
    final realSaved = widget.controller.savedServers.where((e) => !e.isDemo).toList();

    return Scaffold(
      body: SafeArea(
        child: Stack(
          children: [
            Positioned(
              top: 12,
              right: 20,
              child: TextButton(
                onPressed: () {
                  final next = widget.controller.lang == 'tr' ? 'en' : 'tr';
                  widget.controller.updatePreferences(newLang: next);
                },
                style: TextButton.styleFrom(foregroundColor: palette.textMuted),
                child: Text(widget.controller.lang == 'tr' ? 'EN' : 'TR', style: const TextStyle(fontWeight: FontWeight.w600)),
              ),
            ),
            Center(
              child: SingleChildScrollView(
                padding: const EdgeInsets.all(24),
                child: ConstrainedBox(
                  constraints: const BoxConstraints(maxWidth: 420),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      Column(
                        children: [
                          const BiligLogo(size: 52),
                          const SizedBox(height: 16),
                          const Text(
                            'BILIG',
                            style: TextStyle(fontSize: 24, fontWeight: FontWeight.w800, letterSpacing: 2.6),
                          ),
                          const SizedBox(height: 6),
                          Text(
                            s.appSubtitle,
                            textAlign: TextAlign.center,
                            style: TextStyle(color: palette.textMuted, fontSize: 13),
                          ),
                        ],
                      ),
                      const SizedBox(height: 28),
                      Container(
                        padding: const EdgeInsets.all(22),
                        decoration: BoxDecoration(
                          color: palette.bgSurface,
                          borderRadius: BorderRadius.circular(18),
                          border: Border.all(color: palette.border),
                        ),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.stretch,
                          children: [
                            TextField(
                              controller: _urlCtrl,
                              keyboardType: TextInputType.url,
                              autocorrect: false,
                              onSubmitted: (_) => _connect(),
                              decoration: InputDecoration(
                                labelText: s.serverUrlLabel,
                                hintText: s.serverUrlHint,
                                prefixIcon: const Icon(Icons.dns_outlined, size: 19),
                              ),
                            ),
                            const SizedBox(height: 12),
                            TextField(
                              controller: _inviteCtrl,
                              autocorrect: false,
                              onSubmitted: (_) => _connect(),
                              decoration: InputDecoration(
                                labelText: s.inviteKeyLabel,
                                hintText: s.inviteKeyHint,
                                prefixIcon: const Icon(Icons.vpn_key_outlined, size: 19),
                              ),
                            ),
                            const SizedBox(height: 12),
                            TextField(
                              controller: _labelCtrl,
                              onSubmitted: (_) => _connect(),
                              decoration: InputDecoration(
                                labelText: s.serverNameLabel,
                                prefixIcon: const Icon(Icons.tag_rounded, size: 19),
                              ),
                            ),
                            if (widget.controller.errorMessage != null) ...[
                              const SizedBox(height: 14),
                              Container(
                                padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
                                decoration: BoxDecoration(
                                  color: Theme.of(context).colorScheme.error.withValues(alpha: 0.1),
                                  borderRadius: BorderRadius.circular(10),
                                  border: Border.all(color: Theme.of(context).colorScheme.error.withValues(alpha: 0.3)),
                                ),
                                child: Text(
                                  widget.controller.errorMessage!,
                                  style: TextStyle(color: Theme.of(context).colorScheme.error, fontSize: 12.5),
                                ),
                              ),
                            ],
                            const SizedBox(height: 18),
                            FilledButton(
                              onPressed: widget.controller.isBusy ? null : _connect,
                              child: widget.controller.isBusy
                                  ? const SizedBox(
                                      width: 18,
                                      height: 18,
                                      child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white),
                                    )
                                  : Text(s.connectBtn),
                            ),
                            const SizedBox(height: 10),
                            OutlinedButton.icon(
                              onPressed: widget.controller.isBusy ? null : () => widget.controller.enterDemoMode(),
                              icon: const Icon(Icons.play_circle_outline, size: 18),
                              label: Text(s.tryDemoBtn),
                            ),
                          ],
                        ),
                      ),
                      if (realSaved.isNotEmpty) ...[
                        const SizedBox(height: 22),
                        Text(
                          s.savedServersTitle,
                          style: TextStyle(color: palette.textMuted, fontSize: 12, fontWeight: FontWeight.w600),
                        ),
                        const SizedBox(height: 8),
                        ...realSaved.map((srv) => Padding(
                              padding: const EdgeInsets.only(bottom: 8),
                              child: InkWell(
                                borderRadius: BorderRadius.circular(12),
                                onTap: () => widget.controller.probeAndSelectServer(
                                  rawUrl: srv.baseUrl,
                                  label: srv.name,
                                  inviteCode: srv.inviteCode,
                                ),
                                child: Container(
                                  padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 11),
                                  decoration: BoxDecoration(
                                    color: palette.bgSurface,
                                    borderRadius: BorderRadius.circular(12),
                                    border: Border.all(color: palette.border),
                                  ),
                                  child: Row(
                                    children: [
                                      Icon(Icons.dns_rounded, size: 18, color: palette.accentSecondary),
                                      const SizedBox(width: 12),
                                      Expanded(
                                        child: Column(
                                          crossAxisAlignment: CrossAxisAlignment.start,
                                          children: [
                                            Text(srv.name, style: const TextStyle(fontWeight: FontWeight.w600, fontSize: 13.5)),
                                            Text(srv.baseUrl,
                                                maxLines: 1,
                                                overflow: TextOverflow.ellipsis,
                                                style: TextStyle(color: palette.textMuted, fontSize: 12)),
                                          ],
                                        ),
                                      ),
                                      IconButton(
                                        icon: Icon(Icons.close, size: 16, color: palette.textMuted),
                                        onPressed: () => widget.controller.removeSavedServer(srv.id),
                                      ),
                                    ],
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
          ],
        ),
      ),
    );
  }
}
