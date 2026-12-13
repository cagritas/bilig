/**
 * Admin Users, Performance Telemetry & Conversation Inspector (/v1/admin/users/*).
 */

import { escapeHtml, renderMarkdown } from "./markdown.js";

export class UsersAdminView {
  constructor(ctx) {
    this.ctx = ctx;
    this.summary = {};
    this.users = [];
    this.selectedUserId = null;
    this.selectedSessions = [];
    this.selectedSessionId = null;
    this._bindDom();
  }

  _bindDom() {
    document.getElementById("btn-users-refresh")?.addEventListener("click", () => this.refresh());
    document.getElementById("btn-open-create-user")?.addEventListener("click", () => {
      document.getElementById("modal-create-user")?.classList.remove("hidden");
    });
    document.getElementById("btn-close-create-user")?.addEventListener("click", () => {
      document.getElementById("modal-create-user")?.classList.add("hidden");
    });
    document.getElementById("form-admin-create-user")?.addEventListener("submit", (e) => {
      e.preventDefault();
      this.createUser();
    });
    document.getElementById("chk-allow-registration")?.addEventListener("change", async (e) => {
      try {
        await this.ctx.api("/v1/settings", {
          method: "PATCH",
          body: { allow_user_registration: Boolean(e.target.checked) },
        });
        this.ctx.toast(
          e.target.checked ? "Yeni üye kaydı (Register) açıldı." : "Yeni üye kaydı (Register) kapatıldı.",
          "info"
        );
      } catch (err) {
        this.ctx.toast(err.message, "error");
      }
    });
  }

  async onTabActivated() {
    await this.refresh();
  }

  async refresh() {
    try {
      const [usersRes, cfgRes] = await Promise.all([
        this.ctx.api("/v1/admin/users"),
        this.ctx.api("/v1/settings"),
      ]);
      this.summary = usersRes.summary || {};
      this.users = usersRes.users || [];
      const regEl = document.getElementById("chk-allow-registration");
      if (regEl && cfgRes.settings) {
        regEl.checked = Boolean(cfgRes.settings.allow_user_registration);
      }
      this.renderSummary();
      this.renderTable();
      if (this.selectedUserId && this.users.some((u) => u.id === this.selectedUserId)) {
        await this.selectUser(this.selectedUserId);
      } else if (this.users.length > 0 && !this.selectedUserId) {
        await this.selectUser(this.users[0].id);
      }
    } catch (err) {
      this.ctx.toast(`Kullanıcı verileri alınamadı: ${err.message}`, "error");
    }
  }

  renderSummary() {
    const el = document.getElementById("admin-users-kpis");
    if (!el) return;
    const s = this.summary || {};
    el.innerHTML = `
      <div class="kpi-box"><span>Toplam Kullanıcı</span><strong>${escapeHtml(s.total_users ?? 0)}</strong></div>
      <div class="kpi-box"><span>Aktif</span><strong>${escapeHtml(s.active_users ?? 0)}</strong></div>
      <div class="kpi-box"><span>Sohbet / Mesaj</span><strong>${escapeHtml(s.total_sessions ?? 0)} / ${escapeHtml(s.total_messages ?? 0)}</strong></div>
      <div class="kpi-box"><span>Ort. TTFT / Hız</span><strong>${escapeHtml(s.avg_ttft_ms ?? 0)}ms · ${escapeHtml(s.avg_tok_s ?? 0)} tok/s</strong></div>
    `;
  }

  renderTable() {
    const el = document.getElementById("admin-users-table");
    if (!el) return;
    if (!this.users.length) {
      el.innerHTML = `<div class="muted-empty">Henüz kayıtlı kullanıcı yok.</div>`;
      return;
    }
    el.innerHTML = this.users
      .map((u) => {
        const selected = u.id === this.selectedUserId ? "selected" : "";
        const badgeCls = u.role === "admin" ? "role-admin" : "role-user";
        const stateCls = u.is_active ? "st-on" : "st-off";
        return `
          <div class="user-row-card ${selected}" data-uid="${escapeHtml(u.id)}">
            <div class="user-row-main">
              <div class="user-row-top">
                <strong>${escapeHtml(u.display_name || u.username)}</strong>
                <span class="muted-sub">@${escapeHtml(u.username)}</span>
                <span class="badge-role ${badgeCls}">${escapeHtml(u.role.toUpperCase())}</span>
                <span class="badge-state ${stateCls}">${u.is_active ? "AKTİF" : "ASKIDA"}</span>
              </div>
              <div class="user-row-metrics">
                <span>💬 ${u.session_count} sohbet (${u.user_messages} soru)</span>
                <span>⚡ TTFT: ${u.avg_ttft_ms} ms</span>
                <span>🚀 ${u.avg_tok_s} tok/s</span>
                <span>🔤 ${u.total_tokens} tok</span>
              </div>
            </div>
            <div class="user-row-actions">
              <button type="button" class="btn-ghost btn-sm" data-uact="role" title="Rol Değiştir">${u.role === "admin" ? "User Yap" : "Admin Yap"}</button>
              <button type="button" class="btn-ghost btn-sm" data-uact="toggle">${u.is_active ? "Askıya Al" : "Aktifleştir"}</button>
              <button type="button" class="btn-ghost btn-sm" data-uact="pw">Şifre</button>
              <button type="button" class="btn-danger btn-sm" data-uact="del">Sil</button>
            </div>
          </div>
        `;
      })
      .join("");

    el.querySelectorAll(".user-row-card").forEach((card) => {
      const uid = card.dataset.uid;
      const uObj = this.users.find((x) => x.id === uid);
      card.querySelector(".user-row-main")?.addEventListener("click", () => this.selectUser(uid));

      card.querySelector('[data-uact="role"]')?.addEventListener("click", async (e) => {
        e.stopPropagation();
        await this.patchUser(uid, { role: uObj.role === "admin" ? "user" : "admin" });
      });
      card.querySelector('[data-uact="toggle"]')?.addEventListener("click", async (e) => {
        e.stopPropagation();
        await this.patchUser(uid, { is_active: !uObj.is_active });
      });
      card.querySelector('[data-uact="pw"]')?.addEventListener("click", async (e) => {
        e.stopPropagation();
        const npw = prompt(`${uObj.username} için yeni şifre (min 4 karakter):`);
        if (npw && npw.length >= 4) {
          await this.patchUser(uid, { new_password: npw });
        }
      });
      card.querySelector('[data-uact="del"]')?.addEventListener("click", async (e) => {
        e.stopPropagation();
        if (!confirm(`'${uObj.username}' kullanıcısı ve tüm sohbetleri silinsin mi?`)) return;
        await this.deleteUser(uid);
      });
    });
  }

  async selectUser(userId) {
    this.selectedUserId = userId;
    this.renderTable();
    try {
      const detail = await this.ctx.api(`/v1/admin/users/${encodeURIComponent(userId)}`);
      const u = detail.user;
      this.selectedSessions = detail.sessions || [];
      this.renderInspector(u);
      if (this.selectedSessions.length > 0) {
        await this.loadTranscript(userId, this.selectedSessions[0].id);
      } else {
        const tEl = document.getElementById("admin-user-transcript");
        if (tEl) tEl.innerHTML = `<div class="muted-empty">Bu kullanıcının henüz sohbet geçmişi yok.</div>`;
      }
    } catch (err) {
      this.ctx.toast(err.message, "error");
    }
  }

  renderInspector(u) {
    const hdrEl = document.getElementById("admin-inspector-hdr");
    const statsEl = document.getElementById("admin-inspector-stats");
    const sessEl = document.getElementById("admin-user-sessions");
    if (hdrEl) {
      hdrEl.innerHTML = `<strong>${escapeHtml(u.display_name)}</strong> <span class="muted-sub">(@${escapeHtml(u.username)} · ${escapeHtml(u.role)})</span>`;
    }
    if (statsEl) {
      statsEl.innerHTML = `
        <div class="kpi-box"><span>Ort. Gecikme</span><strong>${u.avg_latency_ms} ms</strong></div>
        <div class="kpi-box"><span>Ort. Hız</span><strong>${u.avg_tok_s} tok/s</strong></div>
        <div class="kpi-box"><span>1.7B / Derin</span><strong>${u.fast_turns} / ${u.deep_turns}</strong></div>
        <div class="kpi-box"><span>Toplam Token</span><strong>${u.total_tokens}</strong></div>
      `;
    }
    if (sessEl) {
      sessEl.innerHTML = this.selectedSessions.length
        ? this.selectedSessions
            .map(
              (s) => `
              <button type="button" class="session-audit-pill ${s.id === this.selectedSessionId ? "active" : ""}" data-audit-sid="${escapeHtml(s.id)}">
                <span>${escapeHtml(s.title || s.preview || "Başlıksız Sohbet")}</span>
                <span class="muted-sub">${s.message_count || 0} msj</span>
              </button>
            `
            )
            .join("")
        : `<div class="muted-empty">Sohbet oturumu yok.</div>`;

      sessEl.querySelectorAll("[data-audit-sid]").forEach((btn) => {
        btn.addEventListener("click", () => this.loadTranscript(u.id, btn.dataset.auditSid));
      });
    }
  }

  async loadTranscript(userId, sessionId) {
    this.selectedSessionId = sessionId;
    document.querySelectorAll("[data-audit-sid]").forEach((b) => {
      b.classList.toggle("active", b.dataset.auditSid === sessionId);
    });
    const tEl = document.getElementById("admin-user-transcript");
    if (!tEl) return;
    try {
      const res = await this.ctx.api(
        `/v1/admin/users/${encodeURIComponent(userId)}/sessions/${encodeURIComponent(sessionId)}/messages`
      );
      const msgs = res.messages || [];
      if (!msgs.length) {
        tEl.innerHTML = `<div class="muted-empty">Bu oturumda henüz mesaj yok.</div>`;
        return;
      }
      tEl.innerHTML = msgs
        .map((m) => {
          const isUser = m.role === "user";
          const meta = m.metadata || {};
          const perfLine =
            !isUser && (meta.model_used || meta.ttft_ms || meta.tok_s)
              ? `<div class="turn-metrics">${meta.model_used ? `<span>${escapeHtml(meta.model_used)}</span>` : ""}${
                  meta.ttft_ms ? `<span>TTFT ${Math.round(meta.ttft_ms)}ms</span>` : ""
                }${meta.tok_s ? `<span>${escapeHtml(meta.tok_s)} tok/s</span>` : ""}${
                  meta.latency_ms ? `<span>${Math.round(meta.latency_ms)}ms</span>` : ""
                }</div>`
              : "";
          return `
            <div class="audit-msg ${isUser ? "user" : "assistant"}">
              <div class="audit-msg-hdr"><strong>${isUser ? "USER" : "JARVIS"}</strong><span>${escapeHtml(
                (m.created_at || "").slice(0, 19).replace("T", " ")
              )}</span></div>
              <div class="md-body">${isUser ? escapeHtml(m.content) : renderMarkdown(m.content)}</div>
              ${perfLine}
            </div>
          `;
        })
        .join("");
    } catch (err) {
      tEl.innerHTML = `<div class="muted-empty">${escapeHtml(err.message)}</div>`;
    }
  }

  async createUser() {
    const username = document.getElementById("inp-new-u-username")?.value.trim();
    const display_name = document.getElementById("inp-new-u-display")?.value.trim() || "";
    const password = document.getElementById("inp-new-u-password")?.value || "";
    const role = document.getElementById("inp-new-u-role")?.value || "user";
    if (!username || !password) return;
    try {
      await this.ctx.api("/v1/admin/users", {
        method: "POST",
        body: { username, display_name, password, role },
      });
      document.getElementById("modal-create-user")?.classList.add("hidden");
      document.getElementById("form-admin-create-user")?.reset();
      this.ctx.toast(`Kullanıcı '${username}' oluşturuldu.`, "info");
      await this.refresh();
    } catch (err) {
      this.ctx.toast(err.message, "error");
    }
  }

  async patchUser(uid, patch) {
    try {
      await this.ctx.api(`/v1/admin/users/${encodeURIComponent(uid)}`, {
        method: "PATCH",
        body: patch,
      });
      this.ctx.toast("Kullanıcı güncellendi.", "info");
      await this.refresh();
    } catch (err) {
      this.ctx.toast(err.message, "error");
    }
  }

  async deleteUser(uid) {
    try {
      await this.ctx.api(`/v1/admin/users/${encodeURIComponent(uid)}`, {
        method: "DELETE",
      });
      if (this.selectedUserId === uid) this.selectedUserId = null;
      this.ctx.toast("Kullanıcı silindi.", "info");
      await this.refresh();
    } catch (err) {
      this.ctx.toast(err.message, "error");
    }
  }
}
