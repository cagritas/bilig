/**
 * JARVIS Unified AI OS Shell (/studio/app.js) — v6.1.0
 */

import { ChatView } from "./js/chat_view.js";
import { CompanyHqView } from "./js/company_hq.js";
import {
  applyTranslations,
  applyUiPrefsToDom,
  initHelpTooltipPortal,
  loadUiPrefs,
  playUiSfx,
} from "./js/i18n_and_help.js";
import { escapeHtml, renderColorizedDiff } from "./js/markdown.js";
import { SettingsView } from "./js/settings_view.js";
import { WorkspaceView } from "./js/workspace_view.js";

const TOKEN_KEY = "jarvis_hud_token";
const ACTIVE_TAB_KEY = "jarvis_os_tab";

function initTokenFromUrl() {
  const params = new URLSearchParams(window.location.search);
  const urlTok = params.get("token");
  if (urlTok) {
    localStorage.setItem(TOKEN_KEY, urlTok.trim());
    params.delete("token");
    const cleanUrl = window.location.pathname + (params.toString() ? `?${params.toString()}` : "");
    window.history.replaceState({}, "", cleanUrl);
  }
}

class JarvisStudioOS {
  constructor() {
    initTokenFromUrl();
    const prefs = loadUiPrefs();
    applyUiPrefsToDom(prefs);
    initHelpTooltipPortal();
    applyTranslations(prefs.lang);

    this.token = localStorage.getItem(TOKEN_KEY) || "";
    this.activeTab = localStorage.getItem(ACTIVE_TAB_KEY) || "chat";
    this.ws = null;
    this.wsBoundSession = null;
    this.pendingApproval = null;

    const ctx = {
      api: (path, opts) => this.api(path, opts),
      sendWs: (payload) => this.sendWs(payload),
      bindWsSession: (sid) => this.bindWsSession(sid),
      toast: (msg, kind) => this.toast(msg, kind),
      switchTab: (tab) => this.switchTab(tab),
    };

    this.chatView = new ChatView(ctx);
    this.workspaceView = new WorkspaceView(ctx);
    this.companyView = new CompanyHqView(ctx);
    this.settingsView = new SettingsView(ctx);

    this._bindGlobalControls();
    this.connectWs();
    this.switchTab(this.activeTab);
    this.refreshHealth();
    this.chatView.init();
    this.workspaceView.init();
    this.refreshMemoryAndNightly();
  }

  _bindGlobalControls() {
    document.querySelectorAll("[data-nav-tab]").forEach((btn) => {
      btn.addEventListener("click", () => {
        playUiSfx("click");
        this.switchTab(btn.dataset.navTab);
      });
    });

    document.getElementById("btn-token-modal")?.addEventListener("click", () => {
      const inp = document.getElementById("inp-lan-token");
      if (inp) inp.value = this.token;
      document.getElementById("modal-token")?.classList.remove("hidden");
    });
    document.getElementById("btn-close-token-modal")?.addEventListener("click", () => {
      document.getElementById("modal-token")?.classList.add("hidden");
    });
    document.getElementById("form-lan-token")?.addEventListener("submit", (e) => {
      e.preventDefault();
      const val = document.getElementById("inp-lan-token")?.value.trim() || "";
      this.token = val;
      localStorage.setItem(TOKEN_KEY, val);
      document.getElementById("modal-token")?.classList.add("hidden");
      this.connectWs();
      this.refreshHealth();
      this.chatView.init();
      this.workspaceView.init();
      this.companyView.refreshAll();
      this.settingsView.onTabActivated();
    });

    document.getElementById("btn-gate-approve")?.addEventListener("click", () => this.resolveGateApproval(true));
    document.getElementById("btn-gate-deny")?.addEventListener("click", () => this.resolveGateApproval(false));

    document.getElementById("btn-mem-recall")?.addEventListener("click", () => this.recallMemory());
    document.getElementById("form-mem-remember")?.addEventListener("submit", (e) => {
      e.preventDefault();
      this.rememberFact();
    });
    document.getElementById("btn-run-nightly-now")?.addEventListener("click", () => this.runNightlyNow());

    // Cmd+K / Ctrl+K command palette
    const elCmd = document.getElementById("modal-cmdk");
    const openCmdk = () => elCmd?.classList.remove("hidden");
    document.getElementById("btn-open-cmdk")?.addEventListener("click", (e) => {
      if (e.target.closest?.("[data-help]")) return;
      openCmdk();
    });
    elCmd?.addEventListener("click", (e) => {
      if (e.target === elCmd) elCmd.classList.add("hidden");
    });
    document.addEventListener("keydown", (e) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        elCmd?.classList.contains("hidden") ? openCmdk() : elCmd?.classList.add("hidden");
      } else if (e.key === "Escape") {
        elCmd?.classList.add("hidden");
      }
    });
    document.querySelectorAll("[data-cmdk-action]").forEach((btn) => {
      btn.addEventListener("click", () => {
        elCmd?.classList.add("hidden");
        const act = btn.dataset.cmdkAction;
        if (act.startsWith("tab:")) {
          this.switchTab(act.slice(4));
        } else if (act === "new-chat") {
          this.switchTab("chat");
          this.chatView.createNewSession();
        } else if (act === "office-demo") {
          this.switchTab("company");
          setTimeout(() => this.companyView.office?.triggerDemoSequence(), 150);
        }
      });
    });
  }

  switchTab(tab) {
    this.activeTab = tab || "chat";
    localStorage.setItem(ACTIVE_TAB_KEY, this.activeTab);
    document.querySelectorAll("[data-nav-tab]").forEach((b) => {
      b.classList.toggle("active", b.dataset.navTab === this.activeTab);
    });
    document.querySelectorAll("[data-view-panel]").forEach((p) => {
      p.classList.toggle("hidden", p.dataset.viewPanel !== this.activeTab);
    });
    if (this.activeTab === "company") {
      this.companyView.onTabActivated();
    } else {
      this.companyView.onTabDeactivated();
    }
    if (this.activeTab === "workspace") {
      this.workspaceView.refreshProjects();
    }
    if (this.activeTab === "memory") {
      this.refreshMemoryAndNightly();
    }
    if (this.activeTab === "settings") {
      this.settingsView.onTabActivated();
    }
  }

  async api(path, opts = {}) {
    const headers = { ...(opts.headers || {}) };
    if (this.token) headers["X-Jarvis-Token"] = this.token;
    let body = opts.body;
    if (body && typeof body === "object" && !(body instanceof FormData)) {
      headers["Content-Type"] = "application/json";
      body = JSON.stringify(body);
    }
    const resp = await fetch(path, {
      method: opts.method || "GET",
      headers,
      body,
    });
    if (!resp.ok) {
      let detail = `HTTP ${resp.status}`;
      try {
        const j = await resp.json();
        detail = j.detail || detail;
      } catch {
        // ignore
      }
      throw new Error(detail);
    }
    return await resp.json();
  }

  connectWs() {
    if (this.ws && this.ws.readyState < 2) {
      this.ws.close();
    }
    const proto = window.location.protocol === "https:" ? "wss" : "ws";
    const qs = new URLSearchParams({ mode: "session" });
    if (this.token) qs.set("token", this.token);
    if (this.wsBoundSession) qs.set("session_id", this.wsBoundSession);
    const ws = new WebSocket(`${proto}://${window.location.host}/ws/synapse?${qs.toString()}`);

    ws.onopen = () => {
      this._setWsBadge(true);
      if (this.wsBoundSession) {
        this.sendWs({ type: "session.bind", payload: { session_id: this.wsBoundSession } });
      }
    };
    ws.onclose = () => {
      this._setWsBadge(false);
      setTimeout(() => this.connectWs(), 3500);
    };
    ws.onmessage = (evt) => {
      try {
        const env = JSON.parse(evt.data);
        this._dispatchSynapse(env);
      } catch {
        // ignore malformed frame
      }
    };
    this.ws = ws;
  }

  bindWsSession(sessionId) {
    this.wsBoundSession = sessionId;
    if (sessionId) {
      this.sendWs({ type: "session.bind", payload: { session_id: sessionId } });
    }
  }

  sendWs(obj) {
    if (!this.ws || this.ws.readyState !== WebSocket.OPEN) return false;
    this.ws.send(JSON.stringify(obj));
    return true;
  }

  _dispatchSynapse(env) {
    const et = env.event_type;
    if (et === "sys.telemetry") {
      this._renderTelemetry(env.payload || {});
      return;
    }
    if (et === "gate.approval_req") {
      this.pendingApproval = env.payload;
      this._openGateModal(env.payload);
      return;
    }
    if (et === "company.agent_activity" || et === "company.stage") {
      this.companyView.handleSynapseEvent(env);
      return;
    }
    this.chatView.handleSynapseEvent(env);
  }

  _setPillTextWithHelp(id, text, helpKey) {
    const el = document.getElementById(id);
    if (!el) return;
    el.innerHTML = `${escapeHtml(text)} <span class="help-q" tabindex="0" data-help="${helpKey}">?</span>`;
  }

  _setWsBadge(online) {
    const el = document.getElementById("top-ws-badge");
    if (!el) return;
    this._setPillTextWithHelp("top-ws-badge", online ? "SYNAPSE LIVE" : "OFFLINE", "tel_ws");
    el.classList.toggle("online", online);
  }

  _renderTelemetry(t) {
    if (t.cpu_temp_c != null) {
      this._setPillTextWithHelp("tel-cpu", `CPU ${Number(t.cpu_temp_c).toFixed(1)}°C`, "tel_cpu");
    }
    if (t.ram_used_gib != null && t.ram_total_gib != null) {
      this._setPillTextWithHelp(
        "tel-ram",
        `RAM ${Number(t.ram_used_gib).toFixed(1)}/${Number(t.ram_total_gib).toFixed(0)}G`,
        "tel_ram"
      );
    }
    if (t.gpu_vram_used_gib != null) {
      this._setPillTextWithHelp("tel-gtt", `GTT ${Number(t.gpu_vram_used_gib).toFixed(1)}G`, "tel_gtt");
    }
  }

  async refreshHealth() {
    try {
      const h = await this.api("/health");
      this._setPillTextWithHelp(
        "top-model-badge",
        `${h.models?.primary || "30B-A3B"} + ${h.models?.fast || "1.7B"} · v${h.version || "6.1.0"}`,
        "tel_models"
      );
      if (h.telemetry) this._renderTelemetry(h.telemetry);
    } catch {
      // ignore until token entered on remote LAN
    }
  }

  _openGateModal(req) {
    const modal = document.getElementById("modal-gatekeeper");
    if (!modal || !req) return;
    document.getElementById("gate-summary").textContent = req.summary_tr || `${req.tool_name}: ${req.action}`;
    const diffBox = document.getElementById("gate-diff");
    if (diffBox) {
      diffBox.innerHTML = req.diff_preview
        ? renderColorizedDiff(req.diff_preview)
        : `<pre class="md-pre">${escapeHtml(JSON.stringify(req.arguments || {}, null, 2))}</pre>`;
    }
    const challengeBox = document.getElementById("gate-challenge-box");
    const challengeInput = document.getElementById("gate-challenge-input");
    if (Number(req.tier) === 2) {
      challengeBox?.classList.remove("hidden");
      document.getElementById("gate-challenge-display").textContent = req.display_challenge_code || "****";
      if (challengeInput) challengeInput.value = "";
    } else {
      challengeBox?.classList.add("hidden");
    }
    modal.classList.remove("hidden");
  }

  async resolveGateApproval(approved) {
    if (!this.pendingApproval) return;
    const req = this.pendingApproval;
    const code = document.getElementById("gate-challenge-input")?.value.trim() || null;
    try {
      await this.api(`/v1/approvals/${req.approval_id}`, {
        method: "POST",
        body: {
          approval_id: req.approval_id,
          approved,
          challenge_code: code,
          source_channel: "studio",
        },
      });
      document.getElementById("modal-gatekeeper")?.classList.add("hidden");
      this.pendingApproval = null;
      playUiSfx("chime");
      this.toast(approved ? "Onay gönderildi!" : "İşlem reddedildi.", "info");
      this.companyView.refreshAll();
    } catch (err) {
      this.toast(`Onay hatası: ${err.message}`, "error");
    }
  }

  async refreshMemoryAndNightly() {
    try {
      const [autoRes, runsRes] = await Promise.all([
        this.api("/v1/company/autonomy"),
        this.api("/v1/company/nightly/runs?limit=12"),
      ]);
      const a = autoRes.analytics || {};
      const kpiEl = document.getElementById("mem-autonomy-kpis");
      if (kpiEl) {
        kpiEl.innerHTML = `
          <div class="kpi-box"><span>Yerel Otonomi</span><strong>${escapeHtml(a.local_autonomy_pct ?? 100)}%</strong></div>
          <div class="kpi-box"><span>Öğrenilmiş Ders</span><strong>${escapeHtml(a.lessons_count ?? 0)}</strong></div>
          <div class="kpi-box"><span>Bilgi Önbelleği</span><strong>${escapeHtml(a.cache_entries ?? 0)}</strong></div>
          <div class="kpi-box"><span>Toplam Görev</span><strong>${escapeHtml(a.missions_total ?? 0)}</strong></div>
        `;
      }
      const lEl = document.getElementById("mem-lessons-list");
      if (lEl) {
        const lessons = autoRes.lessons || [];
        lEl.innerHTML = lessons.length
          ? lessons
              .map(
                (l) =>
                  `<div class="lesson-item"><strong>${escapeHtml(l.error_signature)}</strong><p>${escapeHtml(
                    l.fix_pattern_tr
                  )}</p></div>`
              )
              .join("")
          : `<div class="muted-empty">Henüz kaydedilmiş mühendislik dersi yok.</div>`;
      }
      const nEl = document.getElementById("mem-nightly-runs");
      if (nEl) {
        const runs = runsRes.runs || [];
        nEl.innerHTML = runs.length
          ? runs
              .map(
                (r) => `
              <div class="mission-row">
                <div class="mission-row-hdr">
                  <strong>${escapeHtml(r.title)}</strong>
                  <span class="mission-status">${escapeHtml(r.status)}</span>
                </div>
                <div class="mission-meta">${escapeHtml(r.finding_kind)} · ${escapeHtml(r.summary_tr || "")}</div>
              </div>
            `
              )
              .join("")
          : `<div class="muted-empty">Henüz Gece Ar-Ge (NOCTURNE) taraması çalıştırılmadı.</div>`;
      }
    } catch {
      // ignore offline
    }
  }

  async recallMemory() {
    const q = document.getElementById("inp-mem-query")?.value.trim();
    const outEl = document.getElementById("mem-recall-results");
    if (!q || !outEl) return;
    try {
      const res = await this.api("/v1/memory/graph", {
        method: "POST",
        body: { action: "recall", query: q, include_history: true },
      });
      const facts = res.facts || [];
      outEl.innerHTML = facts.length
        ? facts
            .map(
              (f) => `
            <div class="fact-item">
              <span class="dir-scope">${escapeHtml(f.category)}</span>
              <strong>${escapeHtml(f.subject)}</strong>: ${escapeHtml(f.fact_text)}
            </div>
          `
            )
            .join("")
        : `<div class="muted-empty">Eşleşen zamansal gerçek bulunamadı.</div>`;
    } catch (err) {
      this.toast(err.message, "error");
    }
  }

  async rememberFact() {
    const category = document.getElementById("inp-mem-cat")?.value || "preference";
    const subject = document.getElementById("inp-mem-subj")?.value.trim();
    const fact_text = document.getElementById("inp-mem-text")?.value.trim();
    if (!subject || !fact_text) return;
    try {
      await this.api("/v1/memory/graph", {
        method: "POST",
        body: { action: "remember", category, subject, fact_text },
      });
      document.getElementById("inp-mem-text").value = "";
      this.toast("Kalıcı bilgi grafiğine işlendi!", "info");
    } catch (err) {
      this.toast(err.message, "error");
    }
  }

  async runNightlyNow() {
    try {
      await this.api("/v1/company/nightly/run", {
        method: "POST",
        body: { force: true },
      });
      this.toast("NOCTURNE taraması tamamlandı.", "info");
      this.refreshMemoryAndNightly();
    } catch (err) {
      this.toast(err.message, "error");
    }
  }

  toast(message, kind = "info") {
    const box = document.getElementById("toast-stack");
    if (!box) return;
    const item = document.createElement("div");
    item.className = `toast-item ${kind}`;
    item.textContent = message;
    box.appendChild(item);
    setTimeout(() => item.remove(), 3600);
  }
}

window.addEventListener("DOMContentLoaded", () => {
  window.jarvisOS = new JarvisStudioOS();
});
