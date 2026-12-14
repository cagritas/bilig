/**
 * Antigravity-style Agentic Code Workspace (File Tree + Tabbed Code/Diff + bwrap Terminal + IDE Agent).
 */

import { attachCodeCopyHandlers, escapeHtml, renderColorizedDiff, renderMarkdown } from "./markdown.js";

export class WorkspaceView {
  constructor(ctx) {
    this.ctx = ctx;
    this.projects = [];
    this.activeSlug = localStorage.getItem("jarvis_ws_slug") || "";
    this.tree = [];
    this.treeFilter = "";
    this.openTabs = []; // [{path, language, content, lineCount, selection}]
    this.activeTabPath = null;
    this.centerMode = "code"; // "code" | "diff"
    this.gitStatus = null;
    this.agentMessages = [];
    this.pendingSessionId = null;
    this._bindDom();
  }

  _bindDom() {
    this.elProjSelect = document.getElementById("ws-project-select");
    this.elTreeFilter = document.getElementById("ws-tree-filter");
    this.elTree = document.getElementById("ws-file-tree");
    this.elTabs = document.getElementById("ws-editor-tabs");
    this.elViewer = document.getElementById("ws-code-viewer");
    this.elTermOut = document.getElementById("ws-terminal-output");
    this.elAgentLog = document.getElementById("ws-agent-log");
    this.elAgentPrompt = document.getElementById("ws-agent-prompt");
    this.elAgentSelect = document.getElementById("ws-agent-specialist");
    this.elContextChip = document.getElementById("ws-context-chip");
    this.elImportModal = document.getElementById("modal-import-project");

    this.elProjSelect?.addEventListener("change", (e) => {
      this.selectProject(e.target.value);
    });
    this.elTreeFilter?.addEventListener("input", (e) => {
      this.treeFilter = (e.target.value || "").toLowerCase();
      this.renderTree();
    });

    document.getElementById("btn-ws-refresh")?.addEventListener("click", () => this.refreshProjectState());
    document.getElementById("btn-toggle-ide-sidebar")?.addEventListener("click", () => {
      document.getElementById("panel-ide-root")?.classList.toggle("sidebar-collapsed");
    });
    document.getElementById("btn-ws-run-lint")?.addEventListener("click", (e) => {
      if (e.target.closest?.("[data-help]")) return;
      this.runCheck("lint");
    });
    document.getElementById("btn-ws-run-test")?.addEventListener("click", (e) => {
      if (e.target.closest?.("[data-help]")) return;
      this.runCheck("test");
    });
    document.getElementById("btn-ws-run-both")?.addEventListener("click", () => this.runCheck("both"));
    document.getElementById("btn-ws-diff-tab")?.addEventListener("click", (e) => {
      if (e.target.closest?.("[data-help]")) return;
      this.centerMode = "diff";
      this.renderCenterPane();
    });
    document.getElementById("btn-ws-ask-agent")?.addEventListener("click", () => this.askIdeAgent());
    document.getElementById("btn-ws-dispatch-solo")?.addEventListener("click", () => this.dispatchWorktreeTask());
    document.getElementById("btn-open-import-modal")?.addEventListener("click", () => {
      if (this.elImportModal) this.elImportModal.classList.remove("hidden");
    });
    document.getElementById("btn-close-import-modal")?.addEventListener("click", () => {
      if (this.elImportModal) this.elImportModal.classList.add("hidden");
    });
    document.getElementById("form-import-project")?.addEventListener("submit", (e) => {
      e.preventDefault();
      this.submitImportProject();
    });
  }

  async init() {
    await this.refreshProjects();
    if (this.activeSlug && this.projects.some((p) => p.slug === this.activeSlug)) {
      await this.selectProject(this.activeSlug);
    } else if (this.projects.length > 0) {
      await this.selectProject(this.projects[0].slug);
    } else {
      this.renderTree();
      this.renderCenterPane();
    }
  }

  async refreshProjects() {
    try {
      const res = await this.ctx.api("/v1/company/projects");
      this.projects = res.projects || [];
      if (this.elProjSelect) {
        if (!this.projects.length) {
          this.elProjSelect.innerHTML = `<option value="">Proje yok (Ekle / Git Klonla)</option>`;
        } else {
          this.elProjSelect.innerHTML = this.projects
            .map((p) => `<option value="${escapeHtml(p.slug)}">${escapeHtml(p.slug)} (${escapeHtml(p.default_branch)})</option>`)
            .join("");
          if (this.activeSlug) this.elProjSelect.value = this.activeSlug;
        }
      }
    } catch {
      this.projects = [];
    }
  }

  async selectProject(slug) {
    if (!slug) return;
    this.activeSlug = slug;
    localStorage.setItem("jarvis_ws_slug", slug);
    if (this.elProjSelect) this.elProjSelect.value = slug;
    this.openTabs = [];
    this.activeTabPath = null;
    this.centerMode = "code";
    await this.refreshProjectState();
  }

  async refreshProjectState() {
    if (!this.activeSlug) return;
    try {
      const [treeRes, gitRes] = await Promise.all([
        this.ctx.api(`/v1/workspace/${encodeURIComponent(this.activeSlug)}/tree`),
        this.ctx.api(`/v1/workspace/${encodeURIComponent(this.activeSlug)}/git-status`),
      ]);
      this.tree = treeRes.entries || [];
      this.gitStatus = gitRes;
      this.renderTree();
      if (!this.activeTabPath) {
        const firstFile = this.tree.find((e) => e.type === "file" && (e.path.endsWith(".py") || e.path.endsWith(".md"))) ||
          this.tree.find((e) => e.type === "file");
        if (firstFile) await this.openFile(firstFile.path);
      } else {
        this.renderCenterPane();
      }
    } catch (err) {
      this.ctx.toast(`Calisma alani yuklenemedi: ${err.message}`, "error");
    }
  }

  renderTree() {
    if (!this.elTree) return;
    if (!this.activeSlug) {
      this.elTree.innerHTML = `<div class="muted-empty">Soldan bir proje secin veya + Proje Ekle kullanin.</div>`;
      return;
    }
    const files = this.tree.filter((e) => e.type === "file" && (!this.treeFilter || e.path.toLowerCase().includes(this.treeFilter)));
    if (!files.length) {
      this.elTree.innerHTML = `<div class="muted-empty">Eslesen dosya bulunamadi</div>`;
      return;
    }
    this.elTree.innerHTML = files
      .slice(0, 350)
      .map((f) => {
        const active = f.path === this.activeTabPath ? "active" : "";
        return `
          <button type="button" class="tree-file ${active}" data-path="${escapeHtml(f.path)}">
            <span class="tree-lang">${escapeHtml((f.language || "txt").slice(0, 3).toUpperCase())}</span>
            <span class="tree-path">${escapeHtml(f.path)}</span>
          </button>
        `;
      })
      .join("");

    this.elTree.querySelectorAll(".tree-file").forEach((btn) => {
      btn.addEventListener("click", () => this.openFile(btn.dataset.path));
    });
  }

  async openFile(relPath) {
    if (!this.activeSlug || !relPath) return;
    const existing = this.openTabs.find((t) => t.path === relPath);
    if (!existing) {
      try {
        const data = await this.ctx.api(
          `/v1/workspace/${encodeURIComponent(this.activeSlug)}/file?path=${encodeURIComponent(relPath)}`
        );
        this.openTabs.push({
          path: data.path,
          language: data.language,
          content: data.content,
          lineCount: data.line_count,
          selection: "",
        });
      } catch (err) {
        this.ctx.toast(`Dosya acilamadi: ${err.message}`, "error");
        return;
      }
    }
    this.activeTabPath = relPath;
    this.centerMode = "code";
    this.renderTree();
    this.renderCenterPane();
  }

  closeTab(relPath) {
    this.openTabs = this.openTabs.filter((t) => t.path !== relPath);
    if (this.activeTabPath === relPath) {
      this.activeTabPath = this.openTabs.length ? this.openTabs[this.openTabs.length - 1].path : null;
    }
    this.renderTree();
    this.renderCenterPane();
  }

  renderCenterPane() {
    if (this.elTabs) {
      const codeTabs = this.openTabs
        .map((t) => {
          const active = this.centerMode === "code" && t.path === this.activeTabPath ? "active" : "";
          const label = t.path.split("/").pop();
          return `
            <div class="editor-tab ${active}" data-tab-path="${escapeHtml(t.path)}" title="${escapeHtml(t.path)}">
              <span>${escapeHtml(label)}</span>
              <button type="button" class="tab-close" data-close-path="${escapeHtml(t.path)}">×</button>
            </div>
          `;
        })
        .join("");
      const diffActive = this.centerMode === "diff" ? "active" : "";
      this.elTabs.innerHTML =
        codeTabs + `<button type="button" class="editor-tab diff-tab ${diffActive}" id="btn-ws-diff-inline">Git Diff & Onay</button>`;

      this.elTabs.querySelectorAll("[data-tab-path]").forEach((el) => {
        el.addEventListener("click", (e) => {
          if (e.target.classList.contains("tab-close")) return;
          this.activeTabPath = el.dataset.tabPath;
          this.centerMode = "code";
          this.renderCenterPane();
        });
      });
      this.elTabs.querySelectorAll("[data-close-path]").forEach((btn) => {
        btn.addEventListener("click", () => this.closeTab(btn.dataset.closePath));
      });
      document.getElementById("btn-ws-diff-inline")?.addEventListener("click", () => {
        this.centerMode = "diff";
        this.renderCenterPane();
      });
    }

    const activeTab = this.openTabs.find((t) => t.path === this.activeTabPath);
    if (this.elContextChip) {
      this.elContextChip.textContent = activeTab
        ? `Odak: ${activeTab.path}${activeTab.selection ? " (Seçili Satırlar)" : ""}`
        : "Dosya secilmedi";
    }

    if (!this.elViewer) return;

    if (this.centerMode === "diff") {
      const pendingMissions = (this.gitStatus?.missions || []).filter((m) => m.status === "awaiting_ceo");
      const workingDiff = this.gitStatus?.working_diff || "";
      const missionHtml = pendingMissions
        .map(
          (m) => `
          <div class="diff-mission-card">
            <div class="diff-mission-hdr">
              <strong>${escapeHtml(m.title)}</strong>
              <span class="badge-warn">CEO Onayı Bekliyor (${m.review_score || 95}/100)</span>
            </div>
            <div class="diff-box">${renderColorizedDiff((m.final_diff || "(diff bos)").slice(0, 12000))}</div>
            <div class="diff-actions">
              <button type="button" class="btn-primary btn-sm" data-ceo-merge="${escapeHtml(m.id)}" data-approved="1">Onayla & Merge (--no-ff)</button>
              <button type="button" class="btn-danger btn-sm" data-ceo-merge="${escapeHtml(m.id)}" data-approved="0">Reddet</button>
            </div>
          </div>
        `
        )
        .join("");

      this.elViewer.innerHTML = `
        <div class="diff-view-wrap">
          <h4>Aktif Çalışma Ağacı (${escapeHtml(this.gitStatus?.branch || "main")})</h4>
          <div class="diff-box">${renderColorizedDiff(workingDiff || "")}</div>
          ${missionHtml || '<div class="muted-empty">Onay bekleyen worktree gorevi yok.</div>'}
        </div>
      `;

      this.elViewer.querySelectorAll("[data-ceo-merge]").forEach((btn) => {
        btn.addEventListener("click", async () => {
          const mid = btn.dataset.ceoMerge;
          const approved = btn.dataset.approved === "1";
          try {
            await this.ctx.api(`/v1/company/missions/${mid}/approve`, {
              method: "POST",
              body: { approved, source_channel: "studio_ide" },
            });
            this.ctx.toast(approved ? "Dal ana dala birlestirildi!" : "Gorev reddedildi.", "info");
            setTimeout(() => this.refreshProjectState(), 600);
          } catch (err) {
            this.ctx.toast(err.message, "error");
          }
        });
      });
      return;
    }

    if (!activeTab) {
      this.elViewer.innerHTML = `<div class="muted-empty">Görüntülemek için soldaki ağaçtan bir dosya seçin.</div>`;
      return;
    }

    const lines = activeTab.content.split("\n");
    const numbered = lines
      .map(
        (ln, i) =>
          `<div class="code-line"><span class="ln-no">${i + 1}</span><span class="ln-txt">${escapeHtml(ln)}</span></div>`
      )
      .join("");
    this.elViewer.innerHTML = `<div class="code-lines" id="ws-code-lines">${numbered}</div>`;

    // Capture user text selection inside code viewer to enrich IDE agent prompt
    this.elViewer.addEventListener("mouseup", () => {
      const sel = window.getSelection()?.toString()?.trim() || "";
      if (activeTab && sel.length > 0 && sel.length < 2400) {
        activeTab.selection = sel;
        if (this.elContextChip) {
          this.elContextChip.textContent = `Odak: ${activeTab.path} (Seçili Kod: ${sel.split("\n").length} satır)`;
        }
      }
    });
  }

  async runCheck(kind) {
    if (!this.activeSlug || !this.elTermOut) return;
    this.elTermOut.textContent = `[bwrap --unshare-net] ${this.activeSlug} icin '${kind}' dogrulamasi baslatiliyor...\n`;
    try {
      const res = await this.ctx.api(`/v1/workspace/${encodeURIComponent(this.activeSlug)}/run-check`, {
        method: "POST",
        body: { kind },
      });
      const lines = (res.steps || []).map(
        (s) =>
          `=== ${s.name.toUpperCase()} (${s.command.join(" ")}) -> ${s.passed ? "PASS" : "FAIL"} (exit=${s.returncode}) ===\n${s.stdout || ""}${s.stderr || ""}`
      );
      this.elTermOut.textContent = lines.join("\n") || (res.passed ? "PASS" : "FAIL");
    } catch (err) {
      this.elTermOut.textContent = `Sandbox calistirma hatasi: ${err.message}`;
    }
  }

  async askIdeAgent() {
    const prompt = this.elAgentPrompt?.value.trim();
    if (!prompt || !this.activeSlug) return;
    const activeTab = this.openTabs.find((t) => t.path === this.activeTabPath);
    const wsCtx = {
      project_slug: this.activeSlug,
      active_file: activeTab?.path || null,
      selection: activeTab?.selection || null,
      file_excerpt: activeTab ? activeTab.content.slice(0, 3000) : null,
    };

    this.agentMessages.push({ role: "user", text: prompt });
    this.elAgentPrompt.value = "";
    this.renderAgentLog();

    try {
      const res = await this.ctx.api("/v1/chat", {
        method: "POST",
        body: {
          session_id: this.pendingSessionId,
          message: prompt,
          channel: "ide",
          mode: "auto",
          project_slug: this.activeSlug,
          workspace_context: wsCtx,
        },
      });
      this.pendingSessionId = res.session_id;
      this.agentMessages.push({ role: "assistant", text: res.response || "" });
      this.renderAgentLog();
    } catch (err) {
      this.agentMessages.push({ role: "assistant", text: `Hata: ${err.message}` });
      this.renderAgentLog();
    }
  }

  async dispatchWorktreeTask() {
    const prompt = this.elAgentPrompt?.value.trim();
    if (!prompt || !this.activeSlug) return;
    const agentId = this.elAgentSelect?.value || "etkin";
    const activeTab = this.openTabs.find((t) => t.path === this.activeTabPath);
    this.agentMessages.push({
      role: "user",
      text: `[Worktree Kodlama -> ${agentId.toUpperCase()}] ${prompt}`,
    });
    this.elAgentPrompt.value = "";
    this.renderAgentLog();
    try {
      const res = await this.ctx.api(`/v1/workspace/${encodeURIComponent(this.activeSlug)}/agent-task`, {
        method: "POST",
        body: {
          prompt,
          active_file: activeTab?.path || null,
          selection: activeTab?.selection || null,
          agent_id: agentId,
          background: true,
        },
      });
      this.agentMessages.push({
        role: "assistant",
        text: `Izole **${res.callsign || agentId.toUpperCase()}** gorevi kuyruga alindi (\`${res.mission_id}\`). Tamamlaninca **Git Diff & Onay** sekmesinden birlestirebilirsin.`,
      });
      this.renderAgentLog();
    } catch (err) {
      this.ctx.toast(`Gorev baslatilamadi: ${err.message}`, "error");
    }
  }

  renderAgentLog() {
    if (!this.elAgentLog) return;
    if (!this.agentMessages.length) {
      this.elAgentLog.innerHTML = `<div class="muted-empty">Acik dosya veya secili satirlar hakkinda soru sor ya da izole worktree kodlama gorevi ver.</div>`;
      return;
    }
    this.elAgentLog.innerHTML = this.agentMessages
      .map((m) =>
        m.role === "user"
          ? `<div class="ws-msg user">${escapeHtml(m.text)}</div>`
          : `<div class="ws-msg assistant md-body">${renderMarkdown(m.text)}</div>`
      )
      .join("");
    attachCodeCopyHandlers(this.elAgentLog);
    this.elAgentLog.scrollTop = this.elAgentLog.scrollHeight;
  }

  async submitImportProject() {
    const slug = document.getElementById("inp-imp-slug")?.value.trim();
    const repoPath = document.getElementById("inp-imp-path")?.value.trim() || null;
    const gitUrl = document.getElementById("inp-imp-git")?.value.trim() || null;
    const branch = document.getElementById("inp-imp-branch")?.value.trim() || "main";
    if (!slug) return;
    try {
      await this.ctx.api("/v1/workspace/projects/import", {
        method: "POST",
        body: { slug, repo_path: repoPath, git_url: gitUrl, default_branch: branch },
      });
      if (this.elImportModal) this.elImportModal.classList.add("hidden");
      this.ctx.toast(`Proje '${slug}' iceri aktarildi.`, "info");
      await this.refreshProjects();
      await this.selectProject(slug);
    } catch (err) {
      this.ctx.toast(`Proje eklenemedi: ${err.message}`, "error");
    }
  }
}
