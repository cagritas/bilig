import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../l10n/strings.dart';
import '../models/bilig_models.dart';
import '../state/app_controller.dart';
import '../theme/bilig_themes.dart';
import '../widgets/markdown_body.dart';

class ChatScreen extends StatefulWidget {
  final AppController controller;
  final bool wideLayout;
  const ChatScreen({super.key, required this.controller, required this.wideLayout});

  @override
  State<ChatScreen> createState() => _ChatScreenState();
}

class _ChatScreenState extends State<ChatScreen> {
  final TextEditingController _msgCtrl = TextEditingController();
  final TextEditingController _searchCtrl = TextEditingController();
  final ScrollController _scrollCtrl = ScrollController();

  @override
  void dispose() {
    _msgCtrl.dispose();
    _searchCtrl.dispose();
    _scrollCtrl.dispose();
    super.dispose();
  }

  void _submitMessage() {
    final txt = _msgCtrl.text.trim();
    if (txt.isEmpty) return;
    _msgCtrl.clear();
    widget.controller.sendMessage(txt);
    Future.delayed(const Duration(milliseconds: 60), () {
      if (_scrollCtrl.hasClients) {
        _scrollCtrl.animateTo(
          _scrollCtrl.position.maxScrollExtent + 160,
          duration: const Duration(milliseconds: 220),
          curve: Curves.easeOut,
        );
      }
    });
  }

  Widget _buildSidebar(BiligStrings s, BiligPalette palette, {bool closeOnPick = false}) {
    final q = _searchCtrl.text.trim().toLowerCase();
    final filtered = q.isEmpty
        ? widget.controller.sessions
        : widget.controller.sessions.where((sess) => sess.title.toLowerCase().contains(q)).toList();

    return Container(
      width: 272,
      decoration: BoxDecoration(
        color: palette.bgSurface,
        border: Border(right: BorderSide(color: palette.border)),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Padding(
            padding: const EdgeInsets.fromLTRB(12, 12, 12, 8),
            child: FilledButton.icon(
              onPressed: () {
                widget.controller.createNewChat();
                if (closeOnPick) Navigator.of(context).pop();
              },
              icon: const Icon(Icons.add_rounded),
              label: Text(s.newChat),
            ),
          ),
          Padding(
            padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 4),
            child: TextField(
              controller: _searchCtrl,
              onChanged: (_) => setState(() {}),
              decoration: InputDecoration(
                hintText: s.searchChats,
                isDense: true,
                prefixIcon: const Icon(Icons.search, size: 18),
              ),
            ),
          ),
          const SizedBox(height: 6),
          Expanded(
            child: ListView.builder(
              itemCount: filtered.length,
              itemBuilder: (_, idx) {
                final sess = filtered[idx];
                final selected = sess.id == widget.controller.activeSessionId;
                return Padding(
                  padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 2),
                  child: ListTile(
                    dense: true,
                    selected: selected,
                    selectedTileColor: palette.accent.withValues(alpha: 0.14),
                    shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(10)),
                    title: Text(
                      sess.title,
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                      style: TextStyle(
                        fontWeight: selected ? FontWeight.w700 : FontWeight.w500,
                        fontSize: 13,
                      ),
                    ),
                    trailing: IconButton(
                      icon: const Icon(Icons.close, size: 15),
                      onPressed: () => widget.controller.deleteChatSession(sess.id),
                    ),
                    onTap: () {
                      widget.controller.selectSession(sess.id);
                      if (closeOnPick) Navigator.of(context).pop();
                    },
                  ),
                );
              },
            ),
          ),
        ],
      ),
    );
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
      child: Row(
        children: [
          if (widget.wideLayout) _buildSidebar(s, palette),
          Expanded(
            child: Column(
              children: [
                if (widget.controller.isDemo)
                  Container(
                    width: double.infinity,
                    padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 6),
                    color: palette.accent.withValues(alpha: 0.15),
                    child: Text(
                      s.demoBanner,
                      textAlign: TextAlign.center,
                      style: TextStyle(fontSize: 12, color: palette.accent, fontWeight: FontWeight.w600),
                    ),
                  ),
                // Mode bar & mobile Drawer opener
                Padding(
                  padding: const EdgeInsets.fromLTRB(12, 8, 12, 4),
                  child: Row(
                    children: [
                      if (!widget.wideLayout)
                        Builder(
                          builder: (bCtx) => IconButton(
                            icon: const Icon(Icons.menu_rounded),
                            tooltip: s.newChat,
                            onPressed: () => Scaffold.of(bCtx).openDrawer(),
                          ),
                        ),
                      Expanded(
                        child: SingleChildScrollView(
                          scrollDirection: Axis.horizontal,
                          child: Row(
                            children: [
                              _ModeChip(
                                label: s.modeAuto,
                                selected: widget.controller.chatMode == 'auto',
                                onTap: () => setState(() => widget.controller.chatMode = 'auto'),
                              ),
                              const SizedBox(width: 6),
                              _ModeChip(
                                label: s.modeFast,
                                selected: widget.controller.chatMode == 'fast',
                                onTap: () => setState(() => widget.controller.chatMode = 'fast'),
                              ),
                              const SizedBox(width: 6),
                              _ModeChip(
                                label: s.modeDeep,
                                selected: widget.controller.chatMode == 'deep',
                                onTap: () => setState(() => widget.controller.chatMode = 'deep'),
                              ),
                            ],
                          ),
                        ),
                      ),
                      if (!widget.wideLayout)
                        IconButton(
                          icon: const Icon(Icons.edit_square),
                          tooltip: s.newChat,
                          onPressed: widget.controller.createNewChat,
                        ),
                    ],
                  ),
                ),
                Expanded(
                  child: messages.isEmpty
                      ? Center(
                          child: Padding(
                            padding: const EdgeInsets.all(28),
                            child: Column(
                              mainAxisSize: MainAxisSize.min,
                              children: [
                                Container(
                                  width: 56,
                                  height: 56,
                                  decoration: BoxDecoration(
                                    shape: BoxShape.circle,
                                    gradient: RadialGradient(colors: [Colors.white, palette.accent]),
                                  ),
                                ),
                                const SizedBox(height: 14),
                                Text(
                                  s.emptyChatTitle,
                                  style: const TextStyle(fontSize: 18, fontWeight: FontWeight.w800),
                                ),
                                const SizedBox(height: 6),
                                Text(
                                  s.emptyChatSub,
                                  textAlign: TextAlign.center,
                                  style: TextStyle(color: palette.textMuted, fontSize: 13),
                                ),
                              ],
                            ),
                          ),
                        )
                      : ListView.builder(
                          controller: _scrollCtrl,
                          padding: const EdgeInsets.fromLTRB(16, 8, 16, 16),
                          itemCount: messages.length,
                          itemBuilder: (_, idx) => _MessageBubble(
                            message: messages[idx],
                            strings: s,
                            palette: palette,
                          ),
                        ),
                ),
                // Composer
                Container(
                  padding: const EdgeInsets.fromLTRB(14, 8, 14, 14),
                  decoration: BoxDecoration(
                    color: palette.bgSurface,
                    border: Border(top: BorderSide(color: palette.border)),
                  ),
                  child: Row(
                    crossAxisAlignment: CrossAxisAlignment.end,
                    children: [
                      Expanded(
                        child: TextField(
                          controller: _msgCtrl,
                          minLines: 1,
                          maxLines: 5,
                          textInputAction: TextInputAction.send,
                          onSubmitted: (_) => _submitMessage(),
                          decoration: InputDecoration(
                            hintText: s.composerHint,
                            contentPadding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
                          ),
                        ),
                      ),
                      const SizedBox(width: 8),
                      IconButton.filled(
                        onPressed: _submitMessage,
                        icon: const Icon(Icons.arrow_upward_rounded),
                      ),
                    ],
                  ),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

class _ModeChip extends StatelessWidget {
  final String label;
  final bool selected;
  final VoidCallback onTap;
  const _ModeChip({required this.label, required this.selected, required this.onTap});

  @override
  Widget build(BuildContext context) {
    return ChoiceChip(
      label: Text(label, style: const TextStyle(fontSize: 12)),
      selected: selected,
      onSelected: (_) => onTap(),
      visualDensity: VisualDensity.compact,
    );
  }
}

class _MessageBubble extends StatelessWidget {
  final ChatMessage message;
  final BiligStrings strings;
  final BiligPalette palette;
  const _MessageBubble({
    required this.message,
    required this.strings,
    required this.palette,
  });

  @override
  Widget build(BuildContext context) {
    final isUser = message.role == 'user';
    if (isUser) {
      return Align(
        alignment: Alignment.centerRight,
        child: Container(
          constraints: const BoxConstraints(maxWidth: 640),
          margin: const EdgeInsets.only(bottom: 14, left: 48),
          padding: const EdgeInsets.symmetric(horizontal: 15, vertical: 11),
          decoration: BoxDecoration(
            color: palette.accent.withValues(alpha: 0.18),
            borderRadius: BorderRadius.circular(16),
            border: Border.all(color: palette.accent.withValues(alpha: 0.45)),
          ),
          child: SelectableText(message.content, style: const TextStyle(fontSize: 15)),
        ),
      );
    }

    return Container(
      margin: const EdgeInsets.only(bottom: 18, right: 20),
      padding: const EdgeInsets.all(14),
      decoration: BoxDecoration(
        color: palette.bgCard,
        borderRadius: BorderRadius.circular(16),
        border: Border.all(color: palette.border),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Text('BİLİĞ', style: TextStyle(fontWeight: FontWeight.w800, fontSize: 12, color: palette.accent)),
              const SizedBox(width: 8),
              if (message.gear != null)
                Container(
                  padding: const EdgeInsets.symmetric(horizontal: 7, vertical: 2),
                  decoration: BoxDecoration(
                    color: palette.accentSecondary.withValues(alpha: 0.14),
                    borderRadius: BorderRadius.circular(999),
                  ),
                  child: Text(
                    message.gear == 2 ? 'Vites 2 · 30B' : 'Vites 1 · 1.7B',
                    style: TextStyle(fontSize: 10, fontWeight: FontWeight.w700, color: palette.accentSecondary),
                  ),
                ),
              if (message.ttftMs != null) ...[
                const SizedBox(width: 8),
                Text('${message.ttftMs} ms', style: TextStyle(fontSize: 11, color: palette.textMuted)),
              ],
              if (message.isStreaming) ...[
                const Spacer(),
                const SizedBox(width: 12, height: 12, child: CircularProgressIndicator(strokeWidth: 2)),
              ],
            ],
          ),
          if (message.thoughtSteps.isNotEmpty) ...[
            const SizedBox(height: 6),
            Theme(
              data: Theme.of(context).copyWith(dividerColor: Colors.transparent),
              child: ExpansionTile(
                tilePadding: EdgeInsets.zero,
                dense: true,
                title: Text(
                  '${strings.thinkingTrace} (${message.thoughtSteps.length})',
                  style: TextStyle(fontSize: 12, color: palette.textMuted, fontWeight: FontWeight.w600),
                ),
                children: message.thoughtSteps
                    .map((t) => Align(
                          alignment: Alignment.centerLeft,
                          child: Padding(
                            padding: const EdgeInsets.only(bottom: 4),
                            child: Text(
                              '• ${t.step}: ${t.detail}',
                              style: TextStyle(fontSize: 11, color: palette.textMuted, fontFamily: 'monospace'),
                            ),
                          ),
                        ))
                    .toList(),
              ),
            ),
          ],
          const SizedBox(height: 6),
          if (message.content.isEmpty && message.isStreaming)
            Text('...', style: TextStyle(color: palette.textMuted))
          else
            BiligMarkdownBody(data: message.content),
          if (message.sources.isNotEmpty) ...[
            const SizedBox(height: 10),
            Wrap(
              spacing: 6,
              runSpacing: 6,
              children: message.sources
                  .map((src) => Chip(
                        label: Text(src.title, style: const TextStyle(fontSize: 11)),
                        visualDensity: VisualDensity.compact,
                      ))
                  .toList(),
            ),
          ],
        ],
      ),
    );
  }
}
