import 'package:flutter/material.dart';

import '../l10n/strings.dart';
import '../state/app_controller.dart';
import '../theme/bilig_themes.dart';

Future<void> showSettingsSheet(BuildContext context, AppController controller) {
  return showModalBottomSheet<void>(
    context: context,
    isScrollControlled: true,
    showDragHandle: true,
    builder: (ctx) => _SettingsSheetBody(controller: controller),
  );
}

class _SettingsSheetBody extends StatefulWidget {
  final AppController controller;
  const _SettingsSheetBody({required this.controller});

  @override
  State<_SettingsSheetBody> createState() => _SettingsSheetBodyState();
}

class _SettingsSheetBodyState extends State<_SettingsSheetBody> {
  String? _statusMsg;

  @override
  Widget build(BuildContext context) {
    final s = BiligStrings.of(widget.controller.lang);
    final palette = Theme.of(context).extension<BiligPalette>()!;
    final user = widget.controller.currentUser;
    final srv = widget.controller.activeServer;

    return Padding(
      padding: EdgeInsets.fromLTRB(20, 4, 20, 24 + MediaQuery.of(context).viewInsets.bottom),
      child: SingleChildScrollView(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Text(s.settingsTitle, style: const TextStyle(fontSize: 19, fontWeight: FontWeight.w800)),
            const SizedBox(height: 6),
            Text(
              '${user?.displayName ?? 'Operator'} (@${user?.username ?? 'guest'}) · ${user?.role.toUpperCase() ?? 'USER'}',
              style: TextStyle(color: palette.textMuted, fontSize: 13),
            ),
            if (srv != null)
              Text(srv.baseUrl, style: TextStyle(color: palette.accentSecondary, fontSize: 12)),
            const SizedBox(height: 18),
            Text(s.languageLabel, style: const TextStyle(fontWeight: FontWeight.w600)),
            const SizedBox(height: 8),
            SegmentedButton<String>(
              segments: const [
                ButtonSegment(value: 'tr', label: Text('Türkçe')),
                ButtonSegment(value: 'en', label: Text('English')),
              ],
              selected: {widget.controller.lang},
              onSelectionChanged: (sel) {
                widget.controller.updatePreferences(newLang: sel.first);
                setState(() {});
              },
            ),
            const SizedBox(height: 16),
            Text(s.themeLabel, style: const TextStyle(fontWeight: FontWeight.w600)),
            const SizedBox(height: 8),
            Wrap(
              spacing: 8,
              runSpacing: 8,
              children: BiligThemes.allIds.map((id) {
                final selected = widget.controller.themeId == id;
                return ChoiceChip(
                  label: Text(BiligThemes.labelFor(id)),
                  selected: selected,
                  onSelected: (_) {
                    widget.controller.updatePreferences(newTheme: id);
                    setState(() {});
                  },
                );
              }).toList(),
            ),
            if (_statusMsg != null) ...[
              const SizedBox(height: 12),
              Text(_statusMsg!, style: TextStyle(color: Theme.of(context).colorScheme.error, fontSize: 13)),
            ],
            const SizedBox(height: 20),
            Row(
              children: [
                Expanded(
                  child: OutlinedButton.icon(
                    onPressed: () {
                      Navigator.of(context).pop();
                      widget.controller.switchServerFlow();
                    },
                    icon: const Icon(Icons.dns_outlined),
                    label: Text(s.switchServer),
                  ),
                ),
                const SizedBox(width: 10),
                Expanded(
                  child: OutlinedButton.icon(
                    onPressed: () {
                      Navigator.of(context).pop();
                      widget.controller.signOut();
                    },
                    icon: const Icon(Icons.logout),
                    label: Text(s.logout),
                  ),
                ),
              ],
            ),
            if (!widget.controller.isDemo) ...[
              const SizedBox(height: 10),
              TextButton.icon(
                style: TextButton.styleFrom(foregroundColor: Theme.of(context).colorScheme.error),
                onPressed: () async {
                  final ok = await showDialog<bool>(
                    context: context,
                    builder: (dCtx) => AlertDialog(
                      title: Text(s.deleteAccount),
                      content: Text(s.deleteAccountConfirm),
                      actions: [
                        TextButton(onPressed: () => Navigator.pop(dCtx, false), child: Text(s.cancel)),
                        FilledButton(
                          style: FilledButton.styleFrom(backgroundColor: Theme.of(dCtx).colorScheme.error),
                          onPressed: () => Navigator.pop(dCtx, true),
                          child: Text(s.confirm),
                        ),
                      ],
                    ),
                  );
                  if (ok == true) {
                    final err = await widget.controller.deleteOwnAccount();
                    if (!context.mounted) return;
                    if (err != null) {
                      setState(() => _statusMsg = err);
                    } else {
                      Navigator.of(context).pop();
                    }
                  }
                },
                icon: const Icon(Icons.delete_forever_outlined),
                label: Text(s.deleteAccount),
              ),
            ],
          ],
        ),
      ),
    );
  }
}
