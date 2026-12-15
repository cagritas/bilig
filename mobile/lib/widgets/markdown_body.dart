import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../theme/bilig_themes.dart';

class BiligMarkdownBody extends StatelessWidget {
  final String data;
  final TextStyle? baseStyle;

  const BiligMarkdownBody({super.key, required this.data, this.baseStyle});

  @override
  Widget build(BuildContext context) {
    final palette = Theme.of(context).extension<BiligPalette>()!;
    final style = baseStyle ??
        TextStyle(
          color: palette.textPrimary,
          fontSize: 15,
          height: 1.5,
        );

    final blocks = _parseBlocks(data);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: blocks.map((b) {
        if (b.isCode) {
          return _CodeBlockCard(lang: b.lang, code: b.text, palette: palette);
        }
        return Padding(
          padding: const EdgeInsets.only(bottom: 6),
          child: _buildTextBlock(b.text, style, palette),
        );
      }).toList(),
    );
  }

  Widget _buildTextBlock(String block, TextStyle base, BiligPalette palette) {
    final lines = block.split('\n');
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: lines.map((line) {
        final trimmed = line.trimLeft();
        if (trimmed.startsWith('### ')) {
          return Padding(
            padding: const EdgeInsets.only(top: 6, bottom: 3),
            child: _richLine(trimmed.substring(4), base.copyWith(fontSize: 16, fontWeight: FontWeight.w700), palette),
          );
        }
        if (trimmed.startsWith('## ')) {
          return Padding(
            padding: const EdgeInsets.only(top: 8, bottom: 4),
            child: _richLine(trimmed.substring(3), base.copyWith(fontSize: 18, fontWeight: FontWeight.w800), palette),
          );
        }
        if (trimmed.startsWith('# ')) {
          return Padding(
            padding: const EdgeInsets.only(top: 8, bottom: 4),
            child: _richLine(trimmed.substring(2), base.copyWith(fontSize: 20, fontWeight: FontWeight.w800), palette),
          );
        }
        if (trimmed.startsWith('> ')) {
          return Container(
            margin: const EdgeInsets.symmetric(vertical: 4),
            padding: const EdgeInsets.fromLTRB(12, 6, 8, 6),
            decoration: BoxDecoration(
              border: Border(left: BorderSide(color: palette.accent, width: 3)),
              color: palette.bgSurface.withValues(alpha: 0.4),
            ),
            child: _richLine(trimmed.substring(2), base.copyWith(color: palette.textMuted), palette),
          );
        }
        if (trimmed.startsWith('- ') || trimmed.startsWith('* ')) {
          return Padding(
            padding: const EdgeInsets.only(left: 8, bottom: 3),
            child: Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text('•  ', style: base.copyWith(color: palette.accent, fontWeight: FontWeight.bold)),
                Expanded(child: _richLine(trimmed.substring(2), base, palette)),
              ],
            ),
          );
        }
        if (trimmed.isEmpty) return const SizedBox(height: 6);
        return _richLine(line, base, palette);
      }).toList(),
    );
  }

  Widget _richLine(String line, TextStyle base, BiligPalette palette) {
    final spans = <InlineSpan>[];
    final regex = RegExp(r'(\*\*[^*]+\*\*|`[^`]+`)');
    var cursor = 0;
    for (final m in regex.allMatches(line)) {
      if (m.start > cursor) {
        spans.add(TextSpan(text: line.substring(cursor, m.start)));
      }
      final token = m.group(0)!;
      if (token.startsWith('**') && token.endsWith('**') && token.length >= 4) {
        spans.add(TextSpan(
          text: token.substring(2, token.length - 2),
          style: base.copyWith(fontWeight: FontWeight.w700),
        ));
      } else if (token.startsWith('`') && token.endsWith('`') && token.length >= 2) {
        spans.add(TextSpan(
          text: token.substring(1, token.length - 1),
          style: base.copyWith(
            fontFamily: 'monospace',
            fontSize: (base.fontSize ?? 15) - 1,
            color: palette.accentSecondary,
            backgroundColor: palette.bgCanvas,
          ),
        ));
      }
      cursor = m.end;
    }
    if (cursor < line.length) {
      spans.add(TextSpan(text: line.substring(cursor)));
    }
    return SelectableText.rich(TextSpan(style: base, children: spans));
  }

  List<_MdBlock> _parseBlocks(String raw) {
    final blocks = <_MdBlock>[];
    final lines = raw.split('\n');
    final buf = StringBuffer();
    var inCode = false;
    var codeLang = '';

    void flushText() {
      final s = buf.toString().trimRight();
      if (s.isNotEmpty) blocks.add(_MdBlock(isCode: false, text: s));
      buf.clear();
    }

    for (final line in lines) {
      if (line.trimLeft().startsWith('```')) {
        if (!inCode) {
          flushText();
          inCode = true;
          codeLang = line.trimLeft().substring(3).trim();
        } else {
          blocks.add(_MdBlock(isCode: true, lang: codeLang, text: buf.toString().trimRight()));
          buf.clear();
          inCode = false;
          codeLang = '';
        }
      } else {
        buf.writeln(line);
      }
    }
    final tail = buf.toString().trimRight();
    if (tail.isNotEmpty) {
      blocks.add(_MdBlock(isCode: inCode, lang: codeLang, text: tail));
    }
    return blocks;
  }
}

class _MdBlock {
  final bool isCode;
  final String lang;
  final String text;
  const _MdBlock({required this.isCode, this.lang = '', required this.text});
}

class _CodeBlockCard extends StatefulWidget {
  final String lang;
  final String code;
  final BiligPalette palette;
  const _CodeBlockCard({required this.lang, required this.code, required this.palette});

  @override
  State<_CodeBlockCard> createState() => _CodeBlockCardState();
}

class _CodeBlockCardState extends State<_CodeBlockCard> {
  bool _copied = false;

  @override
  Widget build(BuildContext context) {
    return Container(
      margin: const EdgeInsets.symmetric(vertical: 8),
      decoration: BoxDecoration(
        color: const Color(0xFF04060C),
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: widget.palette.border),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Container(
            padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 6),
            decoration: BoxDecoration(
              color: Colors.white.withValues(alpha: 0.04),
              borderRadius: const BorderRadius.vertical(top: Radius.circular(12)),
            ),
            child: Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                Text(
                  widget.lang.isEmpty ? 'code' : widget.lang,
                  style: TextStyle(fontSize: 11, color: widget.palette.textMuted, fontFamily: 'monospace'),
                ),
                InkWell(
                  onTap: () async {
                    await Clipboard.setData(ClipboardData(text: widget.code));
                    if (!mounted) return;
                    setState(() => _copied = true);
                    Future.delayed(const Duration(seconds: 2), () {
                      if (mounted) setState(() => _copied = false);
                    });
                  },
                  child: Padding(
                    padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
                    child: Text(
                      _copied ? '✓ Copied' : 'Copy',
                      style: TextStyle(fontSize: 11, color: widget.palette.accentSecondary, fontWeight: FontWeight.w600),
                    ),
                  ),
                ),
              ],
            ),
          ),
          SingleChildScrollView(
            scrollDirection: Axis.horizontal,
            padding: const EdgeInsets.all(12),
            child: SelectableText(
              widget.code,
              style: const TextStyle(
                fontFamily: 'monospace',
                fontSize: 13,
                color: Color(0xFFE2E8F0),
                height: 1.5,
              ),
            ),
          ),
        ],
      ),
    );
  }
}
