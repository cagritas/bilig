class BiligStrings {
  final String lang;
  const BiligStrings._(this.lang);

  static BiligStrings of(String lang) =>
      BiligStrings._(lang.toLowerCase().startsWith('en') ? 'en' : 'tr');

  bool get isTr => lang == 'tr';

  String get appSubtitle => isTr
      ? 'Kendi Sunucunu Bağla · Egemen Yapay Zeka İstemcisi'
      : 'Bring Your Own Server · Sovereign AI Client';
  String get serverUrlLabel => isTr ? 'Sunucu Adresi (URL)' : 'Server URL';
  String get serverUrlHint => 'https://bilig.example.com';
  String get serverNameLabel => isTr ? 'Etiket (İsteğe Bağlı)' : 'Label (Optional)';
  String get inviteKeyLabel => isTr ? 'Davet Anahtarı (Invite Key)' : 'Server Invite Key';
  String get inviteKeyHint => 'blg-...';
  String get connectBtn => isTr ? 'Bağlan' : 'Connect';
  String get tryDemoBtn => isTr ? 'Çevrimdışı Demo Modu' : 'Offline Demo Mode';
  String get savedServersTitle => isTr ? 'Kayıtlı Sunucular' : 'Saved Servers';
  String get demoBanner => isTr
      ? 'Demo Modu — Yanıtlar cihaz içinde simüle edilir'
      : 'Demo Mode — Responses simulated locally';

  String get loginTab => isTr ? 'Giriş Yap' : 'Sign In';
  String get registerTab => isTr ? 'Kayıt Ol' : 'Create Account';
  String get username => isTr ? 'Kullanıcı Adı' : 'Username';
  String get displayName => isTr ? 'Görünen Ad' : 'Display Name';
  String get password => isTr ? 'Şifre' : 'Password';
  String get switchServer => isTr ? 'Sunucu Değiştir' : 'Switch Server';

  String get chatTab => isTr ? 'Sohbet' : 'Chat';
  String get operatorTab => isTr ? 'Komuta' : 'Operator';
  String get newChat => isTr ? 'Yeni Sohbet' : 'New Chat';
  String get searchChats => isTr ? 'Sohbetlerde ara...' : 'Search chats...';
  String get composerHint => isTr ? 'BILIG ile konuş...' : 'Message BILIG...';
  String get thinkingTrace => isTr ? 'Düşünce & Araç Adımları' : 'Thinking & Tool Trace';
  String get sourcesTitle => isTr ? 'Kaynaklar' : 'Sources';
  String get emptyChatTitle => isTr ? 'Nasıl yardımcı olabilirim?' : 'How can I help today?';
  String get emptyChatSub => isTr
      ? 'Anlık sorular 1.7B hızlı vitesten, derin araştırma ve kodlama görevleri 30B çekirdekten akar.'
      : 'Instant queries run on Gear 1 (1.7B); coding and web-grounded research scale to Gear 2 (30B).';

  List<(String, String)> get starterPrompts => isTr
      ? const [
          ('Şehir & Rota Rehberi', 'Yarın Aydın Efeler’de gezilecek en güzel yerler ve mekanlar nereler?'),
          ('Sistem & Kod Mimarisi', 'Python FastAPI uygulamasında sliding-window rate limiter nasıl tasarlanır?'),
          ('Derin Web Araştırması', 'Yerel LLM çıkarımında Vulkan RADV vs ROCm performans farklarını özetle.'),
          ('Hızlı Kod İncelemesi', 'Async WebSocket istemcisinde exponential backoff reconnect örneği yaz.'),
        ]
      : const [
          ('Local City Guide', 'What are the top spots and historic places to visit tomorrow in Istanbul?'),
          ('System Architecture', 'How do I design a clean sliding-window rate limiter in Python FastAPI?'),
          ('Deep Research', 'Compare Vulkan RADV vs ROCm for local quantized MoE LLM inference.'),
          ('Code Snippet', 'Write a clean exponential backoff reconnect helper for Dart WebSocket.'),
        ];

  String get modeAuto => isTr ? 'Oto' : 'Auto';
  String get modeFast => isTr ? 'Hızlı 1.7B' : 'Fast 1.7B';
  String get modeDeep => isTr ? 'Derin Araştırma' : 'Deep Research';

  String get settingsTitle => isTr ? 'Ayarlar' : 'Settings';
  String get languageLabel => isTr ? 'Dil' : 'Language';
  String get themeLabel => isTr ? 'Tema' : 'Theme';
  String get logout => isTr ? 'Çıkış Yap' : 'Sign Out';
  String get deleteAccount => isTr ? 'Hesabımı Sil' : 'Delete Account';
  String get deleteAccountConfirm => isTr
      ? 'Bu sunucudaki hesabınız ve oturumlarınız kalıcı olarak silinecek. Devam edilsin mi?'
      : 'Your account and sessions on this server will be permanently deleted. Continue?';
  String get cancel => isTr ? 'İptal' : 'Cancel';
  String get confirm => isTr ? 'Onayla' : 'Confirm';

  String get telemetryTitle => isTr ? 'Sistem Telemetrisi' : 'System Telemetry';
  String get specialistsTitle => isTr ? '7 Otonom Uzman Kadro' : '7 Autonomous Specialists';
  String get missionsTitle => isTr ? 'Aktif Görevler & CEO Onayı' : 'Missions & CEO Approvals';
  String get usersTitle => isTr ? 'Kullanıcı Analitikleri' : 'User Analytics';
  String get inviteCardTitle => isTr ? 'Davet Anahtarı & Eşleştirme' : 'Invite Key & Pairing';
  String get rotateKey => isTr ? 'Anahtarı Yenile' : 'Rotate Key';
  String get copy => isTr ? 'Kopyala' : 'Copy';
  String get copied => isTr ? 'Kopyalandı' : 'Copied';
  String get approve => isTr ? 'Onayla & Merge' : 'Approve & Merge';
  String get reject => isTr ? 'Reddet' : 'Reject';
  String get consultHint => isTr ? 'Uzmana doğrudan mesaj gönder...' : 'Send direct message to specialist...';
}
