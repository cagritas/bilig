import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../l10n/strings.dart';
import '../models/bilig_models.dart';
import '../state/app_controller.dart';
import '../theme/bilig_themes.dart';
import '../widgets/bilig_logo.dart';
import '../widgets/markdown_body.dart';

class ChatSidebarContent extends StatefulWidget {
  final AppController controller;
  final VoidCallback? onCloseDrawer;
  final VoidCallback onOpenSettings;

  const ChatSidebarContent({
    super.key,
    required this.controller,
    this.onCloseDrawer,
    required this.onOpenSettings,
  });

  @override
  State<ChatSidebarContent> createState() => _ChatSidebarContentState();
}

class _ChatSidebarContentState extends State<ChatSidebarContent> {
  final TextEditingController _searchCtrl = TextEditingController();

  @override
  void dispose() {
    _searchCtrl.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final s = BiligStrings.of(widget.controller.lang);
    final palette = Theme.of(context).extension<BiligPalette>()!;
    final q = _searchCtrl.text.trim().toLowerCase();
    final filtered = q.isEmpty
        ? widget.controller.sessions
        : widget.controller.sessions.where((sess) => sess.title.toLowerCase().contains(q)).toList();
    final user = widget.controller.currentUser;

    return Container(
      width: 260,
      color: palette.bgSurface,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Padding(
            padding: const EdgeInsets.fromLTRB(16, 14, 10, 10),
            child: Row(
              children: [
                const BiligLogo(size: 24),
                const SizedBox(width: 10),
                const Text(
                  'BILIG',
                  style: TextStyle(fontSize: 15, fontWeight: FontWeight.w800, letterSpacing: 1.6),
                ),
                const Spacer(),
                IconButton(
                  tooltip: s.newChat,
                  onPressed: () {
                    widget.controller.createNewChat();
                    widget.onCloseDrawer?.call();
                  },
                  icon: Icon(Icons.edit_square, size: 18, color: palette.textMuted),
                ),
              ],
            ),
          ),
          Padding(
            padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 2),
            child: TextField(
              controller: _searchCtrl,
              onChanged: (_) => setState(() {}),
              style: const TextStyle(fontSize: 13),
              decoration: InputDecoration(
                hintText: s.searchChats,
                isDense: true,
                contentPadding: const EdgeInsets.symmetric(horizontal: 10, vertical: 9),
                prefixIcon: Icon(Icons.search_rounded, size: 17, color: palette.textMuted),
              ),
            ),
          ),
          const SizedBox(height: 8),
          Expanded(
            child: ListView.builder(
              padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
              itemCount: filtered.length,
              itemBuilder: (_, idx) {
                final sess = filtered[idx];
                final selected = sess.id == widget.controller.activeSessionId;
                return Container(
                  margin: const EdgeInsets.only(bottom: 2),
                  decoration: BoxDecoration(
                    color: selected ? palette.bgCard : Colors.transparent,
                    borderRadius: BorderRadius.circular(10),
                    border: selected ? Border.all(color: palette.border) : null,
                  ),
                  child: InkWell(
                    borderRadius: BorderRadius.circular(10),
                    onTap: () {
                      widget.controller.selectSession(sess.id);
                      widget.onCloseDrawer?.call();
                    },
                    child: Padding(
                      padding: const EdgeInsets.fromLTRB(10, 8, 4, 8),
                      child: Row(
                        children: [
                          Expanded(
                            child: Text(
                              sess.title,
                              maxLines: 1,
                              overflow: TextOverflow.ellipsis,
                              style: TextStyle(
                                fontSize: 13,
                                fontWeight: selected ? FontWeight.w600 : FontWeight.w400,
                                color: selected ? palette.textPrimary : palette.textMuted,
                              ),
                            ),
                          ),
                          InkWell(
                            borderRadius: BorderRadius.circular(6),
                            onTap: () => widget.controller.deleteChatSession(sess.id),
                            child: Padding(
                              padding: const EdgeInsets.all(4),
                              child: Icon(
                                Icons.close_rounded,
                                size: 14,
                                color: palette.textMuted.withValues(alpha: selected ? 0.85 : 0.45),
                              ),
                            ),
                          ),
                        ],
                      ),
                    ),
                  ),
                );
              },
            ),
          ),
          Container(
            padding: const EdgeInsets.fromLTRB(12, 10, 10, 12),
            decoration: BoxDecoration(
              border: Border(top: BorderSide(color: palette.border)),
            ),
            child: InkWell(
              borderRadius: BorderRadius.circular(10),
              onTap: widget.onOpenSettings,
              child: Padding(
                padding: const EdgeInsets.symmetric(horizontal: 4, vertical: 4),
                child: Row(
                  children: [
                    CircleAvatar(
                      radius: 15,
                      backgroundColor: palette.accent.withValues(alpha: 0.18),
                      child: Text(
                        user?.initials ?? 'U',
                        style: TextStyle(fontSize: 11, fontWeight: FontWeight.w700, color: palette.accent),
                      ),
                    ),
                    const SizedBox(width: 10),
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            user?.displayName ?? 'Operator',
                            maxLines: 1,
                            overflow: TextOverflow.ellipsis,
                            style: const TextStyle(fontSize: 13, fontWeight: FontWeight.w600),
                          ),
                          Text(
                            widget.controller.activeServer?.name ?? '',
                            maxLines: 1,
                            overflow: TextOverflow.ellipsis,
                            style: TextStyle(fontSize: 11, color: palette.textMuted),
                          ),
                        ],
                      ),
                    ),
                    Icon(Icons.more_horiz_rounded, size: 18, color: palette.textMuted),
                  ],
                ),
              ),
            ),
          ),
        ],
      ),
    );
  }
}

class ChatScreen extends StatefulWidget {
  final AppController controller;
  const ChatScreen({super.key, required this.controller});

  @override
  State<ChatScreen> createState() => _ChatScreenState();
}

class _ChatScreenState extends State<ChatScreen> {
  final TextEditingController _msgCtrl = TextEditingController();
  final ScrollController _scrollCtrl = ScrollController();

  @override
  void dispose() {
    _msgCtrl.dispose();
    _scrollCtrl.dispose();
    super.dispose();
  }

  void _sendText(String text) {
    final trimmed = text.trim();
    if (trimmed.isEmpty) return;
    _msgCtrl.clear();
    widget.controller.sendMessage(trimmed);
    Future.delayed(const Duration(milliseconds: 80), () {
      if (_scrollCtrl.hasClients) {
        _scrollCtrl.animateTo(
          _scrollCtrl.position.maxScrollExtent + 180,
          duration: const Duration(milliseconds: 220),
          curve: Curves.easeOut,
        );
      }
    });
  }

  @override
  Widget build(BuildContext context) {
    final s = BiligStrings.of(widget.controller.lang);
    final palette = Theme.of(context).extension<BiligPalette>()!;
    final messages = widget.controller.activeMessages;

    return CallbackShortcuts(
      bindings: {
        const SingleActivator(LogicalKeyboardKey.keyN, meta: true): widget.controller.createNewChat,
      },
      child: Column(
        children: [
          if (widget.controller.isDemo)
            Container(
              width: double.infinity,
              padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 6),
              decoration: BoxDecoration(
                color: palette.accent.withValues(alpha: 0.1),
                border: Border(bottom: BorderSide(color: palette.border)),
              ),
              child: Text(
                s.demoBanner,
                textAlign: TextAlign.center,
                style: TextStyle(fontSize: 12, color: palette.accent, fontWeight: FontWeight.w500),
              ),
            ),
          Expanded(
            child: messages.isEmpty
                ? _EmptyHero(
                    strings: s,
                    palette: palette,
                    onPickPrompt: _sendText,
                  )
                : ListView.builder(
                    controller: _scrollCtrl,
                    padding: const EdgeInsets.fromLTRB(20, 20, 20, 12),
                    itemCount: messages.length,
                    itemBuilder: (_, idx) => Center(
                      child: ConstrainedBox(
                        constraints: const BoxConstraints(maxWidth: 760),
                        child: _MessageTurnView(
                          message: messages[idx],
                          strings: s,
                          palette: palette,
                        ),
                      ),
                    ),
                  ),
          ),
          // Centered floating capsule composer
          Padding(
            padding: const EdgeInsets.fromLTRB(16, 4, 16, 16),
            child: Center(
              child: ConstrainedBox(
                constraints: const BoxConstraints(maxWidth: 760),
                child: Container(
                  padding: const EdgeInsets.fromLTRB(14, 10, 10, 10),
                  decoration: BoxDecoration(
                    color: palette.bgCard,
                    borderRadius: BorderRadius.circular(18),
                    border: Border.all(color: palette.border),
                  ),
                  child: Column(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      Focus(
                        onKeyEvent: (_, event) {
                          if (event is KeyDownEvent &&
                              event.logicalKey == LogicalKeyboardKey.enter &&
                              !HardwareKeyboard.instance.isShiftPressed) {
                            _sendText(_msgCtrl.text);
                            return KeyEventResult.handled;
                          }
                          return KeyEventResult.ignored;
                        },
                        child: TextField(
                          controller: _msgCtrl,
                          minLines: 1,
                          maxLines: 6,
                          style: TextStyle(fontSize: 14.5, color: palette.textPrimary),
                          decoration: InputDecoration(
                            hintText: s.composerHint,
                            filled: false,
                            isDense: true,
                            contentPadding: const EdgeInsets.symmetric(horizontal: 4, vertical: 6),
                            border: InputBorder.none,
                            enabledBorder: InputBorder.none,
                            focusedBorder: InputBorder.none,
                          ),
                        ),
                      ),
                      const SizedBox(height: 8),
                      Row(
                        children: [
                          Expanded(
                            child: SingleChildScrollView(
                              scrollDirection: Axis.horizontal,
                              child: Row(
                                children: [
                                  _ComposerModePill(
                                    label: s.modeAuto,
                                    icon: Icons.auto_awesome_rounded,
                                    selected: widget.controller.chatMode == 'auto',
                                    palette: palette,
                                    onTap: () => widget.controller.setChatMode('auto'),
                                  ),
                                  const SizedBox(width: 6),
                                  _ComposerModePill(
                                    label: s.modeFast,
                                    icon: Icons.bolt_rounded,
                                    selected: widget.controller.chatMode == 'fast',
                                    palette: palette,
                                    onTap: () => widget.controller.setChatMode('fast'),
                                  ),
                                  const SizedBox(width: 6),
                                  _ComposerModePill(
                                    label: s.modeDeep,
                                    icon: Icons.travel_explore_rounded,
                                    selected: widget.controller.chatMode == 'deep_research',
                                    palette: palette,
                                    onTap: () => widget.controller.setChatMode('deep_research'),
                                  ),
                                ],
                              ),
                            ),
                          ),
                          const SizedBox(width: 8),
                          Material(
                            color: palette.accent,
                            borderRadius: BorderRadius.circular(12),
                            child: InkWell(
                              borderRadius: BorderRadius.circular(12),
                              onTap: () => _sendText(_msgCtrl.text),
                              child: const Padding(
                                padding: EdgeInsets.all(9),
                                child: Icon(Icons.arrow_upward_rounded, size: 18, color: Colors.white),
                              ),
                            ),
                          ),
                        ],
                      ),
                    ],
                  ),
                ),
              ),
            ),
          ),
        ],
      ),
    );
  }
}

class _EmptyHero extends StatelessWidget {
  final BiligStrings strings;
  final BiligPalette palette;
  final void Function(String prompt) onPickPrompt;

  const _EmptyHero({
    required this.strings,
    required this.palette,
    required this.onPickPrompt,
  });

  @override
  Widget build(BuildContext context) {
    return Center(
      child: SingleChildScrollView(
        padding: const EdgeInsets.all(24),
        child: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 700),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              const BiligLogo(size: 48),
              const SizedBox(height: 16),
              Text(
                strings.emptyChatTitle,
                textAlign: TextAlign.center,
                style: const TextStyle(fontSize: 22, fontWeight: FontWeight.w700, letterSpacing: -0.3),
              ),
              const SizedBox(height: 8),
              Text(
                strings.emptyChatSub,
                textAlign: TextAlign.center,
                style: TextStyle(color: palette.textMuted, fontSize: 13.5),
              ),
              const SizedBox(height: 28),
              Wrap(
                spacing: 10,
                runSpacing: 10,
                alignment: WrapAlignment.center,
                children: strings.starterPrompts.map((item) {
                  return SizedBox(
                    width: 330,
                    child: InkWell(
                      borderRadius: BorderRadius.circular(14),
                      onTap: () => onPickPrompt(item.$2),
                      child: Container(
                        padding: const EdgeInsets.all(14),
                        decoration: BoxDecoration(
                          color: palette.bgSurface,
                          borderRadius: BorderRadius.circular(14),
                          border: Border.all(color: palette.border),
                        ),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              item.$1,
                              style: TextStyle(fontSize: 12, fontWeight: FontWeight.w700, color: palette.accentSecondary),
                            ),
                            const SizedBox(height: 4),
                            Text(
                              item.$2,
                              maxLines: 2,
                              overflow: TextOverflow.ellipsis,
                              style: TextStyle(fontSize: 12.5, color: palette.textMuted, height: 1.35),
                            ),
                          ],
                        ),
                      ),
                    ),
                  );
                }).toList(),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _ComposerModePill extends StatelessWidget {
  final String label;
  final IconData icon;
  final bool selected;
  final BiligPalette palette;
  final VoidCallback onTap;

  const _ComposerModePill({
    required this.label,
    required this.icon,
    required this.selected,
    required this.palette,
    required this.onTap,
  });

  @override
  Widget build(BuildContext context) {
    return InkWell(
      borderRadius: BorderRadius.circular(10),
      onTap: onTap,
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
        decoration: BoxDecoration(
          color: selected ? palette.accent.withValues(alpha: 0.14) : Colors.transparent,
          borderRadius: BorderRadius.circular(10),
          border: Border.all(color: selected ? palette.accent.withValues(alpha: 0.65) : palette.border),
        ),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(icon, size: 13.5, color: selected ? palette.accent : palette.textMuted),
            const SizedBox(width: 5),
            Text(
              label,
              style: TextStyle(
                fontSize: 12,
                fontWeight: selected ? FontWeight.w600 : FontWeight.w500,
                color: selected ? palette.textPrimary : palette.textMuted,
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _MessageTurnView extends StatefulWidget {
  final ChatMessage message;
  final BiligStrings strings;
  final BiligPalette palette;

  const _MessageTurnView({
    required this.message,
    required this.strings,
    required this.palette,
  });

  @override
  State<_MessageTurnView> createState() => _MessageTurnViewState();
}

class _MessageTurnViewState extends State<_MessageTurnView> {
  bool _copied = false;

  @override
  Widget build(BuildContext context) {
    final m = widget.message;
    final p = widget.palette;
    final s = widget.strings;

    if (m.role == 'user') {
      return Padding(
        padding: const EdgeInsets.only(bottom: 22),
        child: Align(
          alignment: Alignment.centerRight,
          child: Container(
            constraints: const BoxConstraints(maxWidth: 580),
            padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 11),
            decoration: BoxDecoration(
              color: p.userBubble,
              borderRadius: BorderRadius.circular(18),
              border: Border.all(color: p.border),
            ),
            child: SelectableText(
              m.content,
              style: TextStyle(fontSize: 14.5, color: p.textPrimary, height: 1.45),
            ),
          ),
        ),
      );
    }

    return Padding(
      padding: const EdgeInsets.only(bottom: 26),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              const BiligLogo(size: 20),
              const SizedBox(width: 8),
              Text('BILIG', style: TextStyle(fontWeight: FontWeight.w700, fontSize: 13, color: p.textPrimary)),
              if (m.gear != null || (m.modelUsed != null && m.modelUsed!.startsWith('gemini:'))) ...[
                const SizedBox(width: 8),
                Container(
                  padding: const EdgeInsets.symmetric(horizontal: 7, vertical: 2),
                  decoration: BoxDecoration(
                    color: p.bgCard,
                    borderRadius: BorderRadius.circular(6),
                    border: Border.all(color: p.border),
                  ),
                  child: Text(
                    (m.modelUsed != null && m.modelUsed!.startsWith('gemini:'))
                        ? 'Gemini Flash'
                        : (m.gear == 2 ? '30B Pro' : '1.7B Fast'),
                    style: TextStyle(fontSize: 10.5, fontWeight: FontWeight.w600, color: p.accentSecondary),
                  ),
                ),
              ],
              if (m.ttftMs != null) ...[
                const SizedBox(width: 8),
                Text('${m.ttftMs} ms', style: TextStyle(fontSize: 11, color: p.textMuted)),
              ],
              if (m.isStreaming) ...[
                const SizedBox(width: 10),
                SizedBox(
                  width: 12,
                  height: 12,
                  child: CircularProgressIndicator(strokeWidth: 1.8, color: p.accent),
                ),
                if (m.activeStatus != null) ...[
                  const SizedBox(width: 6),
                  Flexible(
                    child: Text(
                      m.activeStatus!,
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                      style: TextStyle(fontSize: 11.5, color: p.textMuted),
                    ),
                  ),
                ],
              ],
            ],
          ),
          if (m.thoughtSteps.isNotEmpty) ...[
            const SizedBox(height: 6),
            Theme(
              data: Theme.of(context).copyWith(dividerColor: Colors.transparent),
              child: ExpansionTile(
                tilePadding: EdgeInsets.zero,
                dense: true,
                visualDensity: VisualDensity.compact,
                title: Text(
                  '${s.thinkingTrace} (${m.thoughtSteps.length})',
                  style: TextStyle(fontSize: 12, color: p.textMuted, fontWeight: FontWeight.w500),
                ),
                children: m.thoughtSteps
                    .map((t) => Align(
                          alignment: Alignment.centerLeft,
                          child: Padding(
                            padding: const EdgeInsets.only(bottom: 4, left: 4),
                            child: Text(
                              '• $t',
                              style: TextStyle(fontSize: 11.5, color: p.textMuted, fontFamily: 'monospace'),
                            ),
                          ),
                        ))
                    .toList(),
              ),
            ),
          ],
          const SizedBox(height: 8),
          if (m.content.isEmpty && m.isStreaming)
            Text('...', style: TextStyle(color: p.textMuted, fontSize: 15))
          else
            Padding(
              padding: const EdgeInsets.only(left: 2),
              child: BiligMarkdownBody(data: m.content),
            ),
          if (m.sources.isNotEmpty) ...[
            const SizedBox(height: 10),
            Wrap(
              spacing: 6,
              runSpacing: 6,
              children: m.sources
                  .map((src) => Container(
                        padding: const EdgeInsets.symmetric(horizontal: 9, vertical: 4),
                        decoration: BoxDecoration(
                          color: p.bgCard,
                          borderRadius: BorderRadius.circular(8),
                          border: Border.all(color: p.border),
                        ),
                        child: Text(src.title, style: TextStyle(fontSize: 11, color: p.accentSecondary)),
                      ))
                  .toList(),
            ),
          ],
          if (!m.isStreaming && m.content.isNotEmpty) ...[
            const SizedBox(height: 8),
            InkWell(
              borderRadius: BorderRadius.circular(6),
              onTap: () async {
                await Clipboard.setData(ClipboardData(text: m.content));
                if (!mounted) return;
                setState(() => _copied = true);
                Future.delayed(const Duration(seconds: 2), () {
                  if (mounted) setState(() => _copied = false);
                });
              },
              child: Padding(
                padding: const EdgeInsets.symmetric(horizontal: 4, vertical: 3),
                child: Row(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    Icon(_copied ? Icons.check_rounded : Icons.copy_rounded, size: 13.5, color: p.textMuted),
                    const SizedBox(width: 4),
                    Text(_copied ? s.copied : s.copy, style: TextStyle(fontSize: 11.5, color: p.textMuted)),
                  ],
                ),
              ),
            ),
          ],
        ],
      ),
    );
  }
}
