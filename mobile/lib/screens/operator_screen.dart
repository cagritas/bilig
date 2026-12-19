import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../l10n/strings.dart';
import '../models/bilig_models.dart';
import '../state/app_controller.dart';
import '../theme/bilig_themes.dart';

class OperatorScreen extends StatefulWidget {
  final AppController controller;
  const OperatorScreen({super.key, required this.controller});

  @override
  State<OperatorScreen> createState() => _OperatorScreenState();
}

class _OperatorScreenState extends State<OperatorScreen> {
  bool _copiedInvite = false;
  final TextEditingController _geminiKeyCtrl = TextEditingController();
  bool _geminiBusy = false;
  String? _geminiStatus;

  @override
  void dispose() {
    _geminiKeyCtrl.dispose();
    super.dispose();
  }

  Future<void> _openConsultDialog(SpecialistAgent agent, BiligStrings s, BiligPalette palette) async {
    final ctrl = TextEditingController();
    String? reply;
    var sending = false;

    await showDialog<void>(
      context: context,
      builder: (ctx) => StatefulBuilder(
        builder: (ctx, setModalState) => AlertDialog(
          title: Row(
            children: [
              Text(agent.callsign, style: TextStyle(color: palette.accent, fontWeight: FontWeight.w800)),
              const SizedBox(width: 8),
              Flexible(
                child: Text(agent.title, style: const TextStyle(fontSize: 15, fontWeight: FontWeight.w600)),
              ),
            ],
          ),
          content: SizedBox(
            width: 460,
            child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                Text(agent.specialty, style: TextStyle(fontSize: 12.5, color: palette.textMuted)),
                const SizedBox(height: 14),
                TextField(
                  controller: ctrl,
                  minLines: 2,
                  maxLines: 5,
                  decoration: InputDecoration(hintText: s.consultHint),
                ),
                if (reply != null) ...[
                  const SizedBox(height: 14),
                  Container(
                    constraints: const BoxConstraints(maxHeight: 240),
                    padding: const EdgeInsets.all(12),
                    decoration: BoxDecoration(
                      color: palette.bgCanvas,
                      borderRadius: BorderRadius.circular(12),
                      border: Border.all(color: palette.border),
                    ),
                    child: SingleChildScrollView(
                      child: SelectableText(reply!, style: const TextStyle(fontSize: 13.5, height: 1.45)),
                    ),
                  ),
                ],
              ],
            ),
          ),
          actions: [
            TextButton(onPressed: () => Navigator.pop(ctx), child: Text(s.cancel)),
            FilledButton(
              onPressed: sending
                  ? null
                  : () async {
                      if (ctrl.text.trim().isEmpty) return;
                      setModalState(() => sending = true);
                      try {
                        final out = await widget.controller.consultAgent(agent.id, ctrl.text.trim());
                        if (ctx.mounted) setModalState(() => reply = out);
                      } catch (e) {
                        if (ctx.mounted) setModalState(() => reply = e.toString());
                      } finally {
                        if (ctx.mounted) setModalState(() => sending = false);
                      }
                    },
              child: sending
                  ? const SizedBox(width: 14, height: 14, child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white))
                  : Text(s.confirm),
            ),
          ],
        ),
      ),
    );
    ctrl.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final s = BiligStrings.of(widget.controller.lang);
    final palette = Theme.of(context).extension<BiligPalette>()!;
    final tel = (widget.controller.health['telemetry'] as Map<String, dynamic>?) ?? const {};
    final inviteKey = (widget.controller.inviteInfo['invite_key'] ?? '').toString();
    final pairingUri = (widget.controller.inviteInfo['pairing_uri'] ?? '').toString();

    return RefreshIndicator(
      onRefresh: widget.controller.refreshOperatorData,
      child: Center(
        child: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 960),
          child: ListView(
            padding: const EdgeInsets.fromLTRB(20, 20, 20, 32),
            children: [
              Text(s.telemetryTitle, style: TextStyle(fontSize: 13, fontWeight: FontWeight.w700, color: palette.textMuted)),
              const SizedBox(height: 10),
              Wrap(
                spacing: 12,
                runSpacing: 12,
                children: [
                  _MetricCard(label: 'CPU Load', value: '${tel['cpu_pct'] ?? '--'}%', icon: Icons.memory_rounded, palette: palette),
                  _MetricCard(label: 'Core Temp', value: '${tel['temp_c'] ?? '--'}°C', icon: Icons.thermostat_rounded, palette: palette),
                  _MetricCard(
                    label: 'Memory',
                    value: tel['mem_used_gb'] != null ? '${tel['mem_used_gb']} / ${tel['mem_total_gb'] ?? '--'} GB' : '--',
                    icon: Icons.storage_rounded,
                    palette: palette,
                  ),
                  _MetricCard(
                    label: 'Synapse',
                    value: widget.controller.wsConnected ? 'Live WSS' : (widget.controller.isDemo ? 'Demo' : 'REST'),
                    icon: Icons.sensors_rounded,
                    palette: palette,
                  ),
                ],
              ),
              const SizedBox(height: 24),
              Text(
                widget.controller.lang == 'en'
                    ? 'Gemini AI Studio (User Priority Engine)'
                    : 'Gemini AI Studio (User Öncelik Motoru)',
                style: TextStyle(fontSize: 13, fontWeight: FontWeight.w700, color: palette.textMuted),
              ),
              const SizedBox(height: 10),
              Container(
                padding: const EdgeInsets.all(16),
                decoration: BoxDecoration(
                  color: palette.bgSurface,
                  borderRadius: BorderRadius.circular(14),
                  border: Border.all(color: palette.border),
                ),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    Row(
                      mainAxisAlignment: MainAxisAlignment.spaceBetween,
                      children: [
                        Expanded(
                          child: Text(
                            widget.controller.geminiAdminInfo['configured'] == true
                                ? 'Aktif: ${widget.controller.geminiAdminInfo['masked_key']} (${widget.controller.geminiAdminInfo['gemini_api_model'] ?? 'gemini-4-hydrogen'})'
                                : (widget.controller.lang == 'en'
                                    ? 'No API key set — users fallback to local Qwen3'
                                    : 'Anahtar girilmedi — tüm sohbetler yerel Qwen3 ile çalışıyor'),
                            style: TextStyle(
                              fontSize: 12.5,
                              fontWeight: FontWeight.w600,
                              color: widget.controller.geminiAdminInfo['configured'] == true
                                  ? const Color(0xFF10B981)
                                  : palette.textMuted,
                            ),
                          ),
                        ),
                        const SizedBox(width: 8),
                        Switch(
                          value: widget.controller.geminiAdminInfo['prioritize_gemini_for_users'] != false,
                          onChanged: widget.controller.isDemo || _geminiBusy
                              ? null
                              : (val) async {
                                  await widget.controller.saveGeminiConfig(prioritizeUsers: val);
                                },
                        ),
                      ],
                    ),
                    const SizedBox(height: 10),
                    Row(
                      children: [
                        Expanded(
                          child: TextField(
                            controller: _geminiKeyCtrl,
                            obscureText: true,
                            autocorrect: false,
                            decoration: InputDecoration(
                              isDense: true,
                              hintText: 'Google AI Studio API Key (aistudio.google.com)',
                              prefixIcon: Icon(Icons.auto_awesome_rounded, size: 17, color: palette.accentSecondary),
                            ),
                          ),
                        ),
                        const SizedBox(width: 8),
                        FilledButton(
                          onPressed: _geminiBusy || widget.controller.isDemo
                              ? null
                              : () async {
                                  setState(() {
                                    _geminiBusy = true;
                                    _geminiStatus = null;
                                  });
                                  try {
                                    final typedKey = _geminiKeyCtrl.text.trim();
                                    await widget.controller.saveGeminiConfig(
                                      apiKey: typedKey.isNotEmpty ? typedKey : null,
                                      prioritizeUsers: true,
                                    );
                                    final ping = await widget.controller.testGeminiConfig(
                                      apiKey: typedKey.isNotEmpty ? typedKey : null,
                                    );
                                    _geminiKeyCtrl.clear();
                                    if (mounted) {
                                      setState(() => _geminiStatus =
                                          'Bağlantı başarılı (${ping['model']}, ${ping['latency_ms']} ms)');
                                    }
                                  } catch (e) {
                                    if (mounted) setState(() => _geminiStatus = e.toString());
                                  } finally {
                                    if (mounted) setState(() => _geminiBusy = false);
                                  }
                                },
                          child: _geminiBusy
                              ? const SizedBox(
                                  width: 15,
                                  height: 15,
                                  child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white),
                                )
                              : Text(widget.controller.lang == 'en' ? 'Save & Test' : 'Kaydet & Test Et'),
                        ),
                      ],
                    ),
                    if (_geminiStatus != null) ...[
                      const SizedBox(height: 8),
                      Text(
                        _geminiStatus!,
                        style: TextStyle(fontSize: 12, color: palette.accentSecondary),
                      ),
                    ],
                  ],
                ),
              ),
              const SizedBox(height: 24),
              Text(s.inviteCardTitle, style: TextStyle(fontSize: 13, fontWeight: FontWeight.w700, color: palette.textMuted)),
              const SizedBox(height: 10),
              Container(
                padding: const EdgeInsets.all(16),
                decoration: BoxDecoration(
                  color: palette.bgSurface,
                  borderRadius: BorderRadius.circular(14),
                  border: Border.all(color: palette.border),
                ),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    Row(
                      children: [
                        Icon(Icons.vpn_key_outlined, size: 17, color: palette.accentSecondary),
                        const SizedBox(width: 8),
                        Expanded(
                          child: SelectableText(
                            inviteKey.isEmpty ? 'blg-***' : inviteKey,
                            style: TextStyle(
                              fontFamily: 'monospace',
                              fontSize: 14,
                              color: palette.textPrimary,
                              fontWeight: FontWeight.w700,
                            ),
                          ),
                        ),
                      ],
                    ),
                    if (pairingUri.isNotEmpty) ...[
                      const SizedBox(height: 6),
                      Text(
                        pairingUri,
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                        style: TextStyle(fontSize: 11.5, color: palette.textMuted),
                      ),
                    ],
                    const SizedBox(height: 12),
                    Wrap(
                      spacing: 8,
                      runSpacing: 8,
                      children: [
                        OutlinedButton.icon(
                          onPressed: inviteKey.isEmpty
                              ? null
                              : () async {
                                  await Clipboard.setData(
                                    ClipboardData(text: pairingUri.isNotEmpty ? pairingUri : inviteKey),
                                  );
                                  setState(() => _copiedInvite = true);
                                  Future.delayed(const Duration(seconds: 2), () {
                                    if (mounted) setState(() => _copiedInvite = false);
                                  });
                                },
                          icon: const Icon(Icons.copy_rounded, size: 15),
                          label: Text(_copiedInvite ? s.copied : s.copy),
                        ),
                        if (!widget.controller.isDemo)
                          OutlinedButton.icon(
                            onPressed: widget.controller.rotateInviteKey,
                            icon: const Icon(Icons.refresh_rounded, size: 15),
                            label: Text(s.rotateKey),
                          ),
                      ],
                    ),
                  ],
                ),
              ),
              const SizedBox(height: 24),
              Text(s.specialistsTitle, style: TextStyle(fontSize: 13, fontWeight: FontWeight.w700, color: palette.textMuted)),
              const SizedBox(height: 10),
              Wrap(
                spacing: 12,
                runSpacing: 12,
                children: widget.controller.agents.map((ag) {
                  return SizedBox(
                    width: 222,
                    child: InkWell(
                      borderRadius: BorderRadius.circular(14),
                      onTap: () => _openConsultDialog(ag, s, palette),
                      child: Container(
                        padding: const EdgeInsets.all(15),
                        decoration: BoxDecoration(
                          color: palette.bgSurface,
                          borderRadius: BorderRadius.circular(14),
                          border: Border.all(color: palette.border),
                        ),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Row(
                              mainAxisAlignment: MainAxisAlignment.spaceBetween,
                              children: [
                                Text(
                                  ag.callsign,
                                  style: TextStyle(color: palette.accent, fontWeight: FontWeight.w800, fontSize: 13.5, letterSpacing: 0.6),
                                ),
                                Container(
                                  width: 8,
                                  height: 8,
                                  decoration: BoxDecoration(
                                    shape: BoxShape.circle,
                                    color: ag.status == 'active' ? const Color(0xFF10B981) : palette.textMuted.withValues(alpha: 0.45),
                                  ),
                                ),
                              ],
                            ),
                            const SizedBox(height: 6),
                            Text(ag.title, style: const TextStyle(fontWeight: FontWeight.w600, fontSize: 13.5)),
                            const SizedBox(height: 4),
                            Text(
                              ag.currentTask ?? ag.specialty,
                              maxLines: 2,
                              overflow: TextOverflow.ellipsis,
                              style: TextStyle(fontSize: 12, color: palette.textMuted, height: 1.35),
                            ),
                          ],
                        ),
                      ),
                    ),
                  );
                }).toList(),
              ),
              if (widget.controller.missions.isNotEmpty) ...[
                const SizedBox(height: 24),
                Text(s.missionsTitle, style: TextStyle(fontSize: 13, fontWeight: FontWeight.w700, color: palette.textMuted)),
                const SizedBox(height: 10),
                ...widget.controller.missions.map((m) => Container(
                      margin: const EdgeInsets.only(bottom: 10),
                      padding: const EdgeInsets.all(16),
                      decoration: BoxDecoration(
                        color: palette.bgSurface,
                        borderRadius: BorderRadius.circular(14),
                        border: Border.all(color: palette.border),
                      ),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            '${m.projectSlug} · ${m.stage.toUpperCase()}',
                            style: TextStyle(fontSize: 11, color: palette.accentSecondary, fontWeight: FontWeight.w700),
                          ),
                          const SizedBox(height: 4),
                          Text(m.goal, style: const TextStyle(fontWeight: FontWeight.w600, fontSize: 14)),
                          if (m.reviewScore != null)
                            Padding(
                              padding: const EdgeInsets.only(top: 4),
                              child: Text('KALKAN Score: ${m.reviewScore}/100',
                                  style: TextStyle(fontSize: 12, color: palette.textMuted)),
                            ),
                          if (m.isAwaitingCeo) ...[
                            const SizedBox(height: 12),
                            Row(
                              children: [
                                FilledButton.icon(
                                  onPressed: () => widget.controller.decideMission(m.id, true),
                                  icon: const Icon(Icons.check_rounded, size: 16),
                                  label: Text(s.approve),
                                ),
                                const SizedBox(width: 8),
                                OutlinedButton.icon(
                                  onPressed: () => widget.controller.decideMission(m.id, false),
                                  icon: const Icon(Icons.close_rounded, size: 16),
                                  label: Text(s.reject),
                                ),
                              ],
                            ),
                          ],
                        ],
                      ),
                    )),
              ],
              if (widget.controller.usersAnalytics.isNotEmpty) ...[
                const SizedBox(height: 24),
                Text(s.usersTitle, style: TextStyle(fontSize: 13, fontWeight: FontWeight.w700, color: palette.textMuted)),
                const SizedBox(height: 10),
                ...widget.controller.usersAnalytics.map((u) => Container(
                      margin: const EdgeInsets.only(bottom: 8),
                      decoration: BoxDecoration(
                        color: palette.bgSurface,
                        borderRadius: BorderRadius.circular(14),
                        border: Border.all(color: palette.border),
                      ),
                      child: ListTile(
                        leading: CircleAvatar(
                          backgroundColor: palette.accent.withValues(alpha: 0.16),
                          child: Text(
                            u.username.isNotEmpty ? u.username[0].toUpperCase() : '?',
                            style: TextStyle(color: palette.accent, fontWeight: FontWeight.w700),
                          ),
                        ),
                        title: Text('${u.displayName} (@${u.username})', style: const TextStyle(fontWeight: FontWeight.w600, fontSize: 14)),
                        subtitle: Text(
                          '${u.role.toUpperCase()} · ${u.sessionCount} sessions · ${u.turnCount} turns',
                          style: TextStyle(color: palette.textMuted, fontSize: 12),
                        ),
                      ),
                    )),
              ],
            ],
          ),
        ),
      ),
    );
  }
}

class _MetricCard extends StatelessWidget {
  final String label;
  final String value;
  final IconData icon;
  final BiligPalette palette;
  const _MetricCard({
    required this.label,
    required this.value,
    required this.icon,
    required this.palette,
  });

  @override
  Widget build(BuildContext context) {
    return Container(
      width: 222,
      padding: const EdgeInsets.all(14),
      decoration: BoxDecoration(
        color: palette.bgSurface,
        borderRadius: BorderRadius.circular(14),
        border: Border.all(color: palette.border),
      ),
      child: Row(
        children: [
          Container(
            padding: const EdgeInsets.all(9),
            decoration: BoxDecoration(
              color: palette.bgCard,
              borderRadius: BorderRadius.circular(10),
            ),
            child: Icon(icon, size: 18, color: palette.accentSecondary),
          ),
          const SizedBox(width: 12),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(label, style: TextStyle(fontSize: 11.5, color: palette.textMuted)),
                const SizedBox(height: 2),
                Text(value, style: const TextStyle(fontSize: 15, fontWeight: FontWeight.w700)),
              ],
            ),
          ),
        ],
      ),
    );
  }
}
