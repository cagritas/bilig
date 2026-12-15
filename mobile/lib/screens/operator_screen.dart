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

  Future<void> _openConsultDialog(SpecialistAgent agent, BiligStrings s) async {
    final ctrl = TextEditingController();
    String? reply;
    var sending = false;

    await showDialog<void>(
      context: context,
      builder: (ctx) => StatefulBuilder(
        builder: (ctx, setModalState) => AlertDialog(
          title: Text('${agent.callsign} — ${agent.title}'),
          content: SizedBox(
            width: 420,
            child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                Text(agent.specialty, style: const TextStyle(fontSize: 12, color: Colors.grey)),
                const SizedBox(height: 12),
                TextField(
                  controller: ctrl,
                  minLines: 2,
                  maxLines: 4,
                  decoration: InputDecoration(hintText: s.consultHint),
                ),
                if (reply != null) ...[
                  const SizedBox(height: 12),
                  Container(
                    padding: const EdgeInsets.all(10),
                    decoration: BoxDecoration(
                      color: Colors.black26,
                      borderRadius: BorderRadius.circular(10),
                    ),
                    child: SelectableText(reply!, style: const TextStyle(fontSize: 13)),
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
                  ? const SizedBox(width: 14, height: 14, child: CircularProgressIndicator(strokeWidth: 2))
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
      child: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          Text(s.telemetryTitle, style: const TextStyle(fontSize: 15, fontWeight: FontWeight.w800)),
          const SizedBox(height: 8),
          Wrap(
            spacing: 10,
            runSpacing: 10,
            children: [
              _MetricChip(label: 'CPU', value: '${tel['cpu_pct'] ?? '--'}%', palette: palette),
              _MetricChip(label: 'Temp', value: '${tel['temp_c'] ?? '--'}°C', palette: palette),
              _MetricChip(
                label: 'RAM',
                value: tel['mem_used_gb'] != null ? '${tel['mem_used_gb']}/${tel['mem_total_gb'] ?? '--'} GB' : '--',
                palette: palette,
              ),
              _MetricChip(
                label: 'Synapse',
                value: widget.controller.wsConnected ? 'LIVE' : (widget.controller.isDemo ? 'DEMO' : 'HTTP'),
                palette: palette,
              ),
            ],
          ),
          const SizedBox(height: 20),
          Text(s.inviteCardTitle, style: const TextStyle(fontSize: 15, fontWeight: FontWeight.w800)),
          const SizedBox(height: 8),
          Card(
            child: Padding(
              padding: const EdgeInsets.all(14),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  SelectableText(
                    inviteKey.isEmpty ? 'blg-***' : inviteKey,
                    style: TextStyle(fontFamily: 'monospace', color: palette.accentSecondary, fontWeight: FontWeight.w700),
                  ),
                  if (pairingUri.isNotEmpty) ...[
                    const SizedBox(height: 4),
                    Text(
                      pairingUri,
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                      style: TextStyle(fontSize: 11, color: palette.textMuted),
                    ),
                  ],
                  const SizedBox(height: 10),
                  Row(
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
                        icon: const Icon(Icons.copy, size: 16),
                        label: Text(_copiedInvite ? s.copied : s.copy),
                      ),
                      const SizedBox(width: 8),
                      if (!widget.controller.isDemo)
                        OutlinedButton.icon(
                          onPressed: widget.controller.rotateInviteKey,
                          icon: const Icon(Icons.refresh, size: 16),
                          label: Text(s.rotateKey),
                        ),
                    ],
                  ),
                ],
              ),
            ),
          ),
          const SizedBox(height: 20),
          Text(s.specialistsTitle, style: const TextStyle(fontSize: 15, fontWeight: FontWeight.w800)),
          const SizedBox(height: 8),
          Wrap(
            spacing: 10,
            runSpacing: 10,
            children: widget.controller.agents.map((ag) {
              return SizedBox(
                width: 210,
                child: Card(
                  child: InkWell(
                    borderRadius: BorderRadius.circular(16),
                    onTap: () => _openConsultDialog(ag, s),
                    child: Padding(
                      padding: const EdgeInsets.all(14),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Row(
                            mainAxisAlignment: MainAxisAlignment.spaceBetween,
                            children: [
                              Text(
                                ag.callsign,
                                style: TextStyle(color: palette.accent, fontWeight: FontWeight.w800),
                              ),
                              Container(
                                width: 8,
                                height: 8,
                                decoration: BoxDecoration(
                                  shape: BoxShape.circle,
                                  color: ag.status == 'active' ? Colors.greenAccent : palette.textMuted,
                                ),
                              ),
                            ],
                          ),
                          const SizedBox(height: 4),
                          Text(ag.title, style: const TextStyle(fontWeight: FontWeight.w600, fontSize: 13)),
                          const SizedBox(height: 4),
                          Text(
                            ag.currentTask ?? ag.specialty,
                            maxLines: 2,
                            overflow: TextOverflow.ellipsis,
                            style: TextStyle(fontSize: 11, color: palette.textMuted),
                          ),
                        ],
                      ),
                    ),
                  ),
                ),
              );
            }).toList(),
          ),
          if (widget.controller.missions.isNotEmpty) ...[
            const SizedBox(height: 20),
            Text(s.missionsTitle, style: const TextStyle(fontSize: 15, fontWeight: FontWeight.w800)),
            const SizedBox(height: 8),
            ...widget.controller.missions.map((m) => Card(
                  child: Padding(
                    padding: const EdgeInsets.all(14),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text('${m.projectSlug} · ${m.stage.toUpperCase()}',
                            style: TextStyle(fontSize: 11, color: palette.accentSecondary, fontWeight: FontWeight.w700)),
                        const SizedBox(height: 4),
                        Text(m.goal, style: const TextStyle(fontWeight: FontWeight.w600)),
                        if (m.reviewScore != null)
                          Text('KALKAN Score: ${m.reviewScore}/100',
                              style: TextStyle(fontSize: 12, color: palette.textMuted)),
                        if (m.isAwaitingCeo) ...[
                          const SizedBox(height: 10),
                          Row(
                            children: [
                              FilledButton.icon(
                                onPressed: () => widget.controller.decideMission(m.id, true),
                                icon: const Icon(Icons.check, size: 16),
                                label: Text(s.approve),
                              ),
                              const SizedBox(width: 8),
                              OutlinedButton.icon(
                                onPressed: () => widget.controller.decideMission(m.id, false),
                                icon: const Icon(Icons.close, size: 16),
                                label: Text(s.reject),
                              ),
                            ],
                          ),
                        ],
                      ],
                    ),
                  ),
                )),
          ],
          if (widget.controller.usersAnalytics.isNotEmpty) ...[
            const SizedBox(height: 20),
            Text(s.usersTitle, style: const TextStyle(fontSize: 15, fontWeight: FontWeight.w800)),
            const SizedBox(height: 8),
            ...widget.controller.usersAnalytics.map((u) => Card(
                  child: ListTile(
                    leading: CircleAvatar(
                      backgroundColor: palette.accent.withValues(alpha: 0.2),
                      child: Text(u.username.isNotEmpty ? u.username[0].toUpperCase() : '?'),
                    ),
                    title: Text('${u.displayName} (@${u.username})'),
                    subtitle: Text('${u.role.toUpperCase()} · ${u.sessionCount} sessions · ${u.turnCount} turns'),
                  ),
                )),
          ],
        ],
      ),
    );
  }
}

class _MetricChip extends StatelessWidget {
  final String label;
  final String value;
  final BiligPalette palette;
  const _MetricChip({required this.label, required this.value, required this.palette});

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
      decoration: BoxDecoration(
        color: palette.bgCard,
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: palette.border),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(label, style: TextStyle(fontSize: 11, color: palette.textMuted)),
          Text(value, style: const TextStyle(fontSize: 15, fontWeight: FontWeight.w800)),
        ],
      ),
    );
  }
}
