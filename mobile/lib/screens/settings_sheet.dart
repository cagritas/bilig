import 'package:flutter/material.dart';

import '../l10n/strings.dart';
import '../state/app_controller.dart';
import '../theme/bilig_themes.dart';

Future<void> showSettingsSheet(BuildContext context, AppController controller) {
  return showModalBottomSheet<void>(
    context: context,
    isScrollControlled: true,
    showDragHandle: true,
    constraints: const BoxConstraints(maxWidth: 540),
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
      padding: EdgeInsets.fromLTRB(24, 4, 24, 28 + MediaQuery.of(context).viewInsets.bottom),
      child: SingleChildScrollView(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Row(
              children: [
                CircleAvatar(
                  radius: 20,
                  backgroundColor: palette.accent.withValues(alpha: 0.16),
                  child: Text(
                    user?.initials ?? 'U',
                    style: TextStyle(color: palette.accent, fontWeight: FontWeight.w700, fontSize: 14),
                  ),
                ),
                const SizedBox(width: 12),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        user?.displayName ?? 'Operator',
                        style: const TextStyle(fontSize: 16, fontWeight: FontWeight.w700),
                      ),
                      Text(
                        '@${user?.username ?? 'guest'} · ${user?.role.toUpperCase() ?? 'USER'}',
                        style: TextStyle(color: palette.textMuted, fontSize: 12),
                      ),
                    ],
                  ),
                ),
              ],
            ),
            if (srv != null) ...[
              const SizedBox(height: 10),
              Container(
                padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
                decoration: BoxDecoration(
                  color: palette.bgCard,
                  borderRadius: BorderRadius.circular(10),
                  border: Border.all(color: palette.border),
                ),
                child: Row(
                  children: [
                    Icon(Icons.link_rounded, size: 15, color: palette.accentSecondary),
                    const SizedBox(width: 8),
                    Expanded(
                      child: Text(
                        srv.baseUrl,
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                        style: TextStyle(color: palette.textMuted, fontSize: 12),
                      ),
                    ),
                  ],
                ),
              ),
            ],
            const SizedBox(height: 20),
            Text(s.languageLabel, style: TextStyle(color: palette.textMuted, fontSize: 12, fontWeight: FontWeight.w600)),
            const SizedBox(height: 8),
            Row(
              children: [
                _LangOption(
                  label: 'Türkçe',
                  selected: widget.controller.lang == 'tr',
                  palette: palette,
                  onTap: () {
                    widget.controller.updatePreferences(newLang: 'tr');
                    setState(() {});
                  },
                ),
                const SizedBox(width: 8),
                _LangOption(
                  label: 'English',
                  selected: widget.controller.lang == 'en',
                  palette: palette,
                  onTap: () {
                    widget.controller.updatePreferences(newLang: 'en');
                    setState(() {});
                  },
                ),
              ],
            ),
            const SizedBox(height: 18),
            Text(s.themeLabel, style: TextStyle(color: palette.textMuted, fontSize: 12, fontWeight: FontWeight.w600)),
            const SizedBox(height: 8),
            Wrap(
              spacing: 8,
              runSpacing: 8,
              children: BiligThemes.allIds.map((id) {
                final selected = widget.controller.themeId == id;
                final swatch = BiligThemes.swatchFor(id);
                return InkWell(
                  borderRadius: BorderRadius.circular(10),
                  onTap: () {
                    widget.controller.updatePreferences(newTheme: id);
                    setState(() {});
                  },
                  child: Container(
                    padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
                    decoration: BoxDecoration(
                      color: selected ? swatch.withValues(alpha: 0.14) : palette.bgCard,
                      borderRadius: BorderRadius.circular(10),
                      border: Border.all(color: selected ? swatch : palette.border),
                    ),
                    child: Row(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        Container(
                          width: 10,
                          height: 10,
                          decoration: BoxDecoration(
                            shape: BoxShape.circle,
                            color: id == 'clean-light' ? Colors.white : swatch,
                            border: id == 'clean-light' ? Border.all(color: swatch, width: 2) : null,
                          ),
                        ),
                        const SizedBox(width: 8),
                        Text(
                          BiligThemes.labelFor(id),
                          style: TextStyle(
                            fontSize: 12.5,
                            fontWeight: selected ? FontWeight.w600 : FontWeight.w500,
                            color: selected ? palette.textPrimary : palette.textMuted,
                          ),
                        ),
                      ],
                    ),
                  ),
                );
              }).toList(),
            ),
            if (_statusMsg != null) ...[
              const SizedBox(height: 12),
              Text(_statusMsg!, style: TextStyle(color: Theme.of(context).colorScheme.error, fontSize: 13)),
            ],
            const SizedBox(height: 22),
            Row(
              children: [
                Expanded(
                  child: OutlinedButton.icon(
                    onPressed: () {
                      Navigator.of(context).pop();
                      widget.controller.switchServerFlow();
                    },
                    icon: const Icon(Icons.dns_outlined, size: 17),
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
                    icon: const Icon(Icons.logout_rounded, size: 17),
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
                icon: const Icon(Icons.delete_forever_outlined, size: 18),
                label: Text(s.deleteAccount),
              ),
            ],
          ],
        ),
      ),
    );
  }
}

class _LangOption extends StatelessWidget {
  final String label;
  final bool selected;
  final BiligPalette palette;
  final VoidCallback onTap;

  const _LangOption({
    required this.label,
    required this.selected,
    required this.palette,
    required this.onTap,
  });

  @override
  Widget build(BuildContext context) {
    return Expanded(
      child: InkWell(
        borderRadius: BorderRadius.circular(10),
        onTap: onTap,
        child: Container(
          padding: const EdgeInsets.symmetric(vertical: 10),
          decoration: BoxDecoration(
            color: selected ? palette.accent.withValues(alpha: 0.14) : palette.bgCard,
            borderRadius: BorderRadius.circular(10),
            border: Border.all(color: selected ? palette.accent : palette.border),
          ),
          child: Text(
            label,
            textAlign: TextAlign.center,
            style: TextStyle(
              fontSize: 13,
              fontWeight: selected ? FontWeight.w600 : FontWeight.w500,
              color: selected ? palette.textPrimary : palette.textMuted,
            ),
          ),
        ),
      ),
    );
  }
}
