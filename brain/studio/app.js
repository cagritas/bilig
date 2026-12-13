(() => {
  const TOKEN_KEY = "jarvis_token";
  const STAGES = ["architecting", "coding", "qa_fixing", "reviewing", "awaiting_ceo"];

  const state = {
    token: "",
    projects: [],
    missions: [],
    selectedMissionId: null,
    filter: "all",
    activeTab: "company",
    ws: null,
    chatSessionId: null,
    pendingBrainApproval: null,
    pollTimer: null,
  };

  function el(id) {
    return document.getElementById(id);
  }

  function escapeHtml(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function initTokenFromUrlOrStorage() {
    const params = new URLSearchParams(window.location.search);
    const urlTok = params.get("token");
    if (urlTok) {
      localStorage.setItem(TOKEN_KEY, urlTok.trim());
      params.delete("token");
      const rest = params.toString();
      const cleanUrl = window.location.pathname + (rest ? `?${rest}` : "");
      window.history.replaceState({}, "", cleanUrl);
    }
    state.token = (localStorage.getItem(TOKEN_KEY) || "").trim();
  }

  function openTokenModal() {
    el("token-input").value = state.token;
    el("token-modal").classList.remove("hidden");
  }

  function closeTokenModal() {
    el("token-modal").classList.add("hidden");
  }

  async function apiFetch(path, options = {}) {
    const headers = new Headers(options.headers || {});
    if (state.token) {
      headers.set("X-Jarvis-Token", state.token);
    }
    if (options.body && !headers.has("Content-Type")) {
      headers.set("Content-Type", "application/json");
    }
    const resp = await fetch(path, { ...options, headers });
    if (resp.status === 403) {
      openTokenModal();
      throw new Error("LAN Zero-Trust Auth required (403). Please enter X-Jarvis-Token.");
    }
    if (!resp.ok) {
      let msg = `HTTP ${resp.status}`;
      try {
        const err = await resp.json();
        if (err.detail) msg = err.detail;
      } catch (_) {
        // Keep HTTP code fallback
      }
      throw new Error(msg);
    }
    return resp.json();
  }

  function renderTelemetry(tele, devices) {
    if (tele) {
      el("tele-cpu").textContent = tele.cpu_temp_c != null ? `${tele.cpu_temp_c}°C` : "--";
      el("tele-igpu").textContent = tele.igpu_temp_c != null ? `${tele.igpu_temp_c}°C` : "--";
      if (tele.gtt_used_gib != null && tele.gtt_total_gib != null) {
        el("tele-gtt").textContent = `${tele.gtt_used_gib}/${tele.gtt_total_gib}G`;
      }
      el("tele-ram").textContent = tele.ram_available_gib != null ? `${tele.ram_available_gib}G` : "--";
    }
    if (devices && typeof devices === "object") {
      const first = Object.values(devices)[0];
      if (first) {
        el("tele-hud").textContent = first.battery_pct != null ? `${first.model} (${first.battery_pct}%)` : first.model;
      }
    }
  }

  async function refreshHealth() {
    try {
      const data = await apiFetch("/health");
      el("meta-version").textContent = `v${data.version || "5.1.0"}`;
      el("meta-mode").textContent = data.ai_mode || "local_only";
      renderTelemetry(data.telemetry, data.devices);
    } catch (err) {
      console.debug("Health fetch error:", err.message);
    }
  }

  function renderProjects() {
    const wrap = el("projects-list");
    const sel = el("mission-project");
    const prevSel = sel.value;

    if (!state.projects.length) {
      wrap.innerHTML = `<div class="empty-note">No registered projects yet. Click <b>+ New Project</b> to add one.</div>`;
      sel.innerHTML = `<option value="">No project registered...</option>`;
      return;
    }

    wrap.innerHTML = state.projects
      .map(
        (p) => `
      <div class="project-card">
        <div class="card-top">
          <span class="card-title mono">${escapeHtml(p.slug)}</span>
          <button type="button" class="btn btn-sm btn-ghost btn-repomap" data-slug="${escapeHtml(p.slug)}">AST RepoMap</button>
        </div>
        <div class="card-sub">${escapeHtml(p.repo_path)}</div>
      </div>`
      )
      .join("");

    sel.innerHTML = state.projects
      .map((p) => `<option value="${escapeHtml(p.slug)}">${escapeHtml(p.slug)} (${escapeHtml(p.default_branch || "main")})</option>`)
      .join("");
    if (prevSel && state.projects.some((p) => p.slug === prevSel)) {
      sel.value = prevSel;
    }

    const growthSel = el("growth-project-select");
    if (growthSel) {
      const prevG = growthSel.value;
      growthSel.innerHTML =
        `<option value="">All Registered Projects (up to 3)</option>` +
        state.projects.map((p) => `<option value="${escapeHtml(p.slug)}">${escapeHtml(p.slug)}</option>`).join("");
      if (prevG && state.projects.some((p) => p.slug === prevG)) {
        growthSel.value = prevG;
      }
    }

    wrap.querySelectorAll(".btn-repomap").forEach((btn) => {
      btn.addEventListener("click", (e) => {
        e.stopPropagation();
        openRepoMap(btn.dataset.slug);
      });
    });
  }

  async function refreshProjects() {
    try {
      const data = await apiFetch("/v1/company/projects");
      state.projects = data.projects || [];
      renderProjects();
    } catch (err) {
      el("projects-list").innerHTML = `<div class="empty-note">${escapeHtml(err.message)}</div>`;
    }
  }

  async function openRepoMap(slug) {
    el("repomap-title").textContent = `AST RepoMap // ${slug}`;
    el("repomap-meta").textContent = "Generating AST symbol index...";
    el("repomap-content").textContent = "";
    el("repomap-modal").classList.remove("hidden");
    try {
      const res = await apiFetch(`/v1/company/projects/${encodeURIComponent(slug)}/repo-map?max_tokens=2400`);
      el("repomap-meta").textContent = `Files: ${res.included_files}/${res.total_files} · ~${res.estimated_tokens} tokens · Root: ${res.repo_root}`;
      el("repomap-content").textContent = res.repo_map || "(empty repository)";
    } catch (err) {
      el("repomap-meta").textContent = `Error: ${err.message}`;
    }
  }

  function updatePipelineHighlight(activeStatus) {
    const activeIdx = STAGES.indexOf(activeStatus);
    const isTerminalGood = activeStatus === "merged";
    document.querySelectorAll("#pipeline-bar .pipe-step").forEach((node) => {
      const st = node.dataset.stage;
      const idx = STAGES.indexOf(st);
      node.classList.remove("active", "done");
      if (isTerminalGood || (activeIdx > -1 && idx < activeIdx)) {
        node.classList.add("done");
      } else if (idx === activeIdx) {
        node.classList.add("active");
      }
    });
  }

  function matchesFilter(mission) {
    const f = state.filter;
    if (f === "all") return true;
    if (f === "active") {
      return ["queued", "architecting", "coding", "qa_fixing", "reviewing"].includes(mission.status);
    }
    if (f === "failed") {
      return ["failed", "rejected", "cancelled"].includes(mission.status);
    }
    return mission.status === f;
  }

  function renderMissions() {
    const feed = el("missions-feed");
    const visible = state.missions.filter(matchesFilter);
    if (!visible.length) {
      feed.innerHTML = `<div class="empty-note">No missions in this view.</div>`;
      return;
    }

    feed.innerHTML = visible
      .map((m) => {
        const selected = m.id === state.selectedMissionId ? "selected" : "";
        const score = m.review_score != null ? `Review ${m.review_score}/100` : "Pending review";
        return `
        <div class="mission-card ${selected}" data-id="${escapeHtml(m.id)}">
          <div class="card-top">
            <span class="card-title">${escapeHtml(m.title)}</span>
            <span class="status-badge status-${escapeHtml(m.status)}">${escapeHtml(m.status)}</span>
          </div>
          <div class="card-sub">${escapeHtml(m.project_slug)} · QA ${escapeHtml(m.qa_rounds ?? 0)} · ${escapeHtml(score)}</div>
        </div>`;
      })
      .join("");

    feed.querySelectorAll(".mission-card").forEach((card) => {
      card.addEventListener("click", () => selectMission(card.dataset.id));
    });
  }

  function renderDiff(diffText) {
    const box = el("insp-diff");
    if (!diffText || !diffText.trim()) {
      box.textContent = "No diff generated yet.";
      return;
    }
    const html = diffText
      .split("\n")
      .map((line) => {
        const safe = escapeHtml(line);
        if (line.startsWith("diff --git") || line.startsWith("+++") || line.startsWith("---")) {
          return `<span class="diff-line-file">${safe}</span>`;
        }
        if (line.startsWith("@@")) {
          return `<span class="diff-line-hunk">${safe}</span>`;
        }
        if (line.startsWith("+")) {
          return `<span class="diff-line-add">${safe}</span>`;
        }
        if (line.startsWith("-")) {
          return `<span class="diff-line-del">${safe}</span>`;
        }
        return safe;
      })
      .join("\n");
    box.innerHTML = html;
  }

  function renderInspector(m) {
    if (!m) {
      el("inspector-empty").classList.remove("hidden");
      el("inspector-body").classList.add("hidden");
      return;
    }
    el("inspector-empty").classList.add("hidden");
    el("inspector-body").classList.remove("hidden");

    el("insp-project").textContent = m.project_slug || "--";
    el("insp-branch").textContent = m.branch_name || "(unassigned)";
    el("insp-title").textContent = m.title || "--";
    const badge = el("insp-status-badge");
    badge.textContent = m.status || "--";
    badge.className = `status-badge status-${m.status}`;
    el("insp-brief").textContent = m.brief || "";
    el("insp-qa-rounds").textContent = `QA Rounds: ${m.qa_rounds ?? 0}`;

    updatePipelineHighlight(m.status);

    // CEO Gate visibility
    const isGate = m.status === "awaiting_ceo";
    el("ceo-gate-bar").classList.toggle("hidden", !isGate);

    const isRunning = ["queued", "architecting", "coding", "qa_fixing", "reviewing"].includes(m.status);
    el("active-cancel-bar").classList.toggle("hidden", !isRunning);

    const errBox = el("insp-error-box");
    if (m.error_message) {
      errBox.textContent = m.error_message;
      errBox.classList.remove("hidden");
    } else {
      errBox.classList.add("hidden");
    }

    const arch = m.arch_spec || {};
    el("insp-arch-summary").textContent = arch.summary_tr || "Waiting for Architect specification...";

    const tasks = m.tasks || [];
    el("insp-tasks-body").innerHTML = tasks.length
      ? tasks
          .map(
            (t) => `
          <tr>
            <td><b>${escapeHtml(t.id)}</b>: ${escapeHtml(t.title)}</td>
            <td class="mono">${escapeHtml((t.target_files || []).join(", "))}</td>
            <td class="mono">${escapeHtml((t.depends_on || []).join(", ") || "-")}</td>
            <td class="mono">${t.worker_slot != null ? `Slot ${escapeHtml(t.worker_slot)}` : "-"}</td>
            <td><span class="status-badge status-${escapeHtml(t.status)}">${escapeHtml(t.status)}</span></td>
          </tr>`
          )
          .join("")
      : `<tr><td colspan="5" class="muted-text">No tasks scheduled yet.</td></tr>`;

    const verdict = m.review_verdict || {};
    el("insp-review-score").textContent = m.review_score != null ? `${m.review_score} / 100` : "-- / 100";
    el("insp-review-summary").textContent = verdict.summary_tr || "Principal Reviewer has not run yet.";

    const issues = verdict.blocking_issues || [];
    const praise = verdict.praise_tr || [];
    let revHtml = "";
    if (issues.length) {
      revHtml += `<ul>${issues.map((i) => `<li><b>[${escapeHtml(i.severity)}] ${escapeHtml(i.file)}</b>: ${escapeHtml(i.detail_tr)}</li>`).join("")}</ul>`;
    }
    if (praise.length) {
      revHtml += `<ul>${praise.map((p) => `<li>✓ ${escapeHtml(p)}</li>`).join("")}</ul>`;
    }
    el("insp-review-details").innerHTML = revHtml;

    renderDiff(m.final_diff || "");
  }

  async function selectMission(id) {
    state.selectedMissionId = id;
    renderMissions();
    try {
      const full = await apiFetch(`/v1/company/missions/${encodeURIComponent(id)}`);
      renderInspector(full);
    } catch (err) {
      console.error("Failed loading mission details:", err.message);
    }
  }

  async function refreshMissions(preserveSelection = true) {
    try {
      const data = await apiFetch("/v1/company/missions?limit=30");
      state.missions = data.missions || [];
      if (!preserveSelection || !state.selectedMissionId || !state.missions.some((m) => m.id === state.selectedMissionId)) {
        state.selectedMissionId = state.missions[0]?.id || null;
      }
      renderMissions();
      if (state.selectedMissionId) {
        const full = await apiFetch(`/v1/company/missions/${encodeURIComponent(state.selectedMissionId)}`);
        renderInspector(full);
      } else {
        renderInspector(null);
      }
    } catch (err) {
      el("missions-feed").innerHTML = `<div class="empty-note">${escapeHtml(err.message)}</div>`;
    }
  }

  function appendChat(role, text) {
    const log = el("chat-log");
    const div = document.createElement("div");
    div.className = `chat-msg ${role}`;
    div.textContent = text;
    log.appendChild(div);
    log.scrollTop = log.scrollHeight;
  }

  function handleWsEnvelope(env) {
    const t = env.event_type;
    const p = env.payload || {};

    if (t === "sys.telemetry") {
      renderTelemetry(p, null);
    } else if (t === "company.stage") {
      const stage = p.stage || "";
      el("live-stage-text").textContent = `${stage.toUpperCase()} — ${p.label_tr || ""}`;
      if (stage.startsWith("nightly")) {
        refreshGrowthTab();
      } else if (state.selectedMissionId && p.mission_id === state.selectedMissionId) {
        selectMission(state.selectedMissionId);
      } else {
        refreshMissions(true);
      }
    } else if (t === "brain.gear_selected") {
      el("chat-gear-label").textContent = `Gear: ${p.gear || "?"}`;
    } else if (t === "brain.thought_step" && p.text) {
      appendChat("sys", `[THOUGHT] ${p.text}`);
    } else if (t === "tool.started") {
      appendChat("sys", `[TOOL] ${p.tool_name || p.tool || "tool"}`);
    } else if (t === "gate.approval_req") {
      state.pendingBrainApproval = p;
      el("brain-app-title").textContent = `Gatekeeper Tier ${p.tier ?? 1}: ${p.tool_name || ""}`;
      el("brain-app-summary").textContent = p.summary_tr || "Approval required";
      const diffBox = el("brain-app-diff");
      if (p.diff_preview) {
        diffBox.textContent = p.diff_preview;
        diffBox.classList.remove("hidden");
      } else {
        diffBox.classList.add("hidden");
      }
      el("brain-app-code").classList.toggle("hidden", Number(p.tier) !== 2);
      el("brain-approval-banner").classList.remove("hidden");
    } else if (t === "gate.approval_res") {
      el("brain-approval-banner").classList.add("hidden");
      state.pendingBrainApproval = null;
    }
  }

  function connectWebSocket() {
    if (state.ws) {
      state.ws.close();
      state.ws = null;
    }
    const proto = window.location.protocol === "https:" ? "wss" : "ws";
    const tokQuery = state.token ? `&token=${encodeURIComponent(state.token)}` : "";
    const url = `${proto}://${window.location.host}/ws/synapse?mode=hud${tokQuery}`;
    const dot = el("ws-dot");
    const label = el("ws-status-label");

    try {
      const ws = new WebSocket(url);
      state.ws = ws;
      ws.onopen = () => {
        dot.className = "pulse-dot online";
        label.textContent = "WS: CONNECTED";
      };
      ws.onmessage = (ev) => {
        try {
          handleWsEnvelope(JSON.parse(ev.data));
        } catch (err) {
          console.debug("WS parse error:", err);
        }
      };
      ws.onclose = (ev) => {
        dot.className = ev.code === 4403 ? "pulse-dot error" : "pulse-dot";
        label.textContent = ev.code === 4403 ? "WS: AUTH REQUIRED" : "WS: RECONNECTING";
        if (ev.code === 4403) {
          openTokenModal();
          return;
        }
        setTimeout(() => {
          if (state.ws === ws) connectWebSocket();
        }, 4000);
      };
    } catch (err) {
      dot.className = "pulse-dot error";
      label.textContent = "WS: ERROR";
    }
  }

  function formatDiffHtml(diffText) {
    return diffText
      .split("\n")
      .map((line) => {
        const safe = escapeHtml(line);
        if (line.startsWith("diff --git") || line.startsWith("+++") || line.startsWith("---")) {
          return `<span class="diff-line-file">${safe}</span>`;
        }
        if (line.startsWith("@@")) {
          return `<span class="diff-line-hunk">${safe}</span>`;
        }
        if (line.startsWith("+")) {
          return `<span class="diff-line-add">${safe}</span>`;
        }
        if (line.startsWith("-")) {
          return `<span class="diff-line-del">${safe}</span>`;
        }
        return safe;
      })
      .join("\n");
  }

  async function refreshGrowthTab() {
    try {
      const [autoRes, runsRes] = await Promise.all([
        apiFetch("/v1/company/autonomy"),
        apiFetch("/v1/company/nightly/runs?limit=15"),
      ]);
      const a = autoRes.analytics || {};
      el("kpi-autonomy").textContent = `${a.local_autonomy_pct ?? 100}%`;
      el("kpi-lessons").textContent = `${a.lessons_count ?? 0} (${a.lesson_hits ?? 0} hits)`;
      el("kpi-cache").textContent = `${a.cache_entries ?? 0} (${a.cache_hits ?? 0} hits)`;
      el("kpi-playbooks").textContent = `${a.playbooks_count ?? 0}`;
      el("kpi-frictions").textContent = `${a.open_frictions ?? 0} / ${a.resolved_frictions ?? 0}`;
      el("kpi-nightly-ready").textContent = `${a.nightly_ready ?? 0}`;

      const lessons = autoRes.lessons || [];
      el("lessons-list").innerHTML = lessons.length
        ? lessons
            .map(
              (ls) => `
            <div class="card">
              <div class="card-top">
                <span class="card-title mono">${escapeHtml(ls.error_signature)}</span>
                <span class="status-badge status-done">Hits: ${escapeHtml(ls.hit_count)}</span>
              </div>
              <div class="muted-text">${escapeHtml(ls.root_cause_tr)}</div>
              <div>${escapeHtml(ls.fix_pattern_tr)}</div>
            </div>`
            )
            .join("")
        : `<div class="empty-note">No engineering lessons recorded yet.</div>`;

      const frictions = autoRes.frictions || [];
      el("frictions-list").innerHTML = frictions.length
        ? frictions
            .map(
              (fr) => `
            <div class="card">
              <div class="card-top">
                <span class="card-title mono">#${escapeHtml(fr.id)} · ${escapeHtml(fr.failure_type)}</span>
              </div>
              <div class="muted-text">${escapeHtml(fr.trigger_prompt)}</div>
            </div>`
            )
            .join("")
        : `<div class="empty-note">Zero unresolved friction logs.</div>`;

      const runs = runsRes.runs || [];
      el("nightly-runs-list").innerHTML = runs.length
        ? runs
            .map((r) => {
              const ready = r.status === "candidate_ready";
              const badgeCls = r.status === "candidate_ready" ? "awaiting_ceo" : r.status === "merged" ? "merged" : r.status === "failed" ? "failed" : "queued";
              const actions = ready
                ? `<div class="nightly-card-actions">
                    <button type="button" class="btn btn-sm btn-success btn-nightly-review" data-id="${escapeHtml(r.id)}" data-ok="true">Approve &amp; Merge (--no-ff)</button>
                    <button type="button" class="btn btn-sm btn-danger btn-nightly-review" data-id="${escapeHtml(r.id)}" data-ok="false">Dismiss</button>
                  </div>`
                : "";
              const diffHtml = r.diff_preview ? `<pre class="diff-viewer small">${formatDiffHtml(r.diff_preview)}</pre>` : "";
              return `
              <div class="card">
                <div class="card-top">
                  <span class="card-title">${escapeHtml(r.title)}</span>
                  <span class="status-badge status-${badgeCls}">${escapeHtml(r.finding_kind)} · ${escapeHtml(r.status)}</span>
                </div>
                <div class="card-sub mb-8">${escapeHtml(r.project_slug || "-")} · ${escapeHtml(r.branch_name || "no-branch")}</div>
                <div class="muted-text mb-8">${escapeHtml(r.summary_tr || "")}</div>
                ${diffHtml}
                ${actions}
              </div>`;
            })
            .join("")
        : `<div class="empty-note">No nightly R&amp;D runs yet.</div>`;

      el("nightly-runs-list")
        .querySelectorAll(".btn-nightly-review")
        .forEach((btn) => {
          btn.addEventListener("click", async () => {
            try {
              await apiFetch(`/v1/company/nightly/${encodeURIComponent(btn.dataset.id)}/review`, {
                method: "POST",
                body: JSON.stringify({ approved: btn.dataset.ok === "true", source_channel: "studio" }),
              });
              await refreshGrowthTab();
            } catch (err) {
              alert(err.message);
            }
          });
        });
    } catch (err) {
      console.debug("Growth refresh error:", err.message);
    }
  }

  function bindEvents() {
    // Tabs
    document.querySelectorAll(".tab-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const target = btn.dataset.tab;
        state.activeTab = target;
        document.querySelectorAll(".tab-btn").forEach((b) => b.classList.toggle("active", b === btn));
        el("tab-company").classList.toggle("hidden", target !== "company");
        el("tab-brain").classList.toggle("hidden", target !== "brain");
        el("tab-growth").classList.toggle("hidden", target !== "growth");
        if (target === "growth") {
          refreshGrowthTab();
        }
      });
    });

    el("btn-refresh-growth")?.addEventListener("click", refreshGrowthTab);
    el("nightly-run-form")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      const btn = el("btn-run-nightly");
      btn.disabled = true;
      btn.textContent = "Scanning...";
      try {
        const slug = el("growth-project-select").value || null;
        await apiFetch("/v1/company/nightly/run", {
          method: "POST",
          body: JSON.stringify({ project_slug: slug, force: true }),
        });
        await refreshGrowthTab();
      } catch (err) {
        alert(err.message);
      } finally {
        btn.disabled = false;
        btn.textContent = "Run Nightly R&D Scan Now";
      }
    });

    // HUD Quick Buttons
    el("btn-hud-wake").addEventListener("click", () => apiFetch("/v1/hud/effect", { method: "POST", body: JSON.stringify({ phase: "wake" }) }).catch(() => {}));
    el("btn-hud-standby").addEventListener("click", () => apiFetch("/v1/hud/effect", { method: "POST", body: JSON.stringify({ phase: "standby" }) }).catch(() => {}));

    // Token Modal
    el("btn-open-token").addEventListener("click", openTokenModal);
    el("btn-close-token").addEventListener("click", closeTokenModal);
    el("btn-close-repomap").addEventListener("click", () => el("repomap-modal").classList.add("hidden"));
    el("btn-clear-token").addEventListener("click", () => {
      localStorage.removeItem(TOKEN_KEY);
      state.token = "";
      el("token-input").value = "";
    });
    el("token-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      state.token = el("token-input").value.trim();
      if (state.token) localStorage.setItem(TOKEN_KEY, state.token);
      closeTokenModal();
      connectWebSocket();
      await Promise.all([refreshHealth(), refreshProjects(), refreshMissions()]);
    });

    // Project Toggle & Form
    el("btn-toggle-project").addEventListener("click", () => el("new-project-form").classList.toggle("hidden"));
    el("btn-cancel-project").addEventListener("click", () => el("new-project-form").classList.add("hidden"));
    el("new-project-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      const testCmd = el("proj-test").value.trim().split(/\s+/).filter(Boolean);
      const lintCmd = el("proj-lint").value.trim().split(/\s+/).filter(Boolean);
      const payload = {
        slug: el("proj-slug").value.trim(),
        repo_path: el("proj-path").value.trim() || null,
        default_branch: el("proj-branch").value.trim() || "main",
        test_cmd: testCmd.length ? testCmd : ["pytest", "-q"],
        lint_cmd: lintCmd.length ? lintCmd : ["ruff", "check", "."],
      };
      try {
        await apiFetch("/v1/company/projects", { method: "POST", body: JSON.stringify(payload) });
        el("new-project-form").reset();
        el("proj-branch").value = "main";
        el("proj-test").value = "pytest -q";
        el("proj-lint").value = "ruff check .";
        el("new-project-form").classList.add("hidden");
        await refreshProjects();
      } catch (err) {
        alert(err.message);
      }
    });

    // Launch Mission
    el("launch-mission-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      const payload = {
        project_slug: el("mission-project").value,
        title: el("mission-title").value.trim(),
        brief: el("mission-brief").value.trim(),
      };
      try {
        const res = await apiFetch("/v1/company/missions", { method: "POST", body: JSON.stringify(payload) });
        el("mission-title").value = "";
        el("mission-brief").value = "";
        state.selectedMissionId = res.mission_id;
        await refreshMissions(true);
      } catch (err) {
        alert(err.message);
      }
    });

    // Filters & Refresh
    el("mission-filters").querySelectorAll(".pill").forEach((pill) => {
      pill.addEventListener("click", () => {
        state.filter = pill.dataset.filter;
        el("mission-filters").querySelectorAll(".pill").forEach((p) => p.classList.toggle("active", p === pill));
        renderMissions();
      });
    });
    el("btn-refresh-missions").addEventListener("click", () => refreshMissions(true));

    // CEO Gate Actions
    async function submitCeoDecision(approved) {
      if (!state.selectedMissionId) return;
      const reason = el("ceo-reason-input").value.trim() || null;
      try {
        await apiFetch(`/v1/company/missions/${encodeURIComponent(state.selectedMissionId)}/approve`, {
          method: "POST",
          body: JSON.stringify({ approved, reason, source_channel: "studio" }),
        });
        el("ceo-reason-input").value = "";
        await refreshMissions(true);
      } catch (err) {
        alert(err.message);
      }
    }

    el("btn-ceo-approve").addEventListener("click", () => submitCeoDecision(true));
    el("btn-ceo-reject").addEventListener("click", () => submitCeoDecision(false));
    el("btn-cancel-mission").addEventListener("click", async () => {
      if (!state.selectedMissionId) return;
      try {
        await apiFetch(`/v1/company/missions/${encodeURIComponent(state.selectedMissionId)}/cancel`, { method: "POST" });
        await refreshMissions(true);
      } catch (err) {
        alert(err.message);
      }
    });

    // Brain Chat
    el("chat-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      const input = el("chat-input");
      const text = input.value.trim();
      if (!text) return;
      input.value = "";
      appendChat("user", text);
      try {
        const res = await apiFetch("/v1/chat", {
          method: "POST",
          body: JSON.stringify({ message: text, session_id: state.chatSessionId, channel: "studio", allow_antigravity: true }),
        });
        state.chatSessionId = res.session_id;
        appendChat("bot", res.response || "(empty response)");
      } catch (err) {
        appendChat("sys", `Error: ${err.message}`);
      }
    });

    // Brain Approval Banner
    async function resolveBrainApp(approved) {
      const app = state.pendingBrainApproval;
      if (!app) return;
      try {
        await apiFetch(`/v1/approvals/${encodeURIComponent(app.approval_id)}`, {
          method: "POST",
          body: JSON.stringify({
            approval_id: app.approval_id,
            approved,
            challenge_code: el("brain-app-code").value.trim() || null,
            source_channel: "studio",
          }),
        });
        el("brain-approval-banner").classList.add("hidden");
        state.pendingBrainApproval = null;
      } catch (err) {
        alert(err.message);
      }
    }
    el("btn-brain-approve").addEventListener("click", () => resolveBrainApp(true));
    el("btn-brain-reject").addEventListener("click", () => resolveBrainApp(false));

    // Memory Graph
    el("memory-recall-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      const q = el("mem-query").value.trim();
      if (!q) return;
      try {
        const res = await apiFetch("/v1/memory/graph", {
          method: "POST",
          body: JSON.stringify({ action: "recall", query: q, include_history: true }),
        });
        const facts = res.facts || [];
        el("mem-results").innerHTML = facts.length
          ? facts
              .map(
                (f) => `
              <div class="card">
                <div class="card-top">
                  <span class="card-title mono">${escapeHtml(f.category)}: ${escapeHtml(f.subject)}</span>
                  <span class="status-badge ${f.active ? "status-merged" : "status-rejected"}">${f.active ? "active" : "superseded"} (${escapeHtml(f.similarity)})</span>
                </div>
                <div>${escapeHtml(f.fact_text)}</div>
              </div>`
              )
              .join("")
          : `<div class="empty-note">No matching temporal facts found.</div>`;
      } catch (err) {
        el("mem-results").innerHTML = `<div class="empty-note">${escapeHtml(err.message)}</div>`;
      }
    });

    el("memory-remember-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      try {
        await apiFetch("/v1/memory/graph", {
          method: "POST",
          body: JSON.stringify({
            action: "remember",
            category: el("mem-cat").value,
            subject: el("mem-subj").value.trim(),
            fact_text: el("mem-fact").value.trim(),
          }),
        });
        el("mem-subj").value = "";
        el("mem-fact").value = "";
        el("mem-query").value = "preference";
        el("memory-recall-form").dispatchEvent(new Event("submit"));
      } catch (err) {
        alert(err.message);
      }
    });
  }

  async function boot() {
    initTokenFromUrlOrStorage();
    bindEvents();
    connectWebSocket();
    await Promise.all([refreshHealth(), refreshProjects(), refreshMissions(), refreshGrowthTab()]);
    state.pollTimer = setInterval(refreshHealth, 12000);
  }

  document.addEventListener("DOMContentLoaded", boot);
})();
