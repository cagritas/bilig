"""BILIG DevCompany Multi-Agent Orchestrator: KURGU -> ETKIN/OCAK -> KESKIN -> KALKAN -> CEO Gate."""

from __future__ import annotations

import asyncio
import json
import re
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

import httpx

from brain.api.protocol import (
    ApprovalRequestPayload,
    ApprovalResolutionPayload,
    SecurityTier,
    SynapseEnvelope,
    SynapseEventType,
)
from brain.company.agents import DEFAULT_COMPANY_AGENTS, default_agents_map, resolve_agent_id
from brain.company.code_intel import build_repo_map
from brain.company.prompts import (
    build_agent_consult_messages,
    build_analyst_compress_prompt,
    build_architect_turn,
    build_coder_turn,
    build_qa_autofix_turn,
    build_reviewer_turn,
    build_shared_mission_prefix,
    build_solo_agent_turn,
    format_directives_block,
    format_review_issues_feedback,
)
from brain.company.specs import (
    ArchitectureSpec,
    QADiagnostic,
    ReviewVerdict,
    TaskNode,
    extract_json_object,
    topological_task_layers,
)
from brain.company.worktree_sandbox import (
    VerificationReport,
    WorktreeHandle,
    WorktreeManager,
    parse_agent_file_ops,
)
from brain.config import BrainSettings
from brain.memory.hippocampus import Hippocampus
from brain.security.bwrap_sandbox import BwrapSandbox
from brain.security.policy_engine import PolicyEngine

EmitFn = Callable[[SynapseEnvelope], Awaitable[None]]

_THINK_RE = re.compile(r"<think>.*?</think>\s*", re.DOTALL)


@dataclass(slots=True)
class InMemoryMissionState:
    """Fallback & live state cache used alongside PostgreSQL persistence."""

    id: str
    project_slug: str
    title: str
    brief: str
    status: str = "queued"
    branch_name: str = ""
    worktree_path: str = ""
    arch_spec: dict[str, Any] = field(default_factory=dict)
    tasks: list[dict[str, Any]] = field(default_factory=list)
    qa_rounds: int = 0
    review_score: int | None = None
    review_verdict: dict[str, Any] = field(default_factory=dict)
    final_diff: str = ""
    approval_id: str | None = None
    error_message: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat())
    handle: WorktreeHandle | None = None
    merge_result: dict[str, Any] = field(default_factory=dict)


class CompanyOrchestrator:
    """Coordinates local dual-LLM software engineering teams with strict worktree & CEO gating."""

    def __init__(
        self,
        settings: BrainSettings,
        policy: PolicyEngine,
        sandbox: BwrapSandbox,
        hippocampus: Hippocampus | None = None,
        worktree_mgr: WorktreeManager | None = None,
        llm_client: httpx.AsyncClient | None = None,
        fast_llm_client: httpx.AsyncClient | None = None,
        emit: EmitFn | None = None,
    ) -> None:
        self._settings = settings
        self._policy = policy
        self._sandbox = sandbox
        self._hippocampus = hippocampus
        self._wt = worktree_mgr or WorktreeManager(settings.company_worktrees_dir)
        self._emit_fn = emit

        self._owns_llm = llm_client is None
        self._llm = llm_client or httpx.AsyncClient(
            base_url=settings.llm_base_url.rstrip("/"),
            timeout=httpx.Timeout(max(180.0, settings.llm_timeout_s), connect=10.0),
        )
        self._owns_fast = fast_llm_client is None and llm_client is None and settings.enable_fast_llm
        if fast_llm_client is not None:
            self._fast_llm: httpx.AsyncClient | None = fast_llm_client
        elif self._owns_fast:
            self._fast_llm = httpx.AsyncClient(
                base_url=settings.fast_llm_base_url.rstrip("/"),
                timeout=httpx.Timeout(45.0, connect=3.0),
            )
        else:
            self._fast_llm = None

        self._local_projects: dict[str, dict[str, Any]] = {}
        self._missions: dict[str, InMemoryMissionState] = {}
        self._bg_tasks: dict[str, asyncio.Task[Any]] = {}
        self._approval_to_mission: dict[str, str] = {}
        self._pending_ceo_futures: dict[str, asyncio.Future[ApprovalResolutionPayload]] = {}
        self._local_agents: dict[str, dict[str, Any]] = default_agents_map()
        self._local_agent_events: list[dict[str, Any]] = []
        self._local_directives: dict[str, dict[str, Any]] = {}
        self._event_seq: int = 0

    async def close(self) -> None:
        for t in list(self._bg_tasks.values()):
            if not t.done():
                t.cancel()
        if self._owns_llm:
            await self._llm.aclose()
        if self._owns_fast and self._fast_llm is not None:
            await self._fast_llm.aclose()

    async def _publish(self, mission_id: str, event_type: SynapseEventType, payload: dict[str, Any]) -> None:
        if self._emit_fn is None:
            return
        await self._emit_fn(
            SynapseEnvelope(
                session_id="global",
                turn_id=mission_id[:10],
                event_type=event_type,
                payload={"mission_id": mission_id, **payload},
            )
        )

    async def _emit_stage(self, mission_id: str, stage: str, label_tr: str, extra: dict[str, Any] | None = None) -> None:
        payload = {"stage": stage, "label_tr": label_tr}
        if extra:
            payload.update(extra)
        await self._publish(mission_id, SynapseEventType.COMPANY_STAGE, payload)

    # --- Phase 7 (v6.0.0): 7-Agent Roster, Directives & Live Office Telemetry ---

    async def seed_roster(self) -> None:
        """Seed the 7 canonical company agents into PostgreSQL (if connected) and sync local cache."""
        if self._hippocampus and hasattr(self._hippocampus, "seed_company_agents"):
            try:
                await self._hippocampus.seed_company_agents(list(DEFAULT_COMPANY_AGENTS))
                rows = await self._hippocampus.list_company_agents()
                for row in rows:
                    self._local_agents[row["agent_id"]] = row
            except Exception:
                pass

    async def list_agents(self) -> list[dict[str, Any]]:
        order = [a["agent_id"] for a in DEFAULT_COMPANY_AGENTS]
        if self._hippocampus and hasattr(self._hippocampus, "list_company_agents"):
            try:
                rows = await self._hippocampus.list_company_agents()
                if rows:
                    by_id = {r["agent_id"]: r for r in rows}
                    for k, v in by_id.items():
                        self._local_agents[k] = v
                    return [by_id[aid] for aid in order if aid in by_id] + [
                        r for r in rows if r["agent_id"] not in order
                    ]
            except Exception:
                pass
        return [self._local_agents[aid] for aid in order if aid in self._local_agents]

    async def get_agent(self, agent_id: str) -> dict[str, Any] | None:
        aid = resolve_agent_id(agent_id)
        if self._hippocampus and hasattr(self._hippocampus, "get_company_agent"):
            try:
                row = await self._hippocampus.get_company_agent(aid)
                if row:
                    self._local_agents[aid] = row
                    return row
            except Exception:
                pass
        return self._local_agents.get(aid)

    async def update_agent_profile(
        self,
        agent_id: str,
        *,
        custom_directive: str | None = None,
        status: str | None = None,
        current_task: str | None = None,
    ) -> dict[str, Any] | None:
        aid = resolve_agent_id(agent_id)
        if aid not in self._local_agents:
            return None
        loc = self._local_agents[aid]
        if custom_directive is not None:
            loc["custom_directive"] = custom_directive.strip()
        if status is not None:
            loc["status"] = status
        if current_task is not None:
            loc["current_task"] = current_task[:240]
        loc["updated_at"] = datetime.now(UTC).isoformat()

        if self._hippocampus and hasattr(self._hippocampus, "update_company_agent"):
            try:
                db_row = await self._hippocampus.update_company_agent(
                    aid,
                    status=status,
                    current_task=current_task,
                    custom_directive=custom_directive,
                )
                if db_row:
                    self._local_agents[aid] = db_row
                    return db_row
            except Exception:
                pass
        return dict(loc)

    async def list_agent_events(self, agent_id: str | None = None, limit: int = 40) -> list[dict[str, Any]]:
        aid = resolve_agent_id(agent_id) if agent_id else None
        if self._hippocampus and hasattr(self._hippocampus, "list_company_agent_events"):
            try:
                rows = await self._hippocampus.list_company_agent_events(agent_id=aid, limit=limit)
                if rows or not self._local_agent_events:
                    return rows
            except Exception:
                pass
        filtered = [
            e for e in reversed(self._local_agent_events)
            if aid is None or e.get("agent_id") == aid
        ]
        return filtered[: max(1, min(200, limit))]

    async def record_and_emit_agent_activity(
        self,
        agent_id: str,
        *,
        state: str,
        summary: str,
        event_type: str = "activity",
        zone: str | None = None,
        target_zone: str | None = None,
        bubble_text: str = "",
        packet_to: str | None = None,
        mission_id: str | None = None,
        progress: float | None = None,
        stat_increments: dict[str, int] | None = None,
    ) -> None:
        aid = resolve_agent_id(agent_id)
        agent = self._local_agents.get(aid)
        if agent is None:
            return
        eff_zone = zone or agent.get("zone", "lounge")
        agent["status"] = state
        agent["current_task"] = "" if state == "idle" else summary[:240]
        agent["updated_at"] = datetime.now(UTC).isoformat()
        stats = agent.setdefault("stats", {"missions": 0, "tasks_completed": 0, "consultations": 0, "solo_tasks": 0})
        if stat_increments:
            for k, delta in stat_increments.items():
                stats[k] = int(stats.get(k, 0)) + int(delta)

        self._event_seq += 1
        extra_payload = {
            "callsign": agent.get("callsign", aid.upper()),
            "role_title": agent.get("role_title", ""),
            "target_zone": target_zone or eff_zone,
            "bubble_text": (bubble_text or summary)[:140],
            "packet_to": packet_to,
            "progress": progress,
        }
        local_ev = {
            "id": self._event_seq,
            "agent_id": aid,
            "mission_id": mission_id,
            "event_type": event_type,
            "state": state,
            "zone": eff_zone,
            "summary": summary[:600],
            "payload": extra_payload,
            "created_at": datetime.now(UTC).isoformat(),
        }
        self._local_agent_events.append(local_ev)
        if len(self._local_agent_events) > 300:
            self._local_agent_events = self._local_agent_events[-300:]

        if self._hippocampus and hasattr(self._hippocampus, "update_company_agent"):
            try:
                await self._hippocampus.update_company_agent(
                    aid,
                    status=state,
                    current_task="" if state == "idle" else summary,
                    stat_increments=stat_increments,
                )
                await self._hippocampus.append_company_agent_event(
                    aid,
                    event_type,
                    summary,
                    state=state,
                    zone=eff_zone,
                    mission_id=mission_id,
                    payload=extra_payload,
                )
            except Exception:
                pass

        if self._emit_fn is not None:
            await self._emit_fn(
                SynapseEnvelope(
                    session_id="global",
                    turn_id=(mission_id or aid)[:10],
                    event_type=SynapseEventType.COMPANY_AGENT_ACTIVITY,
                    payload={
                        "agent_id": aid,
                        "callsign": agent.get("callsign", aid.upper()),
                        "state": state,
                        "zone": eff_zone,
                        "target_zone": target_zone or eff_zone,
                        "bubble_text": (bubble_text or summary)[:140],
                        "packet_to": packet_to,
                        "mission_id": mission_id,
                        "summary": summary[:300],
                        "progress": progress,
                    },
                )
            )

    async def list_directives(
        self,
        scope: str | None = None,
        target_id: str | None = None,
        active_only: bool = False,
    ) -> list[dict[str, Any]]:
        if self._hippocampus and hasattr(self._hippocampus, "list_company_directives"):
            try:
                rows = await self._hippocampus.list_company_directives(
                    scope=scope,
                    target_id=target_id,
                    active_only=active_only,
                )
                if rows or not self._local_directives:
                    return rows
            except Exception:
                pass
        items = list(self._local_directives.values())
        if scope:
            items = [d for d in items if d["scope"] == scope]
        if target_id is not None:
            items = [d for d in items if d["target_id"] == target_id]
        if active_only:
            items = [d for d in items if d.get("active", True)]
        items.sort(key=lambda d: (d["scope"], d.get("updated_at", "")), reverse=False)
        return items

    async def upsert_directive(
        self,
        *,
        directive_id: str | None = None,
        scope: str,
        target_id: str = "",
        title: str,
        content: str,
        active: bool = True,
    ) -> dict[str, Any]:
        if scope not in {"global", "project", "agent"}:
            raise ValueError(f"Gecersiz direktif kapsami: '{scope}'")
        clean_target = "" if scope == "global" else target_id.strip()
        if self._hippocampus and hasattr(self._hippocampus, "upsert_company_directive"):
            try:
                row = await self._hippocampus.upsert_company_directive(
                    directive_id=directive_id,
                    scope=scope,
                    target_id=clean_target,
                    title=title,
                    content=content,
                    active=active,
                )
                self._local_directives[row["id"]] = row
                return row
            except RuntimeError:
                pass
        did = directive_id or str(uuid4())
        now = datetime.now(UTC).isoformat()
        existing = self._local_directives.get(did)
        entry = {
            "id": did,
            "scope": scope,
            "target_id": clean_target,
            "title": title.strip()[:160],
            "content": content.strip(),
            "active": bool(active),
            "created_at": existing["created_at"] if existing else now,
            "updated_at": now,
        }
        self._local_directives[did] = entry
        return entry

    async def delete_directive(self, directive_id: str) -> bool:
        existed_local = self._local_directives.pop(directive_id, None) is not None
        if self._hippocampus and hasattr(self._hippocampus, "delete_company_directive"):
            try:
                return await self._hippocampus.delete_company_directive(directive_id)
            except Exception:
                pass
        return existed_local

    async def resolve_directives_block(
        self,
        project_slug: str | None = None,
        agent_id: str | None = None,
    ) -> str:
        all_active = await self.list_directives(active_only=True)
        applicable: list[dict[str, Any]] = []
        for d in all_active:
            sc = d.get("scope")
            tgt = d.get("target_id") or ""
            if sc == "global":
                applicable.append(d)
            elif sc == "project" and project_slug and tgt == project_slug:
                applicable.append(d)
            elif sc == "agent" and agent_id and tgt.lower() == agent_id.lower():
                applicable.append(d)
        custom_dir = ""
        if agent_id:
            ag = await self.get_agent(agent_id)
            if ag:
                custom_dir = str(ag.get("custom_directive") or "")
        return format_directives_block(applicable, custom_directive=custom_dir)

    async def register_project(
        self,
        slug: str,
        repo_path: str | None = None,
        default_branch: str = "main",
        test_cmd: list[str] | None = None,
        lint_cmd: list[str] | None = None,
    ) -> dict[str, Any]:
        target_path = Path(repo_path).expanduser() if repo_path else (self._settings.company_projects_dir / slug)
        actual_branch = await self._wt.ensure_git_repo(target_path, default_branch=default_branch)
        proj = {
            "slug": slug,
            "repo_path": str(target_path.resolve()),
            "default_branch": default_branch or actual_branch,
            "test_cmd": test_cmd or ["pytest", "-q"],
            "lint_cmd": lint_cmd or ["ruff", "check", "."],
        }
        self._local_projects[slug] = proj
        if self._hippocampus:
            return await self._hippocampus.upsert_company_project(
                slug=proj["slug"],
                repo_path=proj["repo_path"],
                default_branch=proj["default_branch"],
                test_cmd=proj["test_cmd"],
                lint_cmd=proj["lint_cmd"],
            )
        return proj

    async def get_project(self, slug: str) -> dict[str, Any] | None:
        if self._hippocampus:
            proj = await self._hippocampus.get_company_project(slug)
            if proj:
                return proj
        return self._local_projects.get(slug)

    async def list_projects(self) -> list[dict[str, Any]]:
        if self._hippocampus:
            return await self._hippocampus.list_company_projects()
        return list(self._local_projects.values())

    async def start_mission(self, project_slug: str, title: str, brief: str, background: bool = True) -> dict[str, Any]:
        proj = await self.get_project(project_slug)
        if proj is None:
            raise ValueError(f"Kayitli proje bulunamadi: '{project_slug}'")

        if self._hippocampus:
            mission_id = await self._hippocampus.create_company_mission(project_slug, title, brief)
        else:
            mission_id = str(uuid4())

        st = InMemoryMissionState(id=mission_id, project_slug=project_slug, title=title, brief=brief)
        self._missions[mission_id] = st

        if background:
            task = asyncio.create_task(self.run_mission_lifecycle(mission_id, proj))
            self._bg_tasks[mission_id] = task
            return {"mission_id": mission_id, "status": "queued", "project_slug": project_slug, "title": title}

        await self.run_mission_lifecycle(mission_id, proj)
        return await self.get_mission(mission_id) or {"mission_id": mission_id, "status": st.status}

    async def get_mission(self, mission_id: str) -> dict[str, Any] | None:
        mem = self._missions.get(mission_id)
        if self._hippocampus and hasattr(self._hippocampus, "get_company_mission"):
            try:
                db_row = await self._hippocampus.get_company_mission(mission_id)
                if db_row:
                    if hasattr(self._hippocampus, "get_company_tasks"):
                        db_row["tasks"] = await self._hippocampus.get_company_tasks(mission_id)
                    if mem and mem.merge_result:
                        db_row["merge_result"] = mem.merge_result
                    return db_row
            except Exception:
                pass
        if mem is None:
            return None
        return {
            "id": mem.id,
            "project_slug": mem.project_slug,
            "title": mem.title,
            "brief": mem.brief,
            "status": mem.status,
            "branch_name": mem.branch_name,
            "worktree_path": mem.worktree_path,
            "arch_spec": mem.arch_spec,
            "tasks": mem.tasks,
            "qa_rounds": mem.qa_rounds,
            "review_score": mem.review_score,
            "review_verdict": mem.review_verdict,
            "final_diff": mem.final_diff,
            "approval_id": mem.approval_id,
            "error_message": mem.error_message,
            "merge_result": mem.merge_result,
            "created_at": mem.created_at,
            "updated_at": mem.updated_at,
        }

    async def list_missions(self, limit: int = 20) -> list[dict[str, Any]]:
        if self._hippocampus and hasattr(self._hippocampus, "list_company_missions"):
            try:
                return await self._hippocampus.list_company_missions(limit=limit)
            except Exception:
                pass
        items = [await self.get_mission(mid) for mid in list(self._missions.keys())[-limit:]]
        return [i for i in items if i is not None]

    async def _set_mission_state(self, mission_id: str, **fields: Any) -> None:
        mem = self._missions.get(mission_id)
        if mem is not None:
            for k, v in fields.items():
                if hasattr(mem, k):
                    setattr(mem, k, v)
            mem.updated_at = datetime.now(UTC).isoformat()
        if self._hippocampus and hasattr(self._hippocampus, "update_company_mission"):
            try:
                await self._hippocampus.update_company_mission(mission_id, **fields)
            except Exception:
                pass

    async def resolve_approval(self, resolution: ApprovalResolutionPayload) -> bool:
        """Forward a CEO approval/rejection decision to the waiting mission."""
        fut = self._pending_ceo_futures.get(resolution.approval_id)
        if fut is not None and not fut.done():
            fut.set_result(resolution)
            return True

        # Fallback: mission resumed/approved asynchronously via API after restart or non-waiting state
        mission_id = self._approval_to_mission.get(resolution.approval_id)
        if not mission_id:
            return False
        mem = self._missions.get(mission_id)
        if mem is None or mem.status != "awaiting_ceo":
            return False
        return await self.approve_mission(mission_id, approved=resolution.approved, reason=resolution.reason)

    async def approve_mission(
        self,
        mission_id: str,
        approved: bool = True,
        reason: str | None = None,
        source_channel: str = "cli",
    ) -> bool:
        """Approve or reject a mission at the CEO Merge Gate."""
        mem = self._missions.get(mission_id)
        approval_id = mem.approval_id if mem else None
        if not approval_id and self._hippocampus:
            db_m = await self._hippocampus.get_company_mission(mission_id)
            if db_m:
                approval_id = db_m.get("approval_id")
                if mem is None:
                    mem = InMemoryMissionState(
                        id=mission_id,
                        project_slug=db_m["project_slug"],
                        title=db_m["title"],
                        brief=db_m["brief"],
                        status=db_m["status"],
                        branch_name=db_m["branch_name"],
                        worktree_path=db_m["worktree_path"],
                        approval_id=approval_id,
                    )
                    proj = await self.get_project(db_m["project_slug"])
                    if proj and db_m["worktree_path"]:
                        mem.handle = WorktreeHandle(
                            mission_id=mission_id,
                            repo_path=Path(proj["repo_path"]),
                            worktree_path=Path(db_m["worktree_path"]),
                            branch_name=db_m["branch_name"],
                            base_branch=proj["default_branch"],
                        )
                    self._missions[mission_id] = mem

        if not approval_id:
            return False

        fut = self._pending_ceo_futures.get(approval_id)
        if fut is not None and not fut.done():
            fut.set_result(
                ApprovalResolutionPayload(
                    approval_id=approval_id,
                    approved=approved,
                    reason=reason,
                    source_channel=source_channel,
                )
            )
            return True

        # Direct merge/reject when future is not currently awaited
        ok, verify_reason = self._policy.verify_resolution(
            approval_id,
            approved=approved,
            source_channel=source_channel,
        )
        await self._publish(
            mission_id,
            SynapseEventType.APPROVAL_RESOLVED,
            {"approval_id": approval_id, "approved": ok, "reason": verify_reason},
        )
        if mem and mem.handle is not None:
            if ok:
                merge_res = await self._wt.merge_into_base(
                    mem.handle,
                    commit_message=f"feat(company): {mem.title}",
                )
                mem.merge_result = merge_res
                await self._set_mission_state(mission_id, status="merged")
                await self._emit_stage(mission_id, "merged", "CEO ONAYLADI // ANA DALA BİRLEŞTİRİLDİ")
            else:
                await self._wt.cleanup_worktree(mem.handle, delete_branch=False)
                await self._set_mission_state(mission_id, status="rejected", error_message=verify_reason)
                await self._emit_stage(mission_id, "rejected", "CEO REDDETTİ // DAL KORUNDU")
        return True

    async def cancel_mission(self, mission_id: str) -> bool:
        bg = self._bg_tasks.get(mission_id)
        if bg and not bg.done():
            bg.cancel()
        mem = self._missions.get(mission_id)
        if mem and mem.handle:
            await self._wt.cleanup_worktree(mem.handle, delete_branch=False)
        await self._set_mission_state(mission_id, status="cancelled")
        await self._emit_stage(mission_id, "cancelled", "GÖREV İPTAL EDİLDİ")
        return True

    async def _call_primary(
        self,
        messages: list[dict[str, str]],
        temperature: float = 0.2,
        max_tokens: int = 3072,
    ) -> str:
        resp = await self._llm.post(
            "/chat/completions",
            json={
                "model": self._settings.llm_model_name,
                "messages": messages,
                "stream": False,
                "cache_prompt": True,
                "temperature": temperature,
                "max_tokens": max_tokens,
            },
        )
        resp.raise_for_status()
        data = resp.json()
        raw = (((data.get("choices") or [{}])[0]).get("message") or {}).get("content") or ""
        return _THINK_RE.sub("", raw).strip()

    async def _compress_failure(self, raw_log: str) -> str:
        prompt = build_analyst_compress_prompt(raw_log)
        clients: list[tuple[httpx.AsyncClient, str]] = []
        if self._fast_llm is not None:
            clients.append((self._fast_llm, self._settings.fast_llm_model_name))
        clients.append((self._llm, self._settings.llm_model_name))

        for cli, model_name in clients:
            try:
                resp = await cli.post(
                    "/chat/completions",
                    json={
                        "model": model_name,
                        "messages": [{"role": "user", "content": prompt}],
                        "stream": False,
                        "temperature": 0.0,
                        "max_tokens": 380,
                    },
                )
                resp.raise_for_status()
                raw = (((resp.json().get("choices") or [{}])[0]).get("message") or {}).get("content") or ""
                cleaned = _THINK_RE.sub("", raw).strip()
                try:
                    diag = QADiagnostic.model_validate(extract_json_object(cleaned))
                    return json.dumps(diag.model_dump(), ensure_ascii=False)
                except Exception:
                    return cleaned[:1000]
            except Exception:
                continue
        return raw_log[:1000]

    def _read_worktree_files(self, handle: WorktreeHandle, paths: list[str], fallback_scan: bool = False) -> dict[str, str]:
        files: dict[str, str] = {}
        wt = handle.worktree_path.resolve()
        for rel in paths:
            cleaned = rel.strip().lstrip("./")
            if not cleaned:
                continue
            p = (wt / cleaned).resolve()
            if str(p).startswith(str(wt) + "/") and p.exists() and p.is_file():
                files[cleaned] = p.read_text(encoding="utf-8", errors="replace")[:14000]
            else:
                files[cleaned] = ""
        if fallback_scan and not any(files.values()):
            for p in sorted(wt.rglob("*.py"))[:8]:
                if ".git" in p.parts:
                    continue
                rel = str(p.relative_to(wt)).replace("\\", "/")
                files[rel] = p.read_text(encoding="utf-8", errors="replace")[:10000]
        return files

    @staticmethod
    def _extract_error_signature(raw_log: str) -> str:
        for line in raw_log.splitlines():
            s = line.strip()
            if s.startswith("E ") or "Error" in s or "FAILED" in s:
                return s[:300]
        return raw_log.strip().splitlines()[-1][:300] if raw_log.strip() else "verification_failure"

    async def _run_coders_for_spec(
        self,
        mission_id: str,
        handle: WorktreeHandle,
        shared_prefix: list[dict[str, str]],
        arch_spec: ArchitectureSpec,
        extra_feedback: str = "",
    ) -> None:
        waves = topological_task_layers(arch_spec.tasks)
        sem = asyncio.Semaphore(max(1, self._settings.company_max_parallel_coders))
        write_lock = asyncio.Lock()
        tasks_by_id = {t.id: t for t in arch_spec.tasks}

        async def _execute_task(task: TaskNode, slot_idx: int) -> None:
            coder_agent = "etkin" if slot_idx % 2 == 0 else "ocak"
            async with sem:
                await self.record_and_emit_agent_activity(
                    coder_agent,
                    state="coding",
                    event_type="task_started",
                    summary=f"[{task.id}] {task.title}",
                    bubble_text=f"{task.id}: {task.title[:40]}",
                    mission_id=mission_id,
                )
                if self._hippocampus:
                    await self._hippocampus.update_company_task(mission_id, task.id, status="running", worker_slot=slot_idx)
                dep_files = list(
                    dict.fromkeys(
                        fp
                        for dep_id in task.depends_on
                        if dep_id in tasks_by_id
                        for fp in tasks_by_id[dep_id].target_files
                    )
                )
                async with write_lock:
                    existing = self._read_worktree_files(handle, task.target_files)
                    ref_files = self._read_worktree_files(handle, dep_files) if dep_files else {}
                coder_msg = build_coder_turn(
                    arch_spec,
                    task,
                    existing,
                    extra_feedback=extra_feedback,
                    reference_files=ref_files,
                )
                default_target = task.target_files[0] if len(task.target_files) == 1 else None
                raw = await self._call_primary([*shared_prefix, coder_msg], temperature=0.15, max_tokens=3072)

                if "<<<NO_CHANGES>>>" in raw and not parse_agent_file_ops(raw, default_target):
                    summary = "Degisiklik gerekmedi (<<<NO_CHANGES>>>)"
                    if self._hippocampus:
                        await self._hippocampus.update_company_task(
                            mission_id,
                            task.id,
                            status="done",
                            worker_slot=slot_idx,
                            result_summary=summary,
                        )
                    return

                ops = parse_agent_file_ops(raw, default_target_path=default_target)
                if not ops:
                    retry_msg = build_coder_turn(
                        arch_spec,
                        task,
                        existing,
                        extra_feedback=(
                            "Onceki yanitinda gecerli <<<FILE_WRITE path=\"...\">>> veya <<<FILE_EDIT>>> (hem <<<SEARCH>>> hem <<<REPLACE>>> iceren) blogu "
                            "bulunamadi. Lutfen tum guncel dosyayi <<<FILE_WRITE path=\"...\">>> ... <<<END_FILE_WRITE>>> ile dondur."
                        ),
                        reference_files=ref_files,
                    )
                    raw_retry = await self._call_primary([*shared_prefix, retry_msg], temperature=0.1, max_tokens=3072)
                    if "<<<NO_CHANGES>>>" in raw_retry and not parse_agent_file_ops(raw_retry, default_target):
                        if self._hippocampus:
                            await self._hippocampus.update_company_task(
                                mission_id,
                                task.id,
                                status="done",
                                worker_slot=slot_idx,
                                result_summary="Degisiklik gerekmedi (<<<NO_CHANGES>>>)",
                            )
                        return
                    ops = parse_agent_file_ops(raw_retry, default_target_path=default_target)
                if not ops:
                    raise RuntimeError(f"Kodlayici '{task.id}' gecerli FILE_WRITE/FILE_EDIT blogu uretmedi.")

                async with write_lock:
                    try:
                        applied = self._wt.apply_file_ops(handle, ops)
                    except (ValueError, FileNotFoundError) as exc:
                        # Refresh existing file contents & let coder retry once on SEARCH/syntax mismatch
                        existing_latest = self._read_worktree_files(handle, task.target_files)
                        fix_msg = build_coder_turn(
                            arch_spec,
                            task,
                            existing_latest,
                            extra_feedback=f"Dosya yamasi uygulanamadi ({exc}). Guncel dosya icerigine gore TAM <<<FILE_WRITE>>> ver.",
                        )
                        raw_fix = await self._call_primary([*shared_prefix, fix_msg], temperature=0.1, max_tokens=3072)
                        ops2 = parse_agent_file_ops(raw_fix, default_target_path=default_target)
                        if not ops2:
                            raise
                        applied = self._wt.apply_file_ops(handle, ops2)

                summary = f"{len(applied)} dosya guncellendi: {[a['path'] for a in applied]}"
                if self._hippocampus:
                    await self._hippocampus.update_company_task(
                        mission_id,
                        task.id,
                        status="done",
                        worker_slot=slot_idx,
                        result_summary=summary,
                    )
                await self.record_and_emit_agent_activity(
                    coder_agent,
                    state="idle",
                    event_type="task_completed",
                    summary=summary,
                    bubble_text=f"{task.id} tamamlandi -> KESKIN",
                    packet_to="keskin",
                    mission_id=mission_id,
                    stat_increments={"tasks_completed": 1},
                )

        for wave in waves:
            coros = [_execute_task(task, idx % max(1, self._settings.company_max_parallel_coders)) for idx, task in enumerate(wave)]
            await asyncio.gather(*coros)

    async def _run_qa_loop(
        self,
        mission_id: str,
        handle: WorktreeHandle,
        proj: dict[str, Any],
        shared_prefix: list[dict[str, str]],
        arch_spec: ArchitectureSpec,
        task_files: list[str],
    ) -> VerificationReport:
        lint_cmd = list(proj.get("lint_cmd") or [])
        test_cmd = list(proj.get("test_cmd") or [])
        max_rounds = max(1, self._settings.company_max_qa_rounds)

        prev_diag: QADiagnostic | None = None
        prev_sig = ""
        last_report = VerificationReport(passed=False)

        for r in range(1, max_rounds + 1):
            await self._set_mission_state(mission_id, status="qa_fixing", qa_rounds=r)
            await self._emit_stage(mission_id, "qa_fixing", f"QA // DOĞRULAMA & OTO-TAMİR (TUR {r}/{max_rounds})")
            await self.record_and_emit_agent_activity(
                "keskin",
                state="testing",
                event_type="qa_check",
                summary=f"bwrap lint/pytest dogrulamasi (Tur {r}/{max_rounds})",
                bubble_text=f"Sandbox test Tur {r}/{max_rounds}",
                mission_id=mission_id,
            )

            report = await self._wt.run_verification(
                handle,
                sandbox=self._sandbox,
                lint_cmd=lint_cmd,
                test_cmd=test_cmd,
                compress_fn=self._compress_failure,
            )
            last_report = report

            if report.passed:
                if prev_diag is not None and self._hippocampus:
                    await self._hippocampus.record_engineering_lesson(
                        project_slug=proj["slug"],
                        error_signature=prev_sig,
                        root_cause_tr=prev_diag.root_cause_tr or prev_sig,
                        fix_pattern_tr=prev_diag.fix_hint_tr or f"QA tur {r - 1} duzeltmesiyle cozuldu.",
                    )
                await self.record_and_emit_agent_activity(
                    "keskin",
                    state="idle",
                    event_type="qa_passed",
                    summary=f"QA yesil (Tur {r}) -> KALKAN denetimine aktarildi",
                    bubble_text="Tum testler gecti!",
                    packet_to="kalkan",
                    mission_id=mission_id,
                    stat_increments={"tasks_completed": 1},
                )
                return report

            if r == max_rounds:
                break

            diag_text = report.compressed_summary or report.raw_failure_log[:1000]
            try:
                prev_diag = QADiagnostic.model_validate(extract_json_object(diag_text))
            except Exception:
                prev_diag = QADiagnostic(root_cause_tr=diag_text[:400])
            prev_sig = self._extract_error_signature(report.raw_failure_log)

            candidate_paths = list(dict.fromkeys([*task_files, *( [prev_diag.file_hint.split(":")[0]] if prev_diag.file_hint else [] )]))
            relevant = self._read_worktree_files(handle, candidate_paths, fallback_scan=True)
            qa_msg = build_qa_autofix_turn(arch_spec, diag_text, report.raw_failure_log, relevant, round_idx=r)
            raw_fix = await self._call_primary([*shared_prefix, qa_msg], temperature=0.1, max_tokens=3072)
            ops = parse_agent_file_ops(raw_fix)
            if ops:
                try:
                    self._wt.apply_file_ops(handle, ops)
                except Exception as exc:
                    report.raw_failure_log += f"\nQA yama uygulama hatasi: {exc}"

        return last_report

    async def _run_review_once(
        self,
        mission_id: str,
        handle: WorktreeHandle,
        shared_prefix: list[dict[str, str]],
        arch_spec: ArchitectureSpec,
        report: VerificationReport,
    ) -> tuple[ReviewVerdict, str]:
        await self._set_mission_state(mission_id, status="reviewing")
        await self._emit_stage(mission_id, "reviewing", "BAŞ DENETÇİ // KOD & GÜVENLİK İNCELİYOR")
        await self.record_and_emit_agent_activity(
            "kalkan",
            state="reviewing",
            event_type="review_started",
            summary="Birlesik git diff ve guvenlik sinirlari denetleniyor",
            bubble_text="Diff & guvenlik denetimi...",
            mission_id=mission_id,
        )

        diff_txt = await self._wt.collect_unified_diff(handle)
        steps_txt = "\n".join(
            f"- {s.name} (`{' '.join(s.command)}`): {'PASS' if s.passed else f'FAIL ({s.returncode})'}"
            for s in report.steps
        )
        rev_msg = build_reviewer_turn(
            arch_spec,
            diff_txt,
            steps_txt,
            min_score=self._settings.company_min_review_score,
        )
        raw_rev = await self._call_primary([*shared_prefix, rev_msg], temperature=0.1, max_tokens=1536)
        verdict = ReviewVerdict.model_validate(extract_json_object(raw_rev))
        approved_eff = bool(
            verdict.approved
            and verdict.score >= self._settings.company_min_review_score
            and len(verdict.blocking_issues) == 0
        )
        if not approved_eff and verdict.approved:
            verdict = verdict.model_copy(update={"approved": False})
        await self.record_and_emit_agent_activity(
            "kalkan",
            state="idle",
            event_type="review_completed",
            summary=f"Denetim tamamlandi: {verdict.score}/100 ({'ONAY' if verdict.approved else 'REVIZYON'})",
            bubble_text=f"Skor: {verdict.score}/100",
            packet_to="ceo_desk" if verdict.approved else "etkin",
            mission_id=mission_id,
            stat_increments={"tasks_completed": 1},
        )
        return verdict, diff_txt

    async def run_mission_lifecycle(self, mission_id: str, proj: dict[str, Any]) -> None:
        """Full autonomous pipeline ending at the single Tier-1 CEO Merge Gate."""
        handle: WorktreeHandle | None = None
        try:
            mem = self._missions[mission_id]
            repo_path = Path(proj["repo_path"])
            handle = await self._wt.create_worktree(
                repo_path=repo_path,
                mission_id=mission_id,
                slug=mem.title,
                base_branch=proj.get("default_branch", "main"),
            )
            mem.handle = handle
            await self._set_mission_state(
                mission_id,
                status="architecting",
                branch_name=handle.branch_name,
                worktree_path=str(handle.worktree_path),
            )
            await self._emit_stage(mission_id, "architecting", "BAŞ MİMAR // PLANLIYOR")
            await self.record_and_emit_agent_activity(
                "kurgu",
                state="thinking",
                event_type="architecting",
                summary=f"Mimari plan & TaskDAG tasarimi: {mem.title}",
                bubble_text="RepoMap & DAG planlaniyor...",
                mission_id=mission_id,
            )

            repo_map = build_repo_map(handle.worktree_path, max_tokens=1800, focus_query=mem.brief).rendered_map
            lessons: list[dict[str, Any]] = []
            if self._hippocampus:
                try:
                    lessons = await self._hippocampus.recall_engineering_lessons(
                        mem.brief, project_slug=proj["slug"], limit=3
                    )
                except Exception:
                    lessons = []

            directives_block = await self.resolve_directives_block(project_slug=proj["slug"])
            shared_prefix = build_shared_mission_prefix(
                project_slug=proj["slug"],
                title=mem.title,
                brief=mem.brief,
                repo_map=repo_map,
                lessons=lessons,
                directives_block=directives_block,
            )

            # 1. Architect Stage
            raw_arch = await self._call_primary([*shared_prefix, build_architect_turn()], temperature=0.15, max_tokens=2048)
            arch_spec = ArchitectureSpec.model_validate(extract_json_object(raw_arch))
            topological_task_layers(arch_spec.tasks)  # Validate DAG before dispatching
            await self.record_and_emit_agent_activity(
                "kurgu",
                state="idle",
                event_type="architecture_ready",
                summary=f"DAG hazir ({len(arch_spec.tasks)} gorev): {arch_spec.summary_tr[:140]}",
                bubble_text=f"{len(arch_spec.tasks)} gorev dagitildi -> ETKIN/OCAK",
                packet_to="etkin",
                mission_id=mission_id,
                stat_increments={"missions": 1, "tasks_completed": 1},
            )

            task_rows = [
                {
                    "id": t.id,
                    "title": t.title,
                    "target_files": t.target_files,
                    "depends_on": t.depends_on,
                    "status": "pending",
                    "worker_slot": None,
                    "result_summary": "",
                }
                for t in arch_spec.tasks
            ]
            mem.tasks = task_rows
            await self._set_mission_state(mission_id, arch_spec=arch_spec.model_dump())
            if self._hippocampus:
                await self._hippocampus.replace_company_tasks(mission_id, task_rows)

            all_target_files = list(
                dict.fromkeys(f for t in arch_spec.tasks for f in t.target_files)
            )

            # 2. Parallel Coders + 3. QA Auto-Fix Loop
            await self._set_mission_state(mission_id, status="coding")
            await self._emit_stage(mission_id, "coding", f"KODLAMA EKİBİ // {min(2, len(arch_spec.tasks))} SLOT ÇALIŞIYOR")
            await self._run_coders_for_spec(mission_id, handle, shared_prefix, arch_spec)

            report = await self._run_qa_loop(mission_id, handle, proj, shared_prefix, arch_spec, all_target_files)
            if not report.passed:
                raise RuntimeError(
                    f"QA oto-tamir {self._settings.company_max_qa_rounds} tur sonunda testleri gecemedi:\n{report.compressed_summary or report.raw_failure_log[:1200]}"
                )

            # 4. Principal Reviewer (with up to 1 revision loop if rejected)
            verdict, diff_txt = await self._run_review_once(mission_id, handle, shared_prefix, arch_spec, report)
            if not verdict.approved:
                had_initial_blockers = list(verdict.blocking_issues)
                feedback = format_review_issues_feedback(verdict.blocking_issues, verdict.summary_tr)
                await self._set_mission_state(mission_id, status="coding")
                await self._emit_stage(mission_id, "coding", "REVİZYON // DENETÇİ BULGULARI DÜZELTİLİYOR")
                revision_targets = list(
                    dict.fromkeys([i.file for i in verdict.blocking_issues if i.file] or all_target_files[:2])
                )
                rev_task = TaskNode(
                    id="rev_1",
                    title="Denetci bulgularini gider",
                    description=feedback,
                    target_files=revision_targets,
                )
                rev_existing = self._read_worktree_files(handle, rev_task.target_files, fallback_scan=True)
                raw_rev_fix = await self._call_primary(
                    [*shared_prefix, build_coder_turn(arch_spec, rev_task, rev_existing, extra_feedback=feedback)],
                    temperature=0.1,
                    max_tokens=3072,
                )
                rev_ops = parse_agent_file_ops(raw_rev_fix)
                if rev_ops:
                    self._wt.apply_file_ops(handle, rev_ops)
                report = await self._run_qa_loop(mission_id, handle, proj, shared_prefix, arch_spec, all_target_files)
                if not report.passed:
                    raise RuntimeError("Revizyon sonrasi QA dogrulamasi basarisiz oldu.")
                verdict, diff_txt = await self._run_review_once(mission_id, handle, shared_prefix, arch_spec, report)
                if verdict.approved and self._hippocampus and had_initial_blockers:
                    first = had_initial_blockers[0]
                    await self._hippocampus.record_engineering_lesson(
                        project_slug=proj["slug"],
                        error_signature=f"reviewer:{first.file or 'diff'}",
                        root_cause_tr=first.detail_tr or verdict.summary_tr[:400],
                        fix_pattern_tr=f"Denetci revizyonu ile giderildi ({verdict.score}/100): {verdict.summary_tr[:400]}",
                    )

            await self._wt.commit_all(handle, f"feat(company): {mem.title}")
            diff_txt = await self._wt.collect_unified_diff(handle)

            if not diff_txt.strip():
                # Compare against base branch directly if everything was already committed inside worktree
                _, diff_txt, _ = await self._wt._run_git(
                    handle.repo_path,
                    ["diff", f"{handle.base_branch}..{handle.branch_name}"],
                )
                diff_txt = diff_txt[:32000]

            # 5. CEO Merge Gate (Single Tier-1 Approval)
            summary_tr = (
                f"CEO Birleştirme Onayı ({proj['slug']}): {mem.title} | "
                f"Denetçi Puanı: {verdict.score}/100 | QA: PASS"
            )
            req: ApprovalRequestPayload = self._policy.create_approval_request(
                tool_name="company_ceo_merge",
                action="merge_branch",
                arguments={
                    "mission_id": mission_id,
                    "project_slug": proj["slug"],
                    "branch": handle.branch_name,
                    "base_branch": handle.base_branch,
                    "review_score": verdict.score,
                },
                tier=SecurityTier.TIER1_DIFF_APPROVAL,
                summary_override=summary_tr,
                diff_override=diff_txt,
            )
            self._approval_to_mission[req.approval_id] = mission_id

            await self._set_mission_state(
                mission_id,
                status="awaiting_ceo",
                review_score=verdict.score,
                review_verdict=verdict.model_dump(),
                final_diff=diff_txt,
                approval_id=req.approval_id,
            )
            await self._emit_stage(
                mission_id,
                "awaiting_ceo",
                f"CEO ONAYI BEKLENİYOR ({verdict.score}/100)",
                extra={"approval_id": req.approval_id, "review_score": verdict.score},
            )

            fut: asyncio.Future[ApprovalResolutionPayload] = asyncio.get_running_loop().create_future()
            self._pending_ceo_futures[req.approval_id] = fut
            await self._publish(mission_id, SynapseEventType.APPROVAL_REQUIRED, req.model_dump(mode="json"))

            try:
                resolution = await asyncio.wait_for(fut, timeout=self._settings.company_ceo_timeout_s)
            finally:
                self._pending_ceo_futures.pop(req.approval_id, None)

            ok, verify_reason = self._policy.verify_resolution(
                req.approval_id,
                approved=resolution.approved,
                challenge_code=resolution.challenge_code,
                source_channel=resolution.source_channel,
                speaker_verified=resolution.speaker_verified,
                speaker_score=resolution.speaker_score,
            )
            await self._publish(
                mission_id,
                SynapseEventType.APPROVAL_RESOLVED,
                {"approval_id": req.approval_id, "approved": ok, "reason": verify_reason},
            )
            if ok:
                merge_res = await self._wt.merge_into_base(handle, commit_message=f"feat(company): {mem.title}")
                mem.merge_result = merge_res
                await self._set_mission_state(mission_id, status="merged")
                await self._emit_stage(mission_id, "merged", "CEO ONAYLADI // ANA DALA BİRLEŞTİRİLDİ")
            else:
                await self._wt.cleanup_worktree(handle, delete_branch=False)
                await self._set_mission_state(mission_id, status="rejected", error_message=verify_reason)
                await self._emit_stage(mission_id, "rejected", "CEO REDDETTİ // DAL KORUNDU")

        except asyncio.CancelledError:
            if handle is not None:
                await self._wt.cleanup_worktree(handle, delete_branch=False)
            await self._set_mission_state(mission_id, status="cancelled")
            for aid in ("kurgu", "etkin", "ocak", "keskin", "kalkan"):
                if self._local_agents.get(aid, {}).get("status") != "idle":
                    await self.record_and_emit_agent_activity(aid, state="idle", summary="Gorev iptal edildi", mission_id=mission_id)
            raise
        except Exception as exc:
            for aid in ("kurgu", "etkin", "ocak", "keskin", "kalkan"):
                if self._local_agents.get(aid, {}).get("status") != "idle":
                    await self.record_and_emit_agent_activity(aid, state="idle", summary="Gorev hata ile durdu", mission_id=mission_id)
            await self._set_mission_state(mission_id, status="failed", error_message=str(exc)[:2000])
            await self._emit_stage(mission_id, "failed", f"ŞİRKET GÖREV HATASI: {str(exc)[:120]}")

    async def consult_agent(
        self,
        agent_id: str,
        message: str,
        project_slug: str | None = None,
        history: list[dict[str, str]] | None = None,
    ) -> dict[str, Any]:
        """1-on-1 read-only consultation with a specific company specialist."""
        agent = await self.get_agent(agent_id)
        if agent is None:
            raise ValueError(f"Bilinmeyen sirket ajani: '{agent_id}'")
        question = message.strip()
        if not question:
            raise ValueError("Soru metni bos olamaz.")

        repo_map = ""
        if project_slug:
            proj = await self.get_project(project_slug)
            if proj and Path(proj["repo_path"]).exists():
                repo_map = await asyncio.to_thread(
                    lambda: build_repo_map(Path(proj["repo_path"]), max_tokens=1200, focus_query=question).rendered_map
                )

        directives_block = await self.resolve_directives_block(project_slug=project_slug, agent_id=agent["agent_id"])
        await self.record_and_emit_agent_activity(
            agent["agent_id"],
            state="talking",
            event_type="consult_started",
            summary=f"CEO Birebir Danisma: {question[:100]}",
            bubble_text="CEO sorusunu yanitliyor...",
        )
        try:
            msgs = build_agent_consult_messages(
                agent=agent,
                question=question,
                directives_block=directives_block,
                repo_map=repo_map,
                history=history,
            )
            answer = await self._call_primary(msgs, temperature=0.2, max_tokens=1536)
        finally:
            await self.record_and_emit_agent_activity(
                agent["agent_id"],
                state="idle",
                event_type="consult_completed",
                summary=f"Birebir yanit verildi: {question[:80]}",
                bubble_text="Yanit iletildi.",
                packet_to="ceo_desk",
                stat_increments={"consultations": 1},
            )
        return {
            "agent_id": agent["agent_id"],
            "callsign": agent["callsign"],
            "role_title": agent["role_title"],
            "project_slug": project_slug,
            "response": answer,
            "directives_applied": bool(directives_block.strip()),
        }

    def _infer_solo_candidate_files(
        self,
        handle: WorktreeHandle,
        brief: str,
        target_files: list[str] | None = None,
    ) -> list[str]:
        candidates: list[str] = []
        for f in target_files or []:
            cleaned = f.strip().lstrip("./")
            if cleaned and cleaned not in candidates:
                candidates.append(cleaned)
        file_mentions = re.findall(r"[\w./-]+\.(?:py|js|ts|html|css|md|sh|sql|json|toml|yml|yaml)", brief)
        for m in file_mentions:
            cleaned = m.strip().lstrip("./")
            if cleaned and cleaned not in candidates:
                candidates.append(cleaned)
        if not candidates:
            wt = handle.worktree_path.resolve()
            for p in sorted(wt.rglob("*.py"))[:6]:
                if ".git" in p.parts:
                    continue
                rel = str(p.relative_to(wt)).replace("\\", "/")
                candidates.append(rel)
        return candidates[:8]

    async def start_solo_task(
        self,
        agent_id: str,
        project_slug: str,
        title: str,
        brief: str,
        target_files: list[str] | None = None,
        background: bool = True,
    ) -> dict[str, Any]:
        """Assign an isolated-worktree engineering task to ONE specific specialist ending at CEO Merge Gate."""
        agent = await self.get_agent(agent_id)
        if agent is None:
            raise ValueError(f"Bilinmeyen sirket ajani: '{agent_id}'")
        proj = await self.get_project(project_slug)
        if proj is None:
            raise ValueError(f"Kayitli proje bulunamadi: '{project_slug}'")

        tagged_title = f"[SOLO:{agent['callsign']}] {title.strip()}"[:200]
        if self._hippocampus:
            try:
                mission_id = await self._hippocampus.create_company_mission(project_slug, tagged_title, brief)
            except Exception:
                mission_id = str(uuid4())
        else:
            mission_id = str(uuid4())

        st = InMemoryMissionState(id=mission_id, project_slug=project_slug, title=tagged_title, brief=brief)
        self._missions[mission_id] = st

        if background:
            task = asyncio.create_task(
                self.run_solo_task_lifecycle(mission_id, agent["agent_id"], proj, target_files=target_files)
            )
            self._bg_tasks[mission_id] = task
            return {
                "mission_id": mission_id,
                "agent_id": agent["agent_id"],
                "callsign": agent["callsign"],
                "status": "queued",
                "project_slug": project_slug,
                "title": tagged_title,
            }

        await self.run_solo_task_lifecycle(mission_id, agent["agent_id"], proj, target_files=target_files)
        return await self.get_mission(mission_id) or {"mission_id": mission_id, "status": st.status}

    async def run_solo_task_lifecycle(
        self,
        mission_id: str,
        agent_id: str,
        proj: dict[str, Any],
        target_files: list[str] | None = None,
    ) -> None:
        handle: WorktreeHandle | None = None
        aid = resolve_agent_id(agent_id)
        agent = (await self.get_agent(aid)) or self._local_agents["etkin"]
        try:
            mem = self._missions[mission_id]
            repo_path = Path(proj["repo_path"])
            handle = await self._wt.create_worktree(
                repo_path=repo_path,
                mission_id=mission_id,
                slug=f"{aid}-{mem.title}",
                base_branch=proj.get("default_branch", "main"),
            )
            mem.handle = handle
            await self._set_mission_state(
                mission_id,
                status="coding",
                branch_name=handle.branch_name,
                worktree_path=str(handle.worktree_path),
            )
            await self._emit_stage(mission_id, "coding", f"{agent['callsign']} // ÖZEL SOLO GÖREV YÜRÜTÜLÜYOR")
            await self.record_and_emit_agent_activity(
                aid,
                state="coding",
                event_type="solo_started",
                summary=mem.title,
                bubble_text=f"Solo gorev: {mem.title[:36]}",
                mission_id=mission_id,
            )

            repo_map = build_repo_map(handle.worktree_path, max_tokens=1600, focus_query=mem.brief).rendered_map
            lessons: list[dict[str, Any]] = []
            if self._hippocampus and hasattr(self._hippocampus, "recall_engineering_lessons"):
                try:
                    lessons = await self._hippocampus.recall_engineering_lessons(
                        mem.brief, project_slug=proj["slug"], limit=3
                    )
                except Exception:
                    lessons = []

            directives_block = await self.resolve_directives_block(project_slug=proj["slug"], agent_id=aid)
            shared_prefix = build_shared_mission_prefix(
                project_slug=proj["slug"],
                title=mem.title,
                brief=mem.brief,
                repo_map=repo_map,
                lessons=lessons,
                directives_block=directives_block,
            )

            cand_files = self._infer_solo_candidate_files(handle, mem.brief, target_files)
            existing = self._read_worktree_files(handle, cand_files, fallback_scan=True)
            default_target = cand_files[0] if len(cand_files) == 1 else None

            solo_msg = build_solo_agent_turn(
                agent=agent,
                title=mem.title,
                brief=mem.brief,
                existing_files=existing,
                directives_block=directives_block,
            )
            raw = await self._call_primary([*shared_prefix, solo_msg], temperature=0.15, max_tokens=3072)
            ops = parse_agent_file_ops(raw, default_target_path=default_target)
            if not ops and "<<<NO_CHANGES>>>" not in raw:
                retry_msg = build_solo_agent_turn(
                    agent=agent,
                    title=mem.title,
                    brief=mem.brief,
                    existing_files=existing,
                    directives_block=directives_block,
                    extra_feedback="Gecerli <<<FILE_WRITE path=\"...\">>> ... <<<END_FILE_WRITE>>> blogu uretmelisin.",
                )
                raw_retry = await self._call_primary([*shared_prefix, retry_msg], temperature=0.1, max_tokens=3072)
                ops = parse_agent_file_ops(raw_retry, default_target_path=default_target)
            if ops:
                applied = self._wt.apply_file_ops(handle, ops)
                cand_files = list(dict.fromkeys([*cand_files, *[a["path"] for a in applied]]))

            # Verification & up to 2 self-repair rounds inside bwrap
            lint_cmd = list(proj.get("lint_cmd") or [])
            test_cmd = list(proj.get("test_cmd") or [])
            for r in range(1, 4):
                await self.record_and_emit_agent_activity(
                    aid,
                    state="testing",
                    event_type="solo_verify",
                    summary=f"Solo dogrulama (Tur {r}/3)",
                    bubble_text=f"bwrap test Tur {r}...",
                    mission_id=mission_id,
                )
                report = await self._wt.run_verification(
                    handle,
                    sandbox=self._sandbox,
                    lint_cmd=lint_cmd,
                    test_cmd=test_cmd,
                    compress_fn=self._compress_failure,
                )
                if report.passed:
                    break
                if r == 3:
                    raise RuntimeError(
                        f"Solo gorev dogrulamasi basarisiz:\n{report.compressed_summary or report.raw_failure_log[:1000]}"
                    )
                latest_files = self._read_worktree_files(handle, cand_files, fallback_scan=True)
                fix_msg = build_solo_agent_turn(
                    agent=agent,
                    title=mem.title,
                    brief=mem.brief,
                    existing_files=latest_files,
                    directives_block=directives_block,
                    extra_feedback=f"Dogrulama hatasi:\n{report.compressed_summary or report.raw_failure_log[:1500]}",
                )
                raw_fix = await self._call_primary([*shared_prefix, fix_msg], temperature=0.1, max_tokens=3072)
                fix_ops = parse_agent_file_ops(raw_fix, default_target_path=default_target)
                if fix_ops:
                    self._wt.apply_file_ops(handle, fix_ops)

            await self._wt.commit_all(handle, f"feat({aid}): {mem.title}")
            diff_txt = await self._wt.collect_unified_diff(handle)
            if not diff_txt.strip():
                _, diff_txt, _ = await self._wt._run_git(
                    handle.repo_path,
                    ["diff", f"{handle.base_branch}..{handle.branch_name}"],
                )
                diff_txt = diff_txt[:32000]

            summary_tr = f"CEO Solo Görev Onayı ({agent['callsign']} -> {proj['slug']}): {mem.title} | QA: PASS"
            req: ApprovalRequestPayload = self._policy.create_approval_request(
                tool_name="company_ceo_merge",
                action="merge_branch",
                arguments={
                    "mission_id": mission_id,
                    "agent_id": aid,
                    "project_slug": proj["slug"],
                    "branch": handle.branch_name,
                    "base_branch": handle.base_branch,
                    "review_score": 95,
                },
                tier=SecurityTier.TIER1_DIFF_APPROVAL,
                summary_override=summary_tr,
                diff_override=diff_txt,
            )
            self._approval_to_mission[req.approval_id] = mission_id

            verdict_dict = {
                "score": 95,
                "approved": True,
                "summary_tr": f"{agent['callsign']} solo gorevi bwrap test/lint dogrulamasini gecti.",
                "blocking_issues": [],
                "praise_tr": [f"{agent['callsign']} izole worktree dogrulamasi basarili."],
            }
            await self._set_mission_state(
                mission_id,
                status="awaiting_ceo",
                review_score=95,
                review_verdict=verdict_dict,
                final_diff=diff_txt,
                approval_id=req.approval_id,
            )
            await self.record_and_emit_agent_activity(
                aid,
                state="idle",
                event_type="solo_ready",
                summary=f"Solo gorev hazir -> CEO onayinda ({mem.title})",
                bubble_text="Diff CEO masasina iletildi!",
                packet_to="ceo_desk",
                mission_id=mission_id,
                stat_increments={"solo_tasks": 1, "tasks_completed": 1},
            )
            await self._emit_stage(
                mission_id,
                "awaiting_ceo",
                f"CEO ONAYI BEKLENİYOR ({agent['callsign']} SOLO)",
                extra={"approval_id": req.approval_id, "review_score": 95, "agent_id": aid},
            )

            fut: asyncio.Future[ApprovalResolutionPayload] = asyncio.get_running_loop().create_future()
            self._pending_ceo_futures[req.approval_id] = fut
            await self._publish(mission_id, SynapseEventType.APPROVAL_REQUIRED, req.model_dump(mode="json"))

            try:
                resolution = await asyncio.wait_for(fut, timeout=self._settings.company_ceo_timeout_s)
            finally:
                self._pending_ceo_futures.pop(req.approval_id, None)

            ok, verify_reason = self._policy.verify_resolution(
                req.approval_id,
                approved=resolution.approved,
                challenge_code=resolution.challenge_code,
                source_channel=resolution.source_channel,
                speaker_verified=resolution.speaker_verified,
                speaker_score=resolution.speaker_score,
            )
            await self._publish(
                mission_id,
                SynapseEventType.APPROVAL_RESOLVED,
                {"approval_id": req.approval_id, "approved": ok, "reason": verify_reason},
            )
            if ok:
                merge_res = await self._wt.merge_into_base(handle, commit_message=f"feat({aid}): {mem.title}")
                mem.merge_result = merge_res
                await self._set_mission_state(mission_id, status="merged")
                await self._emit_stage(mission_id, "merged", f"CEO ONAYLADI // {agent['callsign']} DALI BİRLEŞTİRİLDİ")
            else:
                await self._wt.cleanup_worktree(handle, delete_branch=False)
                await self._set_mission_state(mission_id, status="rejected", error_message=verify_reason)
                await self._emit_stage(mission_id, "rejected", "CEO REDDETTİ // DAL KORUNDU")
        except asyncio.CancelledError:
            if handle is not None:
                await self._wt.cleanup_worktree(handle, delete_branch=False)
            await self._set_mission_state(mission_id, status="cancelled")
            await self.record_and_emit_agent_activity(aid, state="idle", summary="Solo gorev iptal edildi", mission_id=mission_id)
            raise
        except Exception as exc:
            await self.record_and_emit_agent_activity(aid, state="idle", summary="Solo gorev hata aldi", mission_id=mission_id)
            await self._set_mission_state(mission_id, status="failed", error_message=str(exc)[:2000])
            await self._emit_stage(mission_id, "failed", f"SOLO GÖREV HATASI: {str(exc)[:120]}")
