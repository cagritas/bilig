"""Tier 0 Temporal Knowledge Graph memory tool (remember / recall)."""

from __future__ import annotations

from typing import Any

from brain.tools.registry import ToolContext, ToolDefinition


async def execute_memory_graph(
    hippocampus: Any | None,
    *,
    action: str = "recall",
    category: str = "preference",
    subject: str = "",
    fact_text: str = "",
    confidence: float = 0.92,
    query: str = "",
    include_history: bool = False,
) -> dict[str, Any]:
    """Execute remember or recall against Hippocampus temporal knowledge graph."""
    if hippocampus is None:
        return {"error": "Hippocampus veritabani baglantisi aktif degil."}

    act = action.strip().lower()
    if act == "remember":
        cat = category.strip().lower()
        if cat not in {"preference", "project", "hardware", "person", "rule"}:
            cat = "preference"
        subj = subject.strip()
        fact = fact_text.strip()
        if not subj or not fact:
            return {"error": "subject ve fact_text alanlari zorunludur."}
        return await hippocampus.upsert_temporal_fact(
            category=cat,
            subject=subj,
            fact_text=fact,
            confidence=confidence,
        )

    if act == "recall":
        q = query.strip()
        if not q:
            return {"error": "recall icin query zorunludur."}
        mem = await hippocampus.recall_context(query=q, top_facts=6, top_episodes=3, include_history=include_history)
        return {
            "facts": [
                {
                    "id": f.id,
                    "category": f.category,
                    "subject": f.subject,
                    "fact_text": f.fact_text,
                    "active": f.valid_until is None,
                    "superseded_by": f.superseded_by,
                    "similarity": round(f.similarity, 4),
                }
                for f in mem.facts
            ],
            "episodes": mem.episodes,
        }

    return {"error": f"Bilinmeyen memory_graph action: {act}"}


async def _handle_memory_graph(args: dict[str, Any], ctx: ToolContext) -> dict[str, Any]:
    return await execute_memory_graph(
        ctx.hippocampus,
        action=str(args.get("action", "recall")),
        category=str(args.get("category", "preference")),
        subject=str(args.get("subject", "")),
        fact_text=str(args.get("fact_text", "")),
        confidence=float(args.get("confidence", 0.92)),
        query=str(args.get("query", "")),
        include_history=bool(args.get("include_history", False)),
    )


MEMORY_GRAPH_TOOL = ToolDefinition(
    name="memory_graph",
    description=(
        "Cagri'nin tercihlerini, proje kararlarini ve donanim gerceklerini zamansal bilgi grafigine "
        "kaydeder (action='remember' — eski celisen bilgiyi otomatik gunceller/superseded yapar) veya "
        "gecmis bilgileri arar (action='recall')."
    ),
    parameters={
        "type": "object",
        "properties": {
            "action": {"type": "string", "enum": ["remember", "recall"]},
            "category": {
                "type": "string",
                "enum": ["preference", "project", "hardware", "person", "rule"],
            },
            "subject": {"type": "string", "description": "Konu basligi (orn: 'kahve tercihi')."},
            "fact_text": {"type": "string", "description": "Guncel bilgi cumlesi."},
            "query": {"type": "string", "description": "recall icin arama cumlesi."},
            "include_history": {"type": "boolean", "description": "Eskiden gecerli kayitlari da getir."},
        },
        "required": ["action"],
        "additionalProperties": False,
    },
    handler=_handle_memory_graph,
)
