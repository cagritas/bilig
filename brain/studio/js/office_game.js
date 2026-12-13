/**
 * 60 FPS HTML5 Canvas Virtual AI Software Company ("Ofis Oyunu")
 * Upgraded v6.1.0: Cyber-Tech circuit pulses + arc reactor ring, enhanced 16-bit Pixel Startup sprites,
 * localized zone labels, live FPS HUD badge, and optional idle lounge roaming.
 */

export const OFFICE_ZONES = {
  ceo_desk: { label_tr: "CEO KOMUTA", label_en: "CEO COMMAND", x: 0.12, y: 0.20, w: 0.20, h: 0.25, accent: "#ff1f3d" },
  arch_office: { label_tr: "MİMARİ BÜRO", label_en: "ARCHITECT SUITE", x: 0.37, y: 0.12, w: 0.25, h: 0.23, accent: "#00e5ff" },
  code_bay_a: { label_tr: "KODLAMA A (BACKEND)", label_en: "CODE BAY A (BACKEND)", x: 0.12, y: 0.53, w: 0.24, h: 0.24, accent: "#ff3b5c" },
  code_bay_b: { label_tr: "KODLAMA B (SYSTEMS)", label_en: "CODE BAY B (SYSTEMS)", x: 0.41, y: 0.53, w: 0.24, h: 0.24, accent: "#a855f7" },
  qa_lab: { label_tr: "QA TEST LAB", label_en: "QA TEST LAB", x: 0.67, y: 0.12, w: 0.25, h: 0.24, accent: "#00e676" },
  audit_room: { label_tr: "DENETİM ODASI", label_en: "SECURITY AUDIT", x: 0.70, y: 0.43, w: 0.22, h: 0.23, accent: "#ffb300" },
  research_library: { label_tr: "AR-GE KÜTÜPHANESİ", label_en: "R&D LIBRARY", x: 0.41, y: 0.82, w: 0.24, h: 0.14, accent: "#38bdf8" },
  nightly_pod: { label_tr: "GECE OTONOM", label_en: "NIGHTLY POD", x: 0.70, y: 0.73, w: 0.22, h: 0.22, accent: "#f43f5e" },
  lounge: { label_tr: "KAHVE & MOLA", label_en: "COFFEE LOUNGE", x: 0.12, y: 0.82, w: 0.24, h: 0.14, accent: "#94a3b8" },
};

const CIRCUIT_LINKS = [
  ["ceo_desk", "arch_office"],
  ["arch_office", "code_bay_a"],
  ["arch_office", "code_bay_b"],
  ["code_bay_a", "qa_lab"],
  ["code_bay_b", "qa_lab"],
  ["qa_lab", "audit_room"],
  ["audit_room", "ceo_desk"],
  ["nightly_pod", "audit_room"],
  ["research_library", "arch_office"],
];

export class VirtualOfficeGame {
  constructor(canvas, onSelectAgent) {
    this.canvas = canvas;
    this.ctx = canvas.getContext("2d");
    this.onSelectAgent = onSelectAgent;
    this.theme = "cyber"; // "cyber" | "pixel"
    this.lang = "tr";
    this.showFps = true;
    this.idleRoam = true;
    this.selectedAgentId = null;
    this.hoverAgentId = null;
    this.agents = new Map();
    this.packets = [];
    this.particles = [];
    this._rafId = null;
    this._lastTs = 0;
    this._elapsed = 0;
    this._fpsSmooth = 60;
    this._nextRoamAt = 9.0;
    this._demoTimers = [];
    this._bindEvents();
  }

  setTheme(theme) {
    this.theme = theme === "pixel" ? "pixel" : "cyber";
  }

  setPrefs({ lang, theme, showFps, idleRoam }) {
    if (lang) this.lang = lang;
    if (theme) this.setTheme(theme);
    if (typeof showFps === "boolean") this.showFps = showFps;
    if (typeof idleRoam === "boolean") this.idleRoam = idleRoam;
  }

  setSelectedAgent(agentId) {
    this.selectedAgentId = agentId || null;
  }

  syncAgents(roster) {
    const seen = new Set();
    for (const a of roster || []) {
      seen.add(a.agent_id);
      const z = OFFICE_ZONES[a.zone] || OFFICE_ZONES.lounge;
      const homeX = z.x + z.w / 2;
      const homeY = z.y + z.h / 2 + 0.015;
      const prev = this.agents.get(a.agent_id);
      if (prev) {
        prev.callsign = a.callsign;
        prev.role_title = a.role_title;
        prev.color = a.avatar_color || z.accent;
        prev.homeZone = a.zone;
        prev.homeX = homeX;
        prev.homeY = homeY;
        prev.state = a.status || "idle";
        if (prev.state === "idle" && !prev.roamingUntil) {
          prev.tx = homeX;
          prev.ty = homeY;
        }
        if (a.current_task && prev.state !== "idle") {
          prev.bubble = a.current_task.slice(0, 42);
        }
      } else {
        this.agents.set(a.agent_id, {
          id: a.agent_id,
          callsign: a.callsign,
          role_title: a.role_title,
          color: a.avatar_color || z.accent,
          homeZone: a.zone,
          homeX,
          homeY,
          x: homeX,
          y: homeY,
          tx: homeX,
          ty: homeY,
          state: a.status || "idle",
          bubble: a.current_task ? a.current_task.slice(0, 42) : "",
          bubbleUntil: a.current_task ? this._elapsed + 4 : 0,
          roamingUntil: 0,
          bobPhase: Math.random() * Math.PI * 2,
        });
      }
    }
    for (const k of this.agents.keys()) {
      if (!seen.has(k)) this.agents.delete(k);
    }
  }

  applyActivity(ev) {
    if (!ev || !ev.agent_id) return;
    let ag = this.agents.get(ev.agent_id);
    if (!ag) {
      const z = OFFICE_ZONES[ev.zone] || OFFICE_ZONES.code_bay_a;
      ag = {
        id: ev.agent_id,
        callsign: ev.callsign || ev.agent_id.toUpperCase(),
        role_title: "",
        color: z.accent,
        homeZone: ev.zone || "code_bay_a",
        homeX: z.x + z.w / 2,
        homeY: z.y + z.h / 2 + 0.015,
        x: z.x + z.w / 2,
        y: z.y + z.h / 2 + 0.015,
        tx: z.x + z.w / 2,
        ty: z.y + z.h / 2 + 0.015,
        state: "idle",
        bubble: "",
        bubbleUntil: 0,
        roamingUntil: 0,
        bobPhase: 0,
      };
      this.agents.set(ev.agent_id, ag);
    }

    ag.roamingUntil = 0;
    ag.state = ev.state || "idle";
    const targetZone = OFFICE_ZONES[ev.target_zone || ev.zone || ag.homeZone];
    if (targetZone) {
      ag.tx = targetZone.x + targetZone.w / 2;
      ag.ty = targetZone.y + targetZone.h / 2 + 0.015;
    } else {
      ag.tx = ag.homeX;
      ag.ty = ag.homeY;
    }

    if (ev.bubble_text) {
      ag.bubble = String(ev.bubble_text).slice(0, 44);
      ag.bubbleUntil = this._elapsed + 4.8;
    }

    if (ev.packet_to) {
      let destX = 0.22;
      let destY = 0.33;
      const targetAg = this.agents.get(ev.packet_to);
      if (targetAg) {
        destX = targetAg.x;
        destY = targetAg.y;
      } else if (OFFICE_ZONES[ev.packet_to]) {
        const dz = OFFICE_ZONES[ev.packet_to];
        destX = dz.x + dz.w / 2;
        destY = dz.y + dz.h / 2;
      }
      this.packets.push({
        sx: ag.x,
        sy: ag.y,
        dx: destX,
        dy: destY,
        progress: 0,
        color: ag.color,
      });
    }
  }

  triggerDemoSequence() {
    for (const id of this._demoTimers) clearTimeout(id);
    this._demoTimers = [];
    const steps = [
      [0, { agent_id: "atlas", state: "thinking", bubble_text: "Mimari & DAG planlaniyor...", target_zone: "arch_office" }],
      [850, { agent_id: "atlas", state: "idle", bubble_text: "DAG hazir -> NOVA & ORION", packet_to: "nova" }],
      [1300, { agent_id: "nova", state: "coding", bubble_text: "API endpoint yaziliyor..." }],
      [1500, { agent_id: "orion", state: "coding", bubble_text: "Worktree & pgvector optimize!" }],
      [2600, { agent_id: "nova", state: "idle", bubble_text: "QA testine hazir!", packet_to: "pulse" }],
      [2900, { agent_id: "orion", state: "idle", bubble_text: "Test Lab'a aktarildi", packet_to: "pulse" }],
      [3250, { agent_id: "pulse", state: "testing", bubble_text: "bwrap pytest & ruff calisiyor..." }],
      [4300, { agent_id: "pulse", state: "idle", bubble_text: "45/45 PASS -> SENTINEL", packet_to: "sentinel" }],
      [4700, { agent_id: "sentinel", state: "reviewing", bubble_text: "Guvenlik diff skoru: 97/100" }],
      [5800, { agent_id: "sentinel", state: "idle", bubble_text: "CEO onayina sunuldu!", packet_to: "ceo_desk" }],
    ];
    for (const [delay, ev] of steps) {
      const tid = setTimeout(() => this.applyActivity(ev), delay);
      this._demoTimers.push(tid);
    }
  }

  start() {
    if (this._rafId !== null) return;
    const tick = (ts) => {
      if (!this._lastTs) this._lastTs = ts;
      const rawDt = Math.max(0.001, (ts - this._lastTs) / 1000);
      const dt = Math.min(0.05, rawDt);
      this._lastTs = ts;
      this._elapsed += dt;
      this._fpsSmooth = this._fpsSmooth * 0.92 + Math.min(144, 1 / rawDt) * 0.08;
      this._update(dt);
      this._render();
      this._rafId = requestAnimationFrame(tick);
    };
    this._rafId = requestAnimationFrame(tick);
  }

  stop() {
    if (this._rafId !== null) {
      cancelAnimationFrame(this._rafId);
      this._rafId = null;
    }
    for (const id of this._demoTimers) clearTimeout(id);
    this._demoTimers = [];
  }

  _bindEvents() {
    const toNorm = (evt) => {
      const rect = this.canvas.getBoundingClientRect();
      return {
        nx: (evt.clientX - rect.left) / Math.max(1, rect.width),
        ny: (evt.clientY - rect.top) / Math.max(1, rect.height),
      };
    };
    const hitAgent = (nx, ny) => {
      let best = null;
      let bestDist = 0.058;
      for (const ag of this.agents.values()) {
        const d = Math.hypot(ag.x - nx, ag.y - ny);
        if (d < bestDist) {
          bestDist = d;
          best = ag.id;
        }
      }
      return best;
    };
    this.canvas.addEventListener("mousemove", (evt) => {
      const { nx, ny } = toNorm(evt);
      this.hoverAgentId = hitAgent(nx, ny);
      this.canvas.style.cursor = this.hoverAgentId ? "pointer" : "default";
    });
    this.canvas.addEventListener("click", (evt) => {
      const { nx, ny } = toNorm(evt);
      const id = hitAgent(nx, ny);
      if (id) {
        this.selectedAgentId = id;
        if (this.onSelectAgent) this.onSelectAgent(id);
      }
    });
  }

  _update(dt) {
    // Periodic cozy idle roaming to lounge / library when enabled
    if (this.idleRoam && this._elapsed >= this._nextRoamAt && this.agents.size > 0) {
      this._nextRoamAt = this._elapsed + 11 + Math.random() * 6;
      const idlePool = Array.from(this.agents.values()).filter((a) => a.state === "idle" && !a.roamingUntil);
      if (idlePool.length > 0) {
        const pick = idlePool[Math.floor(Math.random() * idlePool.length)];
        const destKey = Math.random() < 0.65 ? "lounge" : "research_library";
        const dz = OFFICE_ZONES[destKey];
        pick.tx = dz.x + dz.w * (0.35 + Math.random() * 0.3);
        pick.ty = dz.y + dz.h * 0.55;
        pick.roamingUntil = this._elapsed + 6.5;
        pick.bubble = destKey === "lounge" ? (this.lang === "en" ? "Coffee break ☕" : "Kahve molası ☕") : (this.lang === "en" ? "Checking docs" : "Doküman tarıyor");
        pick.bubbleUntil = this._elapsed + 3.8;
      }
    }

    for (const ag of this.agents.values()) {
      if (ag.roamingUntil && this._elapsed > ag.roamingUntil) {
        ag.roamingUntil = 0;
        if (ag.state === "idle") {
          ag.tx = ag.homeX;
          ag.ty = ag.homeY;
        }
      }
      const dx = ag.tx - ag.x;
      const dy = ag.ty - ag.y;
      const dist = Math.hypot(dx, dy);
      if (dist > 0.002) {
        const step = Math.min(dist, dt * 0.38);
        ag.x += (dx / dist) * step;
        ag.y += (dy / dist) * step;
      } else {
        ag.x = ag.tx;
        ag.y = ag.ty;
      }
      if (ag.state !== "idle" && Math.random() < dt * 5.0) {
        this.particles.push({
          x: ag.x + (Math.random() - 0.5) * 0.032,
          y: ag.y - 0.025,
          vy: -0.028 - Math.random() * 0.02,
          life: 1.0,
          color: ag.color,
        });
      }
    }

    for (let i = this.packets.length - 1; i >= 0; i--) {
      this.packets[i].progress += dt * 1.4;
      if (this.packets[i].progress >= 1) this.packets.splice(i, 1);
    }
    for (let i = this.particles.length - 1; i >= 0; i--) {
      const p = this.particles[i];
      p.y += p.vy * dt;
      p.life -= dt * 1.4;
      if (p.life <= 0) this.particles.splice(i, 1);
    }
  }

  _resizeCanvas() {
    const rect = this.canvas.getBoundingClientRect();
    const dpr = Math.min(2, window.devicePixelRatio || 1);
    const w = Math.max(320, Math.round(rect.width * dpr));
    const h = Math.max(240, Math.round(rect.height * dpr));
    if (this.canvas.width !== w || this.canvas.height !== h) {
      this.canvas.width = w;
      this.canvas.height = h;
    }
    return { w: rect.width, h: rect.height, dpr };
  }

  _render() {
    const ctx = this.ctx;
    if (!ctx) return;
    const { w, h, dpr } = this._resizeCanvas();
    ctx.save();
    ctx.scale(dpr, dpr);

    const isPixel = this.theme === "pixel";
    // Floor gradient / retro tile base
    if (isPixel) {
      ctx.fillStyle = "#171d29";
      ctx.fillRect(0, 0, w, h);
    } else {
      const bg = ctx.createRadialGradient(w * 0.5, h * 0.45, 40, w * 0.5, h * 0.5, Math.max(w, h) * 0.75);
      bg.addColorStop(0, "#0d1524");
      bg.addColorStop(1, "#05070c");
      ctx.fillStyle = bg;
      ctx.fillRect(0, 0, w, h);
    }

    // Floor Grid
    ctx.strokeStyle = isPixel ? "rgba(255,255,255,0.05)" : "rgba(0, 229, 255, 0.055)";
    ctx.lineWidth = 1;
    const step = isPixel ? 24 : 38;
    for (let gx = 0; gx < w; gx += step) {
      ctx.beginPath();
      ctx.moveTo(gx, 0);
      ctx.lineTo(gx, h);
      ctx.stroke();
    }
    for (let gy = 0; gy < h; gy += step) {
      ctx.beginPath();
      ctx.moveTo(0, gy);
      ctx.lineTo(w, gy);
      ctx.stroke();
    }

    // Animated circuit pathways in Cyber-Tech mode
    if (!isPixel) {
      for (let i = 0; i < CIRCUIT_LINKS.length; i++) {
        const [aKey, bKey] = CIRCUIT_LINKS[i];
        const za = OFFICE_ZONES[aKey];
        const zb = OFFICE_ZONES[bKey];
        const x1 = (za.x + za.w / 2) * w;
        const y1 = (za.y + za.h / 2) * h;
        const x2 = (zb.x + zb.w / 2) * w;
        const y2 = (zb.y + zb.h / 2) * h;
        ctx.strokeStyle = "rgba(0, 229, 255, 0.14)";
        ctx.lineWidth = 1.5;
        ctx.beginPath();
        ctx.moveTo(x1, y1);
        ctx.lineTo(x2, y2);
        ctx.stroke();

        // Ambient signal pulse traveling along pathway
        const pulseT = (this._elapsed * 0.35 + i * 0.17) % 1;
        const px = x1 + (x2 - x1) * pulseT;
        const py = y1 + (y2 - y1) * pulseT;
        ctx.fillStyle = "rgba(0, 229, 255, 0.45)";
        ctx.beginPath();
        ctx.arc(px, py, 2.2, 0, Math.PI * 2);
        ctx.fill();
      }
    }

    // Draw Rooms / Zones
    const busyZones = new Set(
      Array.from(this.agents.values())
        .filter((a) => a.state !== "idle")
        .map((a) => a.homeZone)
    );

    for (const [zKey, z] of Object.entries(OFFICE_ZONES)) {
      const zx = z.x * w;
      const zy = z.y * h;
      const zw = z.w * w;
      const zh = z.h * h;
      const zActive = busyZones.has(zKey);

      ctx.fillStyle = isPixel ? "rgba(28, 37, 54, 0.94)" : zActive ? "rgba(18, 26, 44, 0.92)" : "rgba(10, 16, 28, 0.86)";
      ctx.strokeStyle = isPixel ? (zActive ? z.accent : "#3c4b69") : zActive ? z.accent : z.accent + "55";
      ctx.lineWidth = zActive ? 2 : 1.3;

      if (isPixel) {
        ctx.fillRect(Math.round(zx), Math.round(zy), Math.round(zw), Math.round(zh));
        ctx.strokeRect(Math.round(zx), Math.round(zy), Math.round(zw), Math.round(zh));
      } else {
        ctx.beginPath();
        ctx.roundRect(zx, zy, zw, zh, 11);
        ctx.fill();
        ctx.stroke();
      }

      // Header Tag
      ctx.fillStyle = z.accent;
      ctx.font = isPixel ? "bold 10px monospace" : "700 10px ui-monospace, monospace";
      const lbl = this.lang === "en" ? z.label_en : z.label_tr;
      ctx.fillText(lbl, zx + 9, zy + 16);

      // Room Furniture
      const cx = zx + zw / 2;
      const cy = zy + zh / 2 + 6;
      if (zKey === "lounge") {
        // Coffee espresso station + steam
        ctx.fillStyle = isPixel ? "#b45309" : "rgba(255, 179, 0, 0.28)";
        ctx.fillRect(cx - 26, cy - 11, 18, 22);
        ctx.fillStyle = "#f59e0b";
        ctx.fillRect(cx - 23, cy - 7, 12, 8);
        const steam = Math.sin(this._elapsed * 4) * 2;
        ctx.fillStyle = "rgba(226, 232, 240, 0.55)";
        ctx.fillRect(cx - 19 + steam, cy - 16, 3, 4);
        ctx.fillStyle = isPixel ? "#16a34a" : "rgba(0, 230, 118, 0.3)";
        ctx.fillRect(cx + 12, cy - 8, 14, 16);
      } else if (zKey === "arch_office") {
        // Desk + glowing whiteboard
        ctx.fillStyle = isPixel ? "#1e293b" : "rgba(0, 229, 255, 0.08)";
        ctx.fillRect(zx + zw - 42, zy + 20, 32, 16);
        ctx.strokeStyle = z.accent + "88";
        ctx.strokeRect(zx + zw - 42, zy + 20, 32, 16);
      } else if (zKey !== "ceo_desk") {
        // Workstation desk + dual glowing screens
        ctx.fillStyle = isPixel ? "#243047" : "rgba(255,255,255,0.04)";
        ctx.fillRect(cx - 28, cy - 12, 56, 22);
        ctx.strokeStyle = isPixel ? "#475569" : z.accent + "44";
        ctx.strokeRect(cx - 28, cy - 12, 56, 22);
        // Monitors
        ctx.fillStyle = zActive ? z.accent : "#1e293b";
        ctx.fillRect(cx - 20, cy - 17, 16, 6);
        ctx.fillRect(cx + 4, cy - 17, 16, 6);
      }
    }

    // Arc-Reactor Rotating CEO Hub
    const ceo = OFFICE_ZONES.ceo_desk;
    const ceox = (ceo.x + ceo.w / 2) * w;
    const ceoy = (ceo.y + ceo.h / 2 + 0.015) * h;
    ctx.save();
    ctx.translate(ceox, ceoy);
    ctx.rotate(this._elapsed * 0.6);
    ctx.strokeStyle = "rgba(255, 31, 61, 0.65)";
    ctx.lineWidth = 2;
    ctx.setLineDash([7, 5]);
    ctx.beginPath();
    ctx.arc(0, 0, 21, 0, Math.PI * 2);
    ctx.stroke();
    ctx.restore();

    ctx.fillStyle = "#ff1f3d";
    ctx.beginPath();
    ctx.arc(ceox, ceoy, 12, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = "#ffffff";
    ctx.font = "bold 9px monospace";
    ctx.textAlign = "center";
    ctx.fillText("CEO", ceox, ceoy + 3);
    ctx.textAlign = "left";

    // Flying work packets with glowing trail
    for (const pk of this.packets) {
      const px = (pk.sx + (pk.dx - pk.sx) * pk.progress) * w;
      const py = (pk.sy + (pk.dy - pk.sy) * pk.progress - Math.sin(pk.progress * Math.PI) * 0.045) * h;
      ctx.fillStyle = (pk.color || "#00e5ff") + "55";
      ctx.beginPath();
      ctx.arc(px, py, 9, 0, Math.PI * 2);
      ctx.fill();
      ctx.fillStyle = pk.color || "#00e5ff";
      ctx.beginPath();
      ctx.arc(px, py, isPixel ? 4 : 5, 0, Math.PI * 2);
      ctx.fill();
    }

    // Particles
    for (const pt of this.particles) {
      ctx.globalAlpha = Math.max(0, pt.life);
      ctx.fillStyle = pt.color || "#00e5ff";
      ctx.fillRect(pt.x * w, pt.y * h, 3, 3);
    }
    ctx.globalAlpha = 1;

    // Render 7 Specialist Characters
    for (const ag of this.agents.values()) {
      const ax = ag.x * w;
      const busy = ag.state !== "idle";
      const walking = Math.hypot(ag.tx - ag.x, ag.ty - ag.y) > 0.005;
      const bob = busy || walking ? Math.sin(this._elapsed * 10 + ag.bobPhase) * 2.6 : Math.sin(this._elapsed * 2 + ag.bobPhase) * 0.9;
      const ay = ag.y * h + bob;
      const isSelected = ag.id === this.selectedAgentId;
      const isHovered = ag.id === this.hoverAgentId;

      if (isSelected || isHovered || busy) {
        ctx.strokeStyle = isSelected ? "#ffffff" : ag.color;
        ctx.lineWidth = isSelected ? 2.5 : 1.5;
        ctx.beginPath();
        ctx.arc(ax, ay, busy ? 21 + Math.sin(this._elapsed * 6) * 2 : 19, 0, Math.PI * 2);
        ctx.stroke();
      }

      if (isPixel) {
        // 16-bit crisp pixel sprite with visor/feet walk cycle
        const stride = walking ? Math.round(Math.sin(this._elapsed * 14) * 2) : 0;
        ctx.fillStyle = ag.color;
        ctx.fillRect(Math.round(ax - 9), Math.round(ay - 11), 18, 12);
        ctx.fillStyle = "#e2e8f0";
        ctx.fillRect(Math.round(ax - 7), Math.round(ay - 20), 14, 9);
        ctx.fillStyle = "#0f172a";
        ctx.fillRect(Math.round(ax - 4), Math.round(ay - 17), 3, 3);
        ctx.fillRect(Math.round(ax + 1), Math.round(ay - 17), 3, 3);
        ctx.fillStyle = "#94a3b8";
        ctx.fillRect(Math.round(ax - 6), Math.round(ay + 1 + stride), 4, 4);
        ctx.fillRect(Math.round(ax + 2), Math.round(ay + 1 - stride), 4, 4);
      } else {
        ctx.fillStyle = "#0b1220";
        ctx.beginPath();
        ctx.arc(ax, ay, 14, 0, Math.PI * 2);
        ctx.fill();
        ctx.strokeStyle = ag.color;
        ctx.lineWidth = 2.6;
        ctx.stroke();
        ctx.fillStyle = ag.color;
        ctx.beginPath();
        ctx.arc(ax, ay, busy ? 7.5 : 5, 0, Math.PI * 2);
        ctx.fill();
      }

      // Callsign + state
      ctx.textAlign = "center";
      ctx.font = "bold 11px ui-monospace, monospace";
      ctx.fillStyle = "#f8fafc";
      ctx.fillText(ag.callsign, ax, ay + 27);

      if (busy) {
        ctx.font = "700 9px ui-monospace, monospace";
        ctx.fillStyle = ag.color;
        ctx.fillText(ag.state.toUpperCase(), ax, ay + 38);
      }

      // Speech Bubble
      if (ag.bubble && (busy || this._elapsed < ag.bubbleUntil)) {
        const txt = ag.bubble;
        ctx.font = "500 10px system-ui, sans-serif";
        const tw = Math.min(205, Math.max(64, ctx.measureText(txt).width + 14));
        const bx = Math.max(6, Math.min(w - tw - 6, ax - tw / 2));
        const by = Math.max(4, ay - 46);
        ctx.fillStyle = "rgba(9, 14, 24, 0.95)";
        ctx.strokeStyle = ag.color;
        ctx.lineWidth = 1.3;
        ctx.beginPath();
        ctx.roundRect(bx, by, tw, 20, 6);
        ctx.fill();
        ctx.stroke();
        ctx.fillStyle = "#f1f5f9";
        ctx.fillText(txt.slice(0, 32), bx + tw / 2, by + 13);
      }
      ctx.textAlign = "left";
    }

    // Top-right Live FPS & Active Count HUD Overlay
    if (this.showFps) {
      const activeCnt = Array.from(this.agents.values()).filter((a) => a.state !== "idle").length;
      const hudTxt = `${Math.round(this._fpsSmooth)} FPS · ${activeCnt}/${this.agents.size} ${this.lang === "en" ? "ACTIVE" : "AKTİF"}`;
      ctx.font = "600 10.5px ui-monospace, monospace";
      const hw = ctx.measureText(hudTxt).width + 16;
      ctx.fillStyle = "rgba(5, 8, 15, 0.78)";
      ctx.strokeStyle = "rgba(0, 229, 255, 0.32)";
      ctx.lineWidth = 1;
      ctx.beginPath();
      ctx.roundRect(w - hw - 10, 8, hw, 22, 6);
      ctx.fill();
      ctx.stroke();
      ctx.fillStyle = "#00e5ff";
      ctx.fillText(hudTxt, w - hw - 2, 23);
    }

    ctx.restore();
  }
}
