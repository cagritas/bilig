/**
 * JARVIS Unified AI OS — Bilingual (TR/EN) i18n, UI Preferences & Floating "?" Tooltip Portal
 */

export const UI_PREFS_KEY = "jarvis_ui_prefs";

export const DEFAULT_UI_PREFS = {
  lang: "tr",
  theme: "stark-crimson",
  scale: "normal",
  hudGlow: true,
  showHelpIcons: true,
  sfxEnabled: false,
  defaultChatMode: "auto",
  officeTheme: "cyber",
  officeShowFps: true,
  officeIdleRoam: true,
};

export function loadUiPrefs() {
  try {
    const raw = localStorage.getItem(UI_PREFS_KEY);
    if (!raw) return { ...DEFAULT_UI_PREFS };
    return { ...DEFAULT_UI_PREFS, ...JSON.parse(raw) };
  } catch {
    return { ...DEFAULT_UI_PREFS };
  }
}

export function saveUiPrefs(prefs) {
  const merged = { ...DEFAULT_UI_PREFS, ...(prefs || {}) };
  localStorage.setItem(UI_PREFS_KEY, JSON.stringify(merged));
  applyUiPrefsToDom(merged);
  applyTranslations(merged.lang);
  window.dispatchEvent(new CustomEvent("jarvis:prefs-changed", { detail: merged }));
  return merged;
}

export function resetUiPrefs() {
  localStorage.removeItem(UI_PREFS_KEY);
  return saveUiPrefs({ ...DEFAULT_UI_PREFS });
}

export function applyUiPrefsToDom(prefs) {
  const p = prefs || loadUiPrefs();
  document.documentElement.dataset.osTheme = p.theme || "stark-crimson";
  document.documentElement.dataset.uiScale = p.scale || "normal";
  document.documentElement.lang = p.lang || "tr";
  document.body.classList.toggle("hide-help-icons", !p.showHelpIcons);
  document.body.classList.toggle("no-hud-glow", !p.hudGlow);
}

let _audioCtx = null;
export function playUiSfx(kind = "click") {
  const prefs = loadUiPrefs();
  if (!prefs.sfxEnabled) return;
  try {
    const Ctx = window.AudioContext || window.webkitAudioContext;
    if (!Ctx) return;
    if (!_audioCtx) _audioCtx = new Ctx();
    if (_audioCtx.state === "suspended") _audioCtx.resume();
    const osc = _audioCtx.createOscillator();
    const gain = _audioCtx.createGain();
    osc.type = kind === "chime" ? "triangle" : "sine";
    const now = _audioCtx.currentTime;
    osc.frequency.setValueAtTime(kind === "chime" ? 660 : 520, now);
    osc.frequency.exponentialRampToValueAtTime(kind === "chime" ? 990 : 320, now + 0.06);
    gain.gain.setValueAtTime(0.035, now);
    gain.gain.exponentialRampToValueAtTime(0.0001, now + 0.08);
    osc.connect(gain);
    gain.connect(_audioCtx.destination);
    osc.start(now);
    osc.stop(now + 0.085);
  } catch {
    // WebAudio blocked or unsupported
  }
}

export const UI_STRINGS = {
  tr: {
    nav_chat: "Sohbet",
    nav_ide: "IDE Stüdyo",
    nav_company: "Şirket HQ",
    nav_memory: "Hafıza",
    nav_users: "Kullanıcılar",
    nav_settings: "Ayarlar",
    btn_cmdk: "⌘K",
    btn_token: "Token",
    btn_logout: "Çıkış",
    auth_title: "JARVIS OS // KİMLİK DOĞRULAMA",
    auth_sub: "Yerel ağ veya ZeroTier üzerinden güvenli erişim.",
    auth_login_tab: "Giriş Yap",
    auth_register_tab: "Kayıt Ol",
    users_title: "KULLANICI YÖNETİMİ & PERFORMANS ANALİTİĞİ",
    users_sub: "Ağındaki kullanıcıları yönet, token/TTFT/hız metriklerini ve sohbet kayıtlarını incele.",
    new_chat: "+ Yeni Sohbet",
    chat_search_ph: "Sohbetlerde ara...",
    mode_auto: "Auto Router",
    mode_fast: "Hızlı 1.7B",
    mode_deep: "Derin Araştırma",
    hero_title: "Merhaba Çağrı, ne üzerinde çalışalım?",
    hero_sub: "Tüm sohbetlerin PostgreSQL + pgvector hafızasında saklanır ve 1.7B tarafından otomatik başlıklandırılır.",
    starter_hw: "Donanım & Model Durumu",
    starter_arch: "Kod Mimarisi Özeti",
    starter_deep: "Derin Araştırma Başlat",
    chat_input_ph: "JARVIS'e sor veya araştırma başlat... (Enter ile gönder)",
    send: "Gönder",
    ide_add_proj: "+ Proje",
    ide_filter_ph: "Dosya filtrele...",
    ide_term_title: "SANDBOX TERMİNAL (bwrap --unshare-net)",
    ide_run_lint: "Ruff Lint",
    ide_run_test: "Pytest",
    ide_run_both: "Tam Doğrulama",
    ide_diff_tab: "Diff & Merge",
    ide_agent_title: "IDE KODLAMA AJANI",
    ide_agent_ph: "Seçili dosya/satırlar için soru sor veya worktree değişikliği iste...",
    ide_ask: "Anlık Analiz",
    ide_worktree: "Worktree'de Kodla",
    hq_title: "SANAL YAZILIM ŞİRKETİ // CANLI OFİS HQ",
    hq_sub: "Herhangi bir uzmana tıkla: canlı loglarını gör, 1-on-1 soru sor, özel iş ata veya direktif ver.",
    hq_cyber: "Cyber-Tech HQ",
    hq_pixel: "Pixel Startup",
    hq_demo: "Canlı Akış Simülasyonu",
    hq_mission_hdr: "Tam Kadro 5-Ajan Görevi Başlat",
    hq_mission_btn: "Ekibi Göreve Gönder (DAG)",
    hq_dir_hdr: "CEO Direktif Merkezi (Kalıcı Kurallar)",
    hq_dir_btn: "Direktifi Kaydet",
    hq_merge_hdr: "Görevler & CEO Merge Kapısı",
    hq_feed_hdr: "Canlı Ofis Olay Akışı",
    mem_kpi_hdr: "Otonomi & Öz-Öğrenme KPI",
    mem_run_nightly: "NOCTURNE Taraması Başlat",
    mem_lessons_hdr: "Öğrenilmiş Mühendislik Dersleri",
    mem_runs_hdr: "Gece Ar-Ge (NOCTURNE) Koşuları",
    mem_graph_hdr: "pgvector Zamansal Bilgi Grafiği",
    mem_recall_btn: "Sorgula",
    mem_remember_hdr: "Yeni Kalıcı Bilgi / Tercih Ekle",
    mem_remember_btn: "Hafızaya İşle",
    set_title: "SİSTEM & ARAYÜZ AYARLARI",
    set_sub: "Arayüz dilini, neon HUD temasını, ofis oyununu ve canlı JARVIS arka uç motorunu tek ekrandan yönet.",
    set_card_ui: "Görünüm, Dil & Arayüz",
    set_card_office: "Sanal Ofis & Duvar Tableti HUD",
    set_card_engine: "Yapay Zeka & Şirket Motoru (Canlı Sunucu)",
    set_card_conn: "Bağlantı, Güvenlik & Sistem Sağlığı",
  },
  en: {
    nav_chat: "Chat",
    nav_ide: "IDE Studio",
    nav_company: "Company HQ",
    nav_memory: "Memory",
    nav_users: "Users",
    nav_settings: "Settings",
    btn_cmdk: "⌘K",
    btn_token: "Token",
    btn_logout: "Sign Out",
    auth_title: "JARVIS OS // AUTHENTICATION",
    auth_sub: "Secure Zero-Trust access across LAN & ZeroTier.",
    auth_login_tab: "Sign In",
    auth_register_tab: "Register",
    users_title: "USER MANAGEMENT & PERFORMANCE ANALYTICS",
    users_sub: "Manage accounts, audit conversation transcripts, and inspect per-user TTFT, tok/s & token telemetry.",
    new_chat: "+ New Chat",
    chat_search_ph: "Search conversations...",
    mode_auto: "Auto Router",
    mode_fast: "Fast 1.7B",
    mode_deep: "Deep Research",
    hero_title: "Hello Cagri, what shall we build today?",
    hero_sub: "Every conversation is persisted in PostgreSQL + pgvector memory and auto-titled asynchronously by 1.7B.",
    starter_hw: "Hardware & Model Status",
    starter_arch: "Code Architecture Summary",
    starter_deep: "Run Deep Research",
    chat_input_ph: "Ask JARVIS or start research... (Enter to send)",
    send: "Send",
    ide_add_proj: "+ Project",
    ide_filter_ph: "Filter files...",
    ide_term_title: "SANDBOX TERMINAL (bwrap --unshare-net)",
    ide_run_lint: "Ruff Lint",
    ide_run_test: "Pytest",
    ide_run_both: "Full Verify",
    ide_diff_tab: "Diff & Merge",
    ide_agent_title: "IDE CODING AGENT",
    ide_agent_ph: "Ask about active file/selection or dispatch isolated worktree coding...",
    ide_ask: "Instant Analysis",
    ide_worktree: "Code in Worktree",
    hq_title: "VIRTUAL AI SOFTWARE COMPANY // LIVE OFFICE HQ",
    hq_sub: "Click any specialist: inspect live logs, consult 1-on-1, assign solo worktree tasks, or edit directives.",
    hq_cyber: "Cyber-Tech HQ",
    hq_pixel: "Pixel Startup",
    hq_demo: "Live Workflow Demo",
    hq_mission_hdr: "Launch Full 5-Agent DAG Mission",
    hq_mission_btn: "Dispatch Team (DAG)",
    hq_dir_hdr: "CEO Directive Center (Persistent Rules)",
    hq_dir_btn: "Save Directive",
    hq_merge_hdr: "Missions & CEO Merge Gate",
    hq_feed_hdr: "Live Office Event Feed",
    mem_kpi_hdr: "Autonomy & Self-Learning KPIs",
    mem_run_nightly: "Run NOCTURNE Scan Now",
    mem_lessons_hdr: "Learned Engineering Lessons",
    mem_runs_hdr: "Nightly R&D (NOCTURNE) Runs",
    mem_graph_hdr: "pgvector Temporal Knowledge Graph",
    mem_recall_btn: "Recall",
    mem_remember_hdr: "Store New Temporal Fact / Preference",
    mem_remember_btn: "Commit to Memory",
    set_title: "SYSTEM & STUDIO SETTINGS",
    set_sub: "Control interface language, HUD theme, Virtual Office behavior, wall tablet effects, and live backend parameters.",
    set_card_ui: "Appearance, Language & Interface",
    set_card_office: "Virtual Office & Wall Tablet HUD",
    set_card_engine: "AI & Software Company Engine (Live Backend)",
    set_card_conn: "Connection, Security & Health Probe",
  },
};

export function t(key, langOverride) {
  const lang = langOverride || loadUiPrefs().lang || "tr";
  return UI_STRINGS[lang]?.[key] || UI_STRINGS.tr[key] || key;
}

export function applyTranslations(langOverride) {
  const lang = langOverride || loadUiPrefs().lang || "tr";
  document.querySelectorAll("[data-i18n]").forEach((el) => {
    const k = el.dataset.i18n;
    if (k) el.textContent = t(k, lang);
  });
  document.querySelectorAll("[data-i18n-placeholder]").forEach((el) => {
    const k = el.dataset.i18nPlaceholder;
    if (k) el.setAttribute("placeholder", t(k, lang));
  });
}

export const HELP_TOOLTIPS = {
  tr: {
    tel_models: { title: "Aktif Çift-Model Hattı", body: "Ana kodlama/muhakeme motoru Qwen3-Coder-30B-A3B (:8081) ile ultra hızlı yan motor Qwen3-1.7B (:8084) ve çalışma sürümünü gösterir." },
    tel_cpu: { title: "CPU Paketi Sıcaklığı", body: "Ryzen 7 5825U işlemcinin canlı sıcaklığı. Gece Ar-Ge birimi varsayılan olarak 58°C altında çalışır." },
    tel_ram: { title: "Sistem RAM Kullanımı", body: "Toplam 32 GB sistem belleğinin ne kadarının aktif kullandığını gösterir." },
    tel_gtt: { title: "Vulkan GTT VRAM", body: "APU için ayrılan 24 GiB birleşik GPU belleği üzerinde yüklü GGUF modellerinin kapladığı alanı gösterir." },
    tel_ws: { title: "SynapseBus WebSocket", body: "Tarayıcı ile JARVIS FastAPI çekirdeği arasındaki gerçek zamanlı akış bağlantısının durumudur." },
    cmd_palette: { title: "Hızlı Komut Paleti (⌘K)", body: "Klavyeden Cmd+K veya Ctrl+K basarak sekmeler arası hızlı geçiş ve ofis simülasyonunu açar." },
    lan_token: { title: "LAN Zero-Trust Erişim Tokenı", body: "Yerel ağda API ve WebSocket çağrılarını doğrulayan 64 karakterlik X-Jarvis-Token anahtarını kaydeder." },

    chat_sessions: { title: "Kalıcı Sohbet Oturumları", body: "Tüm sohbetlerin PostgreSQL veritabanında saklanır. ★ ile sabitleyebilir, yeniden adlandırabilir veya silebilirsin." },
    chat_search: { title: "Semantik / Metin Arama", body: "Geçmiş sohbet başlıkları ve mesaj içerikleri içinde anlık arama yapar." },
    mode_auto: { title: "Auto Router (Vites 1-3)", body: "CortexRouter mesajı analiz edip <1 ms içinde en uygun motoru (1.7B, 30B ReAct veya yerel araçlar) seçer." },
    mode_fast: { title: "Hızlı 1.7B Modu", body: "Araç çağırmadan doğrudan Qwen3-1.7B yan motorunu kullanarak ~175 ms ilk token hızıyla anında yanıt üretir." },
    mode_deep: { title: "Derin Araştırma Modu", body: "SearXNG yerel web arama, AST kod analizi ve hafıza araçlarını zincirleyerek kaynaklı kapsamlı rapor üretir." },

    ide_project: { title: "Kayıtlı Depolar & Git Klonla", body: "JARVIS Şirketi ve IDE içine eklenen Git projelerini listeler. '+ Proje' ile Git URL klonlayabilir veya yerel dizin bağlayabilirsin." },
    ide_tree: { title: "Filtrelenebilir Dosya Ağacı", body: "Depodaki tüm kaynak dosyaları tarar (.venv ve .git gizlenir). Tıklayarak sağdaki sekmeli editörde açabilirsin." },
    ide_editor: { title: "Bağlam Farkındalıklı Kod Editörü", body: "Herhangi bir kod bloğunu fareyle seçtiğinde sağdaki IDE ajanı otomatik olarak o dosya ve seçili satırları bağlam alır." },
    ide_terminal: { title: "İzole Sandbox Terminal", body: "Komutlar doğrudan ana dalı kirletmeden geçici git worktree ve bwrap (--unshare-net) kafesi içinde çalıştırılır." },
    ide_lint: { title: "Ruff Lint Doğrulaması", body: "Projenin tanımlı lint komutunu bwrap sandbox altında çalıştırır ve temizlik raporu üretir." },
    ide_pytest: { title: "Pytest Birim Testleri", body: "Projenin test paketini ağ erişimi kapalı geçici worktree içinde çalıştırır." },
    ide_diff: { title: "Git Diff & CEO Merge Kapısı", body: "Ajanların izole worktree dallarında hazırladığı renkli diff paketlerini inceleyip tek tıkla '--no-ff' merge etmeni sağlar." },
    ide_agent: { title: "IDE Kodlama Ajanı", body: "Açık dosya/satırlar için anında soru sorabilir (Anlık Analiz) veya seçili uzmanı izole worktree dalında kod yazmaya gönderebilirsin." },

    hq_office: { title: "60 FPS İnteraktif Sanal Ofis", body: "7 uzman ajanın odalar arası hareketini, çalışma durumunu, konuşma balonlarını ve veri paketi transferlerini gerçek zamanlı gösterir. Masadaki ajana tıklayarak 1-on-1 çekmeceyi açabilirsin." },
    hq_theme_cyber: { title: "Cyber-Tech HQ Modu", body: "Karanlık cam odalar, animasyonlu devre yolları, reaktör halkası ve hologram masalarla fütüristik JARVIS ofisi." },
    hq_theme_pixel: { title: "Pixel Startup Modu", body: "Retro 16-bit ofis zemini, piksel karakterler, yazı tahtası ve kahve makinesiyle eğlenceli startup görünümü." },
    hq_demo: { title: "Canlı Akış Simülasyonu", body: "ATLAS -> NOVA/ORION -> PULSE -> SENTINEL -> CEO sırasını görselleştiren örnek ofis animasyonunu oynatır." },
    hq_roster: { title: "7 Uzman Mühendislik Kadrosu", body: "ATLAS (Mimar), NOVA (Backend), ORION (DevOps/RAG), PULSE (QA), SENTINEL (Denetim), VANGUARD (Ar-Ge), NOCTURNE (Gece Otonom). Tıkla ve birebir yönet." },
    hq_dag_mission: { title: "Tam Kadro 5-Ajan DAG Görevi", body: "Mimar görev ağacı çıkarır; 2 paralel kodlayıcı worktree içinde kod yazar; QA bwrap testini geçer; Denetçi puanlar ve CEO onayına sunar." },
    hq_directives: { title: "CEO Direktif Merkezi", body: "Buraya eklediğin Global, Proje veya Ajan kuralları tüm prompt ön eklerine ve birebir danışmalara zorunlu kural olarak enjekte edilir." },
    hq_merge_gate: { title: "CEO Merge Kapısı", body: "Tüm testlerden geçmiş görevler ana dala kendiliğinden karışmaz; yalnızca senin buradaki onayınla '--no-ff' birleştirilir." },
    hq_feed: { title: "Canlı Ofis Olay Akışı", body: "Ajanların görev başlangıcı, test sonucu, danışma ve teslim olaylarının kronolojik akışıdır." },

    drawer_activity: { title: "Ajan Aktivite Geçmişi", body: "Seçili uzmanın geçmişte ve şu anda gerçekleştirdiği tüm görev, test ve danışma olaylarını gösterir." },
    drawer_consult: { title: "1-on-1 Soru Sor (Consult)", body: "Dosya değiştirmeden doğrudan seçili uzmanla (kendi rol kişiliği ve direktifleriyle) teknik sohbet etmeni sağlar." },
    drawer_solo: { title: "Özel Solo Görev Ata", body: "Tam ekibi kaldırmadan sadece bu uzmana izole git worktree içinde bağımsız bir geliştirme/düzeltme görevi verir." },
    drawer_directive: { title: "Ajan Özel Direktifi", body: "Yalnızca bu uzmanın tüm danışma ve görevlerinde uyması gereken kalıcı özel talimatı saklar." },

    mem_autonomy: { title: "Yerel Otonomi & KPI", body: "Bulut bağımlılığı olmadan yerel modellerle çözülen görev oranını, öğrenilmiş mühendislik derslerini ve önbellek isabetini ölçer." },
    mem_nightly: { title: "NOCTURNE Gece Otonom Ar-Ge", body: "Sistem boşta ve 58°C altındayken test eksiklerini/lint hatalarını AST ile tarayıp jarvis/nightly-* dalları hazırlar." },
    mem_graph: { title: "Zamansal pgvector Grafiği", body: "Eski gerçekleri silmeden 'superseded' olarak işaretleyen, 1024-boyutlu HNSW vektör aramalı uzun süreli hafıza grafiği." },

    set_lang: { title: "Arayüz Dili (TR / EN)", body: "Stüdyo arayüzündeki tüm menü, etiket ve yardım baloncuklarını anında Türkçe veya İngilizce'ye çevirir." },
    set_theme: { title: "Komuta Merkezi Teması", body: "5 farklı yüksek kontrastlı bilim-kurgu / aydınlık OS renk paleti arasında anında geçiş yapar." },
    set_scale: { title: "Arayüz Yoğunluğu", body: "Yazı ve panel boşluklarını kompakt, standart veya geniş ekran moduna ölçekler." },
    set_help: { title: "? Yardım İpuçları", body: "Tüm arayüzdeki soru işareti rehber ikonlarını açar veya sade görünüm için gizler." },
    set_glow: { title: "HUD Neon Parlama & Izgara", body: "Cam panellerdeki hologram parlama, kenar ışıkları ve reaktör animasyon efektlerini kontrol eder." },
    set_sfx: { title: "Mikro Ses Efektleri", body: "Tarayıcı WebAudio sentezleyicisi ile sekme değişimi ve bildirimlerde hafif sci-fi tınılar üretir (varsayılan kapalı)." },
    set_office_roam: { title: "Ofis Boşta Dolaşım", body: "Boştaki ajanların ara sıra kahve alanına veya kütüphaneye uğrayıp masasına dönmesini sağlar." },
    set_hud_fx: { title: "Fiziksel Duvar Tableti HUD", body: "OpenGL duvar tabletine (/ws/synapse) anında BOOT, WAKE veya STANDBY animasyon sinyali gönderir." },
    set_ai_mode: { title: "Yapay Zeka Çalışma Modu", body: "local_only yalnızca yerel 30B+1.7B kullanır; hybrid açıkça izin verilen durumlarda bulut köprüsünü etkinleştirir." },
    set_react_steps: { title: "Maksimum ReAct Adımı", body: "ExecutiveLoop'un tek bir kullanıcı sorusunda en fazla kaç düşünme/araç döngüsü kurabileceğini belirler (2-12)." },
    set_parallel: { title: "Paralel Kodlayıcı Slotu", body: "DevCompany DAG dalgalarında aynı anda çalışabilecek kodlayıcı sayısını ayarlar (Ryzen 32GB için 1 veya 2)." },
    set_qa_rounds: { title: "Maksimum QA Oto-Tamir Turu", body: "PULSE ajanının bwrap hata çıktısına göre kodu otomatik düzeltmeyi kaç tur deneyeceğini belirler (1-6)." },
    set_review_score: { title: "Denetçi Minimum Onay Puanı", body: "SENTINEL Baş Denetçisinin bir dalı CEO onayına göndermesi için gereken asgari kalite puanıdır (60-100)." },
    set_nightly: { title: "Gece Otonom Ar-Ge Zamanlayıcı", body: "NOCTURNE arka plan taramasının aktifliğini ve izin verilen maksimum CPU sıcaklık sınırını (°C) canlı günceller." },
    set_registration: { title: "Ağdan Yeni Üye Kaydı", body: "Açıkken ZeroTier/LAN ağına bağlanan kişiler giriş ekranından 'user' yetkili hesap açıp yalnızca Sohbet ekranına erişebilir." },
    users_overview: { title: "Çok Kullanıcılı RBAC & Performans", body: "Kayıtlı her kullanıcının kaç sohbet açtığını, ortalama TTFT (ilk token) gecikmesini, tok/s üretim hızını ve tüm konuşmalarını görürsün." },
    users_inspector: { title: "Konuşma & Performans Denetçisi", body: "Seçtiğin kullanıcının sohbet geçmişini satır satır inceleyebilir, model/gecikme verilerini görebilir veya hesabı askıya alabilirsin." },
    user_prefs_btn: { title: "Dil, Tema & Şifre", body: "Sohbet ekranını Türkçe/İngilizce yapabilir, Gemini karanlık/aydınlık temasını seçebilir ve şifreni değiştirebilirsin." },
  },
  en: {
    tel_models: { title: "Active Dual-LLM Pipeline", body: "Shows primary coding/reasoning engine Qwen3-Coder-30B-A3B (:8081), reflex sidecar Qwen3-1.7B (:8084), and runtime version." },
    tel_cpu: { title: "CPU Package Temp", body: "Live Ryzen 7 5825U die temperature. Nightly R&D idles above the configured thermal threshold (default 58°C)." },
    tel_ram: { title: "System RAM Usage", body: "Real-time consumption across the 32 GB DDR4 unified host memory." },
    tel_gtt: { title: "Vulkan GTT VRAM", body: "Unified GPU memory footprint of loaded GGUF weights inside the 24 GiB Vulkan allocation." },
    tel_ws: { title: "SynapseBus WebSocket", body: "Real-time bidirectional event stream status between Studio OS and JARVIS FastAPI brain." },
    cmd_palette: { title: "Command Palette (⌘K)", body: "Press Cmd+K or Ctrl+K anywhere for instant workspace switching and Virtual Office workflow demo." },
    lan_token: { title: "LAN Zero-Trust Token", body: "Stores the 64-char X-Jarvis-Token secret required for authenticated LAN REST & WebSocket requests." },

    chat_sessions: { title: "Persistent Chat Sessions", body: "All threads live in PostgreSQL. Pin (★), rename, search, or delete sessions at any time." },
    chat_search: { title: "Thread Search", body: "Instantly filters stored conversation titles and message history." },
    mode_auto: { title: "Auto Router (Gears 1-3)", body: "Deterministic <1ms CortexRouter picks 1.7B fast reflex, 30B tool loop, or local code intelligence." },
    mode_fast: { title: "Fast 1.7B Mode", body: "Bypasses heavy tool loops and streams straight from Qwen3-1.7B at ~175 ms TTFT." },
    mode_deep: { title: "Deep Research Mode", body: "Chains local SearXNG search, AST code tools, and temporal memory for structured cited answers." },

    ide_project: { title: "Repositories & Git Clone", body: "Switch registered DevCompany projects or use '+ Project' to clone a Git URL / mount a host repo." },
    ide_tree: { title: "Repository File Tree", body: "Scans project source files (hiding .venv/.git). Click any file to inspect it in the tabbed viewer." },
    ide_editor: { title: "Context-Aware Code Viewer", body: "Highlight any code lines in the viewer to attach exact selection context to the right-side IDE agent." },
    ide_terminal: { title: "Isolated Sandbox Terminal", body: "Runs checks inside an ephemeral git worktree + bwrap (--unshare-net) cage without touching main." },
    ide_lint: { title: "Ruff Lint Check", body: "Executes configured lint checks inside the network-disabled bwrap sandbox." },
    ide_pytest: { title: "Pytest Suite Check", body: "Executes project unit tests inside an isolated temporary worktree." },
    ide_diff: { title: "Git Diff & CEO Merge Gate", body: "Inspect colorized unified diffs prepared in worktrees and merge (--no-ff) or reject with one click." },
    ide_agent: { title: "IDE Coding Agent", body: "Ask instant questions about the open file (Instant Analysis) or dispatch an isolated worktree coding task." },

    hq_office: { title: "60 FPS Virtual Office Game", body: "Live visualization of all 7 specialists moving between zones, speech bubbles, and data packet handoffs. Click any agent to inspect." },
    hq_theme_cyber: { title: "Cyber-Tech HQ Mode", body: "Dark glass rooms, glowing circuit pathways, arc-reactor CEO hub, and holographic workstations." },
    hq_theme_pixel: { title: "Pixel Startup Mode", body: "Retro 16-bit tile office with pixel characters, whiteboard, potted plants, and steaming coffee bar." },
    hq_demo: { title: "Live Workflow Demo", body: "Plays an animated end-to-end showcase across ATLAS -> NOVA/ORION -> PULSE -> SENTINEL -> CEO." },
    hq_roster: { title: "7-Specialist Roster", body: "ATLAS, NOVA, ORION, PULSE, SENTINEL, VANGUARD, and NOCTURNE. Click any card for 1-on-1 controls." },
    hq_dag_mission: { title: "Full 5-Agent DAG Mission", body: "Architect splits tasks into a DAG -> 2 parallel coders implement -> QA runs bwrap fixes -> Reviewer scores -> CEO Gate." },
    hq_directives: { title: "CEO Directive Center", body: "Global, Project, and Agent directives saved here are automatically injected into mission & consult prompts." },
    hq_merge_gate: { title: "CEO Merge Gate", body: "Passed branches never auto-merge to main without explicit human CEO approval (--no-ff)." },
    hq_feed: { title: "Live Office Event Feed", body: "Real-time chronological audit trail of agent state changes, consultations, and handoffs." },

    drawer_activity: { title: "Agent Activity History", body: "Chronological log of all past and live tasks handled by this specialist." },
    drawer_consult: { title: "1-on-1 Consult (Read-Only)", body: "Chat directly with this specialist using their role persona, optional RepoMap context, and active directives." },
    drawer_solo: { title: "Assign Solo Worktree Task", body: "Give a standalone engineering task to this single specialist inside a safe isolated git worktree." },
    drawer_directive: { title: "Agent Custom Directive", body: "Persistent custom instructions always applied to this specific specialist." },

    mem_autonomy: { title: "Local Autonomy & KPIs", body: "Tracks percentage of turns completed 100% locally alongside engineering lessons and knowledge cache hits." },
    mem_nightly: { title: "NOCTURNE Nightly R&D", body: "When idle & below thermal limits, scans AST test gaps/lint failures and prepares jarvis/nightly-* branches." },
    mem_graph: { title: "Temporal pgvector Graph", body: "Bi-temporal HNSW semantic memory that supersedes outdated facts cleanly rather than overwriting history." },

    set_lang: { title: "Interface Language (TR / EN)", body: "Switches all UI labels, tooltips, and office zones instantly between Turkish and English." },
    set_theme: { title: "Command Center Theme", body: "Instantly applies one of 5 sci-fi dark or daylight OS color palettes across every panel." },
    set_scale: { title: "UI Density", body: "Scales typography and spacing across Compact, Standard, and Large workstation presets." },
    set_help: { title: "Show ? Help Badges", body: "Toggles interactive '?' guidance badges next to controls throughout the workspace." },
    set_glow: { title: "HUD Neon Glow & Grid", body: "Controls glassmorphic glow shadows, reactor ring animations, and sci-fi grid backdrops." },
    set_sfx: { title: "Micro Audio Feedback", body: "Optional zero-dependency WebAudio subtle clicks & chimes on actions (off by default)." },
    set_office_roam: { title: "Idle Office Roaming", body: "Allows idle specialists to periodically stroll to the coffee lounge or research library." },
    set_hud_fx: { title: "Physical Wall Tablet HUD", body: "Broadcasts BOOT, WAKE, or STANDBY animations directly to the OpenGL wall tablet via SynapseBus." },
    set_ai_mode: { title: "AI Execution Mode", body: "local_only enforces 100% offline 30B+1.7B execution; hybrid permits explicit cloud bridge escalation." },
    set_react_steps: { title: "Max ReAct Steps", body: "Maximum reasoning/tool-call loop depth allowed per single chat turn (2-12)." },
    set_parallel: { title: "Parallel Coder Slots", body: "Maximum concurrent coder waves inside DevCompany DAGs (1 or 2 for 32GB unified memory)." },
    set_qa_rounds: { title: "Max QA Auto-Fix Rounds", body: "How many bwrap failure-diagnosis & self-repair iterations PULSE can run per mission (1-6)." },
    set_review_score: { title: "Reviewer Min Score", body: "Minimum audit score (60-100) SENTINEL requires before forwarding a branch to the CEO Gate." },
    set_nightly: { title: "Nightly R&D Scheduler", body: "Toggles autonomous NOCTURNE background R&D and configures its max safe CPU temperature (°C)." },
    set_registration: { title: "Public Network Registration", body: "When enabled, users on your LAN or ZeroTier network can register a restricted 'user' account with access to Chat & Theme settings only." },
    users_overview: { title: "Multi-User RBAC & Telemetry", body: "Inspect per-user sessions, average TTFT latency, tok/s generation throughput, token consumption, and audit logs." },
    users_inspector: { title: "Transcript & Performance Inspector", body: "Review any user's conversations turn-by-turn along with per-response model & speed metrics." },
    user_prefs_btn: { title: "Language, Theme & Password", body: "Customize your chat language, theme, UI density, and account password." },
  },
};

export function helpBadgeHtml(key, extraClass = "") {
  return `<span class="help-q ${extraClass}" tabindex="0" role="button" aria-label="Bilgi" data-help="${key}">?</span>`;
}

export function initHelpTooltipPortal() {
  if (document.getElementById("jarvis-tooltip-portal")) return;
  const portal = document.createElement("div");
  portal.id = "jarvis-tooltip-portal";
  portal.className = "hud-tooltip hidden";
  portal.innerHTML = `<div class="hud-tooltip-title"></div><div class="hud-tooltip-body"></div>`;
  document.body.appendChild(portal);

  let showTimer = null;
  let activeEl = null;

  const positionAt = (target) => {
    const r = target.getBoundingClientRect();
    portal.classList.remove("hidden");
    const pw = portal.offsetWidth || 260;
    const ph = portal.offsetHeight || 88;
    let left = r.left + r.width / 2 - pw / 2;
    left = Math.max(10, Math.min(window.innerWidth - pw - 10, left));
    let top = r.bottom + 8;
    if (top + ph > window.innerHeight - 10) {
      top = Math.max(10, r.top - ph - 8);
    }
    portal.style.left = `${Math.round(left)}px`;
    portal.style.top = `${Math.round(top)}px`;
  };

  const showFor = (target) => {
    const key = target.dataset.help;
    if (!key) return;
    const lang = loadUiPrefs().lang || "tr";
    const entry = HELP_TOOLTIPS[lang]?.[key] || HELP_TOOLTIPS.tr[key];
    if (!entry) return;
    activeEl = target;
    portal.querySelector(".hud-tooltip-title").textContent = entry.title;
    portal.querySelector(".hud-tooltip-body").textContent = entry.body;
    positionAt(target);
  };

  const hide = () => {
    if (showTimer) {
      clearTimeout(showTimer);
      showTimer = null;
    }
    activeEl = null;
    portal.classList.add("hidden");
  };

  document.addEventListener("mouseover", (e) => {
    const badge = e.target.closest?.("[data-help]");
    if (!badge) return;
    if (showTimer) clearTimeout(showTimer);
    showTimer = setTimeout(() => showFor(badge), 60);
  });

  document.addEventListener("mouseout", (e) => {
    const badge = e.target.closest?.("[data-help]");
    if (badge && badge === activeEl) hide();
    else if (badge && showTimer) {
      clearTimeout(showTimer);
      showTimer = null;
    }
  });

  document.addEventListener("focusin", (e) => {
    const badge = e.target.closest?.("[data-help]");
    if (badge) showFor(badge);
  });

  document.addEventListener("focusout", (e) => {
    const badge = e.target.closest?.("[data-help]");
    if (badge) hide();
  });

  document.addEventListener("click", (e) => {
    const badge = e.target.closest?.("[data-help]");
    if (badge) {
      e.preventDefault();
      e.stopPropagation();
      showFor(badge);
    } else if (!e.target.closest?.("#jarvis-tooltip-portal")) {
      hide();
    }
  });
}
