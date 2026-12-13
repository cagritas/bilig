/**
 * JARVIS Multi-User Auth Portal (/v1/auth/status, /login, /register, /me, /logout).
 */

import { applyTranslations, loadUiPrefs, playUiSfx, saveUiPrefs } from "./i18n_and_help.js";

export const USER_TOKEN_KEY = "jarvis_user_token";
export const LEGACY_TOKEN_KEY = "jarvis_hud_token";

export class AuthPortal {
  constructor(onAuthenticated, onLoggedOut) {
    this.onAuthenticated = onAuthenticated;
    this.onLoggedOut = onLoggedOut;
    this.user = null;
    this.mode = "login"; // "login" | "register"
    this.allowRegistration = true;
    this.hasAdmin = true;
    this._bindDom();
  }

  getActiveToken() {
    return (
      localStorage.getItem(USER_TOKEN_KEY) ||
      localStorage.getItem(LEGACY_TOKEN_KEY) ||
      ""
    ).trim();
  }

  setUserToken(tok) {
    if (tok) localStorage.setItem(USER_TOKEN_KEY, tok.trim());
    else localStorage.removeItem(USER_TOKEN_KEY);
  }

  _bindDom() {
    this.elOverlay = document.getElementById("auth-gate-overlay");
    this.elErr = document.getElementById("auth-error-msg");
    this.elTabLogin = document.getElementById("btn-auth-tab-login");
    this.elTabRegister = document.getElementById("btn-auth-tab-register");
    this.elNameRow = document.getElementById("auth-displayname-row");
    this.elSubmitBtn = document.getElementById("btn-auth-submit");
    this.elHint = document.getElementById("auth-boot-hint");

    this.elTabLogin?.addEventListener("click", () => this.setMode("login"));
    this.elTabRegister?.addEventListener("click", () => this.setMode("register"));

    document.querySelectorAll("[data-auth-lang]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const cur = loadUiPrefs();
        saveUiPrefs({ ...cur, lang: btn.dataset.authLang || "tr" });
        this._syncLangButtons();
      });
    });
    this._syncLangButtons();

    document.getElementById("form-auth-portal")?.addEventListener("submit", (e) => {
      e.preventDefault();
      this.submit();
    });
  }

  _syncLangButtons() {
    const lang = loadUiPrefs().lang || "tr";
    document.querySelectorAll("[data-auth-lang]").forEach((b) => {
      b.classList.toggle("active", b.dataset.authLang === lang);
    });
    applyTranslations(lang);
  }

  setMode(mode) {
    this.mode = mode === "register" && (this.allowRegistration || !this.hasAdmin) ? "register" : "login";
    this.elTabLogin?.classList.toggle("active", this.mode === "login");
    this.elTabRegister?.classList.toggle("active", this.mode === "register");
    this.elNameRow?.classList.toggle("hidden", this.mode !== "register");
    const lang = loadUiPrefs().lang || "tr";
    if (this.elSubmitBtn) {
      this.elSubmitBtn.textContent =
        this.mode === "register"
          ? lang === "en"
            ? "Create Account"
            : "Hesap Oluştur"
          : lang === "en"
          ? "Sign In"
          : "Giriş Yap";
    }
    this._setError("");
  }

  _setError(msg) {
    if (!this.elErr) return;
    this.elErr.textContent = msg || "";
    this.elErr.classList.toggle("hidden", !msg);
  }

  showOverlay() {
    this.elOverlay?.classList.remove("hidden");
    document.body.dataset.authState = "guest";
  }

  hideOverlay() {
    this.elOverlay?.classList.add("hidden");
    document.body.dataset.authState = "authenticated";
  }

  async bootstrap() {
    try {
      const stResp = await fetch("/v1/auth/status");
      if (stResp.ok) {
        const st = await stResp.json();
        this.hasAdmin = Boolean(st.has_admin);
        this.allowRegistration = Boolean(st.allow_registration);
        this.elTabRegister?.classList.toggle("hidden", this.hasAdmin && !this.allowRegistration);
        if (!this.hasAdmin && this.elHint) {
          this.elHint.textContent =
            loadUiPrefs().lang === "en"
              ? "No admin account yet — first registered user becomes Admin."
              : "Henüz yönetici yok — ilk kayıt olan hesap Yönetici (Admin) olur.";
          this.elHint.classList.remove("hidden");
          this.setMode("register");
        }
      }
    } catch {
      // ignore offline probe
    }

    const tok = this.getActiveToken();
    if (!tok) {
      this.showOverlay();
      return null;
    }

    try {
      const resp = await fetch("/v1/auth/me", {
        headers: { "X-Jarvis-Token": tok },
      });
      if (!resp.ok) {
        this.setUserToken("");
        this.showOverlay();
        return null;
      }
      const data = await resp.json();
      this.user = data.user;
      this.applyServerPrefs();
      this.hideOverlay();
      this.onAuthenticated?.(this.user);
      return this.user;
    } catch {
      this.showOverlay();
      return null;
    }
  }

  applyServerPrefs() {
    if (!this.user?.preferences) return;
    const cur = loadUiPrefs();
    const p = this.user.preferences;
    saveUiPrefs({
      ...cur,
      lang: p.lang || cur.lang,
      theme: p.theme || cur.theme,
      scale: p.scale || cur.scale,
    });
  }

  async submit() {
    const username = document.getElementById("inp-auth-username")?.value.trim() || "";
    const password = document.getElementById("inp-auth-password")?.value || "";
    const display_name = document.getElementById("inp-auth-displayname")?.value.trim() || "";
    if (!username || !password) return;

    this._setError("");
    const endpoint = this.mode === "register" ? "/v1/auth/register" : "/v1/auth/login";
    const body =
      this.mode === "register"
        ? { username, password, display_name }
        : { username, password };

    try {
      const resp = await fetch(endpoint, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      const data = await resp.json();
      if (!resp.ok) {
        this._setError(data.detail || `HTTP ${resp.status}`);
        return;
      }
      this.setUserToken(data.token);
      this.user = data.user;
      const pwEl = document.getElementById("inp-auth-password");
      if (pwEl) pwEl.value = "";
      playUiSfx("chime");
      this.applyServerPrefs();
      this.hideOverlay();
      this.onAuthenticated?.(this.user);
    } catch (err) {
      this._setError(err.message);
    }
  }

  async logout() {
    const tok = this.getActiveToken();
    if (tok && tok.startsWith("jvs1.")) {
      try {
        await fetch("/v1/auth/logout", {
          method: "POST",
          headers: { "X-Jarvis-Token": tok },
        });
      } catch {
        // ignore network error on logout
      }
    }
    this.setUserToken("");
    this.user = null;
    this.showOverlay();
    this.onLoggedOut?.();
  }
}
