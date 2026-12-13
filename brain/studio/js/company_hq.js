/**
 * Virtual AI Software Company HQ controller:
 * - 7-agent roster cards + 60 FPS Office Game canvas
 * - CEO Global/Project/Agent Directives CRUD
 * - Full 5-agent team Mission Launcher & CEO Merge Gate diffs
 * - Slide-over 1-on-1 Agent Inspector Drawer (Activity, Consult, Solo Task, Custom Directive)
 */

import { loadUiPrefs, playUiSfx } from "./i18n_and_help.js";
import { attachCodeCopyHandlers, escapeHtml, renderMarkdown } from "./markdown.js";
import { OFFICE_ZONES, VirtualOfficeGame } from "./office_game.js";

export class CompanyHqView {
  constructor(ctx) {
    this.ctx = ctx;
    this.agents = [];
    this.events = [];
    this.directives = [];
    this.missions = [];
    this.projects = [];
    this.selectedAgentId = null;
    this.consultHistory = new Map(); // agent_id -> [{role, text}]
    this.drawerTab = "activity";
    this.office = null;
    this._bindDom();
  }

  _bindDom() {
    this.elCanvas = document.getElementById("office-canvas");
    if (this.elCanvas) {
      this.office = new VirtualOfficeGame(this.elCanvas, (aid) => this.openAgentDrawer(aid));
      const prefs = loadUiPrefs();
      this.office.setPrefs({
        lang: prefs.lang,
        theme: prefs.officeTheme,
        showFps: prefs.officeShowFps,
        idleRoam: prefs.officeIdleRoam,
      });
      document.getElementById("btn-office-theme-cyber")?.classList.toggle("active", prefs.officeTheme !== "pixel");
      document.getElementById("btn-office-theme-pixel")?.classList.toggle("active", prefs.officeTheme === "pixel");
    }

    window.addEventListener("jarvis:prefs-changed", (e) => {
      const p = e.detail;
      if (!p || !this.office) return;
      this.office.setPrefs({
        lang: p.lang,
        theme: p.officeTheme,
        showFps: p.officeShowFps,
        idleRoam: p.officeIdleRoam,
      });
      document.getElementById("btn-office-theme-cyber")?.classList.toggle("active", p.officeTheme !== "pixel");
      document.getElementById("btn-office-theme-pixel")?.classList.toggle("active", p.officeTheme === "pixel");
      this.renderRoster();
    });

    document.getElementById("btn-office-theme-cyber")?.addEventListener("click", (e) => {
      if (e.target.closest?.("[data-help]")) return;
      playUiSfx("click");
      this.office?.setTheme("cyber");
      document.getElementById("btn-office-theme-cyber")?.classList.add("active");
      document.getElementById("btn-office-theme-pixel")?.classList.remove("active");
    });
    document.getElementById("btn-office-theme-pixel")?.addEventListener("click", (e) => {
      if (e.target.closest?.("[data-help]")) return;
      playUiSfx("click");
      this.office?.setTheme("pixel");
      document.getElementById("btn-office-theme-pixel")?.classList.add("active");
      document.getElementById("btn-office-theme-cyber")?.classList.remove("active");
    });
    document.getElementById("btn-office-demo")?.addEventListener("click", (e) => {
      if (e.target.closest?.("[data-help]")) return;
      playUiSfx("chime");
      this.office?.triggerDemoSequence();
    });

    document.getElementById("btn-close-agent-drawer")?.addEventListener("click", () => this.closeAgentDrawer());
    document.querySelectorAll("[data-drawer-tab]").forEach((btn) => {
      btn.addEventListener("click", (e) => {
        if (e.target.closest?.("[data-help]")) return;
        this.drawerTab = btn.dataset.drawerTab || "activity";
        this._syncDrawerTabs();
      });
    });

    document.getElementById("btn-agent-save-directive")?.addEventListener("click", () => this.saveAgentCustomDirective());
    document.getElementById("btn-agent-consult-send")?.addEventListener("click", () => this.sendConsultMessage());
    document.getElementById("form-agent-solo-task")?.addEventListener("submit", (e) => {
      e.preventDefault();
      this.submitSoloTask();
    });
    document.getElementById("form-company-directive")?.addEventListener("submit", (e) => {
      e.preventDefault();
      this.saveCompanyDirective();
    });
    document.getElementById("form-company-mission")?.addEventListener("submit", (e) => {
      e.preventDefault();
      this.launchTeamMission();
    });
  }

  onTabActivated() {
    this.office?.start();
    this.refreshAll();
  }

  onTabDeactivated() {
    this.office?.stop();
  }

  async refreshAll() {
    try {
      const [agRes, evRes, dirRes, mRes, pRes] = await Promise.all([
        this.ctx.api("/v1/company/agents"),
        this.ctx.api("/v1/company/agents/events?limit=40"),
        this.ctx.api("/v1/company/directives"),
        this.ctx.api("/v1/company/missions?limit=15"),
        this.ctx.api("/v1/company/projects"),
      ]);
      this.agents = agRes.agents || [];
      this.events = evRes.events || [];
      this.directives = dirRes.directives || [];
      this.missions = mRes.missions || [];
      this.projects = pRes.projects || [];

      this.office?.syncAgents(this.agents);
      this.renderRoster();
      this.renderFeed();
      this.renderDirectives();
      this.renderMissions();
      this.syncProjectSelects();
      if (this.selectedAgentId) this.renderDrawerDetails();
    } catch {
      // Offline / startup tolerance
    }
  }

  renderRoster() {
    const el = document.getElementById("hq-roster-grid");
    if (!el) return;
    const lang = loadUiPrefs().lang || "tr";
    el.innerHTML = this.agents
      .map((a) => {
        const zoneObj = OFFICE_ZONES[a.zone];
        const z = zoneObj ? (lang === "en" ? zoneObj.label_en : zoneObj.label_tr) : a.zone;
        const busy = a.status && a.status !== "idle";
        const stats = a.stats || {};
        return `
          <button type="button" class="agent-card ${busy ? "busy" : ""} ${
            this.selectedAgentId === a.agent_id ? "selected" : ""
          }" data-agent-card="${escapeHtml(a.agent_id)}">
            <div class="agent-card-top">
              <span class="agent-dot" style="background:${escapeHtml(a.avatar_color)}"></span>
              <strong>${escapeHtml(a.callsign)}</strong>
              <span class="agent-status-pill">${escapeHtml(a.status || "idle")}</span>
            </div>
            <div class="agent-role">${escapeHtml(a.role_title)}</div>
            <div class="agent-zone">${escapeHtml(z)} · Görev: ${stats.tasks_completed || 0} · Danışma: ${
              stats.consultations || 0
            }</div>
            <div class="agent-task-line">${escapeHtml(a.current_task || "Hazır — Birebir soru veya görev bekliyor")}</div>
          </button>
        `;
      })
      .join("");

    el.querySelectorAll("[data-agent-card]").forEach((card) => {
      card.addEventListener("click", () => this.openAgentDrawer(card.dataset.agentCard));
    });
  }

  renderFeed() {
    const el = document.getElementById("hq-event-feed");
    if (!el) return;
    if (!this.events.length) {
      el.innerHTML = `<div class="muted-empty">Henüz ajan olayı kaydedilmedi.</div>`;
      return;
    }
    el.innerHTML = this.events
      .slice(0, 25)
      .map(
        (ev) => `
        <div class="feed-row">
          <span class="feed-badge">${escapeHtml(String(ev.agent_id || "").toUpperCase())}</span>
          <span class="feed-summary">${escapeHtml(ev.summary)}</span>
        </div>
      `
      )
      .join("");
  }

  renderDirectives() {
    const el = document.getElementById("hq-directives-list");
    if (!el) return;
    if (!this.directives.length) {
      el.innerHTML = `<div class="muted-empty">Aktif CEO direktifi yok (yukarıdan Global, Proje veya Ajan kuralı ekleyebilirsiniz).</div>`;
      return;
    }
    el.innerHTML = this.directives
      .map(
        (d) => `
        <div class="directive-row">
          <div>
            <span class="dir-scope">${escapeHtml(d.scope.toUpperCase())}${d.target_id ? `:${escapeHtml(d.target_id)}` : ""}</span>
            <strong>${escapeHtml(d.title)}</strong>
            <div class="dir-content">${escapeHtml(d.content)}</div>
          </div>
          <button type="button" class="icon-btn danger" data-del-dir="${escapeHtml(d.id)}" title="Sil">×</button>
        </div>
      `
      )
      .join("");

    el.querySelectorAll("[data-del-dir]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        try {
          await this.ctx.api(`/v1/company/directives/${btn.dataset.delDir}`, { method: "DELETE" });
          this.refreshAll();
        } catch (err) {
          this.ctx.toast(err.message, "error");
        }
      });
    });
  }

  renderMissions() {
    const el = document.getElementById("hq-missions-list");
    if (!el) return;
    if (!this.missions.length) {
      el.innerHTML = `<div class="muted-empty">Henüz şirket görevi başlatılmadı.</div>`;
      return;
    }
    el.innerHTML = this.missions
      .slice(0, 8)
      .map((m) => {
        const waitCeo = m.status === "awaiting_ceo";
        return `
          <div class="mission-row">
            <div class="mission-row-hdr">
              <strong>${escapeHtml(m.title)}</strong>
              <span class="mission-status st-${escapeHtml(m.status)}">${escapeHtml(m.status)}</span>
            </div>
            <div class="mission-meta">${escapeHtml(m.project_slug)} · Branch: <code>${escapeHtml(m.branch_name || "-")}</code>${
              m.review_score ? ` · Skor: ${m.review_score}/100` : ""
            }</div>
            ${
              waitCeo
                ? `<div class="mission-ceo-actions">
                     <button type="button" class="btn-primary btn-sm" data-hq-approve="${escapeHtml(m.id)}" data-ok="1">CEO Onayı & Merge</button>
                     <button type="button" class="btn-danger btn-sm" data-hq-approve="${escapeHtml(m.id)}" data-ok="0">Reddet</button>
                   </div>`
                : ""
            }
          </div>
        `;
      })
      .join("");

    el.querySelectorAll("[data-hq-approve]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const ok = btn.dataset.ok === "1";
        try {
          await this.ctx.api(`/v1/company/missions/${btn.dataset.hqApprove}/approve`, {
            method: "POST",
            body: { approved: ok, source_channel: "studio_hq" },
          });
          this.ctx.toast(ok ? "Dal birlestirildi!" : "Gorev reddedildi.", "info");
          setTimeout(() => this.refreshAll(), 600);
        } catch (err) {
          this.ctx.toast(err.message, "error");
        }
      });
    });
  }

  syncProjectSelects() {
    const projectOpts = this.projects
      .map((p) => `<option value="${escapeHtml(p.slug)}">${escapeHtml(p.slug)}</option>`)
      .join("");
    const requiredOpts = this.projects.length ? projectOpts : `<option value="">Önce proje ekleyin</option>`;
    ["hq-mission-project", "drawer-solo-project"].forEach((id) => {
      const sel = document.getElementById(id);
      if (sel) sel.innerHTML = requiredOpts;
    });
    const consultSel = document.getElementById("drawer-consult-project");
    if (consultSel) {
      consultSel.innerHTML = `<option value="">Proje bağlamı (opsiyonel)</option>${projectOpts}`;
    }
  }

  async openAgentDrawer(agentId) {
    this.selectedAgentId = agentId;
    this.office?.setSelectedAgent(agentId);
    this.renderRoster();
    const drawer = document.getElementById("agent-inspector-drawer");
    drawer?.classList.remove("hidden");
    await this.renderDrawerDetails();
  }

  closeAgentDrawer() {
    this.selectedAgentId = null;
    this.office?.setSelectedAgent(null);
    document.getElementById("agent-inspector-drawer")?.classList.add("hidden");
    this.renderRoster();
  }

  _syncDrawerTabs() {
    document.querySelectorAll("[data-drawer-tab]").forEach((b) => {
      b.classList.toggle("active", b.dataset.drawerTab === this.drawerTab);
    });
    document.querySelectorAll("[data-drawer-pane]").forEach((p) => {
      p.classList.toggle("hidden", p.dataset.drawerPane !== this.drawerTab);
    });
  }

  async renderDrawerDetails() {
    if (!this.selectedAgentId) return;
    let ag = this.agents.find((a) => a.agent_id === this.selectedAgentId);
    let agEvents = [];
    try {
      const detail = await this.ctx.api(`/v1/company/agents/${this.selectedAgentId}`);
      if (detail.agent) ag = detail.agent;
      agEvents = detail.events || [];
    } catch {
      agEvents = this.events.filter((e) => e.agent_id === this.selectedAgentId);
    }
    if (!ag) return;

    const elTitle = document.getElementById("drawer-agent-title");
    const elSub = document.getElementById("drawer-agent-sub");
    const elPersona = document.getElementById("drawer-agent-persona");
    const elDir = document.getElementById("drawer-agent-directive");
    const elAct = document.getElementById("drawer-activity-list");

    if (elTitle) elTitle.textContent = `${ag.callsign} — ${ag.role_title}`;
    if (elSub) elSub.textContent = `${ag.department} · Durum: ${ag.status} · Model: ${ag.model_tier}`;
    if (elPersona) elPersona.textContent = ag.system_persona || "";
    if (elDir) elDir.value = ag.custom_directive || "";

    if (elAct) {
      elAct.innerHTML = agEvents.length
        ? agEvents
            .map(
              (ev) => `
              <div class="drawer-ev-item">
                <span class="drawer-ev-state">${escapeHtml(ev.state)}</span>
                <span>${escapeHtml(ev.summary)}</span>
              </div>
            `
            )
            .join("")
        : `<div class="muted-empty">Bu ajan için henüz aktivite kaydı yok.</div>`;
    }

    this._renderConsultLog();
    this._syncDrawerTabs();
  }

  _renderConsultLog() {
    const el = document.getElementById("drawer-consult-log");
    if (!el || !this.selectedAgentId) return;
    const hist = this.consultHistory.get(this.selectedAgentId) || [];
    if (!hist.length) {
      el.innerHTML = `<div class="muted-empty">Bu uzmana teknik mimari, kod veya proje hakkında birebir soru sor.</div>`;
      return;
    }
    el.innerHTML = hist
      .map((h) =>
        h.role === "user"
          ? `<div class="ws-msg user">${escapeHtml(h.text)}</div>`
          : `<div class="ws-msg assistant md-body">${renderMarkdown(h.text)}</div>`
      )
      .join("");
    attachCodeCopyHandlers(el);
    el.scrollTop = el.scrollHeight;
  }

  async sendConsultMessage() {
    if (!this.selectedAgentId) return;
    const inp = document.getElementById("drawer-consult-input");
    const projSel = document.getElementById("drawer-consult-project");
    const msg = inp?.value.trim();
    if (!msg) return;
    const aid = this.selectedAgentId;
    const hist = this.consultHistory.get(aid) || [];
    hist.push({ role: "user", text: msg });
    this.consultHistory.set(aid, hist);
    inp.value = "";
    this._renderConsultLog();

    try {
      const apiHist = hist.slice(-8, -1).map((h) => ({ role: h.role, content: h.text }));
      const res = await this.ctx.api(`/v1/company/agents/${aid}/consult`, {
        method: "POST",
        body: {
          message: msg,
          project_slug: projSel?.value || null,
          history: apiHist,
        },
      });
      hist.push({ role: "assistant", text: res.response || "" });
      this._renderConsultLog();
      this.refreshAll();
    } catch (err) {
      hist.push({ role: "assistant", text: `Hata: ${err.message}` });
      this._renderConsultLog();
    }
  }

  async saveAgentCustomDirective() {
    if (!this.selectedAgentId) return;
    const txt = document.getElementById("drawer-agent-directive")?.value ?? "";
    try {
      await this.ctx.api(`/v1/company/agents/${this.selectedAgentId}`, {
        method: "PATCH",
        body: { custom_directive: txt },
      });
      this.ctx.toast("Ajan özel direktifi kaydedildi.", "info");
      this.refreshAll();
    } catch (err) {
      this.ctx.toast(err.message, "error");
    }
  }

  async submitSoloTask() {
    if (!this.selectedAgentId) return;
    const project_slug = document.getElementById("drawer-solo-project")?.value;
    const title = document.getElementById("drawer-solo-title")?.value.trim();
    const brief = document.getElementById("drawer-solo-brief")?.value.trim();
    const filesRaw = document.getElementById("drawer-solo-files")?.value.trim() || "";
    const target_files = filesRaw
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean);
    if (!project_slug || !title || !brief) return;

    try {
      await this.ctx.api(`/v1/company/agents/${this.selectedAgentId}/solo-task`, {
        method: "POST",
        body: { project_slug, title, brief, target_files, background: true },
      });
      document.getElementById("drawer-solo-title").value = "";
      document.getElementById("drawer-solo-brief").value = "";
      this.ctx.toast("Solo görev kuyruğa alındı!", "info");
      this.refreshAll();
    } catch (err) {
      this.ctx.toast(err.message, "error");
    }
  }

  async saveCompanyDirective() {
    const scope = document.getElementById("inp-dir-scope")?.value || "global";
    const target_id = document.getElementById("inp-dir-target")?.value.trim() || "";
    const title = document.getElementById("inp-dir-title")?.value.trim();
    const content = document.getElementById("inp-dir-content")?.value.trim();
    if (!title || !content) return;
    try {
      await this.ctx.api("/v1/company/directives", {
        method: "PUT",
        body: { scope, target_id, title, content, active: true },
      });
      document.getElementById("inp-dir-title").value = "";
      document.getElementById("inp-dir-content").value = "";
      this.ctx.toast("Şirket direktifi kaydedildi.", "info");
      this.refreshAll();
    } catch (err) {
      this.ctx.toast(err.message, "error");
    }
  }

  async launchTeamMission() {
    const project_slug = document.getElementById("hq-mission-project")?.value;
    const title = document.getElementById("hq-mission-title")?.value.trim();
    const brief = document.getElementById("hq-mission-brief")?.value.trim();
    if (!project_slug || !title || !brief) return;
    try {
      await this.ctx.api("/v1/company/missions", {
        method: "POST",
        body: { project_slug, title, brief },
      });
      document.getElementById("hq-mission-title").value = "";
      document.getElementById("hq-mission-brief").value = "";
      this.ctx.toast("Tam kadro 5-Ajan görevi başlatıldı!", "info");
      this.refreshAll();
    } catch (err) {
      this.ctx.toast(err.message, "error");
    }
  }

  handleSynapseEvent(env) {
    if (env.event_type === "company.agent_activity") {
      this.office?.applyActivity(env.payload);
      const p = env.payload || {};
      const ag = this.agents.find((a) => a.agent_id === p.agent_id);
      if (ag) {
        ag.status = p.state || "idle";
        ag.current_task = p.state === "idle" ? "" : p.summary || "";
      }
      this.events.unshift({
        agent_id: p.agent_id,
        state: p.state,
        summary: p.summary || p.bubble_text || "",
      });
      this.renderRoster();
      this.renderFeed();
    } else if (env.event_type === "company.stage") {
      this.refreshAll();
    }
  }
}
