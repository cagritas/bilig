/**
 * JARVIS Settings & Control Center view (/studio Settings tab).
 * Controls client preferences (Language TR/EN, Theme, Density, Tooltips, Glow, SFX, Office)
 * + live backend runtime settings via GET/PATCH /v1/settings + Physical Tablet HUD triggers.
 */

import { loadUiPrefs, playUiSfx, resetUiPrefs, saveUiPrefs } from "./i18n_and_help.js";
import { escapeHtml } from "./markdown.js";

export class SettingsView {
  constructor(ctx) {
    this.ctx = ctx;
    this.prefs = loadUiPrefs();
    this._bindDom();
    this.syncUiFromPrefs();
  }

  _bindDom() {
    document.querySelectorAll("[data-set-lang]").forEach((btn) => {
      btn.addEventListener("click", () => {
        playUiSfx("click");
        this.updatePref("lang", btn.dataset.setLang || "tr");
      });
    });

    document.querySelectorAll("[data-set-theme]").forEach((btn) => {
      btn.addEventListener("click", () => {
        playUiSfx("click");
        this.updatePref("theme", btn.dataset.setTheme || "stark-crimson");
      });
    });

    document.querySelectorAll("[data-set-scale]").forEach((btn) => {
      btn.addEventListener("click", () => {
        playUiSfx("click");
        this.updatePref("scale", btn.dataset.setScale || "normal");
      });
    });

    document.getElementById("set-show-help")?.addEventListener("change", (e) => {
      this.updatePref("showHelpIcons", Boolean(e.target.checked));
    });
    document.getElementById("user-pref-show-help")?.addEventListener("change", (e) => {
      this.updatePref("showHelpIcons", Boolean(e.target.checked));
    });
    document.getElementById("set-hud-glow")?.addEventListener("change", (e) => {
      this.updatePref("hudGlow", Boolean(e.target.checked));
    });
    document.getElementById("set-sfx")?.addEventListener("change", (e) => {
      this.updatePref("sfxEnabled", Boolean(e.target.checked));
      if (e.target.checked) playUiSfx("chime");
    });
    document.getElementById("user-pref-sfx")?.addEventListener("change", (e) => {
      this.updatePref("sfxEnabled", Boolean(e.target.checked));
      if (e.target.checked) playUiSfx("chime");
    });
    document.getElementById("set-default-chat-mode")?.addEventListener("change", (e) => {
      this.updatePref("defaultChatMode", e.target.value || "auto");
    });
    document.getElementById("set-office-theme")?.addEventListener("change", (e) => {
      this.updatePref("officeTheme", e.target.value || "cyber");
    });
    document.getElementById("set-office-fps")?.addEventListener("change", (e) => {
      this.updatePref("officeShowFps", Boolean(e.target.checked));
    });
    document.getElementById("set-office-roam")?.addEventListener("change", (e) => {
      this.updatePref("officeIdleRoam", Boolean(e.target.checked));
    });

    document.querySelectorAll("[data-hud-fx]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const phase = btn.dataset.hudFx;
        try {
          await this.ctx.api("/v1/hud/effect", { method: "POST", body: { phase } });
          playUiSfx("chime");
          this.ctx.toast(`Duvar tableti HUD sinyali gonderildi: ${phase.toUpperCase()}`, "info");
        } catch (err) {
          this.ctx.toast(err.message, "error");
        }
      });
    });

    document.getElementById("form-backend-settings")?.addEventListener("submit", (e) => {
      e.preventDefault();
      this.saveBackendSettings();
    });

    document.getElementById("btn-test-connection")?.addEventListener("click", () => this.refreshConnectionHealth());
    document.getElementById("btn-copy-invite-key")?.addEventListener("click", () => this.copyInviteValue("invite_key"));
    document.getElementById("btn-copy-pairing-uri")?.addEventListener("click", () => this.copyInviteValue("pairing_uri"));
    document.getElementById("btn-rotate-invite-key")?.addEventListener("click", () => this.rotateInviteKey());
    document.getElementById("btn-save-gemini")?.addEventListener("click", () => this.saveGeminiConfig());
    document.getElementById("btn-test-gemini")?.addEventListener("click", () => this.testGeminiConfig());
    document.getElementById("btn-reset-ui-prefs")?.addEventListener("click", () => {
      this.prefs = resetUiPrefs();
      this.syncUiFromPrefs();
      this.ctx.toast(this.prefs.lang === "en" ? "UI preferences reset to defaults." : "Arayüz ayarları varsayılana sıfırlandı.", "info");
    });
  }

  updatePref(key, val) {
    this.prefs = saveUiPrefs({ ...this.prefs, [key]: val });
    this.syncUiFromPrefs();
    if (key === "lang" || key === "theme" || key === "scale") {
      this.ctx.syncUserPreferences?.(this.prefs);
    }
  }

  syncUiFromPrefs() {
    this.prefs = loadUiPrefs();
    document.querySelectorAll("[data-set-lang]").forEach((b) => {
      b.classList.toggle("active", b.dataset.setLang === this.prefs.lang);
    });
    document.querySelectorAll("[data-set-theme]").forEach((b) => {
      b.classList.toggle("active", b.dataset.setTheme === this.prefs.theme);
    });
    document.querySelectorAll("[data-set-scale]").forEach((b) => {
      b.classList.toggle("active", b.dataset.setScale === this.prefs.scale);
    });

    const setCheck = (id, v) => {
      const el = document.getElementById(id);
      if (el) el.checked = Boolean(v);
    };
    const setVal = (id, v) => {
      const el = document.getElementById(id);
      if (el) el.value = v;
    };
    setCheck("set-show-help", this.prefs.showHelpIcons);
    setCheck("user-pref-show-help", this.prefs.showHelpIcons);
    setCheck("set-hud-glow", this.prefs.hudGlow);
    setCheck("set-sfx", this.prefs.sfxEnabled);
    setCheck("user-pref-sfx", this.prefs.sfxEnabled);
    setCheck("set-office-fps", this.prefs.officeShowFps);
    setCheck("set-office-roam", this.prefs.officeIdleRoam);
    setVal("set-default-chat-mode", this.prefs.defaultChatMode || "auto");
    setVal("set-office-theme", this.prefs.officeTheme || "cyber");
  }

  async onTabActivated() {
    this.syncUiFromPrefs();
    await Promise.all([
      this.loadBackendSettings(),
      this.refreshConnectionHealth(),
      this.loadInviteInfo(),
      this.loadGeminiInfo(),
    ]);
  }

  async loadBackendSettings() {
    try {
      const res = await this.ctx.api("/v1/settings");
      const s = res.settings || {};
      const setVal = (id, val) => {
        const el = document.getElementById(id);
        if (el && val !== undefined && val !== null) el.value = val;
      };
      setVal("be-ai-mode", s.ai_mode);
      setVal("be-react-steps", s.max_react_steps);
      setVal("be-parallel-coders", s.company_max_parallel_coders);
      setVal("be-qa-rounds", s.company_max_qa_rounds);
      setVal("be-review-score", s.company_min_review_score);
      setVal("be-nightly-temp", s.nightly_max_cpu_temp_c);
      setVal("be-public-base-url", s.public_base_url || "");
      const nEl = document.getElementById("be-enable-nightly");
      if (nEl) nEl.checked = Boolean(s.enable_nightly_rnd);
      const regEl = document.getElementById("be-allow-registration");
      if (regEl && s.allow_user_registration !== undefined) {
        regEl.checked = Boolean(s.allow_user_registration);
      }
      const invReg = document.getElementById("be-require-invite-reg");
      if (invReg && s.require_invite_for_registration !== undefined) {
        invReg.checked = Boolean(s.require_invite_for_registration);
      }
      const invTun = document.getElementById("be-require-invite-tunnel");
      if (invTun && s.require_invite_for_tunnel_login !== undefined) {
        invTun.checked = Boolean(s.require_invite_for_tunnel_login);
      }
    } catch {
      // Offline / awaiting LAN token
    }
  }

  async saveBackendSettings() {
    const payload = {
      ai_mode: document.getElementById("be-ai-mode")?.value || "local_only",
      max_react_steps: Number(document.getElementById("be-react-steps")?.value || 6),
      company_max_parallel_coders: Number(document.getElementById("be-parallel-coders")?.value || 2),
      company_max_qa_rounds: Number(document.getElementById("be-qa-rounds")?.value || 4),
      company_min_review_score: Number(document.getElementById("be-review-score")?.value || 85),
      nightly_max_cpu_temp_c: Number(document.getElementById("be-nightly-temp")?.value || 58),
      enable_nightly_rnd: Boolean(document.getElementById("be-enable-nightly")?.checked),
      allow_user_registration: Boolean(document.getElementById("be-allow-registration")?.checked ?? true),
      require_invite_for_registration: Boolean(document.getElementById("be-require-invite-reg")?.checked ?? true),
      require_invite_for_tunnel_login: Boolean(document.getElementById("be-require-invite-tunnel")?.checked),
      public_base_url: (document.getElementById("be-public-base-url")?.value || "").trim(),
    };
    try {
      await this.ctx.api("/v1/settings", { method: "PATCH", body: payload });
      await this.loadInviteInfo();
      playUiSfx("chime");
      this.ctx.toast(
        this.prefs.lang === "en" ? "Backend runtime settings saved live!" : "Sunucu çalışma ayarları canlı güncellendi!",
        "info"
      );
    } catch (err) {
      this.ctx.toast(err.message, "error");
    }
  }

  async loadInviteInfo() {
    try {
      const data = await this.ctx.api("/v1/admin/invite");
      this._inviteCache = data;
      const el = document.getElementById("set-invite-key-masked");
      if (el && data.invite_key) {
        const k = data.invite_key;
        el.textContent = `${k.slice(0, 7)}...${k.slice(-4)}`;
      }
    } catch {
      // Non-admin or unauthenticated
    }
  }

  async copyInviteValue(field) {
    if (!this._inviteCache) await this.loadInviteInfo();
    const val = this._inviteCache?.[field];
    if (!val) {
      this.ctx.toast("Davet bilgisi henüz yüklenmedi.", "error");
      return;
    }
    try {
      await navigator.clipboard.writeText(val);
      playUiSfx("chime");
      this.ctx.toast(field === "pairing_uri" ? "bilig:// eşleştirme bağlantısı kopyalandı!" : "Davet anahtarı kopyalandı!", "info");
    } catch (err) {
      this.ctx.toast(err.message || "Kopyalama başarısız.", "error");
    }
  }

  async rotateInviteKey() {
    try {
      const data = await this.ctx.api("/v1/admin/invite/rotate", { method: "POST" });
      this._inviteCache = data;
      const el = document.getElementById("set-invite-key-masked");
      if (el && data.invite_key) {
        const k = data.invite_key;
        el.textContent = `${k.slice(0, 7)}...${k.slice(-4)}`;
      }
      playUiSfx("chime");
      this.ctx.toast("Sunucu Davet Anahtarı yenilendi!", "info");
    } catch (err) {
      this.ctx.toast(err.message, "error");
    }
  }

  async loadGeminiInfo() {
    try {
      const data = await this.ctx.api("/v1/admin/gemini");
      const maskEl = document.getElementById("set-gemini-masked");
      if (maskEl) {
        maskEl.textContent = data.configured ? `${data.masked_key} (Aktif)` : "Anahtar girilmedi (Yerel Qwen3)";
      }
      const pEl = document.getElementById("be-prioritize-gemini-users");
      if (pEl) pEl.checked = Boolean(data.prioritize_gemini_for_users);
      const mEl = document.getElementById("be-gemini-model");
      if (mEl && data.gemini_api_model) mEl.value = data.gemini_api_model;
    } catch {
      // Non-admin or unauthenticated
    }
  }

  async saveGeminiConfig() {
    const keyInp = document.getElementById("be-gemini-api-key");
    const payload = {
      gemini_api_model: (document.getElementById("be-gemini-model")?.value || "gemini-4-hydrogen").trim(),
      prioritize_gemini_for_users: Boolean(document.getElementById("be-prioritize-gemini-users")?.checked ?? true),
    };
    const rawKey = (keyInp?.value || "").trim();
    if (rawKey) payload.api_key = rawKey;
    try {
      await this.ctx.api("/v1/admin/gemini", { method: "PUT", body: payload });
      if (keyInp) keyInp.value = "";
      await this.loadGeminiInfo();
      playUiSfx("chime");
      this.ctx.toast("Gemini AI Studio ayarları kaydedildi!", "info");
    } catch (err) {
      this.ctx.toast(err.message, "error");
    }
  }

  async testGeminiConfig() {
    const rawKey = (document.getElementById("be-gemini-api-key")?.value || "").trim();
    const model = (document.getElementById("be-gemini-model")?.value || "gemini-4-hydrogen").trim();
    try {
      const res = await this.ctx.api("/v1/admin/gemini/test", {
        method: "POST",
        body: { api_key: rawKey || null, model },
      });
      playUiSfx("chime");
      this.ctx.toast(`Gemini bağlantı başarılı (${res.model}, ${res.latency_ms} ms)`, "info");
    } catch (err) {
      this.ctx.toast(err.message, "error");
    }
  }

  async refreshConnectionHealth() {
    const elDeps = document.getElementById("set-deps-grid");
    try {
      const h = await this.ctx.api("/health");
      const deps = h.dependencies || {};
      if (elDeps) {
        elDeps.innerHTML = Object.entries(deps)
          .map(([k, v]) => {
            const ok = v === "ok";
            return `<div class="dep-pill ${ok ? "ok" : "err"}"><span>${escapeHtml(k.toUpperCase())}</span><strong>${escapeHtml(v)}</strong></div>`;
          })
          .join("");
      }
      const tokEl = document.getElementById("set-token-masked");
      if (tokEl) {
        const tok = this.ctx.getToken?.() || localStorage.getItem("jarvis_hud_token") || "";
        tokEl.textContent = tok ? `${tok.slice(0, 6)}...${tok.slice(-6)} (Aktif)` : "Loopback / Tanımlanmadı";
      }
    } catch (err) {
      if (elDeps) elDeps.innerHTML = `<div class="muted-empty">${escapeHtml(err.message)}</div>`;
    }
  }
}
