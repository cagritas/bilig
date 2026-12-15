const I18N = {
  tr: {
    nav_arch: "Mimari",
    nav_agents: "7 Uzman Ajan",
    nav_apps: "Mobil & Masaüstü",
    nav_deploy: "Kurulum",
    hero_badge: "Açık Kaynak Yerel Yapay Zeka İşletim Sistemi",
    hero_title_1: "Tamamen Yerel. ",
    hero_title_2: "Egemen Yapay Zeka Stüdyosu.",
    hero_desc:
      "BILIG, AMD/Linux veya yerel sunucunuzda Qwen3-Coder 30B + Qwen3-1.7B + PostgreSQL pgvector hafızayı birleştiren, 7 Öztürkçe uzman ajanlı sanal yazılım şirketi ve zero-trust BYOS iOS/macOS/Android uygulaması sunan açık kaynak AI çekirdeğidir.",
    cta_github: "GitHub'da İncele",
    cta_mobile: "Uygulama ile Bağlan (BYOS)",
    cta_hf: "HuggingFace Modeller",
    m1_lbl: "Dual-Gear Yerel LLM",
    m2_lbl: "Öztürkçe Uzman Kadro",
    m3_lbl: "Zero-Trust Koruma",
    arch_kicker: "Sovereign Stack",
    arch_title: "Genel Vitrin + Korumalı API Mimarisi",
    arch_sub:
      "Bu alan adı açık kaynak projeyi sergiler; yönetim paneli tünel üzerinden gizlidir ve LLM çekirdeği yalnızca Davet Anahtarı + PBKDF2 oturumuna sahip uygulamalara açılır.",
    agents_kicker: "Sanal Yazılım Şirketi",
    agents_title: "7 Öztürkçe Uzman Yapay Zeka Kadrosu",
    agents_sub:
      "İzole git worktree'leri üzerinde paralel kodlama, zorunlu QA onarımı ve yönetici Merge onayı ile otonom geliştirme.",
    deploy_kicker: "Self-Host & BYOS",
    deploy_title: "Kendi Sunucuna 3 Dakikada Kur",
    deploy_sub:
      "Depoyu klonla, GPU/APU çekirdeğini ayağa kaldır, Cloudflare Tunnel'ını bağla ve iOS/macOS/Android uygulamasını kendi sunucu adresine yönlendir.",
    btn_copy: "Kopyala",
    copied: "Kopyalandı!",
    modal_title: "BILIG Uygulamasını Bu Sunucuya Bağla",
    modal_desc:
      "BILIG mobil ve macOS uygulaması açık kaynak BYOS (Bring Your Own Server) mimarisiyle çalışır. Herhangi bir kendi kurduğun sunucuya bağlanabilirsin:",
    modal_url_lbl: "Sunucu Adresi (Server URL)",
    modal_note:
      "Güvenlik Notu: Yeni kullanıcı kayıtları Davet Anahtarı (Invite Key / blg-...) gerektirir. Sunucu sahibi misafirlerine Studio → Ayarlar → Mobil Eşleştirme bölümünden davet linki paylaşabilir.",
    modal_open_app: "BILIG Uygulamasında Aç",
    online_prefix: "Çekirdek Çevrimiçi",
    offline_prefix: "Vitrin Modu",
  },
  en: {
    nav_arch: "Architecture",
    nav_agents: "7 Specialists",
    nav_apps: "Mobile & Desktop",
    nav_deploy: "Quickstart",
    hero_badge: "Open-Source Sovereign AI Operating System",
    hero_title_1: "Fully Local. ",
    hero_title_2: "Zero-Cloud AI Studio.",
    hero_desc:
      "BILIG is an open-source sovereign AI brain combining Qwen3-Coder 30B + Qwen3-1.7B dual-gear inference, PostgreSQL pgvector memory, a 7-agent autonomous software company, and a native Flutter iOS/macOS/Android BYOS app.",
    cta_github: "View on GitHub",
    cta_mobile: "Connect with App (BYOS)",
    cta_hf: "HuggingFace Benchmarks",
    m1_lbl: "Dual-Gear Local LLM",
    m2_lbl: "Autonomous Agents",
    m3_lbl: "Tunnel & RBAC Guard",
    arch_kicker: "Sovereign Stack",
    arch_title: "Public Showcase + Zero-Trust API Gateway",
    arch_sub:
      "This public URL presents the open-source project while keeping operator consoles hidden over the tunnel and guarding LLM endpoints behind Invite Keys and PBKDF2 bearer sessions.",
    agents_kicker: "Autonomous Software House",
    agents_title: "7 Specialized AI Agents",
    agents_sub:
      "Parallel isolated git worktrees, mandatory QA self-healing loops, security scoring, and human CEO merge approval.",
    deploy_kicker: "Self-Host & BYOS",
    deploy_title: "Run on Your Own Hardware",
    deploy_sub:
      "Clone the repository, start the FastAPI + llama.cpp brain, attach your own Cloudflare Tunnel domain, and point the BILIG mobile app to your URL.",
    btn_copy: "Copy",
    copied: "Copied!",
    modal_title: "Pair BILIG App to This Instance",
    modal_desc:
      "The BILIG iOS, macOS, and Android app follows a universal Bring-Your-Own-Server (BYOS) model. Enter any self-hosted endpoint in onboarding:",
    modal_url_lbl: "Server URL",
    modal_note:
      "Zero-Trust Protection: Registration over public tunnels requires a Server Invite Key (blg-...) shared privately by the server owner inside Studio → Settings → Mobile Pairing.",
    modal_open_app: "Open in BILIG App",
    online_prefix: "Brain Live",
    offline_prefix: "Showcase Mode",
  },
};

const AGENTS = [
  { code: "KURGU", role_tr: "Baş Mimar", role_en: "Chief Architect", desc_tr: "Görevleri analiz eder, sistem planını ve dosya sınırlarını kurgular.", desc_en: "Decomposes specs, architects modules, and defines clean file boundaries." },
  { code: "ETKIN", role_tr: "Çekirdek & API Kodlayıcı", role_en: "Backend & API Coder", desc_tr: "İzole worktree üzerinde servis ve endpoint implementasyonu yapar.", desc_en: "Implements core backend services and endpoints inside isolated worktrees." },
  { code: "OCAK", role_tr: "Sistem, DevOps & RAG", role_en: "Systems & RAG Engineer", desc_tr: "Altyapı, veritabanı şeması ve vektör hafıza entegrasyonunu kurar.", desc_en: "Builds infra automation, schemas, and pgvector RAG pipelines." },
  { code: "KESKIN", role_tr: "QA & Test Uzmanı", role_en: "QA & Test Engineer", desc_tr: "Otomatik testler çalıştırır ve hataları kendisi onarım döngüsüne sokar.", desc_en: "Executes test suites and drives deterministic self-healing rounds." },
  { code: "KALKAN", role_tr: "Güvenlik & Kod Denetçisi", role_en: "Security Reviewer", desc_tr: "Zafiyet taraması yapar, 0–100 güvenlik skoru olmadan Merge onaylamaz.", desc_en: "Audits diffs for vulnerabilities and enforces strict quality gates." },
  { code: "ULAK", role_tr: "Derin Araştırma & Doküman", role_en: "Deep Research & Docs", desc_tr: "Yerel SearXNG + doküman grafiğiyle çoklu kaynak sentezi üretir.", desc_en: "Synthesizes local SearXNG web & repo knowledge with citations." },
  { code: "ALTAN", role_tr: "Gece Otonom Ar-Ge Lideri", role_en: "Nightly Evolution Lead", desc_tr: "Termal bütçe içinde projeleri tarayıp sabah için PR hazırlar.", desc_en: "Runs overnight R&D within thermal limits and prepares reviewable branches." },
];

let currentLang = navigator.language?.toLowerCase().startsWith("tr") ? "tr" : "en";

function renderAgents() {
  const grid = document.getElementById("agents-grid");
  if (!grid) return;
  grid.innerHTML = AGENTS.map((a) => `
    <div class="card">
      <span class="card-badge">${a.code}</span>
      <h3>${currentLang === "tr" ? a.role_tr : a.role_en}</h3>
      <p>${currentLang === "tr" ? a.desc_tr : a.desc_en}</p>
    </div>
  `).join("");
}

function applyLang(lang) {
  currentLang = lang;
  const dict = I18N[lang] || I18N.en;
  document.documentElement.lang = lang;
  document.querySelectorAll("[data-i18n]").forEach((el) => {
    const key = el.getAttribute("data-i18n");
    if (dict[key]) el.textContent = dict[key];
  });
  const toggleBtn = document.getElementById("btn-lang-toggle");
  if (toggleBtn) toggleBtn.textContent = lang === "tr" ? "EN" : "TR";
  renderAgents();
}

async function probeDiscovery() {
  const chip = document.getElementById("live-status-text");
  const verEl = document.getElementById("core-version");
  const instEl = document.getElementById("core-instance");
  const urlInput = document.getElementById("modal-server-url");
  const deepLink = document.getElementById("modal-deeplink");

  const origin = window.location.origin;
  if (urlInput) urlInput.value = origin;
  if (deepLink) deepLink.href = `bilig://connect?url=${encodeURIComponent(origin)}`;

  try {
    const res = await fetch("/v1/discovery", { cache: "no-store" });
    if (!res.ok) throw new Error("http");
    const data = await res.json();
    const dict = I18N[currentLang] || I18N.en;
    if (chip) chip.textContent = `${dict.online_prefix} · v${data.version || "8.0.0"}`;
    if (verEl) verEl.textContent = `v${data.version || "8.0.0"}`;
    if (instEl) instEl.textContent = data.instance_name || "BILIG Sovereign AI";
  } catch {
    const dict = I18N[currentLang] || I18N.en;
    if (chip) chip.textContent = dict.offline_prefix;
  }
}

function startNeuralCanvas() {
  const canvas = document.getElementById("neural-canvas");
  if (!canvas) return;
  const ctx = canvas.getContext("2d");
  let w = 0;
  let h = 0;
  const resize = () => {
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    w = canvas.clientWidth || 340;
    h = canvas.clientHeight || 320;
    canvas.width = w * dpr;
    canvas.height = h * dpr;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  };
  resize();
  window.addEventListener("resize", resize);

  const nodes = Array.from({ length: 28 }, (_, i) => ({
    angle: (i / 28) * Math.PI * 2,
    radius: 62 + (i % 4) * 20,
    speed: 0.004 + (i % 5) * 0.0014,
    size: 2.2 + (i % 3) * 1.1,
  }));

  let t = 0;
  function draw() {
    t += 0.016;
    ctx.clearRect(0, 0, w, h);
    const cx = w / 2;
    const cy = h / 2;

    // Outer orbital rings
    [118, 88, 56].forEach((r, idx) => {
      ctx.beginPath();
      ctx.strokeStyle = idx === 1 ? "rgba(34, 211, 238, 0.22)" : "rgba(230, 57, 70, 0.25)";
      ctx.lineWidth = 1.2;
      ctx.setLineDash(idx === 1 ? [6, 8] : []);
      ctx.arc(cx, cy, r, t * (idx % 2 === 0 ? 0.35 : -0.45), t * (idx % 2 === 0 ? 0.35 : -0.45) + Math.PI * 1.65);
      ctx.stroke();
    });
    ctx.setLineDash([]);

    // Core glow
    const grad = ctx.createRadialGradient(cx, cy, 4, cx, cy, 52 + Math.sin(t * 2) * 5);
    grad.addColorStop(0, "rgba(255, 130, 145, 0.95)");
    grad.addColorStop(0.45, "rgba(230, 57, 70, 0.55)");
    grad.addColorStop(1, "rgba(230, 57, 70, 0)");
    ctx.fillStyle = grad;
    ctx.beginPath();
    ctx.arc(cx, cy, 58, 0, Math.PI * 2);
    ctx.fill();

    // Orbiting particles & synapses
    const pts = nodes.map((n) => {
      const a = n.angle + t * n.speed * 60 * 0.04;
      const rr = n.radius + Math.sin(t * 1.8 + n.angle) * 6;
      return { x: cx + Math.cos(a) * rr, y: cy + Math.sin(a) * rr, s: n.size };
    });

    ctx.strokeStyle = "rgba(34, 211, 238, 0.14)";
    ctx.lineWidth = 0.9;
    for (let i = 0; i < pts.length; i += 2) {
      const p1 = pts[i];
      const p2 = pts[(i + 5) % pts.length];
      ctx.beginPath();
      ctx.moveTo(p1.x, p1.y);
      ctx.lineTo(p2.x, p2.y);
      ctx.stroke();
    }

    pts.forEach((p, idx) => {
      ctx.fillStyle = idx % 3 === 0 ? "#22d3ee" : "#ff6b78";
      ctx.beginPath();
      ctx.arc(p.x, p.y, p.s, 0, Math.PI * 2);
      ctx.fill();
    });

    // Center monogram
    ctx.fillStyle = "#ffffff";
    ctx.font = "800 15px -apple-system, BlinkMacSystemFont, sans-serif";
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText("BILIG", cx, cy);

    requestAnimationFrame(draw);
  }
  draw();
}

document.addEventListener("DOMContentLoaded", () => {
  applyLang(currentLang);
  probeDiscovery();
  startNeuralCanvas();

  document.getElementById("btn-lang-toggle")?.addEventListener("click", () => {
    applyLang(currentLang === "tr" ? "en" : "tr");
    probeDiscovery();
  });

  const modal = document.getElementById("connect-modal");
  document.querySelectorAll("[data-open-connect]").forEach((btn) => {
    btn.addEventListener("click", () => modal?.classList.remove("hidden"));
  });
  document.getElementById("btn-close-modal")?.addEventListener("click", () => {
    modal?.classList.add("hidden");
  });
  modal?.addEventListener("click", (e) => {
    if (e.target === modal) modal.classList.add("hidden");
  });

  document.getElementById("btn-copy-quickstart")?.addEventListener("click", async (e) => {
    const code = document.getElementById("quickstart-code")?.textContent || "";
    try {
      await navigator.clipboard.writeText(code.trim());
      const btn = e.currentTarget;
      const old = btn.textContent;
      btn.textContent = I18N[currentLang].copied;
      setTimeout(() => (btn.textContent = old), 1600);
    } catch {}
  });

  document.getElementById("btn-copy-server-url")?.addEventListener("click", async (e) => {
    const val = document.getElementById("modal-server-url")?.value || "";
    try {
      await navigator.clipboard.writeText(val);
      const btn = e.currentTarget;
      const old = btn.textContent;
      btn.textContent = I18N[currentLang].copied;
      setTimeout(() => (btn.textContent = old), 1600);
    } catch {}
  });
});
