/**
 * 60 FPS HTML5 Canvas Virtual AI Software Company ("Ofis Oyunu")
 * Dual theme engine: "cyber" (Cyber-Tech HQ) & "pixel" (Pixel Startup Office).
 */

export const OFFICE_ZONES = {
  ceo_desk: { label: "CEO KOMUTA", x: 0.13, y: 0.21, w: 0.19, h: 0.24, accent: "#ff1f3d" },
  arch_office: { label: "MIMARI BURO", x: 0.37, y: 0.13, w: 0.25, h: 0.22, accent: "#00e5ff" },
  code_bay_a: { label: "KODLAMA A (BACKEND)", x: 0.13, y: 0.53, w: 0.24, h: 0.25, accent: "#ff3b5c" },
  code_bay_b: { label: "KODLAMA B (SYSTEMS)", x: 0.41, y: 0.53, w: 0.24, h: 0.25, accent: "#a855f7" },
  qa_lab: { label: "QA TEST LAB", x: 0.67, y: 0.13, w: 0.25, h: 0.23, accent: "#00e676" },
  audit_room: { label: "DENETIM ODASI", x: 0.70, y: 0.43, w: 0.22, h: 0.23, accent: "#ffb300" },
  research_library: { label: "AR-GE KUTUPHANESI", x: 0.41, y: 0.82, w: 0.24, h: 0.14, accent: "#38bdf8" },
  nightly_pod: { label: "GECE OTONOM", x: 0.70, y: 0.73, w: 0.22, h: 0.22, accent: "#f43f5e" },
  lounge: { label: "KAHVE & MOLA", x: 0.13, y: 0.82, w: 0.24, h: 0.14, accent: "#64748b" },
};

const DESK_OFFSETS = {
  atlas: { dx: 0.0, dy: 0.01 },
  nova: { dx: 0.0, dy: 0.01 },
  orion: { dx: 0.0, dy: 0.01 },
  pulse: { dx: 0.0, dy: 0.01 },
  sentinel: { dx: 0.0, dy: 0.01 },
  vanguard: { dx: 0.0, dy: 0.0 },
  nocturne: { dx: 0.0, dy: 0.01 },
};

export class VirtualOfficeGame {
  constructor(canvas, onSelectAgent) {
    this.canvas = canvas;
    this.ctx = canvas.getContext("2d");
    this.onSelectAgent = onSelectAgent;
    this.theme = "cyber"; // "cyber" | "pixel"
    this.selectedAgentId = null;
    this.hoverAgentId = null;
    this.agents = new Map();
    this.packets = [];
    this.particles = [];
    this._rafId = null;
    this._lastTs = 0;
    this._elapsed = 0;
    this._demoTimers = [];
    this._bindEvents();
  }

  setTheme(theme) {
    this.theme = theme === "pixel" ? "pixel" : "cyber";
  }

  setSelectedAgent(agentId) {
    this.selectedAgentId = agentId || null;
  }

  syncAgents(roster) {
    const seen = new Set();
    for (const a of roster || []) {
      seen.add(a.agent_id);
      const z = OFFICE_ZONES[a.zone] || OFFICE_ZONES.lounge;
      const off = DESK_OFFSETS[a.agent_id] || { dx: 0, dy: 0 };
      const homeX = z.x + z.w / 2 + off.dx;
      const homeY = z.y + z.h / 2 + off.dy;
      const prev = this.agents.get(a.agent_id);
      if (prev) {
        prev.callsign = a.callsign;
        prev.role_title = a.role_title;
        prev.color = a.avatar_color || z.accent;
        prev.homeZone = a.zone;
        prev.homeX = homeX;
        prev.homeY = homeY;
        prev.state = a.status || "idle";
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
        homeY: z.y + z.h / 2,
        x: z.x + z.w / 2,
        y: z.y + z.h / 2,
        tx: z.x + z.w / 2,
        ty: z.y + z.h / 2,
        state: "idle",
        bubble: "",
        bubbleUntil: 0,
        bobPhase: 0,
      };
      this.agents.set(ev.agent_id, ag);
    }

    ag.state = ev.state || "idle";
    const targetZone = OFFICE_ZONES[ev.target_zone || ev.zone || ag.homeZone];
    if (targetZone) {
      ag.tx = targetZone.x + targetZone.w / 2;
      ag.ty = targetZone.y + targetZone.h / 2;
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
      [900, { agent_id: "atlas", state: "idle", bubble_text: "DAG hazir -> NOVA & ORION", packet_to: "nova" }],
      [1400, { agent_id: "nova", state: "coding", bubble_text: "API endpoint yaziliyor..." }],
      [1600, { agent_id: "orion", state: "coding", bubble_text: "Worktree & pgvector optimize!" }],
      [2700, { agent_id: "nova", state: "idle", bubble_text: "QA testine hazir!", packet_to: "pulse" }],
      [3000, { agent_id: "orion", state: "idle", bubble_text: "Test Lab'a aktarildi", packet_to: "pulse" }],
      [3300, { agent_id: "pulse", state: "testing", bubble_text: "bwrap pytest & ruff calisiyor..." }],
      [4400, { agent_id: "pulse", state: "idle", bubble_text: "42/42 PASS -> SENTINEL", packet_to: "sentinel" }],
      [4800, { agent_id: "sentinel", state: "reviewing", bubble_text: "Guvenlik diff skoru: 96/100" }],
      [5900, { agent_id: "sentinel", state: "idle", bubble_text: "CEO onayina sunuldu!", packet_to: "ceo_desk" }],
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
      const dt = Math.min(0.05, (ts - this._lastTs) / 1000);
      this._lastTs = ts;
      this._elapsed += dt;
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
      let bestDist = 0.055;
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
    for (const ag of this.agents.values()) {
      const dx = ag.tx - ag.x;
      const dy = ag.ty - ag.y;
      const dist = Math.hypot(dx, dy);
      if (dist > 0.002) {
        const step = Math.min(dist, dt * 0.42);
        ag.x += (dx / dist) * step;
        ag.y += (dy / dist) * step;
      } else {
        ag.x = ag.tx;
        ag.y = ag.ty;
      }
      if (ag.state !== "idle" && Math.random() < dt * 4.5) {
        this.particles.push({
          x: ag.x + (Math.random() - 0.5) * 0.03,
          y: ag.y - 0.025,
          vy: -0.025 - Math.random() * 0.02,
          life: 1.0,
          color: ag.color,
        });
      }
    }
    for (let i = this.packets.length - 1; i >= 0; i--) {
      this.packets[i].progress += dt * 1.45;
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
    // Background floor
    ctx.fillStyle = isPixel ? "#161b26" : "#070a11";
    ctx.fillRect(0, 0, w, h);

    // Grid / floor tiles
    ctx.strokeStyle = isPixel ? "rgba(255,255,255,0.045)" : "rgba(0, 229, 255, 0.055)";
    ctx.lineWidth = 1;
    const step = isPixel ? 24 : 36;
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

    // Draw zones
    for (const [zKey, z] of Object.entries(OFFICE_ZONES)) {
      const zx = z.x * w;
      const zy = z.y * h;
      const zw = z.w * w;
      const zh = z.h * h;

      ctx.fillStyle = isPixel ? "rgba(28, 36, 52, 0.92)" : "rgba(12, 17, 29, 0.85)";
      ctx.strokeStyle = isPixel ? "#394867" : z.accent + "55";
      ctx.lineWidth = isPixel ? 2 : 1.5;

      if (isPixel) {
        ctx.fillRect(Math.round(zx), Math.round(zy), Math.round(zw), Math.round(zh));
        ctx.strokeRect(Math.round(zx), Math.round(zy), Math.round(zw), Math.round(zh));
      } else {
        ctx.beginPath();
        ctx.roundRect(zx, zy, zw, zh, 10);
        ctx.fill();
        ctx.stroke();
      }

      // Zone header label
      ctx.fillStyle = z.accent;
      ctx.font = isPixel ? "bold 10px monospace" : "600 10px ui-monospace, monospace";
      ctx.fillText(z.label, zx + 8, zy + 15);

      // Furniture hint (desk / coffee machine / whiteboard)
      const cx = zx + zw / 2;
      const cy = zy + zh / 2 + 4;
      if (zKey === "lounge") {
        // Coffee machine icon
        ctx.fillStyle = isPixel ? "#d97706" : "rgba(255, 179, 0, 0.25)";
        ctx.fillRect(cx - 22, cy - 10, 16, 20);
        ctx.fillStyle = "#94a3b8";
        ctx.fillRect(cx + 8, cy - 6, 18, 12);
      } else {
        ctx.fillStyle = isPixel ? "#243047" : "rgba(255,255,255,0.04)";
        ctx.fillRect(cx - 26, cy - 10, 52, 20);
        ctx.strokeStyle = isPixel ? "#475569" : z.accent + "40";
        ctx.strokeRect(cx - 26, cy - 10, 52, 20);
      }
    }

    // Draw CEO Desk emblem
    const ceo = OFFICE_ZONES.ceo_desk;
    const ceox = (ceo.x + ceo.w / 2) * w;
    const ceoy = (ceo.y + ceo.h / 2 + 0.01) * h;
    ctx.fillStyle = "#ff1f3d";
    ctx.beginPath();
    ctx.arc(ceox, ceoy, 11, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = "#ffffff";
    ctx.font = "bold 9px monospace";
    ctx.textAlign = "center";
    ctx.fillText("CEO", ceox, ceoy + 3);
    ctx.textAlign = "left";

    // Draw flying data packets
    for (const pk of this.packets) {
      const px = (pk.sx + (pk.dx - pk.sx) * pk.progress) * w;
      const py = (pk.sy + (pk.dy - pk.sy) * pk.progress - Math.sin(pk.progress * Math.PI) * 0.04) * h;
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

    // Draw specialist agents
    for (const ag of this.agents.values()) {
      const ax = ag.x * w;
      const busy = ag.state !== "idle";
      const bob = busy ? Math.sin(this._elapsed * 9 + ag.bobPhase) * 2.5 : Math.sin(this._elapsed * 2 + ag.bobPhase) * 1.0;
      const ay = ag.y * h + bob;
      const isSelected = ag.id === this.selectedAgentId;
      const isHovered = ag.id === this.hoverAgentId;

      if (isSelected || isHovered || busy) {
        ctx.strokeStyle = isSelected ? "#ffffff" : ag.color;
        ctx.lineWidth = isSelected ? 2.5 : 1.5;
        ctx.beginPath();
        ctx.arc(ax, ay, busy ? 20 + Math.sin(this._elapsed * 6) * 2 : 18, 0, Math.PI * 2);
        ctx.stroke();
      }

      if (isPixel) {
        // 16-bit blocky sprite
        ctx.fillStyle = ag.color;
        ctx.fillRect(Math.round(ax - 9), Math.round(ay - 12), 18, 12);
        ctx.fillStyle = "#e2e8f0";
        ctx.fillRect(Math.round(ax - 7), Math.round(ay - 20), 14, 9);
        ctx.fillStyle = "#0f172a";
        ctx.fillRect(Math.round(ax - 4), Math.round(ay - 17), 3, 3);
        ctx.fillRect(Math.round(ax + 1), Math.round(ay - 17), 3, 3);
      } else {
        // Futuristic Cyber-Tech orb avatar
        ctx.fillStyle = "#0f172a";
        ctx.beginPath();
        ctx.arc(ax, ay, 14, 0, Math.PI * 2);
        ctx.fill();
        ctx.strokeStyle = ag.color;
        ctx.lineWidth = 2.5;
        ctx.stroke();
        ctx.fillStyle = ag.color;
        ctx.beginPath();
        ctx.arc(ax, ay, busy ? 7 : 5, 0, Math.PI * 2);
        ctx.fill();
      }

      // Callsign + state badge
      ctx.textAlign = "center";
      ctx.font = "bold 11px ui-monospace, monospace";
      ctx.fillStyle = "#f8fafc";
      ctx.fillText(ag.callsign, ax, ay + 27);

      if (busy) {
        ctx.font = "600 9px ui-monospace, monospace";
        ctx.fillStyle = ag.color;
        ctx.fillText(ag.state.toUpperCase(), ax, ay + 38);
      }

      // Speech bubble
      if (ag.bubble && (busy || this._elapsed < ag.bubbleUntil)) {
        const txt = ag.bubble;
        ctx.font = "500 10px system-ui, sans-serif";
        const tw = Math.min(200, Math.max(60, ctx.measureText(txt).width + 14));
        const bx = Math.max(6, Math.min(w - tw - 6, ax - tw / 2));
        const by = Math.max(4, ay - 46);
        ctx.fillStyle = "rgba(15, 23, 42, 0.94)";
        ctx.strokeStyle = ag.color;
        ctx.lineWidth = 1.2;
        ctx.beginPath();
        ctx.roundRect(bx, by, tw, 20, 6);
        ctx.fill();
        ctx.stroke();
        ctx.fillStyle = "#e2e8f0";
        ctx.fillText(txt.slice(0, 32), bx + tw / 2, by + 13);
      }
      ctx.textAlign = "left";
    }

    ctx.restore();
  }
}
