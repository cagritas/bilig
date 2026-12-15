"""Three-layer Hippocampus memory: Working Memory + pgvector Episodic + Temporal Knowledge Graph."""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import asyncpg
from pgvector.asyncpg import register_vector


@dataclass(slots=True)
class TemporalFactRecord:
    """Active or historical temporal knowledge graph node."""

    id: str
    category: str
    subject: str
    fact_text: str
    confidence: float
    valid_from: datetime
    valid_until: datetime | None
    superseded_by: str | None
    similarity: float = 1.0


@dataclass(slots=True)
class MemoryContext:
    """Recalled temporal facts and episodic conversation snippets."""

    facts: list[TemporalFactRecord] = field(default_factory=list)
    episodes: list[dict[str, Any]] = field(default_factory=list)


class Hippocampus:
    """Manages PostgreSQL + pgvector long-term episodic and temporal memory."""

    def __init__(self, dsn: str, embedder: Any) -> None:
        self._dsn = dsn
        self._embedder = embedder
        self._pool: asyncpg.Pool | None = None

    async def connect(self, schema_path: Path | None = None) -> None:
        """Initialize connection pool with pgvector codec and optionally ensure schema."""
        if self._pool is not None:
            return

        async def _init_conn(conn: asyncpg.Connection) -> None:
            await register_vector(conn)

        self._pool = await asyncpg.create_pool(
            dsn=self._dsn,
            min_size=1,
            max_size=10,
            init=_init_conn,
        )
        if schema_path and schema_path.exists():
            sql = schema_path.read_text(encoding="utf-8")
            async with self._pool.acquire() as conn:
                await conn.execute(sql)

    async def close(self) -> None:
        if self._pool is not None:
            await self._pool.close()
            self._pool = None

    def _require_pool(self) -> asyncpg.Pool:
        if self._pool is None:
            raise RuntimeError("Hippocampus baglantisi henuz baslatilmadi.")
        return self._pool

    async def ensure_session(
        self,
        session_id: str | None = None,
        channel: str = "cli",
        *,
        title: str = "",
        agent_id: str | None = None,
        project_slug: str | None = None,
        user_id: str | None = None,
    ) -> str:
        """Return an existing session UUID or insert a new session row."""
        pool = self._require_pool()
        sid = uuid.UUID(session_id) if session_id else uuid.uuid4()
        uid = uuid.UUID(user_id) if user_id else None
        async with pool.acquire() as conn:
            await conn.execute(
                """
                INSERT INTO sessions (id, channel, title, agent_id, project_slug, user_id)
                VALUES ($1, $2, $3, $4, $5, $6)
                ON CONFLICT (id) DO NOTHING
                """,
                sid,
                channel,
                title[:160],
                agent_id,
                project_slug,
                uid,
            )
        return str(sid)

    async def append_message(
        self,
        session_id: str,
        role: str,
        content: str,
        embed_text: bool = True,
        precomputed_vec: list[float] | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> int:
        """Persist a chat message with optional JSONB metadata and index its 1024d embedding."""
        pool = self._require_pool()
        if precomputed_vec is not None:
            vec = precomputed_vec
        else:
            vec = await self._embedder.embed(content) if (embed_text and len(content.strip()) >= 4) else None
        sid_uuid = uuid.UUID(session_id)
        meta_json = json.dumps(metadata or {}, ensure_ascii=False)
        async with pool.acquire() as conn:
            row = await conn.fetchrow(
                """
                INSERT INTO messages (session_id, role, content, embedding, metadata)
                VALUES ($1, $2, $3, $4, $5::jsonb)
                RETURNING id
                """,
                sid_uuid,
                role,
                content,
                vec,
                meta_json,
            )
            await conn.execute("UPDATE sessions SET updated_at = NOW() WHERE id = $1", sid_uuid)
        return int(row["id"])

    def _row_to_session_dict(self, r: asyncpg.Record) -> dict[str, Any]:
        uid = r["user_id"] if "user_id" in r else None
        return {
            "id": str(r["id"]),
            "channel": r["channel"],
            "title": r["title"] or "",
            "pinned": bool(r["pinned"]),
            "archived": bool(r["archived"]),
            "agent_id": r["agent_id"],
            "project_slug": r["project_slug"],
            "user_id": str(uid) if uid else None,
            "metadata": self._decode_json_val(r["metadata"], {}),
            "started_at": r["started_at"].astimezone(UTC).isoformat(),
            "updated_at": r["updated_at"].astimezone(UTC).isoformat(),
            "message_count": int(r["message_count"]) if "message_count" in r and r["message_count"] is not None else 0,
            "preview": (r["preview"] or "") if "preview" in r else "",
        }

    async def create_session(
        self,
        *,
        channel: str = "studio",
        title: str = "",
        agent_id: str | None = None,
        project_slug: str | None = None,
        user_id: str | None = None,
    ) -> dict[str, Any]:
        pool = self._require_pool()
        sid = uuid.uuid4()
        uid = uuid.UUID(user_id) if user_id else None
        async with pool.acquire() as conn:
            r = await conn.fetchrow(
                """
                INSERT INTO sessions (id, channel, title, agent_id, project_slug, user_id)
                VALUES ($1, $2, $3, $4, $5, $6)
                RETURNING id, channel, title, pinned, archived, agent_id, project_slug, user_id,
                          metadata, started_at, updated_at, 0::bigint AS message_count, ''::text AS preview
                """,
                sid,
                channel,
                title[:160],
                agent_id,
                project_slug,
                uid,
            )
        return self._row_to_session_dict(r)

    async def get_session(self, session_id: str) -> dict[str, Any] | None:
        pool = self._require_pool()
        sid = uuid.UUID(session_id)
        async with pool.acquire() as conn:
            r = await conn.fetchrow(
                """
                SELECT s.id, s.channel, s.title, s.pinned, s.archived, s.agent_id,
                       s.project_slug, s.user_id, s.metadata, s.started_at, s.updated_at,
                       (SELECT COUNT(*) FROM messages m WHERE m.session_id = s.id) AS message_count,
                       COALESCE((
                           SELECT LEFT(m.content, 120) FROM messages m
                           WHERE m.session_id = s.id ORDER BY m.id DESC LIMIT 1
                       ), '') AS preview
                FROM sessions s
                WHERE s.id = $1
                """,
                sid,
            )
        return self._row_to_session_dict(r) if r else None

    async def list_sessions(
        self,
        limit: int = 40,
        query: str | None = None,
        include_archived: bool = False,
        *,
        user_id: str | None = None,
        include_unowned: bool = True,
    ) -> list[dict[str, Any]]:
        pool = self._require_pool()
        lim = max(1, min(100, limit))
        q = (query or "").strip()
        uid = uuid.UUID(user_id) if user_id else None
        async with pool.acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT s.id, s.channel, s.title, s.pinned, s.archived, s.agent_id,
                       s.project_slug, s.user_id, s.metadata, s.started_at, s.updated_at,
                       (SELECT COUNT(*) FROM messages m WHERE m.session_id = s.id) AS message_count,
                       COALESCE((
                           SELECT LEFT(m.content, 120) FROM messages m
                           WHERE m.session_id = s.id ORDER BY m.id DESC LIMIT 1
                       ), '') AS preview
                FROM sessions s
                WHERE ($1 OR s.archived = FALSE)
                  AND (
                    $4::uuid IS NULL
                    OR s.user_id = $4::uuid
                    OR ($5 AND s.user_id IS NULL)
                  )
                  AND (
                    $2 = ''
                    OR s.title ILIKE '%' || $2 || '%'
                    OR EXISTS (
                        SELECT 1 FROM messages m
                        WHERE m.session_id = s.id AND m.content ILIKE '%' || $2 || '%'
                    )
                  )
                ORDER BY s.pinned DESC, s.updated_at DESC
                LIMIT $3
                """,
                include_archived,
                q,
                lim,
                uid,
                bool(include_unowned),
            )
        return [self._row_to_session_dict(r) for r in rows]

    async def get_session_messages(self, session_id: str, limit: int = 120) -> list[dict[str, Any]]:
        pool = self._require_pool()
        lim = max(1, min(500, limit))
        async with pool.acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT id, role, content, metadata, created_at
                FROM messages
                WHERE session_id = $1
                ORDER BY id DESC
                LIMIT $2
                """,
                uuid.UUID(session_id),
                lim,
            )
        return [
            {
                "id": int(r["id"]),
                "role": r["role"],
                "content": r["content"],
                "metadata": self._decode_json_val(r["metadata"], {}),
                "created_at": r["created_at"].astimezone(UTC).isoformat(),
            }
            for r in reversed(rows)
        ]

    async def update_session(
        self,
        session_id: str,
        *,
        title: str | None = None,
        pinned: bool | None = None,
        archived: bool | None = None,
        project_slug: str | None = None,
    ) -> dict[str, Any] | None:
        pool = self._require_pool()
        set_clauses: list[str] = ["updated_at = NOW()"]
        params: list[Any] = [uuid.UUID(session_id)]
        idx = 2
        if title is not None:
            set_clauses.append(f"title = ${idx}")
            params.append(title[:160])
            idx += 1
        if pinned is not None:
            set_clauses.append(f"pinned = ${idx}")
            params.append(bool(pinned))
            idx += 1
        if archived is not None:
            set_clauses.append(f"archived = ${idx}")
            params.append(bool(archived))
            idx += 1
        if project_slug is not None:
            set_clauses.append(f"project_slug = ${idx}")
            params.append(project_slug or None)
            idx += 1
        sql = f"UPDATE sessions SET {', '.join(set_clauses)} WHERE id = $1"
        async with pool.acquire() as conn:
            await conn.execute(sql, *params)
        return await self.get_session(session_id)

    async def delete_session(self, session_id: str) -> bool:
        pool = self._require_pool()
        async with pool.acquire() as conn:
            res = await conn.execute("DELETE FROM sessions WHERE id = $1", uuid.UUID(session_id))
        return res.endswith("1")

    async def get_recent_messages(self, session_id: str, limit: int = 12) -> list[dict[str, str]]:
        """Return chronological recent messages for working-memory prompt assembly."""
        pool = self._require_pool()
        async with pool.acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT role, content
                FROM messages
                WHERE session_id = $1
                ORDER BY id DESC
                LIMIT $2
                """,
                uuid.UUID(session_id),
                limit,
            )
        return [{"role": r["role"], "content": r["content"]} for r in reversed(rows)]

    async def upsert_temporal_fact(
        self,
        category: str,
        subject: str,
        fact_text: str,
        confidence: float = 0.92,
    ) -> dict[str, Any]:
        """Insert a new active temporal fact and supersede contradicting/matching prior active facts."""
        pool = self._require_pool()
        vec = await self._embedder.embed(f"{subject}: {fact_text}")
        new_id = uuid.uuid4()

        async with pool.acquire() as conn:
            async with conn.transaction():
                prior_rows = await conn.fetch(
                    """
                    SELECT id, subject, fact_text,
                           1 - (embedding <=> $1) AS sim
                    FROM temporal_facts
                    WHERE valid_until IS NULL
                      AND category = $2
                      AND (
                        lower(subject) = lower($3)
                        OR (1 - (embedding <=> $1)) > 0.88
                      )
                    """,
                    vec,
                    category,
                    subject.strip(),
                )

                await conn.execute(
                    """
                    INSERT INTO temporal_facts (id, category, subject, fact_text, embedding, confidence)
                    VALUES ($1, $2, $3, $4, $5, $6)
                    """,
                    new_id,
                    category,
                    subject.strip(),
                    fact_text.strip(),
                    vec,
                    float(confidence),
                )

                superseded_ids = [r["id"] for r in prior_rows]
                if superseded_ids:
                    await conn.execute(
                        """
                        UPDATE temporal_facts
                        SET valid_until = NOW(),
                            superseded_by = $1
                        WHERE id = ANY($2::uuid[])
                        """,
                        new_id,
                        superseded_ids,
                    )

        return {
            "id": str(new_id),
            "category": category,
            "subject": subject.strip(),
            "fact_text": fact_text.strip(),
            "superseded_ids": [str(x) for x in superseded_ids],
        }

    async def recall_context(
        self,
        query: str,
        top_facts: int = 5,
        top_episodes: int = 3,
        include_history: bool = False,
        exclude_session_id: str | None = None,
        precomputed_vec: list[float] | None = None,
        user_id: str | None = None,
        include_global_facts: bool = True,
    ) -> MemoryContext:
        """Retrieve semantically relevant active temporal facts and episodic past turns."""
        pool = self._require_pool()
        vec = precomputed_vec if precomputed_vec is not None else await self._embedder.embed(query)
        active_filter = "" if include_history else "WHERE valid_until IS NULL"

        user_uuid: uuid.UUID | None = None
        if user_id:
            try:
                user_uuid = uuid.UUID(str(user_id))
            except ValueError:
                user_uuid = None

        async with pool.acquire() as conn:
            if include_global_facts:
                fact_rows = await conn.fetch(
                    f"""
                    SELECT id, category, subject, fact_text, confidence,
                           valid_from, valid_until, superseded_by,
                           1 - (embedding <=> $1) AS sim
                    FROM temporal_facts
                    {active_filter}
                    ORDER BY embedding <=> $1
                    LIMIT $2
                    """,
                    vec,
                    top_facts,
                )
            else:
                fact_rows = []

            if not include_global_facts and user_uuid is None:
                ep_rows = []
            else:
                clauses = ["m.embedding IS NOT NULL"]
                params: list[Any] = [vec]
                if exclude_session_id:
                    params.append(uuid.UUID(exclude_session_id))
                    clauses.append(f"m.session_id <> ${len(params)}")
                if user_uuid is not None:
                    params.append(user_uuid)
                    if include_global_facts:
                        clauses.append(f"(s.user_id = ${len(params)} OR s.user_id IS NULL)")
                    else:
                        clauses.append(f"s.user_id = ${len(params)}")
                params.append(top_episodes)
                where_sql = " AND ".join(clauses)
                ep_rows = await conn.fetch(
                    f"""
                    SELECT m.session_id, m.role, m.content, m.created_at,
                           1 - (m.embedding <=> $1) AS sim
                    FROM messages m
                    JOIN sessions s ON s.id = m.session_id
                    WHERE {where_sql}
                    ORDER BY m.embedding <=> $1
                    LIMIT ${len(params)}
                    """,
                    *params,
                )

        facts = [
            TemporalFactRecord(
                id=str(r["id"]),
                category=r["category"],
                subject=r["subject"],
                fact_text=r["fact_text"],
                confidence=float(r["confidence"]),
                valid_from=r["valid_from"],
                valid_until=r["valid_until"],
                superseded_by=str(r["superseded_by"]) if r["superseded_by"] else None,
                similarity=float(r["sim"]),
            )
            for r in fact_rows
        ]
        episodes = [
            {
                "session_id": str(r["session_id"]),
                "role": r["role"],
                "content": r["content"],
                "created_at": r["created_at"].astimezone(UTC).isoformat(),
                "similarity": round(float(r["sim"]), 4),
            }
            for r in ep_rows
            if float(r["sim"]) >= 0.35
        ]
        return MemoryContext(facts=facts, episodes=episodes)

    async def log_audit(
        self,
        session_id: str | None,
        tool_name: str,
        security_tier: int,
        arguments: dict[str, Any],
        decision: str,
        detail: str = "",
    ) -> None:
        """Append immutable audit trail record for every tool evaluation."""
        pool = self._require_pool()
        sid = uuid.UUID(session_id) if session_id else None
        async with pool.acquire() as conn:
            await conn.execute(
                """
                INSERT INTO audit_trail (session_id, tool_name, security_tier, arguments, decision, detail)
                VALUES ($1, $2, $3, $4::jsonb, $5, $6)
                """,
                sid,
                tool_name,
                int(security_tier),
                json.dumps(arguments, ensure_ascii=False),
                decision,
                detail[:1000],
            )

    async def search_knowledge_cache(
        self,
        query: str,
        min_similarity: float = 0.86,
        limit: int = 2,
        precomputed_vec: list[float] | None = None,
    ) -> list[dict[str, Any]]:
        """Lookup unexpired distilled knowledge hits matching semantic query."""
        pool = self._require_pool()
        vec = precomputed_vec if precomputed_vec is not None else await self._embedder.embed(query)
        async with pool.acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT id, topic, query_text, summary_tr, sources, source_engine, hit_count,
                       1 - (embedding <=> $1) AS sim
                FROM knowledge_cache
                WHERE (expires_at IS NULL OR expires_at > NOW())
                  AND (1 - (embedding <=> $1)) >= $2
                ORDER BY embedding <=> $1
                LIMIT $3
                """,
                vec,
                float(min_similarity),
                limit,
            )
            hit_ids = [r["id"] for r in rows]
            if hit_ids:
                await conn.execute(
                    "UPDATE knowledge_cache SET hit_count = hit_count + 1 WHERE id = ANY($1::uuid[])",
                    hit_ids,
                )

        results: list[dict[str, Any]] = []
        for r in rows:
            raw_sources = r["sources"]
            if isinstance(raw_sources, str):
                try:
                    raw_sources = json.loads(raw_sources)
                except Exception:
                    raw_sources = []
            results.append(
                {
                    "id": str(r["id"]),
                    "topic": r["topic"],
                    "query_text": r["query_text"],
                    "summary_tr": r["summary_tr"],
                    "sources": raw_sources or [],
                    "source_engine": r["source_engine"],
                    "hit_count": int(r["hit_count"]),
                    "similarity": round(float(r["sim"]), 4),
                }
            )
        return results

    async def save_knowledge_cache(
        self,
        topic: str,
        query_text: str,
        summary_tr: str,
        sources: list[Any] | None = None,
        source_engine: str = "gemini-cli",
        ttl_days: int | None = 7,
        precomputed_vec: list[float] | None = None,
    ) -> str:
        """Persist a verified external research summary into pgvector knowledge_cache."""
        pool = self._require_pool()
        vec = precomputed_vec if precomputed_vec is not None else await self._embedder.embed(f"{topic}: {query_text}")
        row_id = uuid.uuid4()
        async with pool.acquire() as conn:
            await conn.execute(
                """
                INSERT INTO knowledge_cache (id, topic, query_text, summary_tr, sources, source_engine, embedding, expires_at)
                VALUES (
                    $1, $2, $3, $4, $5::jsonb, $6, $7,
                    CASE WHEN $8::int > 0 THEN NOW() + make_interval(days => $8::int) ELSE NULL END
                )
                """,
                row_id,
                topic[:240],
                query_text[:1000],
                summary_tr[:8000],
                json.dumps(sources or [], ensure_ascii=False),
                source_engine,
                vec,
                int(ttl_days or 0),
            )
        return str(row_id)

    async def recall_playbooks(
        self,
        query: str,
        min_similarity: float = 0.84,
        limit: int = 2,
        precomputed_vec: list[float] | None = None,
    ) -> list[dict[str, Any]]:
        """Retrieve successful procedural tool patterns for similar past tasks."""
        pool = self._require_pool()
        vec = precomputed_vec if precomputed_vec is not None else await self._embedder.embed(query)
        async with pool.acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT intent_pattern, tool_chain, notes_tr, success_count,
                       1 - (embedding <=> $1) AS sim
                FROM procedural_playbooks
                WHERE success_count > fail_count
                  AND (1 - (embedding <=> $1)) >= $2
                ORDER BY embedding <=> $1, success_count DESC
                LIMIT $3
                """,
                vec,
                float(min_similarity),
                limit,
            )
        out: list[dict[str, Any]] = []
        for r in rows:
            chain = r["tool_chain"]
            if isinstance(chain, str):
                try:
                    chain = json.loads(chain)
                except Exception:
                    chain = []
            out.append(
                {
                    "intent_pattern": r["intent_pattern"],
                    "tool_chain": chain,
                    "notes_tr": r["notes_tr"],
                    "success_count": int(r["success_count"]),
                    "similarity": round(float(r["sim"]), 4),
                }
            )
        return out

    async def record_playbook(
        self,
        intent_pattern: str,
        tool_chain: list[dict[str, Any]],
        notes_tr: str = "",
        success: bool = True,
        precomputed_vec: list[float] | None = None,
    ) -> None:
        """Record or reinforce a reusable multi-step tool chain playbook."""
        if not tool_chain:
            return
        pool = self._require_pool()
        vec = precomputed_vec if precomputed_vec is not None else await self._embedder.embed(intent_pattern)
        async with pool.acquire() as conn:
            existing = await conn.fetchrow(
                """
                SELECT id
                FROM procedural_playbooks
                WHERE (1 - (embedding <=> $1)) >= 0.90
                ORDER BY embedding <=> $1
                LIMIT 1
                """,
                vec,
            )
            if existing:
                col = "success_count" if success else "fail_count"
                await conn.execute(
                    f"""
                    UPDATE procedural_playbooks
                    SET {col} = {col} + 1,
                        tool_chain = $2::jsonb,
                        notes_tr = CASE WHEN length($3) > 0 THEN $3 ELSE notes_tr END,
                        last_used_at = NOW()
                    WHERE id = $1
                    """,
                    existing["id"],
                    json.dumps(tool_chain, ensure_ascii=False),
                    notes_tr[:1000],
                )
            else:
                await conn.execute(
                    """
                    INSERT INTO procedural_playbooks (intent_pattern, tool_chain, notes_tr, embedding, success_count, fail_count)
                    VALUES ($1, $2::jsonb, $3, $4, $5, $6)
                    """,
                    intent_pattern[:500],
                    json.dumps(tool_chain, ensure_ascii=False),
                    notes_tr[:1000],
                    vec,
                    1 if success else 0,
                    0 if success else 1,
                )

    async def log_friction(
        self,
        trigger_prompt: str,
        failure_type: str,
        diagnostic_context: dict[str, Any],
    ) -> None:
        """Record cognitive/tool friction for future Phase 6 Growth Mode."""
        pool = self._require_pool()
        async with pool.acquire() as conn:
            await conn.execute(
                """
                INSERT INTO friction_logs (trigger_prompt, failure_type, diagnostic_context)
                VALUES ($1, $2, $3::jsonb)
                """,
                trigger_prompt[:2000],
                failure_type,
                json.dumps(diagnostic_context, ensure_ascii=False),
            )

    @staticmethod
    def _decode_json_val(raw: Any, default: Any) -> Any:
        if raw is None:
            return default
        if isinstance(raw, str):
            try:
                return json.loads(raw)
            except Exception:
                return default
        return raw

    async def upsert_company_project(
        self,
        slug: str,
        repo_path: str,
        default_branch: str = "main",
        test_cmd: list[str] | None = None,
        lint_cmd: list[str] | None = None,
    ) -> dict[str, Any]:
        """Register or update a git repository managed by JARVIS DevCompany."""
        pool = self._require_pool()
        t_cmd = test_cmd or ["pytest", "-q"]
        l_cmd = lint_cmd or ["ruff", "check", "."]
        async with pool.acquire() as conn:
            await conn.execute(
                """
                INSERT INTO company_projects (slug, repo_path, default_branch, test_cmd, lint_cmd)
                VALUES ($1, $2, $3, $4::jsonb, $5::jsonb)
                ON CONFLICT (slug) DO UPDATE SET
                    repo_path = EXCLUDED.repo_path,
                    default_branch = EXCLUDED.default_branch,
                    test_cmd = EXCLUDED.test_cmd,
                    lint_cmd = EXCLUDED.lint_cmd
                """,
                slug,
                repo_path,
                default_branch,
                json.dumps(t_cmd, ensure_ascii=False),
                json.dumps(l_cmd, ensure_ascii=False),
            )
        return {
            "slug": slug,
            "repo_path": repo_path,
            "default_branch": default_branch,
            "test_cmd": t_cmd,
            "lint_cmd": l_cmd,
        }

    async def get_company_project(self, slug: str) -> dict[str, Any] | None:
        pool = self._require_pool()
        async with pool.acquire() as conn:
            r = await conn.fetchrow(
                "SELECT slug, repo_path, default_branch, test_cmd, lint_cmd, created_at FROM company_projects WHERE slug = $1",
                slug,
            )
        if not r:
            return None
        return {
            "slug": r["slug"],
            "repo_path": r["repo_path"],
            "default_branch": r["default_branch"],
            "test_cmd": self._decode_json_val(r["test_cmd"], ["pytest", "-q"]),
            "lint_cmd": self._decode_json_val(r["lint_cmd"], ["ruff", "check", "."]),
            "created_at": r["created_at"].astimezone(UTC).isoformat(),
        }

    async def list_company_projects(self) -> list[dict[str, Any]]:
        pool = self._require_pool()
        async with pool.acquire() as conn:
            rows = await conn.fetch(
                "SELECT slug, repo_path, default_branch, test_cmd, lint_cmd, created_at FROM company_projects ORDER BY created_at DESC"
            )
        return [
            {
                "slug": r["slug"],
                "repo_path": r["repo_path"],
                "default_branch": r["default_branch"],
                "test_cmd": self._decode_json_val(r["test_cmd"], ["pytest", "-q"]),
                "lint_cmd": self._decode_json_val(r["lint_cmd"], ["ruff", "check", "."]),
                "created_at": r["created_at"].astimezone(UTC).isoformat(),
            }
            for r in rows
        ]

    async def create_company_mission(self, project_slug: str, title: str, brief: str) -> str:
        pool = self._require_pool()
        mid = uuid.uuid4()
        async with pool.acquire() as conn:
            await conn.execute(
                """
                INSERT INTO company_missions (id, project_slug, title, brief, status)
                VALUES ($1, $2, $3, $4, 'queued')
                """,
                mid,
                project_slug,
                title[:200],
                brief,
            )
        return str(mid)

    async def update_company_mission(self, mission_id: str, **fields: Any) -> None:
        allowed = {
            "status",
            "branch_name",
            "worktree_path",
            "arch_spec",
            "qa_rounds",
            "review_score",
            "review_verdict",
            "final_diff",
            "approval_id",
            "error_message",
        }
        updates = {k: v for k, v in fields.items() if k in allowed}
        if not updates:
            return
        pool = self._require_pool()
        set_clauses: list[str] = ["updated_at = NOW()"]
        params: list[Any] = [uuid.UUID(mission_id)]
        idx = 2
        for col, val in updates.items():
            if col in {"arch_spec", "review_verdict"}:
                set_clauses.append(f"{col} = ${idx}::jsonb")
                params.append(json.dumps(val, ensure_ascii=False))
            else:
                set_clauses.append(f"{col} = ${idx}")
                params.append(val)
            idx += 1
        sql = f"UPDATE company_missions SET {', '.join(set_clauses)} WHERE id = $1"
        async with pool.acquire() as conn:
            await conn.execute(sql, *params)

    def _row_to_mission_dict(self, r: asyncpg.Record) -> dict[str, Any]:
        return {
            "id": str(r["id"]),
            "project_slug": r["project_slug"],
            "title": r["title"],
            "brief": r["brief"],
            "status": r["status"],
            "branch_name": r["branch_name"],
            "worktree_path": r["worktree_path"],
            "arch_spec": self._decode_json_val(r["arch_spec"], {}),
            "qa_rounds": int(r["qa_rounds"]),
            "review_score": r["review_score"],
            "review_verdict": self._decode_json_val(r["review_verdict"], {}),
            "final_diff": r["final_diff"],
            "approval_id": r["approval_id"],
            "error_message": r["error_message"],
            "created_at": r["created_at"].astimezone(UTC).isoformat(),
            "updated_at": r["updated_at"].astimezone(UTC).isoformat(),
        }

    async def get_company_mission(self, mission_id: str) -> dict[str, Any] | None:
        pool = self._require_pool()
        async with pool.acquire() as conn:
            r = await conn.fetchrow("SELECT * FROM company_missions WHERE id = $1", uuid.UUID(mission_id))
        if not r:
            return None
        return self._row_to_mission_dict(r)

    async def list_company_missions(self, limit: int = 20) -> list[dict[str, Any]]:
        pool = self._require_pool()
        async with pool.acquire() as conn:
            rows = await conn.fetch("SELECT * FROM company_missions ORDER BY updated_at DESC LIMIT $1", limit)
        return [self._row_to_mission_dict(r) for r in rows]

    async def replace_company_tasks(self, mission_id: str, tasks: list[dict[str, Any]]) -> None:
        pool = self._require_pool()
        mid = uuid.UUID(mission_id)
        async with pool.acquire() as conn:
            async with conn.transaction():
                await conn.execute("DELETE FROM company_tasks WHERE mission_id = $1", mid)
                for t in tasks:
                    await conn.execute(
                        """
                        INSERT INTO company_tasks (id, mission_id, title, target_files, depends_on, status, worker_slot, result_summary)
                        VALUES ($1, $2, $3, $4::jsonb, $5::jsonb, $6, $7, $8)
                        """,
                        str(t["id"]),
                        mid,
                        str(t["title"])[:200],
                        json.dumps(t.get("target_files") or [], ensure_ascii=False),
                        json.dumps(t.get("depends_on") or [], ensure_ascii=False),
                        str(t.get("status", "pending")),
                        t.get("worker_slot"),
                        str(t.get("result_summary", ""))[:2000],
                    )

    async def update_company_task(
        self,
        mission_id: str,
        task_id: str,
        status: str,
        worker_slot: int | None = None,
        result_summary: str | None = None,
    ) -> None:
        pool = self._require_pool()
        async with pool.acquire() as conn:
            await conn.execute(
                """
                UPDATE company_tasks
                SET status = $3,
                    worker_slot = COALESCE($4, worker_slot),
                    result_summary = COALESCE($5, result_summary)
                WHERE mission_id = $1 AND id = $2
                """,
                uuid.UUID(mission_id),
                task_id,
                status,
                worker_slot,
                result_summary[:2000] if result_summary is not None else None,
            )

    async def get_company_tasks(self, mission_id: str) -> list[dict[str, Any]]:
        pool = self._require_pool()
        async with pool.acquire() as conn:
            rows = await conn.fetch(
                "SELECT id, title, target_files, depends_on, status, worker_slot, result_summary FROM company_tasks WHERE mission_id = $1",
                uuid.UUID(mission_id),
            )
        return [
            {
                "id": r["id"],
                "title": r["title"],
                "target_files": self._decode_json_val(r["target_files"], []),
                "depends_on": self._decode_json_val(r["depends_on"], []),
                "status": r["status"],
                "worker_slot": r["worker_slot"],
                "result_summary": r["result_summary"],
            }
            for r in rows
        ]

    async def record_engineering_lesson(
        self,
        project_slug: str | None,
        error_signature: str,
        root_cause_tr: str,
        fix_pattern_tr: str,
    ) -> str:
        """Persist a verified bugfix lesson into pgvector for future Architect/Coder runs."""
        pool = self._require_pool()
        vec = await self._embedder.embed(f"{error_signature}\n{root_cause_tr}")
        row_id = uuid.uuid4()
        async with pool.acquire() as conn:
            existing = await conn.fetchrow(
                """
                SELECT id
                FROM engineering_lessons
                WHERE (1 - (embedding <=> $1)) >= 0.90
                ORDER BY embedding <=> $1
                LIMIT 1
                """,
                vec,
            )
            if existing:
                await conn.execute(
                    """
                    UPDATE engineering_lessons
                    SET hit_count = hit_count + 1,
                        fix_pattern_tr = $2
                    WHERE id = $1
                    """,
                    existing["id"],
                    fix_pattern_tr[:1500],
                )
                return str(existing["id"])
            await conn.execute(
                """
                INSERT INTO engineering_lessons (id, project_slug, error_signature, root_cause_tr, fix_pattern_tr, embedding)
                VALUES ($1, $2, $3, $4, $5, $6)
                """,
                row_id,
                project_slug,
                error_signature[:400],
                root_cause_tr[:1200],
                fix_pattern_tr[:1500],
                vec,
            )
        return str(row_id)

    async def recall_engineering_lessons(
        self,
        query: str,
        project_slug: str | None = None,
        limit: int = 3,
        min_similarity: float = 0.72,
    ) -> list[dict[str, Any]]:
        """Retrieve relevant historical engineering bugfix lessons."""
        pool = self._require_pool()
        vec = await self._embedder.embed(query)
        async with pool.acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT project_slug, error_signature, root_cause_tr, fix_pattern_tr, hit_count,
                       1 - (embedding <=> $1) AS sim
                FROM engineering_lessons
                WHERE ($2::text IS NULL OR project_slug = $2 OR project_slug IS NULL)
                  AND (1 - (embedding <=> $1)) >= $3
                ORDER BY embedding <=> $1
                LIMIT $4
                """,
                vec,
                project_slug,
                float(min_similarity),
                limit,
            )
        return [
            {
                "project_slug": r["project_slug"],
                "error_signature": r["error_signature"],
                "root_cause_tr": r["root_cause_tr"],
                "fix_pattern_tr": r["fix_pattern_tr"],
                "hit_count": int(r["hit_count"]),
                "similarity": round(float(r["sim"]), 4),
            }
            for r in rows
        ]

    async def list_engineering_lessons(
        self,
        project_slug: str | None = None,
        limit: int = 30,
    ) -> list[dict[str, Any]]:
        """List stored self-learning engineering lessons ordered by hit frequency and recency."""
        pool = self._require_pool()
        async with pool.acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT id, project_slug, error_signature, root_cause_tr, fix_pattern_tr, hit_count, created_at
                FROM engineering_lessons
                WHERE ($1::text IS NULL OR project_slug = $1)
                ORDER BY hit_count DESC, created_at DESC
                LIMIT $2
                """,
                project_slug,
                max(1, min(100, limit)),
            )
        return [
            {
                "id": str(r["id"]),
                "project_slug": r["project_slug"],
                "error_signature": r["error_signature"],
                "root_cause_tr": r["root_cause_tr"],
                "fix_pattern_tr": r["fix_pattern_tr"],
                "hit_count": int(r["hit_count"]),
                "created_at": r["created_at"].astimezone(UTC).isoformat(),
            }
            for r in rows
        ]

    async def list_unresolved_frictions(self, limit: int = 20) -> list[dict[str, Any]]:
        """Return open friction_logs entries not yet resolved by Nightly Growth Mode."""
        pool = self._require_pool()
        async with pool.acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT id, trigger_prompt, failure_type, diagnostic_context, logged_at
                FROM friction_logs
                WHERE resolved_by_growth = FALSE
                ORDER BY logged_at DESC
                LIMIT $1
                """,
                max(1, min(100, limit)),
            )
        return [
            {
                "id": int(r["id"]),
                "trigger_prompt": r["trigger_prompt"],
                "failure_type": r["failure_type"],
                "diagnostic_context": self._decode_json_val(r["diagnostic_context"], {}),
                "logged_at": r["logged_at"].astimezone(UTC).isoformat(),
            }
            for r in rows
        ]

    async def mark_frictions_resolved(self, friction_ids: list[int]) -> int:
        """Mark resolved_by_growth = TRUE for the supplied friction_logs row IDs."""
        clean_ids = [int(fid) for fid in friction_ids if fid is not None]
        if not clean_ids:
            return 0
        pool = self._require_pool()
        async with pool.acquire() as conn:
            res = await conn.execute(
                "UPDATE friction_logs SET resolved_by_growth = TRUE WHERE id = ANY($1::bigint[])",
                clean_ids,
            )
        try:
            return int(str(res).split()[-1])
        except Exception:
            return len(clean_ids)

    async def create_nightly_run(
        self,
        *,
        project_slug: str | None,
        trigger_source: str,
        finding_kind: str,
        title: str,
        status: str = "running",
        friction_ids: list[int] | None = None,
    ) -> str:
        """Insert a nightly_rnd_runs row and return its UUID."""
        pool = self._require_pool()
        rid = uuid.uuid4()
        async with pool.acquire() as conn:
            await conn.execute(
                """
                INSERT INTO nightly_rnd_runs (
                    id, project_slug, trigger_source, finding_kind, title, status, friction_ids
                )
                VALUES ($1, $2, $3, $4, $5, $6, $7::jsonb)
                """,
                rid,
                project_slug,
                trigger_source,
                finding_kind,
                title[:200],
                status,
                json.dumps(friction_ids or []),
            )
        return str(rid)

    async def update_nightly_run(self, run_id: str, **fields: Any) -> None:
        """Update allowed columns on nightly_rnd_runs."""
        allowed = {
            "finding_kind",
            "title",
            "summary_tr",
            "branch_name",
            "diff_preview",
            "verification_passed",
            "status",
            "friction_ids",
            "diagnostics",
        }
        updates = {k: v for k, v in fields.items() if k in allowed}
        if not updates:
            return
        pool = self._require_pool()
        set_clauses: list[str] = ["updated_at = NOW()"]
        params: list[Any] = [uuid.UUID(run_id)]
        idx = 2
        for col, val in updates.items():
            if col in {"friction_ids", "diagnostics"}:
                set_clauses.append(f"{col} = ${idx}::jsonb")
                params.append(json.dumps(val, ensure_ascii=False))
            else:
                set_clauses.append(f"{col} = ${idx}")
                params.append(val)
            idx += 1
        sql = f"UPDATE nightly_rnd_runs SET {', '.join(set_clauses)} WHERE id = $1"
        async with pool.acquire() as conn:
            await conn.execute(sql, *params)

    def _row_to_nightly_dict(self, r: asyncpg.Record) -> dict[str, Any]:
        return {
            "id": str(r["id"]),
            "project_slug": r["project_slug"],
            "trigger_source": r["trigger_source"],
            "finding_kind": r["finding_kind"],
            "title": r["title"],
            "summary_tr": r["summary_tr"],
            "branch_name": r["branch_name"],
            "diff_preview": r["diff_preview"],
            "verification_passed": bool(r["verification_passed"]),
            "status": r["status"],
            "friction_ids": self._decode_json_val(r["friction_ids"], []),
            "diagnostics": self._decode_json_val(r["diagnostics"], {}),
            "created_at": r["created_at"].astimezone(UTC).isoformat(),
            "updated_at": r["updated_at"].astimezone(UTC).isoformat(),
        }

    async def get_nightly_run(self, run_id: str) -> dict[str, Any] | None:
        pool = self._require_pool()
        async with pool.acquire() as conn:
            r = await conn.fetchrow("SELECT * FROM nightly_rnd_runs WHERE id = $1", uuid.UUID(run_id))
        if not r:
            return None
        return self._row_to_nightly_dict(r)

    async def list_nightly_runs(self, limit: int = 20) -> list[dict[str, Any]]:
        pool = self._require_pool()
        async with pool.acquire() as conn:
            rows = await conn.fetch(
                "SELECT * FROM nightly_rnd_runs ORDER BY created_at DESC LIMIT $1",
                max(1, min(100, limit)),
            )
        return [self._row_to_nightly_dict(r) for r in rows]

    async def get_autonomy_analytics(self) -> dict[str, Any]:
        """Compute local-autonomy ratio and compounding memory telemetry across PostgreSQL tables."""
        pool = self._require_pool()
        async with pool.acquire() as conn:
            row = await conn.fetchrow(
                """
                SELECT
                    (SELECT COUNT(*) FROM messages WHERE role = 'assistant') AS assistant_turns,
                    (SELECT COUNT(*) FROM audit_trail
                     WHERE tool_name IN ('ask_gemini_cli', 'escalate_to_antigravity')
                       AND decision IN ('auto_allowed', 'approved')) AS cloud_calls,
                    (SELECT COUNT(*) FROM audit_trail
                     WHERE tool_name NOT IN ('ask_gemini_cli', 'escalate_to_antigravity')
                       AND decision IN ('auto_allowed', 'approved')) AS local_tool_calls,
                    (SELECT COUNT(*) FROM engineering_lessons) AS lessons_count,
                    (SELECT COALESCE(SUM(hit_count), 0) FROM engineering_lessons) AS lesson_hits,
                    (SELECT COUNT(*) FROM knowledge_cache) AS cache_entries,
                    (SELECT COALESCE(SUM(hit_count), 0) FROM knowledge_cache) AS cache_hits,
                    (SELECT COUNT(*) FROM procedural_playbooks) AS playbooks_count,
                    (SELECT COALESCE(SUM(success_count), 0) FROM procedural_playbooks) AS playbook_successes,
                    (SELECT COUNT(*) FROM friction_logs WHERE resolved_by_growth = FALSE) AS open_frictions,
                    (SELECT COUNT(*) FROM friction_logs WHERE resolved_by_growth = TRUE) AS resolved_frictions,
                    (SELECT COUNT(*) FROM company_missions) AS missions_total,
                    (SELECT COUNT(*) FROM company_missions WHERE status = 'merged') AS missions_merged,
                    (SELECT COALESCE(ROUND(AVG(review_score)::numeric, 1), 0)
                     FROM company_missions WHERE review_score IS NOT NULL) AS avg_review_score,
                    (SELECT COUNT(*) FROM nightly_rnd_runs WHERE status = 'candidate_ready') AS nightly_ready
                """
            )
        assistant_turns = int(row["assistant_turns"] or 0)
        cloud_calls = int(row["cloud_calls"] or 0)
        missions_total = int(row["missions_total"] or 0)
        denom = max(1, assistant_turns + missions_total)
        autonomy_pct = 100.0 if cloud_calls == 0 else round(100.0 * max(0, denom - cloud_calls) / denom, 2)
        return {
            "local_autonomy_pct": autonomy_pct,
            "assistant_turns": assistant_turns,
            "cloud_calls": cloud_calls,
            "local_tool_calls": int(row["local_tool_calls"] or 0),
            "lessons_count": int(row["lessons_count"] or 0),
            "lesson_hits": int(row["lesson_hits"] or 0),
            "cache_entries": int(row["cache_entries"] or 0),
            "cache_hits": int(row["cache_hits"] or 0),
            "playbooks_count": int(row["playbooks_count"] or 0),
            "playbook_successes": int(row["playbook_successes"] or 0),
            "open_frictions": int(row["open_frictions"] or 0),
            "resolved_frictions": int(row["resolved_frictions"] or 0),
            "missions_total": missions_total,
            "missions_merged": int(row["missions_merged"] or 0),
            "avg_review_score": float(row["avg_review_score"] or 0.0),
            "nightly_ready": int(row["nightly_ready"] or 0),
        }

    # --- Phase 7 (v6.0.0): Virtual Software Company Roster, Events & Directives ---

    def _row_to_agent_dict(self, r: asyncpg.Record) -> dict[str, Any]:
        return {
            "agent_id": r["agent_id"],
            "callsign": r["callsign"],
            "role_title": r["role_title"],
            "department": r["department"],
            "zone": r["zone"],
            "avatar_color": r["avatar_color"],
            "model_tier": r["model_tier"],
            "system_persona": r["system_persona"],
            "custom_directive": r["custom_directive"] or "",
            "status": r["status"] or "idle",
            "current_task": r["current_task"] or "",
            "stats": self._decode_json_val(
                r["stats_json"],
                {"missions": 0, "tasks_completed": 0, "consultations": 0, "solo_tasks": 0},
            ),
            "updated_at": r["updated_at"].astimezone(UTC).isoformat(),
        }

    async def seed_company_agents(self, agents: list[dict[str, Any]]) -> None:
        from brain.company.agents import LEGACY_AGENT_ALIASES

        pool = self._require_pool()
        async with pool.acquire() as conn:
            for a in agents:
                await conn.execute(
                    """
                    INSERT INTO company_agents (
                        agent_id, callsign, role_title, department, zone,
                        avatar_color, model_tier, system_persona
                    )
                    VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
                    ON CONFLICT (agent_id) DO UPDATE SET
                        callsign = EXCLUDED.callsign,
                        role_title = EXCLUDED.role_title,
                        department = EXCLUDED.department,
                        zone = EXCLUDED.zone,
                        avatar_color = EXCLUDED.avatar_color,
                        model_tier = EXCLUDED.model_tier,
                        system_persona = EXCLUDED.system_persona
                    """,
                    a["agent_id"],
                    a["callsign"],
                    a["role_title"],
                    a["department"],
                    a["zone"],
                    a.get("avatar_color", "#ff1f3d"),
                    a.get("model_tier", "qwen3-coder-30b-a3b"),
                    a.get("system_persona", ""),
                )
            for old_id, new_id in LEGACY_AGENT_ALIASES.items():
                old_row = await conn.fetchrow(
                    "SELECT custom_directive FROM company_agents WHERE agent_id = $1",
                    old_id,
                )
                if old_row:
                    if old_row["custom_directive"]:
                        await conn.execute(
                            """
                            UPDATE company_agents
                            SET custom_directive = $2
                            WHERE agent_id = $1 AND COALESCE(custom_directive, '') = ''
                            """,
                            new_id,
                            old_row["custom_directive"],
                        )
                    await conn.execute(
                        "UPDATE company_agent_events SET agent_id = $2 WHERE agent_id = $1",
                        old_id,
                        new_id,
                    )
                    await conn.execute(
                        "UPDATE company_directives SET target_id = $2 WHERE scope = 'agent' AND target_id = $1",
                        old_id,
                        new_id,
                    )
                    await conn.execute(
                        "UPDATE sessions SET agent_id = $2 WHERE agent_id = $1",
                        old_id,
                        new_id,
                    )
                    await conn.execute(
                        "DELETE FROM company_agents WHERE agent_id = $1",
                        old_id,
                    )

    async def list_company_agents(self) -> list[dict[str, Any]]:
        pool = self._require_pool()
        async with pool.acquire() as conn:
            rows = await conn.fetch("SELECT * FROM company_agents ORDER BY agent_id ASC")
        return [self._row_to_agent_dict(r) for r in rows]

    async def get_company_agent(self, agent_id: str) -> dict[str, Any] | None:
        pool = self._require_pool()
        async with pool.acquire() as conn:
            r = await conn.fetchrow("SELECT * FROM company_agents WHERE agent_id = $1", agent_id)
        return self._row_to_agent_dict(r) if r else None

    async def update_company_agent(
        self,
        agent_id: str,
        *,
        status: str | None = None,
        current_task: str | None = None,
        custom_directive: str | None = None,
        stat_increments: dict[str, int] | None = None,
    ) -> dict[str, Any] | None:
        pool = self._require_pool()
        async with pool.acquire() as conn:
            row = await conn.fetchrow("SELECT * FROM company_agents WHERE agent_id = $1", agent_id)
            if not row:
                return None
            stats = self._decode_json_val(
                row["stats_json"],
                {"missions": 0, "tasks_completed": 0, "consultations": 0, "solo_tasks": 0},
            )
            if stat_increments:
                for k, delta in stat_increments.items():
                    stats[k] = int(stats.get(k, 0)) + int(delta)
            new_status = status if status is not None else row["status"]
            new_task = current_task[:240] if current_task is not None else row["current_task"]
            new_dir = custom_directive if custom_directive is not None else row["custom_directive"]
            updated = await conn.fetchrow(
                """
                UPDATE company_agents
                SET status = $2,
                    current_task = $3,
                    custom_directive = $4,
                    stats_json = $5::jsonb,
                    updated_at = NOW()
                WHERE agent_id = $1
                RETURNING *
                """,
                agent_id,
                new_status,
                new_task,
                new_dir,
                json.dumps(stats, ensure_ascii=False),
            )
        return self._row_to_agent_dict(updated) if updated else None

    async def append_company_agent_event(
        self,
        agent_id: str,
        event_type: str,
        summary: str,
        *,
        state: str = "idle",
        zone: str = "",
        mission_id: str | None = None,
        payload: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        pool = self._require_pool()
        mid: uuid.UUID | None = None
        if mission_id:
            try:
                mid = uuid.UUID(mission_id)
            except ValueError:
                mid = None
        async with pool.acquire() as conn:
            r = await conn.fetchrow(
                """
                INSERT INTO company_agent_events (agent_id, mission_id, event_type, state, zone, summary, payload)
                VALUES ($1, $2, $3, $4, $5, $6, $7::jsonb)
                RETURNING *
                """,
                agent_id,
                mid,
                event_type,
                state,
                zone,
                summary[:600],
                json.dumps(payload or {}, ensure_ascii=False),
            )
        return {
            "id": int(r["id"]),
            "agent_id": r["agent_id"],
            "mission_id": str(r["mission_id"]) if r["mission_id"] else None,
            "event_type": r["event_type"],
            "state": r["state"],
            "zone": r["zone"],
            "summary": r["summary"],
            "payload": self._decode_json_val(r["payload"], {}),
            "created_at": r["created_at"].astimezone(UTC).isoformat(),
        }

    async def list_company_agent_events(
        self,
        agent_id: str | None = None,
        limit: int = 40,
    ) -> list[dict[str, Any]]:
        pool = self._require_pool()
        lim = max(1, min(200, limit))
        async with pool.acquire() as conn:
            if agent_id:
                rows = await conn.fetch(
                    """
                    SELECT * FROM company_agent_events
                    WHERE agent_id = $1
                    ORDER BY created_at DESC, id DESC
                    LIMIT $2
                    """,
                    agent_id,
                    lim,
                )
            else:
                rows = await conn.fetch(
                    """
                    SELECT * FROM company_agent_events
                    ORDER BY created_at DESC, id DESC
                    LIMIT $1
                    """,
                    lim,
                )
        return [
            {
                "id": int(r["id"]),
                "agent_id": r["agent_id"],
                "mission_id": str(r["mission_id"]) if r["mission_id"] else None,
                "event_type": r["event_type"],
                "state": r["state"],
                "zone": r["zone"],
                "summary": r["summary"],
                "payload": self._decode_json_val(r["payload"], {}),
                "created_at": r["created_at"].astimezone(UTC).isoformat(),
            }
            for r in rows
        ]

    def _row_to_directive_dict(self, r: asyncpg.Record) -> dict[str, Any]:
        return {
            "id": str(r["id"]),
            "scope": r["scope"],
            "target_id": r["target_id"] or "",
            "title": r["title"],
            "content": r["content"],
            "active": bool(r["active"]),
            "created_at": r["created_at"].astimezone(UTC).isoformat(),
            "updated_at": r["updated_at"].astimezone(UTC).isoformat(),
        }

    async def list_company_directives(
        self,
        scope: str | None = None,
        target_id: str | None = None,
        active_only: bool = False,
    ) -> list[dict[str, Any]]:
        pool = self._require_pool()
        clauses: list[str] = []
        params: list[Any] = []
        if scope:
            params.append(scope)
            clauses.append(f"scope = ${len(params)}")
        if target_id is not None:
            params.append(target_id)
            clauses.append(f"target_id = ${len(params)}")
        if active_only:
            clauses.append("active = TRUE")
        where_sql = ("WHERE " + " AND ".join(clauses)) if clauses else ""
        async with pool.acquire() as conn:
            rows = await conn.fetch(
                f"SELECT * FROM company_directives {where_sql} ORDER BY scope ASC, updated_at DESC",
                *params,
            )
        return [self._row_to_directive_dict(r) for r in rows]

    async def upsert_company_directive(
        self,
        *,
        directive_id: str | None = None,
        scope: str,
        target_id: str = "",
        title: str,
        content: str,
        active: bool = True,
    ) -> dict[str, Any]:
        pool = self._require_pool()
        did = uuid.UUID(directive_id) if directive_id else uuid.uuid4()
        async with pool.acquire() as conn:
            r = await conn.fetchrow(
                """
                INSERT INTO company_directives (id, scope, target_id, title, content, active)
                VALUES ($1, $2, $3, $4, $5, $6)
                ON CONFLICT (id) DO UPDATE SET
                    scope = EXCLUDED.scope,
                    target_id = EXCLUDED.target_id,
                    title = EXCLUDED.title,
                    content = EXCLUDED.content,
                    active = EXCLUDED.active,
                    updated_at = NOW()
                RETURNING *
                """,
                did,
                scope,
                target_id.strip(),
                title.strip()[:160],
                content.strip(),
                bool(active),
            )
        return self._row_to_directive_dict(r)

    async def delete_company_directive(self, directive_id: str) -> bool:
        pool = self._require_pool()
        async with pool.acquire() as conn:
            res = await conn.execute("DELETE FROM company_directives WHERE id = $1", uuid.UUID(directive_id))
        return res.endswith("1")

    # --- Phase 8 (v6.2.0): Multi-User Accounts & Per-User Performance Analytics ---

    def _row_to_app_user_dict(self, r: asyncpg.Record) -> dict[str, Any]:
        return {
            "id": str(r["id"]),
            "username": r["username"],
            "display_name": r["display_name"] or r["username"],
            "password_hash": r["password_hash"],
            "role": r["role"],
            "is_active": bool(r["is_active"]),
            "token_version": int(r["token_version"]),
            "preferences": self._decode_json_val(
                r["preferences"],
                {"lang": "tr", "theme": "stark-crimson", "scale": "normal"},
            ),
            "created_at": r["created_at"].astimezone(UTC).isoformat(),
            "last_login_at": r["last_login_at"].astimezone(UTC).isoformat() if r["last_login_at"] else None,
        }

    async def create_app_user(
        self,
        *,
        username: str,
        display_name: str,
        password_hash: str,
        role: str = "user",
        preferences: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        pool = self._require_pool()
        uid = uuid.uuid4()
        prefs = json.dumps(
            preferences or {"lang": "tr", "theme": "stark-crimson", "scale": "normal"},
            ensure_ascii=False,
        )
        async with pool.acquire() as conn:
            r = await conn.fetchrow(
                """
                INSERT INTO app_users (id, username, display_name, password_hash, role, preferences)
                VALUES ($1, $2, $3, $4, $5, $6::jsonb)
                RETURNING *
                """,
                uid,
                username.strip(),
                (display_name or username).strip()[:80],
                password_hash,
                role,
                prefs,
            )
        return self._row_to_app_user_dict(r)

    async def get_app_user_by_username(self, username: str) -> dict[str, Any] | None:
        pool = self._require_pool()
        async with pool.acquire() as conn:
            r = await conn.fetchrow(
                "SELECT * FROM app_users WHERE lower(username) = lower($1)",
                username.strip(),
            )
        return self._row_to_app_user_dict(r) if r else None

    async def get_app_user_by_id(self, user_id: str) -> dict[str, Any] | None:
        pool = self._require_pool()
        async with pool.acquire() as conn:
            r = await conn.fetchrow("SELECT * FROM app_users WHERE id = $1", uuid.UUID(user_id))
        return self._row_to_app_user_dict(r) if r else None

    async def count_admin_users(self) -> int:
        pool = self._require_pool()
        async with pool.acquire() as conn:
            cnt = await conn.fetchval("SELECT COUNT(*) FROM app_users WHERE role = 'admin' AND is_active = TRUE")
        return int(cnt or 0)

    async def has_any_app_users(self) -> bool:
        pool = self._require_pool()
        async with pool.acquire() as conn:
            cnt = await conn.fetchval("SELECT COUNT(*) FROM app_users")
        return int(cnt or 0) > 0

    async def touch_app_user_login(self, user_id: str) -> None:
        pool = self._require_pool()
        async with pool.acquire() as conn:
            await conn.execute("UPDATE app_users SET last_login_at = NOW() WHERE id = $1", uuid.UUID(user_id))

    async def update_app_user(
        self,
        user_id: str,
        *,
        display_name: str | None = None,
        role: str | None = None,
        is_active: bool | None = None,
        password_hash: str | None = None,
        bump_token_version: bool = False,
        preferences: dict[str, Any] | None = None,
    ) -> dict[str, Any] | None:
        pool = self._require_pool()
        set_clauses: list[str] = []
        params: list[Any] = [uuid.UUID(user_id)]
        idx = 2
        if display_name is not None:
            set_clauses.append(f"display_name = ${idx}")
            params.append(display_name.strip()[:80])
            idx += 1
        if role is not None:
            set_clauses.append(f"role = ${idx}")
            params.append(role)
            idx += 1
        if is_active is not None:
            set_clauses.append(f"is_active = ${idx}")
            params.append(bool(is_active))
            idx += 1
        if password_hash is not None:
            set_clauses.append(f"password_hash = ${idx}")
            params.append(password_hash)
            idx += 1
        if bump_token_version:
            set_clauses.append("token_version = token_version + 1")
        if preferences is not None:
            set_clauses.append(f"preferences = preferences || ${idx}::jsonb")
            params.append(json.dumps(preferences, ensure_ascii=False))
            idx += 1
        if not set_clauses:
            return await self.get_app_user_by_id(user_id)
        sql = f"UPDATE app_users SET {', '.join(set_clauses)} WHERE id = $1 RETURNING *"
        async with pool.acquire() as conn:
            r = await conn.fetchrow(sql, *params)
        return self._row_to_app_user_dict(r) if r else None

    async def delete_app_user(self, user_id: str) -> bool:
        pool = self._require_pool()
        async with pool.acquire() as conn:
            res = await conn.execute("DELETE FROM app_users WHERE id = $1", uuid.UUID(user_id))
        return res.endswith("1")

    async def list_app_users_with_analytics(self) -> list[dict[str, Any]]:
        pool = self._require_pool()
        async with pool.acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT
                    u.id, u.username, u.display_name, u.role, u.is_active,
                    u.preferences, u.created_at, u.last_login_at,
                    COUNT(DISTINCT s.id) AS session_count,
                    COUNT(m.id) FILTER (WHERE m.role = 'user') AS user_messages,
                    COUNT(m.id) FILTER (WHERE m.role = 'assistant') AS assistant_messages,
                    COALESCE(AVG((m.metadata->>'ttft_ms')::double precision)
                        FILTER (WHERE m.role = 'assistant' AND m.metadata ? 'ttft_ms' AND (m.metadata->>'ttft_ms') ~ '^[0-9.]+$'), 0) AS avg_ttft_ms,
                    COALESCE(AVG((m.metadata->>'tok_s')::double precision)
                        FILTER (WHERE m.role = 'assistant' AND m.metadata ? 'tok_s' AND (m.metadata->>'tok_s') ~ '^[0-9.]+$'), 0) AS avg_tok_s,
                    COALESCE(AVG((m.metadata->>'latency_ms')::double precision)
                        FILTER (WHERE m.role = 'assistant' AND m.metadata ? 'latency_ms' AND (m.metadata->>'latency_ms') ~ '^[0-9.]+$'), 0) AS avg_latency_ms,
                    COALESCE(SUM((m.metadata->>'completion_tokens')::bigint)
                        FILTER (WHERE m.role = 'assistant' AND m.metadata ? 'completion_tokens' AND (m.metadata->>'completion_tokens') ~ '^[0-9]+$'), 0) AS completion_tokens,
                    COALESCE(SUM((m.metadata->>'prompt_tokens')::bigint)
                        FILTER (WHERE m.role = 'assistant' AND m.metadata ? 'prompt_tokens' AND (m.metadata->>'prompt_tokens') ~ '^[0-9]+$'), 0) AS prompt_tokens,
                    COUNT(m.id) FILTER (WHERE m.role = 'assistant' AND m.metadata->>'mode' = 'fast') AS fast_turns,
                    COUNT(m.id) FILTER (WHERE m.role = 'assistant' AND m.metadata->>'mode' = 'deep_research') AS deep_turns,
                    MAX(m.created_at) AS last_active_at
                FROM app_users u
                LEFT JOIN sessions s ON s.user_id = u.id
                LEFT JOIN messages m ON m.session_id = s.id
                GROUP BY u.id
                ORDER BY u.role ASC, u.created_at ASC
                """
            )
        out: list[dict[str, Any]] = []
        for r in rows:
            ct = int(r["completion_tokens"] or 0)
            pt = int(r["prompt_tokens"] or 0)
            out.append(
                {
                    "id": str(r["id"]),
                    "username": r["username"],
                    "display_name": r["display_name"] or r["username"],
                    "role": r["role"],
                    "is_active": bool(r["is_active"]),
                    "preferences": self._decode_json_val(r["preferences"], {}),
                    "created_at": r["created_at"].astimezone(UTC).isoformat(),
                    "last_login_at": r["last_login_at"].astimezone(UTC).isoformat() if r["last_login_at"] else None,
                    "session_count": int(r["session_count"] or 0),
                    "user_messages": int(r["user_messages"] or 0),
                    "assistant_messages": int(r["assistant_messages"] or 0),
                    "avg_ttft_ms": round(float(r["avg_ttft_ms"] or 0.0), 1),
                    "avg_tok_s": round(float(r["avg_tok_s"] or 0.0), 2),
                    "avg_latency_ms": round(float(r["avg_latency_ms"] or 0.0), 1),
                    "total_tokens": ct + pt,
                    "completion_tokens": ct,
                    "prompt_tokens": pt,
                    "fast_turns": int(r["fast_turns"] or 0),
                    "deep_turns": int(r["deep_turns"] or 0),
                    "last_active_at": r["last_active_at"].astimezone(UTC).isoformat() if r["last_active_at"] else None,
                }
            )
        return out

    async def list_sessions_for_user_admin(self, user_id: str, limit: int = 60) -> list[dict[str, Any]]:
        return await self.list_sessions(
            limit=limit,
            query=None,
            include_archived=True,
            user_id=user_id,
            include_unowned=False,
        )
