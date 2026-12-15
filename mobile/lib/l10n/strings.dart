class BiligStrings {
  final String lang;
  const BiligStrings._(this.lang);

  static BiligStrings of(String lang) =>
      BiligStrings._(lang.toLowerCase().startsWith('en') ? 'en' : 'tr');

  bool get isTr => lang == 'tr';

  String get appSubtitle => isTr
      ? 'Kendi Sunucunu Bağla (BYOS) · Açık Kaynak Yerel Yapay Zeka'
      : 'Bring Your Own Server · Open-Source Sovereign AI';
  String get serverUrlLabel => isTr ? 'Sunucu Adresi (URL)' : 'Server URL';
  String get serverUrlHint => 'https://bilig.example.com';
  String get serverNameLabel => isTr ? 'Sunucu Adı (İsteğe Bağlı)' : 'Server Label (Optional)';
  String get inviteKeyLabel => isTr ? 'Sunucu Davet Anahtarı (Invite Key)' : 'Server Invite Key (Optional)';
  String get inviteKeyHint => 'blg-...';
  String get connectBtn => isTr ? 'Sunucuyu Doğrula & Bağlan' : 'Verify & Connect Server';
  String get tryDemoBtn => isTr ? 'Çevrimdışı Demo Modunu Dene' : 'Try Offline Demo Mode';
  String get savedServersTitle => isTr ? 'Kayıtlı Sunucular' : 'Saved Servers';
  String get demoBanner => isTr
      ? 'Demo Modu Aktif — Yanıtlar cihaz içinde simüle edilir.'
      : 'Demo Mode Active — Responses are simulated locally on-device.';

  String get loginTab => isTr ? 'Giriş Yap' : 'Sign In';
  String get registerTab => isTr ? 'Kayıt Ol' : 'Create Account';
  String get username => isTr ? 'Kullanıcı Adı' : 'Username';
  String get displayName => isTr ? 'Görünen Ad' : 'Display Name';
  String get password => isTr ? 'Şifre' : 'Password';
  String get switchServer => isTr ? 'Sunucu Değiştir' : 'Switch Server';

  String get chatTab => isTr ? 'Sohbet' : 'Chat';
  String get operatorTab => isTr ? 'Komuta' : 'Operator';
  String get newChat => isTr ? 'Yeni Sohbet' : 'New Chat';
  String get searchChats => isTr ? 'Sohbetlerde ara...' : 'Search conversations...';
  String get composerHint => isTr ? 'BILIG çekirdeğine sor veya araştır...' : 'Ask BILIG or run deep research...';
  String get thinkingTrace => isTr ? 'Düşünce Zinciri' : 'Thinking Trace';
  String get sourcesTitle => isTr ? 'Kaynaklar' : 'Sources';
  String get emptyChatTitle => isTr ? 'Egemen Yerel Yapay Zeka Hazır' : 'Sovereign Local AI Ready';
  String get emptyChatSub => isTr
      ? 'Hızlı yanıt için 1.7B Vites 1, kodlama & derin araştırma için 30B Vites 2 otomatik devreye girer.'
      : 'Gear 1 (1.7B) handles instant queries; Gear 2 (30B) drives coding & deep research.';

  String get modeAuto => isTr ? 'Oto Vites' : 'Auto';
  String get modeFast => isTr ? 'Hızlı 1.7B' : 'Fast 1.7B';
  String get modeDeep => isTr ? 'Derin Araştırma' : 'Deep Research';

  String get settingsTitle => isTr ? 'Ayarlar & Güvenlik' : 'Settings & Security';
  String get languageLabel => isTr ? 'Dil' : 'Language';
  String get themeLabel => isTr ? 'Tema' : 'Theme';
  String get changePassword => isTr ? 'Şifre Değiştir' : 'Change Password';
  String get logout => isTr ? 'Çıkış Yap' : 'Sign Out';
  String get deleteAccount => isTr ? 'Hesabımı Sil' : 'Delete My Account';
  String get deleteAccountConfirm => isTr
      ? 'Bu sunucudaki hesabınız ve oturumlarınız kalıcı olarak silinecek. Devam edilsin mi?'
      : 'Your account and sessions on this server will be permanently deleted. Continue?';
  String get cancel => isTr ? 'İptal' : 'Cancel';
  String get confirm => isTr ? 'Onayla' : 'Confirm';

  String get telemetryTitle => isTr ? 'Canlı Çekirdek Telemetrisi' : 'Live Brain Telemetry';
  String get specialistsTitle => isTr ? '7 Öztürkçe Uzman Kadro' : '7 Autonomous Specialists';
  String get missionsTitle => isTr ? 'Aktif Görevler & CEO Onayı' : 'Missions & CEO Approvals';
  String get usersTitle => isTr ? 'Kullanıcı Analitikleri' : 'User Analytics';
  String get inviteCardTitle => isTr ? 'Cloudflare Davet Anahtarı & Eşleştirme' : 'Invite Key & Pairing';
  String get rotateKey => isTr ? 'Anahtarı Yenile' : 'Rotate Key';
  String get copy => isTr ? 'Kopyala' : 'Copy';
  String get copied => isTr ? 'Kopyalandı' : 'Copied';
  String get approve => isTr ? 'Onayla & Merge' : 'Approve & Merge';
  String get reject => isTr ? 'Reddet' : 'Reject';
  String get consultHint => isTr ? 'Uzmana doğrudan mesaj gönder...' : 'Send direct message to specialist...';
}
