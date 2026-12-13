/**
 * Gemini-style Multi-Session Chat & Deep Research controller.
 */

import { loadUiPrefs, playUiSfx } from "./i18n_and_help.js";
import { attachCodeCopyHandlers, escapeHtml, renderMarkdown } from "./markdown.js";

export class ChatView {
  constructor(ctx) {
    this.ctx = ctx;
    this.sessions = [];
    this.activeSessionId = localStorage.getItem("jarvis_active_session") || null;
    this.mode = localStorage.getItem("jarvis_chat_mode") || loadUiPrefs().defaultChatMode || "auto";
    this.searchQuery = "";
    this.messages = [];
    this.streamingTurn = null;
    this._bindDom();
  }

  _bindDom() {
    this.elSessionList = document.getElementById("chat-session-list");
    this.elSearch = document.getElementById("chat-session-search");
    this.elBtnNew = document.getElementById("btn-new-chat");
    this.elMessages = document.getElementById("chat-messages");
    this.elInput = document.getElementById("chat-input");
    this.elSend = document.getElementById("btn-send-chat");
    this.elModePills = document.querySelectorAll("[data-chat-mode]");
    this.elHeaderTitle = document.getElementById("chat-active-title");

    this.elBtnNew?.addEventListener("click", () => this.createNewSession());
    this.elSearch?.addEventListener("input", (e) => {
      this.searchQuery = e.target.value || "";
      this.refreshSessions();
    });

    this.elModePills.forEach((btn) => {
      btn.addEventListener("click", (e) => {
        if (e.target.closest?.("[data-help]")) return;
        playUiSfx("click");
        this.mode = btn.dataset.chatMode || "auto";
        localStorage.setItem("jarvis_chat_mode", this.mode);
        this._syncModePills();
      });
    });
    this._syncModePills();

    document.getElementById("btn-toggle-chat-sidebar")?.addEventListener("click", () => {
      document.getElementById("panel-chat-root")?.classList.toggle("sidebar-collapsed");
    });

    window.addEventListener("jarvis:prefs-changed", (e) => {
      const defMode = e.detail?.defaultChatMode;
      if (defMode && !localStorage.getItem("jarvis_chat_mode")) {
        this.mode = defMode;
        this._syncModePills();
      }
    });

    this.elSend?.addEventListener("click", () => this.sendMessage());
    this.elInput?.addEventListener("keydown", (e) => {
      if (e.key === "Enter" && !e.shiftKey) {
        e.preventDefault();
        this.sendMessage();
      }
    });

    // Starter prompt chips
    document.querySelectorAll("[data-starter-prompt]").forEach((btn) => {
      btn.addEventListener("click", () => {
        if (!this.elInput) return;
        this.elInput.value = btn.dataset.starterPrompt || "";
        this.sendMessage();
      });
    });
  }

  _syncModePills() {
    this.elModePills.forEach((b) => {
      b.classList.toggle("active", b.dataset.chatMode === this.mode);
    });
  }

  async init() {
    this.activeSessionId = localStorage.getItem("jarvis_active_session") || null;
    await this.refreshSessions();
    if (this.activeSessionId && this.sessions.some((s) => s.id === this.activeSessionId)) {
      await this.selectSession(this.activeSessionId);
    } else if (this.sessions.length > 0) {
      await this.selectSession(this.sessions[0].id);
    } else {
      await this.createNewSession();
    }
  }

  reset() {
    this.sessions = [];
    this.messages = [];
    this.activeSessionId = null;
    this.streamingTurn = null;
    localStorage.removeItem("jarvis_active_session");
    this.renderSessionList();
    if (this.elMessages) this.elMessages.innerHTML = "";
  }

  async refreshSessions() {
    try {
      const q = encodeURIComponent(this.searchQuery.trim());
      const res = await this.ctx.api(`/v1/sessions?limit=40&q=${q}`);
      this.sessions = res.sessions || [];
      this.renderSessionList();
    } catch {
      this.renderSessionList();
    }
  }

  async createNewSession() {
    try {
      const res = await this.ctx.api("/v1/sessions", {
        method: "POST",
        body: { channel: "studio", title: "" },
      });
      if (res.session?.id) {
        this.sessions.unshift(res.session);
        await this.selectSession(res.session.id);
        this.renderSessionList();
      }
    } catch (err) {
      this.ctx.toast(`Yeni sohbet acilamadi: ${err.message}`, "error");
    }
  }

  async selectSession(sessionId) {
    this.activeSessionId = sessionId;
    localStorage.setItem("jarvis_active_session", sessionId);
    this.ctx.bindWsSession(sessionId);
    const meta = this.sessions.find((s) => s.id === sessionId);
    if (this.elHeaderTitle) {
      this.elHeaderTitle.textContent = meta?.title || "Yeni Sohbet";
    }
    this.renderSessionList();
    try {
      const res = await this.ctx.api(`/v1/sessions/${sessionId}/messages?limit=120`);
      this.messages = res.messages || [];
      this.renderMessages();
    } catch {
      this.messages = [];
      this.renderMessages();
    }
  }

  async togglePin(sessionId, currentPinned) {
    try {
      await this.ctx.api(`/v1/sessions/${sessionId}`, {
        method: "PATCH",
        body: { pinned: !currentPinned },
      });
      await this.refreshSessions();
    } catch (err) {
      this.ctx.toast(err.message, "error");
    }
  }

  async renameSession(sessionId, currentTitle) {
    const next = prompt("Yeni sohbet basligi:", currentTitle || "");
    if (next === null || !next.trim()) return;
    try {
      await this.ctx.api(`/v1/sessions/${sessionId}`, {
        method: "PATCH",
        body: { title: next.trim() },
      });
      await this.refreshSessions();
      if (sessionId === this.activeSessionId && this.elHeaderTitle) {
        this.elHeaderTitle.textContent = next.trim();
      }
    } catch (err) {
      this.ctx.toast(err.message, "error");
    }
  }

  async deleteSession(sessionId) {
    try {
      await this.ctx.api(`/v1/sessions/${sessionId}`, { method: "DELETE" });
      this.sessions = this.sessions.filter((s) => s.id !== sessionId);
      if (this.activeSessionId === sessionId) {
        this.activeSessionId = null;
        if (this.sessions.length > 0) {
          await this.selectSession(this.sessions[0].id);
        } else {
          await this.createNewSession();
        }
      } else {
        this.renderSessionList();
      }
    } catch (err) {
      this.ctx.toast(err.message, "error");
    }
  }

  renderSessionList() {
    if (!this.elSessionList) return;
    if (!this.sessions.length) {
      this.elSessionList.innerHTML = `<div class="muted-empty">Kayitli sohbet yok</div>`;
      return;
    }
    this.elSessionList.innerHTML = this.sessions
      .map((s) => {
        const active = s.id === this.activeSessionId ? "active" : "";
        const title = escapeHtml(s.title || s.preview || "Yeni Sohbet");
        const pinCls = s.pinned ? "pinned" : "";
        return `
          <div class="session-item ${active}" data-sid="${escapeHtml(s.id)}">
            <div class="session-main">
              <span class="session-title">${s.pinned ? '<span class="pin-dot">★</span> ' : ""}${title}</span>
              <span class="session-sub">${escapeHtml(s.channel || "studio")} · ${s.message_count || 0} msj</span>
            </div>
            <div class="session-actions">
              <button type="button" class="icon-btn ${pinCls}" data-act="pin" title="Sabitle">★</button>
              <button type="button" class="icon-btn" data-act="rename" title="Yeniden adlandir">✎</button>
              <button type="button" class="icon-btn danger" data-act="delete" title="Sil">×</button>
            </div>
          </div>
        `;
      })
      .join("");

    this.elSessionList.querySelectorAll(".session-item").forEach((row) => {
      const sid = row.dataset.sid;
      const meta = this.sessions.find((x) => x.id === sid);
      row.querySelector(".session-main")?.addEventListener("click", () => this.selectSession(sid));
      row.querySelector('[data-act="pin"]')?.addEventListener("click", (e) => {
        e.stopPropagation();
        this.togglePin(sid, Boolean(meta?.pinned));
      });
      row.querySelector('[data-act="rename"]')?.addEventListener("click", (e) => {
        e.stopPropagation();
        this.renameSession(sid, meta?.title || "");
      });
      row.querySelector('[data-act="delete"]')?.addEventListener("click", (e) => {
        e.stopPropagation();
        this.deleteSession(sid);
      });
    });
  }

  renderMessages() {
    if (!this.elMessages) return;
    const emptyBox = document.getElementById("chat-empty-hero");
    if (!this.messages.length && !this.streamingTurn) {
      if (emptyBox) emptyBox.style.display = "flex";
      this.elMessages.innerHTML = "";
      return;
    }
    if (emptyBox) emptyBox.style.display = "none";

    const items = [...this.messages];
    if (this.streamingTurn) {
      items.push({
        role: "assistant",
        content: this.streamingTurn.text || "",
        streaming: true,
        metadata: {
          gear: this.streamingTurn.gear,
          mode: this.mode,
          thought_steps: this.streamingTurn.thoughts,
          sources: this.streamingTurn.sources || [],
          ttft_ms: this.streamingTurn.ttft_ms,
        },
      });
    }

    this.elMessages.innerHTML = items
      .map((m) => {
        const isUser = m.role === "user";
        const meta = m.metadata || {};
        const thoughts = Array.isArray(meta.thought_steps) ? meta.thought_steps : [];
        const sources = Array.isArray(meta.sources) ? meta.sources : [];

        let thoughtHtml = "";
        if (!isUser && thoughts.length > 0) {
          const openAttr = m.streaming ? "open" : "";
          thoughtHtml = `
            <details class="thought-accordion" ${openAttr}>
              <summary>Düşünme & Araç Adımları (${thoughts.length})</summary>
              <ul>${thoughts.map((t) => `<li>${escapeHtml(t)}</li>`).join("")}</ul>
            </details>
          `;
        }

        let sourcesHtml = "";
        if (!isUser && sources.length > 0) {
          sourcesHtml = `
            <div class="source-pills">
              ${sources
                .map(
                  (src) =>
                    `<a class="source-pill" href="${escapeHtml(src.url)}" target="_blank" rel="noopener noreferrer">${escapeHtml(src.title || src.url)}</a>`
                )
                .join("")}
            </div>
          `;
        }

        const metricsHtml =
          !isUser && (meta.gear || meta.ttft_ms)
            ? `<div class="turn-metrics">${meta.gear ? `<span>Vites ${escapeHtml(meta.gear)}</span>` : ""}${
                meta.ttft_ms ? `<span>TTFT ${Math.round(meta.ttft_ms)} ms</span>` : ""
              }${meta.mode ? `<span>${escapeHtml(meta.mode)}</span>` : ""}</div>`
            : "";

        const bodyHtml = isUser
          ? `<div class="msg-user-text">${escapeHtml(m.content)}</div>`
          : `<div class="md-body">${renderMarkdown(m.content || (m.streaming ? "Yanıt üretiliyor..." : ""))}</div>`;

        const userBadge = escapeHtml(this.ctx.getUserBadge?.() || "U");
        return `
          <div class="chat-bubble ${isUser ? "user" : "assistant"}">
            <div class="chat-avatar">${isUser ? userBadge : "J"}</div>
            <div class="chat-content">
              ${thoughtHtml}
              ${bodyHtml}
              ${sourcesHtml}
              ${metricsHtml}
            </div>
          </div>
        `;
      })
      .join("");

    attachCodeCopyHandlers(this.elMessages);
    this.elMessages.scrollTop = this.elMessages.scrollHeight;
  }

  async sendMessage() {
    if (!this.elInput) return;
    const text = this.elInput.value.trim();
    if (!text) return;
    if (!this.activeSessionId) {
      await this.createNewSession();
    }
    const sid = this.activeSessionId;
    this.elInput.value = "";
    this.messages.push({ role: "user", content: text, metadata: {} });
    this.streamingTurn = { session_id: sid, text: "", thoughts: [], sources: [], gear: null, ttft_ms: null };
    this.renderMessages();

    const sentWs = this.ctx.sendWs({
      type: "user.input",
      payload: {
        session_id: sid,
        message: text,
        channel: "studio",
        mode: this.mode,
        allow_antigravity: true,
      },
    });
    if (!sentWs) {
      try {
        const res = await this.ctx.api("/v1/chat", {
          method: "POST",
          body: {
            session_id: sid,
            message: text,
            channel: "studio",
            mode: this.mode,
            allow_antigravity: true,
          },
        });
        this.streamingTurn = null;
        this.messages.push({
          role: "assistant",
          content: res.response || "",
          metadata: {
            gear: res.gear,
            mode: res.mode,
            ttft_ms: res.ttft_ms,
            thought_steps: res.thought_steps || [],
            sources: res.sources || [],
          },
        });
        this.renderMessages();
        await this.refreshSessions();
      } catch (err) {
        this.streamingTurn = null;
        this.ctx.toast(`Sohbet hatasi: ${err.message}`, "error");
        this.renderMessages();
      }
    }
  }

  handleSynapseEvent(env) {
    const et = env.event_type;
    const p = env.payload || {};

    if (et === "session.updated") {
      const sid = p.session_id || env.session_id;
      const found = this.sessions.find((s) => s.id === sid);
      if (found && p.title) found.title = p.title;
      if (sid === this.activeSessionId && this.elHeaderTitle && p.title) {
        this.elHeaderTitle.textContent = p.title;
      }
      this.refreshSessions();
      return;
    }

    if (env.session_id !== this.activeSessionId) return;

    if (et === "brain.gear_selected" && this.streamingTurn) {
      this.streamingTurn.gear = p.gear;
      this.streamingTurn.thoughts.push(p.reason || `Vites ${p.gear} secildi`);
      this.renderMessages();
    } else if (et === "brain.thought_step" && this.streamingTurn && p.text) {
      this.streamingTurn.thoughts.push(p.text);
      this.renderMessages();
    } else if (et === "tool.started" && this.streamingTurn) {
      this.streamingTurn.thoughts.push(`Arac calisiyor: ${p.tool_name || ""}`);
      this.renderMessages();
    } else if (et === "brain.token_delta" && this.streamingTurn) {
      this.streamingTurn.text += p.delta || p.text || "";
      this.renderMessages();
    } else if (et === "brain.final_response") {
      const finalTxt = p.text || this.streamingTurn?.text || "";
      const thoughts = p.thought_steps || this.streamingTurn?.thoughts || [];
      this.streamingTurn = null;
      this.messages.push({
        role: "assistant",
        content: finalTxt,
        metadata: {
          gear: p.gear,
          mode: p.mode || this.mode,
          ttft_ms: p.ttft_ms,
          thought_steps: thoughts,
          sources: p.sources || [],
        },
      });
      this.renderMessages();
      this.refreshSessions();
    } else if (et === "sys.error" && this.streamingTurn) {
      this.streamingTurn = null;
      this.messages.push({ role: "assistant", content: `**Hata:** ${p.error || "Bilinmeyen hata"}`, metadata: {} });
      this.renderMessages();
    }
  }
}
