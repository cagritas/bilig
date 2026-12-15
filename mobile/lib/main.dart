import 'package:flutter/material.dart';

import 'l10n/strings.dart';
import 'screens/auth_screen.dart';
import 'screens/chat_screen.dart';
import 'screens/operator_screen.dart';
import 'screens/server_connect_screen.dart';
import 'screens/settings_sheet.dart';
import 'state/app_controller.dart';
import 'theme/bilig_themes.dart';
import 'widgets/bilig_logo.dart';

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
    return MaterialApp(
      title: 'BILIG',
      debugShowCheckedModeBanner: false,
      theme: BiligThemes.build(c.themeId),
      home: switch (c.stage) {
        AppStage.loading => const Scaffold(
            body: Center(child: CircularProgressIndicator()),
          ),
        AppStage.serverConnect => ServerConnectScreen(controller: c),
        AppStage.auth => AuthScreen(controller: c),
        AppStage.home => _HomeWorkspaceShell(controller: c),
      },
    );
  }
}

class _HomeWorkspaceShell extends StatefulWidget {
  final AppController controller;
  const _HomeWorkspaceShell({required this.controller});

  @override
  State<_HomeWorkspaceShell> createState() => _HomeWorkspaceShellState();
}

class _HomeWorkspaceShellState extends State<_HomeWorkspaceShell> {
  final GlobalKey<ScaffoldState> _scaffoldKey = GlobalKey<ScaffoldState>();
  int _tabIndex = 0;
  bool _sidebarCollapsed = false;

  @override
  Widget build(BuildContext context) {
    final c = widget.controller;
    final s = BiligStrings.of(c.lang);
    final palette = Theme.of(context).extension<BiligPalette>()!;
    final wide = MediaQuery.of(context).size.width >= 780;
    final hasOperator = c.isAdmin;
    final activeIdx = hasOperator ? _tabIndex.clamp(0, 1) : 0;

    final activeSessionTitle = c.sessions
        .where((sess) => sess.id == c.activeSessionId)
        .map((sess) => sess.title)
        .firstOrNull ??
        'BILIG';

    return Scaffold(
      key: _scaffoldKey,
      backgroundColor: palette.bgCanvas,
      drawer: (!wide && activeIdx == 0)
          ? Drawer(
              child: SafeArea(
                child: ChatSidebarContent(
                  controller: c,
                  onCloseDrawer: () => Navigator.of(context).pop(),
                  onOpenSettings: () {
                    Navigator.of(context).pop();
                    showSettingsSheet(context, c);
                  },
                ),
              ),
            )
          : null,
      body: SafeArea(
        child: Row(
          children: [
            if (wide && activeIdx == 0 && !_sidebarCollapsed) ...[
              ChatSidebarContent(
                controller: c,
                onOpenSettings: () => showSettingsSheet(context, c),
              ),
              VerticalDivider(width: 1, thickness: 1, color: palette.border),
            ],
            Expanded(
              child: Column(
                children: [
                  // Single unified minimal header bar
                  Container(
                    height: 52,
                    padding: const EdgeInsets.symmetric(horizontal: 12),
                    decoration: BoxDecoration(
                      color: palette.bgCanvas,
                      border: Border(bottom: BorderSide(color: palette.border)),
                    ),
                    child: Row(
                      children: [
                        if (activeIdx == 0)
                          IconButton(
                            icon: Icon(
                              wide
                                  ? (_sidebarCollapsed ? Icons.view_sidebar_outlined : Icons.menu_open_rounded)
                                  : Icons.menu_rounded,
                              size: 19,
                              color: palette.textMuted,
                            ),
                            onPressed: () {
                              if (wide) {
                                setState(() => _sidebarCollapsed = !_sidebarCollapsed);
                              } else {
                                _scaffoldKey.currentState?.openDrawer();
                              }
                            },
                          )
                        else
                          const Padding(
                            padding: EdgeInsets.symmetric(horizontal: 8),
                            child: BiligLogo(size: 22),
                          ),
                        const SizedBox(width: 4),
                        Expanded(
                          child: Text(
                            activeIdx == 1 ? '${c.activeServer?.name ?? 'BILIG'} · ${s.operatorTab}' : activeSessionTitle,
                            maxLines: 1,
                            overflow: TextOverflow.ellipsis,
                            style: TextStyle(fontSize: 13.5, fontWeight: FontWeight.w600, color: palette.textPrimary),
                          ),
                        ),
                        if (hasOperator)
                          Container(
                            padding: const EdgeInsets.all(3),
                            decoration: BoxDecoration(
                              color: palette.bgSurface,
                              borderRadius: BorderRadius.circular(10),
                              border: Border.all(color: palette.border),
                            ),
                            child: Row(
                              mainAxisSize: MainAxisSize.min,
                              children: [
                                _HeaderTab(
                                  label: s.chatTab,
                                  selected: activeIdx == 0,
                                  palette: palette,
                                  onTap: () => setState(() => _tabIndex = 0),
                                ),
                                _HeaderTab(
                                  label: s.operatorTab,
                                  selected: activeIdx == 1,
                                  palette: palette,
                                  onTap: () {
                                    setState(() => _tabIndex = 1);
                                    c.refreshOperatorData();
                                  },
                                ),
                              ],
                            ),
                          ),
                        const SizedBox(width: 8),
                        Container(
                          padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
                          decoration: BoxDecoration(
                            color: palette.bgSurface,
                            borderRadius: BorderRadius.circular(999),
                            border: Border.all(color: palette.border),
                          ),
                          child: Row(
                            mainAxisSize: MainAxisSize.min,
                            children: [
                              Container(
                                width: 7,
                                height: 7,
                                decoration: BoxDecoration(
                                  shape: BoxShape.circle,
                                  color: c.wsConnected
                                      ? const Color(0xFF10B981)
                                      : (c.isDemo ? const Color(0xFFF59E0B) : palette.textMuted),
                                ),
                              ),
                              const SizedBox(width: 5),
                              Text(
                                c.wsConnected ? 'WSS' : (c.isDemo ? 'Demo' : 'REST'),
                                style: TextStyle(fontSize: 11, fontWeight: FontWeight.w600, color: palette.textMuted),
                              ),
                            ],
                          ),
                        ),
                        if (!wide && activeIdx == 0)
                          IconButton(
                            icon: Icon(Icons.edit_square, size: 18, color: palette.textMuted),
                            tooltip: s.newChat,
                            onPressed: c.createNewChat,
                          ),
                        IconButton(
                          icon: Icon(Icons.tune_rounded, size: 19, color: palette.textMuted),
                          tooltip: s.settingsTitle,
                          onPressed: () => showSettingsSheet(context, c),
                        ),
                      ],
                    ),
                  ),
                  Expanded(
                    child: activeIdx == 1
                        ? OperatorScreen(controller: c)
                        : ChatScreen(controller: c),
                  ),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _HeaderTab extends StatelessWidget {
  final String label;
  final bool selected;
  final BiligPalette palette;
  final VoidCallback onTap;

  const _HeaderTab({
    required this.label,
    required this.selected,
    required this.palette,
    required this.onTap,
  });

  @override
  Widget build(BuildContext context) {
    return GestureDetector(
      onTap: onTap,
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 11, vertical: 5),
        decoration: BoxDecoration(
          color: selected ? palette.bgCard : Colors.transparent,
          borderRadius: BorderRadius.circular(7),
          border: selected ? Border.all(color: palette.border) : null,
        ),
        child: Text(
          label,
          style: TextStyle(
            fontSize: 12,
            fontWeight: selected ? FontWeight.w600 : FontWeight.w500,
            color: selected ? palette.textPrimary : palette.textMuted,
          ),
        ),
      ),
    );
  }
}
