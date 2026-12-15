import 'package:flutter/material.dart';

import '../l10n/strings.dart';
import '../state/app_controller.dart';
import '../theme/bilig_themes.dart';

class AuthScreen extends StatefulWidget {
  final AppController controller;
  const AuthScreen({super.key, required this.controller});

  @override
  State<AuthScreen> createState() => _AuthScreenState();
}

class _AuthScreenState extends State<AuthScreen> {
  bool _isRegister = false;
  late final TextEditingController _userCtrl;
  late final TextEditingController _passCtrl;
  late final TextEditingController _displayCtrl;
  late final TextEditingController _inviteCtrl;

  @override
  void initState() {
    super.initState();
    _userCtrl = TextEditingController();
    _passCtrl = TextEditingController();
    _displayCtrl = TextEditingController();
    _inviteCtrl = TextEditingController(text: widget.controller.activeServer?.inviteCode ?? '');
  }

  @override
  void dispose() {
    _userCtrl.dispose();
    _passCtrl.dispose();
    _displayCtrl.dispose();
    _inviteCtrl.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final s = BiligStrings.of(widget.controller.lang);
    final palette = Theme.of(context).extension<BiligPalette>()!;
    final srv = widget.controller.activeServer;
    final allowReg = widget.controller.authStatus?.allowRegistration ?? true;

    return Scaffold(
      appBar: AppBar(
        backgroundColor: Colors.transparent,
        title: Text(srv?.name ?? 'BILIG'),
        actions: [
          TextButton.icon(
            onPressed: () => widget.controller.switchServerFlow(),
            icon: const Icon(Icons.swap_horiz),
            label: Text(s.switchServer),
          ),
        ],
      ),
      body: SafeArea(
        child: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.all(24),
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 420),
              child: Card(
                child: Padding(
                  padding: const EdgeInsets.all(22),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      Text(
                        srv?.baseUrl ?? '',
                        style: TextStyle(color: palette.accentSecondary, fontSize: 12),
                      ),
                      const SizedBox(height: 14),
                      if (allowReg)
                        SegmentedButton<bool>(
                          segments: [
                            ButtonSegment(value: false, label: Text(s.loginTab)),
                            ButtonSegment(value: true, label: Text(s.registerTab)),
                          ],
                          selected: {_isRegister},
                          onSelectionChanged: (sel) => setState(() => _isRegister = sel.first),
                        ),
                      const SizedBox(height: 18),
                      TextField(
                        controller: _userCtrl,
                        autocorrect: false,
                        decoration: InputDecoration(
                          labelText: s.username,
                          prefixIcon: const Icon(Icons.person_outline),
                        ),
                      ),
                      if (_isRegister) ...[
                        const SizedBox(height: 12),
                        TextField(
                          controller: _displayCtrl,
                          decoration: InputDecoration(
                            labelText: s.displayName,
                            prefixIcon: const Icon(Icons.badge_outlined),
                          ),
                        ),
                      ],
                      const SizedBox(height: 12),
                      TextField(
                        controller: _passCtrl,
                        obscureText: true,
                        decoration: InputDecoration(
                          labelText: s.password,
                          prefixIcon: const Icon(Icons.lock_outline),
                        ),
                      ),
                      if (_isRegister || (widget.controller.authStatus?.tunnelInviteRequired == true)) ...[
                        const SizedBox(height: 12),
                        TextField(
                          controller: _inviteCtrl,
                          autocorrect: false,
                          decoration: InputDecoration(
                            labelText: s.inviteKeyLabel,
                            hintText: s.inviteKeyHint,
                            prefixIcon: const Icon(Icons.vpn_key_outlined),
                          ),
                        ),
                      ],
                      if (widget.controller.errorMessage != null) ...[
                        const SizedBox(height: 12),
                        Text(
                          widget.controller.errorMessage!,
                          style: TextStyle(color: Theme.of(context).colorScheme.error, fontSize: 13),
                        ),
                      ],
                      const SizedBox(height: 20),
                      FilledButton(
                        onPressed: widget.controller.isBusy
                            ? null
                            : () {
                                widget.controller.authenticate(
                                  isRegister: _isRegister,
                                  username: _userCtrl.text,
                                  password: _passCtrl.text,
                                  displayName: _displayCtrl.text,
                                  inviteCode: _inviteCtrl.text,
                                );
                              },
                        child: widget.controller.isBusy
                            ? const SizedBox(
                                width: 18,
                                height: 18,
                                child: CircularProgressIndicator(strokeWidth: 2),
                              )
                            : Text(_isRegister ? s.registerTab : s.loginTab),
                      ),
                    ],
                  ),
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}
