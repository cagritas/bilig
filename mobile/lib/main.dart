import 'package:flutter/material.dart';

import 'l10n/strings.dart';
import 'screens/auth_screen.dart';
import 'screens/chat_screen.dart';
import 'screens/operator_screen.dart';
import 'screens/server_connect_screen.dart';
import 'screens/settings_sheet.dart';
import 'state/app_controller.dart';
import 'theme/bilig_themes.dart';

void main() {
  WidgetsFlutterBinding.ensureInitialized();
  final controller = AppController()..bootstrap();
  runApp(BiligApp(controller: controller));
}

class BiligApp extends StatefulWidget {
  final AppController controller;
  const BiligApp({super.key, required this.controller});

  @override
  State<BiligApp> createState() => _BiligAppState();
}

class _BiligAppState extends State<BiligApp> {
  int _tabIndex = 0;

  @override
  void initState() {
    super.initState();
    widget.controller.addListener(_onStateChanged);
  }

  @override
  void dispose() {
    widget.controller.removeListener(_onStateChanged);
    super.dispose();
  }

  void _onStateChanged() {
    if (mounted) setState(() {});
  }

  @override
  Widget build(BuildContext context) {
    final c = widget.controller;
    final theme = BiligThemes.build(c.themeId);

    return MaterialApp(
      title: 'BILIG',
      debugShowCheckedModeBanner: false,
      theme: theme,
      home: switch (c.stage) {
        AppStage.loading => const Scaffold(
            body: Center(child: CircularProgressIndicator()),
          ),
        AppStage.serverConnect => ServerConnectScreen(controller: c),
        AppStage.auth => AuthScreen(controller: c),
        AppStage.home => _buildHomeScaffold(c),
      },
    );
  }

  Widget _buildHomeScaffold(AppController c) {
    final s = BiligStrings.of(c.lang);
    final wide = MediaQuery.of(context).size.width >= 820;
    final hasOperator = c.isAdmin;
    final activeIdx = hasOperator ? _tabIndex.clamp(0, 1) : 0;

    return Scaffold(
      appBar: AppBar(
        backgroundColor: Theme.of(context).colorScheme.surface,
        title: Row(
          children: [
            const Text('BİLİĞ', style: TextStyle(fontWeight: FontWeight.w800, letterSpacing: 1.8)),
            const SizedBox(width: 10),
            Flexible(
              child: Text(
                c.activeServer?.name ?? '',
                overflow: TextOverflow.ellipsis,
                style: TextStyle(
                  fontSize: 12,
                  color: Theme.of(context).extension<BiligPalette>()?.textMuted,
                ),
              ),
            ),
          ],
        ),
        actions: [
          if (hasOperator)
            Padding(
              padding: const EdgeInsets.only(right: 6),
              child: SegmentedButton<int>(
                segments: [
                  ButtonSegment(value: 0, label: Text(s.chatTab)),
                  ButtonSegment(value: 1, label: Text(s.operatorTab)),
                ],
                selected: {activeIdx},
                onSelectionChanged: (sel) {
                  setState(() => _tabIndex = sel.first);
                  if (sel.first == 1) c.refreshOperatorData();
                },
              ),
            ),
          Builder(
            builder: (btnCtx) => IconButton(
              icon: const Icon(Icons.tune_rounded),
              tooltip: s.settingsTitle,
              onPressed: () => showSettingsSheet(btnCtx, c),
            ),
          ),
        ],
      ),
      drawer: (!wide && activeIdx == 0)
          ? Drawer(
              child: SafeArea(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    Padding(
                      padding: const EdgeInsets.fromLTRB(16, 12, 12, 8),
                      child: FilledButton.icon(
                        onPressed: () {
                          c.createNewChat();
                          Navigator.of(context).pop();
                        },
                        icon: const Icon(Icons.add_rounded),
                        label: Text(s.newChat),
                      ),
                    ),
                    Expanded(
                      child: ListView(
                        children: c.sessions
                            .map((sess) => ListTile(
                                  selected: sess.id == c.activeSessionId,
                                  title: Text(sess.title, maxLines: 1, overflow: TextOverflow.ellipsis),
                                  trailing: IconButton(
                                    icon: const Icon(Icons.close, size: 16),
                                    onPressed: () => c.deleteChatSession(sess.id),
                                  ),
                                  onTap: () {
                                    c.selectSession(sess.id);
                                    Navigator.of(context).pop();
                                  },
                                ))
                            .toList(),
                      ),
                    ),
                  ],
                ),
              ),
            )
          : null,
      body: activeIdx == 1
          ? OperatorScreen(controller: c)
          : ChatScreen(controller: c, wideLayout: wide),
    );
  }
}
