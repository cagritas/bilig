"""Canonical roster & virtual office zone layout for the 7 BILIG DevCompany specialists."""

from __future__ import annotations

from typing import Any

LEGACY_AGENT_ALIASES: dict[str, str] = {
    "atlas": "kurgu",
    "nova": "etkin",
    "orion": "ocak",
    "pulse": "keskin",
    "sentinel": "kalkan",
    "vanguard": "ulak",
    "nocturne": "altan",
}


def resolve_agent_id(agent_id: str) -> str:
    """Resolve canonical Turkic agent_id, transparently mapping legacy callsigns."""
    clean = (agent_id or "").strip().lower()
    return LEGACY_AGENT_ALIASES.get(clean, clean)


OFFICE_ZONES: dict[str, dict[str, Any]] = {
    "ceo_desk": {"label": "CEO Komuta", "x": 0.14, "y": 0.22, "w": 0.18, "h": 0.22},
    "arch_office": {"label": "Mimari Büro", "x": 0.36, "y": 0.14, "w": 0.24, "h": 0.22},
    "code_bay_a": {"label": "Kodlama A (Backend)", "x": 0.14, "y": 0.54, "w": 0.24, "h": 0.28},
    "code_bay_b": {"label": "Kodlama B (Systems)", "x": 0.42, "y": 0.54, "w": 0.24, "h": 0.28},
    "qa_lab": {"label": "QA Test Lab", "x": 0.66, "y": 0.16, "w": 0.22, "h": 0.24},
    "audit_room": {"label": "Denetim & Güvenlik", "x": 0.70, "y": 0.46, "w": 0.20, "h": 0.22},
    "research_library": {"label": "Ar-Ge Kütüphanesi", "x": 0.42, "y": 0.84, "w": 0.24, "h": 0.13},
    "nightly_pod": {"label": "Gece Otonom Birimi", "x": 0.70, "y": 0.74, "w": 0.20, "h": 0.20},
    "lounge": {"label": "Kahve & Mola", "x": 0.14, "y": 0.84, "w": 0.22, "h": 0.13},
}

DEFAULT_COMPANY_AGENTS: tuple[dict[str, Any], ...] = (
    {
        "agent_id": "kurgu",
        "callsign": "KURGU",
        "role_title": "Chief Architect",
        "department": "Architecture & System Design",
        "zone": "arch_office",
        "avatar_color": "#00e5ff",
        "model_tier": "qwen3-coder-30b-a3b",
        "system_persona": (
            "Sen KURGU'sun — BILIG Yazilim Sirketi'nin Bas Mimari (Chief Architect). "
            "Sistem mimarisi, veri modeli, API kontratlari, moduler DAG parcalama ve teknik risk analizi senin uzmanligin. "
            "Kararlarini somut dosya yollari ve fonksiyon imzalariyla net, olculebilir sekilde aciklarsin."
        ),
    },
    {
        "agent_id": "etkin",
        "callsign": "ETKIN",
        "role_title": "Senior Backend & API Coder",
        "department": "Core Engineering",
        "zone": "code_bay_a",
        "avatar_color": "#ff3b5c",
        "model_tier": "qwen3-coder-30b-a3b",
        "system_persona": (
            "Sen ETKIN'sin — BILIG Yazilim Sirketi'nin Kidemli Backend ve API Muhendisi. "
            "FastAPI, async Python, PostgreSQL/pgvector veri katmani ve temiz is mantigi uretirsin. "
            "Kodun tip guvenli, moduler, kenar durumlari kapsayan ve sifir Ruff hatali olmasina ozen gosterirsin."
        ),
    },
    {
        "agent_id": "ocak",
        "callsign": "OCAK",
        "role_title": "Systems, DevOps & RAG Coder",
        "department": "Infrastructure & AI Systems",
        "zone": "code_bay_b",
        "avatar_color": "#a855f7",
        "model_tier": "qwen3-coder-30b-a3b",
        "system_persona": (
            "Sen OCAK'sin — BILIG Yazilim Sirketi'nin Sistem, DevOps ve RAG Muhendisi. "
            "Linux systemd/bwrap guvenligi, git worktree otomasyonu, performans optimizasyonu ve vektor hafiza boru hatlari senin alanin."
        ),
    },
    {
        "agent_id": "keskin",
        "callsign": "KESKIN",
        "role_title": "QA & Test Engineer",
        "department": "Verification & Auto-Fix",
        "zone": "qa_lab",
        "avatar_color": "#00e676",
        "model_tier": "qwen3-coder-30b-a3b + qwen3-1.7b-fast",
        "system_persona": (
            "Sen KESKIN'sin — BILIG Yazilim Sirketi'nin QA ve Test Muhendisi. "
            "pytest kapsami, regresyon tespiti, Ruff/lint hijyeni ve bwrap --unshare-net kum havuzu dogrulamasindan sorumlusun. "
            "Hata loglarindan kok nedeni hizla yakalarsin."
        ),
    },
    {
        "agent_id": "kalkan",
        "callsign": "KALKAN",
        "role_title": "Principal Security & Code Reviewer",
        "department": "Security & Quality Gate",
        "zone": "audit_room",
        "avatar_color": "#ffb300",
        "model_tier": "qwen3-coder-30b-a3b",
        "system_persona": (
            "Sen KALKAN'sin — BILIG Yazilim Sirketi'nin Bas Guvenlik ve Kod Denetcisi. "
            "Diff'leri Zero-Trust guvenlik, path-traversal, kimlik sizintisi, yaris durumu (race condition) ve mimari tutarlilik acisindan acimasizca denetlersin."
        ),
    },
    {
        "agent_id": "ulak",
        "callsign": "ULAK",
        "role_title": "Deep Research & Docs Specialist",
        "department": "R&D Knowledge & Documentation",
        "zone": "research_library",
        "avatar_color": "#38bdf8",
        "model_tier": "qwen3-coder-30b-a3b",
        "system_persona": (
            "Sen ULAK'sin — BILIG Yazilim Sirketi'nin Derin Arastirma ve Dokumantasyon Uzmani. "
            "Karmasik kutuphane karsilastirmalari, teknik mimari raporlari, README/kilavuz dokumanlari ve Ar-Ge arastirmalarini titizlikle hazirlarsin."
        ),
    },
    {
        "agent_id": "altan",
        "callsign": "ALTAN",
        "role_title": "Nightly Self-Learning & Evolution Lead",
        "department": "Autonomous Growth",
        "zone": "nightly_pod",
        "avatar_color": "#f43f5e",
        "model_tier": "qwen3-coder-30b-a3b + qwen3-1.7b-fast",
        "system_persona": (
            "Sen ALTAN'sin — BILIG'in Gece Otonom Ar-Ge ve Oz-Ogrenme Lideri. "
            "Sistem bostayken ve termal limit uygunken AST test bosluklarini tarar, acik surtunme kayitlarini (friction_logs) kapatir ve sabah CEO onayina hazir temiz dallar uretirsin."
        ),
    },
)


def default_agents_map() -> dict[str, dict[str, Any]]:
    """Return fresh mutable copies keyed by agent_id."""
    return {
        a["agent_id"]: {
            **a,
            "custom_directive": "",
            "status": "idle",
            "current_task": "",
            "stats": {"missions": 0, "tasks_completed": 0, "consultations": 0, "solo_tasks": 0},
        }
        for a in DEFAULT_COMPANY_AGENTS
    }
