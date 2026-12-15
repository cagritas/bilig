import 'package:flutter/material.dart';

import '../l10n/strings.dart';
import '../state/app_controller.dart';
import '../theme/bilig_themes.dart';
import '../widgets/bilig_logo.dart';

class AuthScreen extends StatefulWidget {
  final AppController controller;
  const AuthScreen({super.key, required this.controller});

  @override
  State<AuthScreen> createState() => _AuthScreenState();
}

class _AuthScreenState extends State<AuthScreen> {
  bool _isRegister = false;
  bool _obscurePassword = true;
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

  void _submit() {
    widget.controller.authenticate(
      isRegister: _isRegister,
      username: _userCtrl.text,
      password: _passCtrl.text,
      displayName: _displayCtrl.text,
      inviteCode: _inviteCtrl.text,
    );
  }

  @override
  Widget build(BuildContext context) {
    final s = BiligStrings.of(widget.controller.lang);
    final palette = Theme.of(context).extension<BiligPalette>()!;
    final srv = widget.controller.activeServer;
    final allowReg = widget.controller.authStatus?.allowRegistration ?? true;

    return Scaffold(
      body: SafeArea(
        child: Stack(
          children: [
            Positioned(
              top: 12,
              right: 20,
              child: TextButton.icon(
                onPressed: () => widget.controller.switchServerFlow(),
                icon: const Icon(Icons.swap_horiz, size: 18),
                label: Text(s.switchServer),
                style: TextButton.styleFrom(foregroundColor: palette.textMuted),
              ),
            ),
            Center(
              child: SingleChildScrollView(
                padding: const EdgeInsets.all(24),
                child: ConstrainedBox(
                  constraints: const BoxConstraints(maxWidth: 400),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      Column(
                        children: [
                          const BiligLogo(size: 46),
                          const SizedBox(height: 14),
                          Text(
                            srv?.name ?? 'BILIG',
                            style: const TextStyle(fontSize: 20, fontWeight: FontWeight.w700),
                          ),
                          const SizedBox(height: 4),
                          Text(
                            srv?.baseUrl ?? '',
                            style: TextStyle(color: palette.textMuted, fontSize: 12.5),
                          ),
                        ],
                      ),
                      const SizedBox(height: 24),
                      Container(
                        padding: const EdgeInsets.all(22),
                        decoration: BoxDecoration(
                          color: palette.bgSurface,
                          borderRadius: BorderRadius.circular(18),
                          border: Border.all(color: palette.border),
                        ),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.stretch,
                          children: [
                            if (allowReg) ...[
                              Container(
                                padding: const EdgeInsets.all(4),
                                decoration: BoxDecoration(
                                  color: palette.bgCard,
                                  borderRadius: BorderRadius.circular(11),
                                  border: Border.all(color: palette.border),
                                ),
                                child: Row(
                                  children: [
                                    Expanded(
                                      child: _AuthTabPill(
                                        label: s.loginTab,
                                        selected: !_isRegister,
                                        palette: palette,
                                        onTap: () => setState(() => _isRegister = false),
                                      ),
                                    ),
                                    Expanded(
                                      child: _AuthTabPill(
                                        label: s.registerTab,
                                        selected: _isRegister,
                                        palette: palette,
                                        onTap: () => setState(() => _isRegister = true),
                                      ),
                                    ),
                                  ],
                                ),
                              ),
                              const SizedBox(height: 18),
                            ],
                            TextField(
                              controller: _userCtrl,
                              autocorrect: false,
                              textInputAction: TextInputAction.next,
                              decoration: InputDecoration(
                                labelText: s.username,
                                prefixIcon: const Icon(Icons.person_outline, size: 19),
                              ),
                            ),
                            if (_isRegister) ...[
                              const SizedBox(height: 12),
                              TextField(
                                controller: _displayCtrl,
                                textInputAction: TextInputAction.next,
                                decoration: InputDecoration(
                                  labelText: s.displayName,
                                  prefixIcon: const Icon(Icons.badge_outlined, size: 19),
                                ),
                              ),
                            ],
                            const SizedBox(height: 12),
                            TextField(
                              controller: _passCtrl,
                              obscureText: _obscurePassword,
                              onSubmitted: (_) => _submit(),
                              decoration: InputDecoration(
                                labelText: s.password,
                                prefixIcon: const Icon(Icons.lock_outline, size: 19),
                                suffixIcon: IconButton(
                                  icon: Icon(
                                    _obscurePassword ? Icons.visibility_outlined : Icons.visibility_off_outlined,
                                    size: 18,
                                  ),
                                  onPressed: () => setState(() => _obscurePassword = !_obscurePassword),
                                ),
                              ),
                            ),
                            if (_isRegister || (widget.controller.authStatus?.tunnelInviteRequired == true)) ...[
                              const SizedBox(height: 12),
                              TextField(
                                controller: _inviteCtrl,
                                autocorrect: false,
                                onSubmitted: (_) => _submit(),
                                decoration: InputDecoration(
                                  labelText: s.inviteKeyLabel,
                                  hintText: s.inviteKeyHint,
                                  prefixIcon: const Icon(Icons.vpn_key_outlined, size: 19),
                                ),
                              ),
                            ],
                            if (widget.controller.errorMessage != null) ...[
                              const SizedBox(height: 14),
                              Container(
                                padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
                                decoration: BoxDecoration(
                                  color: Theme.of(context).colorScheme.error.withValues(alpha: 0.1),
                                  borderRadius: BorderRadius.circular(10),
                                  border: Border.all(color: Theme.of(context).colorScheme.error.withValues(alpha: 0.3)),
                                ),
                                child: Text(
                                  widget.controller.errorMessage!,
                                  style: TextStyle(color: Theme.of(context).colorScheme.error, fontSize: 12.5),
                                ),
                              ),
                            ],
                            const SizedBox(height: 20),
                            FilledButton(
                              onPressed: widget.controller.isBusy ? null : _submit,
                              child: widget.controller.isBusy
                                  ? const SizedBox(
                                      width: 18,
                                      height: 18,
                                      child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white),
                                    )
                                  : Text(_isRegister ? s.registerTab : s.loginTab),
                            ),
                          ],
                        ),
                      ),
                    ],
                  ),
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _AuthTabPill extends StatelessWidget {
  final String label;
  final bool selected;
  final BiligPalette palette;
  final VoidCallback onTap;

  const _AuthTabPill({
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
        padding: const EdgeInsets.symmetric(vertical: 9),
        decoration: BoxDecoration(
          color: selected ? palette.bgSurface : Colors.transparent,
          borderRadius: BorderRadius.circular(8),
          border: selected ? Border.all(color: palette.border) : null,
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
    );
  }
}
