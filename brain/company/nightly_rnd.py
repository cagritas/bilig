"""Autonomous Nightly R&D Engine (Phase 6): thermal/idle guarded self-improvement & morning CEO candidates."""

from __future__ import annotations

import ast
import os
import re
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

import httpx

from brain.api.protocol import SynapseEnvelope, SynapseEventType
from brain.company.code_intel import build_repo_map
from brain.company.orchestrator import CompanyOrchestrator
from brain.company.worktree_sandbox import VerificationReport, WorktreeHandle, WorktreeManager, parse_agent_file_ops
from brain.config import BrainSettings
from brain.core.proprioception import get_cached_telemetry
from brain.memory.hippocampus import Hippocampus
from brain.security.bwrap_sandbox import BwrapSandbox

EmitFn = Callable[[SynapseEnvelope], Awaitable[None]]

_SKIP_SCAN_DIRS = {".git", ".venv", "venv", "node_modules", "__pycache__", "build", "dist", ".pytest_cache", ".ruff_cache"}
_ACTIVE_MISSION_STATUSES = {"queued", "architecting", "coding", "qa_fixing", "reviewing"}
_THINK_RE = re.compile(r"<think>.*?</think>\s*", re.DOTALL)


def _is_test_file(rel_path: str) -> bool:
    p = Path(rel_path)
    name = p.name.lower()
    if "tests" in {part.lower() for part in p.parts}:
        return True
    return name.startswith("test_") or name.endswith("_test.py")


def scan_repository_gaps(repo_root: Path) -> list[dict[str, Any]]:
    """Inspect Python modules with AST to find public top-level functions/classes absent from test files."""
    root = repo_root.resolve()
    py_files: list[tuple[str, Path]] = []
    for cur_dir, dirs, files in os.walk(root):
        dirs[:] = [d for d in sorted(dirs) if d not in _SKIP_SCAN_DIRS and not d.startswith(".")]
        for fname in sorted(files):
            if not fname.endswith(".py"):
                continue
            full = Path(cur_dir) / fname
            rel = str(full.relative_to(root)).replace("\\", "/")
            py_files.append((rel, full))

    test_chunks: list[str] = []
    prod_files: list[tuple[str, Path]] = []
    for rel, full in py_files:
        if _is_test_file(rel):
            test_chunks.append(full.read_text(encoding="utf-8", errors="replace"))
        elif full.name != "__init__.py":
            prod_files.append((rel, full))

    test_corpus = "\n".join(test_chunks)
    gaps: list[dict[str, Any]] = []

    for rel, full in prod_files:
        src = full.read_text(encoding="utf-8", errors="replace")
        try:
            tree = ast.parse(src, filename=rel)
        except SyntaxError:
            continue

        public_syms = [
            node.name
            for node in tree.body
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
            and not node.name.startswith("_")
        ]
        if not public_syms:
            continue

        untested = [
            sym
            for sym in public_syms
            if not re.search(rf"\b{re.escape(sym)}\b", test_corpus)
        ]
        if untested:
            gaps.append(
                {
                    "rel_path": rel,
                    "untested_symbols": untested,
                    "line_count": len(src.splitlines()),
                }
            )

    gaps.sort(key=lambda g: (-len(g["untested_symbols"]), g["rel_path"]))
    return gaps


class NightlyRnDEngine:
    """Scans registered repositories while idle/cool and prototypes verified `jarvis/nightly-*` candidates."""

    def __init__(
        self,
        settings: BrainSettings,
        company: CompanyOrchestrator,
        sandbox: BwrapSandbox,
        hippocampus: Hippocampus | None = None,
        worktree_mgr: WorktreeManager | None = None,
        llm_client: httpx.AsyncClient | None = None,
        fast_llm_client: httpx.AsyncClient | None = None,
        emit: EmitFn | None = None,
        telemetry_fn: Callable[[], Awaitable[dict[str, Any]]] | None = None,
    ) -> None:
        self._settings = settings
        self._company = company
        self._sandbox = sandbox
        self._hippocampus = hippocampus
        self._wt = worktree_mgr or WorktreeManager(settings.company_worktrees_dir)
        self._emit_fn = emit
        self._telemetry_fn = telemetry_fn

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

        self._runs: dict[str, dict[str, Any]] = {}

    async def close(self) -> None:
        if self._owns_llm:
            await self._llm.aclose()
        if self._owns_fast and self._fast_llm is not None:
            await self._fast_llm.aclose()

    async def _publish_stage(self, run_id: str, stage: str, label_tr: str) -> None:
        if self._emit_fn is None:
            return
        await self._emit_fn(
            SynapseEnvelope(
                session_id="global",
                turn_id=run_id[:10],
                event_type=SynapseEventType.COMPANY_STAGE,
                payload={"mission_id": run_id, "stage": stage, "label_tr": label_tr},
            )
        )

    async def _call_primary(self, prompt: str, *, temperature: float = 0.1, max_tokens: int = 2500) -> str:
        resp = await self._llm.post(
            "/chat/completions",
            json={
                "model": self._settings.llm_model_name,
                "messages": [
                    {
                        "role": "system",
                        "content": (
                            "You are ALTAN, the BILIG Nightly R&D Engineer running completely offline. "
                            "Respond cleanly with <<<FILE_WRITE path=\"...\">>> or <<<FILE_EDIT path=\"...\">>> blocks, "
                            "or <<<NO_CHANGES>>> if no reliable fix/test is appropriate."
                        ),
                    },
                    {"role": "user", "content": prompt},
                ],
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
        if self._fast_llm is None:
            return raw_log[:1000]
        try:
            resp = await self._fast_llm.post(
                "/chat/completions",
                json={
                    "model": self._settings.fast_llm_model_name,
                    "messages": [
                        {
                            "role": "user",
                            "content": f"Summarize this lint/pytest failure in <=5 lines with file & root cause:\n{raw_log[:6000]}",
                        }
                    ],
                    "stream": False,
                    "temperature": 0.0,
                    "max_tokens": 300,
                },
            )
            resp.raise_for_status()
            data = resp.json()
            raw = (((data.get("choices") or [{}])[0]).get("message") or {}).get("content") or ""
            return _THINK_RE.sub("", raw).strip() or raw_log[:1000]
        except Exception:
            return raw_log[:1000]

    async def can_run_idle_cycle(self, force: bool = False) -> tuple[bool, str]:
        """Verify zero active DevCompany missions and safe CPU thermal headroom."""
        if force:
            return True, "ok"

        missions = await self._company.list_missions(limit=10)
        if any(m.get("status") in _ACTIVE_MISSION_STATUSES for m in missions):
            return False, "Aktif DevCompany gorevi devam ediyor."

        tele = await (self._telemetry_fn() if self._telemetry_fn else get_cached_telemetry(self._settings.telemetry_interval_s))
        cpu_temp = tele.get("cpu_temp_c")
        if isinstance(cpu_temp, (int, float)) and cpu_temp > self._settings.nightly_max_cpu_temp_c:
            return False, f"CPU sicakligi ({cpu_temp}C) esigin ({self._settings.nightly_max_cpu_temp_c}C) uzerinde."
        return True, "ok"

    async def _create_run(
        self,
        *,
        project_slug: str | None,
        trigger_source: str,
        finding_kind: str,
        title: str,
        status: str = "running",
        friction_ids: list[int] | None = None,
    ) -> dict[str, Any]:
        now = datetime.now(UTC).isoformat()
        rid = str(uuid4())
        if self._hippocampus:
            try:
                rid = await self._hippocampus.create_nightly_run(
                    project_slug=project_slug,
                    trigger_source=trigger_source,
                    finding_kind=finding_kind,
                    title=title,
                    status=status,
                    friction_ids=friction_ids,
                )
            except Exception:
                pass
        entry = {
            "id": rid,
            "project_slug": project_slug,
            "trigger_source": trigger_source,
            "finding_kind": finding_kind,
            "title": title,
            "summary_tr": "",
            "branch_name": "",
            "diff_preview": "",
            "verification_passed": False,
            "status": status,
            "friction_ids": list(friction_ids or []),
            "diagnostics": {},
            "created_at": now,
            "updated_at": now,
        }
        self._runs[rid] = entry
        return entry

    async def _update_run(self, run_id: str, **fields: Any) -> dict[str, Any]:
        if run_id in self._runs:
            self._runs[run_id].update(fields)
            self._runs[run_id]["updated_at"] = datetime.now(UTC).isoformat()
        if self._hippocampus:
            try:
                await self._hippocampus.update_nightly_run(run_id, **fields)
            except Exception:
                pass
        return self._runs[run_id]

    async def _list_open_frictions(self) -> list[dict[str, Any]]:
        if self._hippocampus:
            try:
                return await self._hippocampus.list_unresolved_frictions(limit=15)
            except Exception:
                return []
        return []

    async def _list_lessons(self, slug: str) -> list[dict[str, Any]]:
        if self._hippocampus:
            try:
                return await self._hippocampus.list_engineering_lessons(project_slug=slug, limit=5)
            except Exception:
                return []
        return []

    async def _verify_project(self, handle: WorktreeHandle, proj: dict[str, Any]) -> VerificationReport:
        return await self._wt.run_verification(
            handle,
            sandbox=self._sandbox,
            lint_cmd=list(proj.get("lint_cmd") or []),
            test_cmd=list(proj.get("test_cmd") or []),
            compress_fn=self._compress_failure,
        )

    async def _process_project(
        self,
        proj: dict[str, Any],
        frictions: list[dict[str, Any]],
        trigger_source: str,
    ) -> dict[str, Any]:
        slug = proj["slug"]
        date_slug = datetime.now(UTC).strftime("%Y%m%d")
        run = await self._create_run(
            project_slug=slug,
            trigger_source=trigger_source,
            finding_kind="clean",
            title=f"Nightly scan: {slug}",
            status="running",
        )
        run_id = run["id"]
        handle: WorktreeHandle | None = None

        try:
            handle = await self._wt.create_worktree(
                repo_path=Path(proj["repo_path"]),
                mission_id=run_id,
                slug=date_slug,
                base_branch=proj.get("default_branch", "main"),
                branch_prefix="jarvis/nightly",
            )
            await self._publish_stage(run_id, "nightly_scan", f"GECE AR-GE // {slug} TARANIYOR")

            baseline = await self._verify_project(handle, proj)
            auto_diff = await self._wt.collect_unified_diff(handle)
            repo_map = build_repo_map(handle.worktree_path, max_tokens=1600).rendered_map
            lessons = await self._list_lessons(slug)
            lesson_notes = "\n".join(
                f"- {ls['error_signature']}: {ls['fix_pattern_tr']}" for ls in lessons
            ) or "(none)"

            matched_friction_ids: list[int] = []
            finding_kind = "clean"
            title = f"Nightly scan: {slug}"
            summary_tr = ""
            final_report = baseline

            if not baseline.passed:
                lint_failed = any(s.name == "lint" and not s.passed for s in baseline.steps)
                finding_kind = "lint_fix" if lint_failed else "test_failure"
                title = f"Fix {finding_kind.replace('_', ' ')} in {slug}"
                prompt = (
                    f"Project `{slug}` failed baseline verification in nightly R&D.\n\n"
                    f"RepoMap:\n{repo_map}\n\nPast lessons:\n{lesson_notes}\n\n"
                    f"Failure summary:\n{baseline.compressed_summary or baseline.raw_failure_log[:2500]}\n\n"
                    "Apply the smallest clean fix using <<<FILE_WRITE>>> or <<<FILE_EDIT>>> blocks."
                )
                raw = await self._call_primary(prompt)
                ops = parse_agent_file_ops(raw)
                if ops:
                    self._wt.apply_file_ops(handle, ops)
                    final_report = await self._verify_project(handle, proj)
                    if not final_report.passed:
                        retry_prompt = (
                            f"Previous patch still failed verification:\n"
                            f"{final_report.compressed_summary or final_report.raw_failure_log[:2000]}\n"
                            "Emit updated <<<FILE_WRITE>>> or <<<FILE_EDIT>>> blocks."
                        )
                        retry_ops = parse_agent_file_ops(await self._call_primary(retry_prompt))
                        if retry_ops:
                            self._wt.apply_file_ops(handle, retry_ops)
                            final_report = await self._verify_project(handle, proj)
                summary_tr = f"Basarisiz {finding_kind} icin otomatik onarim adayi uretildi."

            elif auto_diff.strip():
                finding_kind = "lint_fix"
                title = f"Apply automatic Ruff lint fixes in {slug}"
                summary_tr = "Otomatik lint duzeltmeleri dogrulandi."

            else:
                gaps = scan_repository_gaps(handle.worktree_path)
                if gaps:
                    top_gap = gaps[0]
                    rel_mod = top_gap["rel_path"]
                    syms = top_gap["untested_symbols"][:6]
                    finding_kind = "test_gap"
                    stem = re.sub(r"[^a-zA-Z0-9_]", "_", Path(rel_mod).stem)
                    target_test = f"tests/test_nightly_{stem}.py"
                    title = f"Add unit tests for {rel_mod}"
                    mod_src = (handle.worktree_path / rel_mod).read_text(encoding="utf-8", errors="replace")[:4000]
                    matched_friction_ids = [
                        f["id"] for f in frictions if slug.lower() in f["trigger_prompt"].lower() or Path(rel_mod).stem.lower() in f["trigger_prompt"].lower()
                    ][:3]
                    prompt = (
                        f"Module `{rel_mod}` in project `{slug}` has untested public symbols: {syms}.\n\n"
                        f"RepoMap:\n{repo_map}\n\nSource (`{rel_mod}`):\n```python\n{mod_src}\n```\n\n"
                        f"Write clean offline pytest unit tests in `{target_test}` covering {syms}.\n"
                        f"Wrap the file in <<<FILE_WRITE path=\"{target_test}\">>> ... <<<END_FILE_WRITE>>>."
                    )
                    ops = parse_agent_file_ops(await self._call_primary(prompt), default_target_path=target_test)
                    if ops:
                        self._wt.apply_file_ops(handle, ops)
                        final_report = await self._verify_project(handle, proj)
                        if not final_report.passed:
                            retry_ops = parse_agent_file_ops(
                                await self._call_primary(
                                    f"Tests failed:\n{final_report.compressed_summary or final_report.raw_failure_log[:2000]}\nFix `{target_test}`."
                                ),
                                default_target_path=target_test,
                            )
                            if retry_ops:
                                self._wt.apply_file_ops(handle, retry_ops)
                                final_report = await self._verify_project(handle, proj)
                    summary_tr = f"Test kapsami acigi tespit edildi ({rel_mod}: {', '.join(syms)})."
                elif frictions:
                    top_f = frictions[0]
                    finding_kind = "friction_fix"
                    title = f"Address open friction #{top_f['id']} in {slug}"
                    prompt = (
                        f"Open friction report for `{slug}`: {top_f['trigger_prompt']}\n"
                        f"Context: {top_f.get('diagnostic_context')}\nRepoMap:\n{repo_map}\n\n"
                        "If applicable to this repo, write a small safe improvement/test via <<<FILE_WRITE>>>/<<<FILE_EDIT>>>; "
                        "otherwise respond with <<<NO_CHANGES>>>."
                    )
                    ops = parse_agent_file_ops(await self._call_primary(prompt))
                    if ops:
                        matched_friction_ids = [top_f["id"]]
                        self._wt.apply_file_ops(handle, ops)
                        final_report = await self._verify_project(handle, proj)
                    summary_tr = f"Acik surtunme kaydi (#{top_f['id']}) incelendi."

            diff_txt = await self._wt.collect_unified_diff(handle)
            if not diff_txt.strip():
                await self._wt.cleanup_worktree(handle, delete_branch=True)
                return await self._update_run(
                    run_id,
                    finding_kind="clean" if finding_kind == "clean" else finding_kind,
                    title=title,
                    summary_tr=summary_tr or "Herhangi bir eksik veya bozukluk tespit edilmedi.",
                    status="no_action_needed",
                    verification_passed=baseline.passed,
                )

            if not final_report.passed:
                await self._wt.cleanup_worktree(handle, delete_branch=True)
                return await self._update_run(
                    run_id,
                    finding_kind=finding_kind,
                    title=title,
                    summary_tr="Uretilen gece yamasi bwrap/pytest dogrulamasini gecemedigi icin temizlendi.",
                    status="failed",
                    verification_passed=False,
                    diagnostics={"raw_failure": final_report.raw_failure_log[:1200]},
                )

            await self._wt.commit_all(handle, f"chore(nightly): {title}")
            _, branch_diff, _ = await self._wt._run_git(
                handle.repo_path,
                ["diff", f"{handle.base_branch}..{handle.branch_name}"],
            )
            branch_diff = (branch_diff or diff_txt)[:32000]
            branch_name = handle.branch_name
            await self._wt.cleanup_worktree(handle, delete_branch=False)

            if finding_kind == "test_failure" and self._hippocampus:
                try:
                    await self._hippocampus.record_engineering_lesson(
                        project_slug=slug,
                        error_signature=f"nightly:{slug}",
                        root_cause_tr=baseline.compressed_summary or baseline.raw_failure_log[:400],
                        fix_pattern_tr=summary_tr,
                    )
                except Exception:
                    pass

            await self._publish_stage(run_id, "nightly_ready", f"GECE AR-GE ADAYI HAZIR // {slug}")
            return await self._update_run(
                run_id,
                finding_kind=finding_kind,
                title=title,
                summary_tr=summary_tr,
                branch_name=branch_name,
                diff_preview=branch_diff,
                verification_passed=True,
                status="candidate_ready",
                friction_ids=matched_friction_ids,
                diagnostics={"steps": [{"name": s.name, "passed": s.passed} for s in final_report.steps]},
            )
        except Exception as exc:
            if handle is not None:
                await self._wt.cleanup_worktree(handle, delete_branch=True)
            return await self._update_run(
                run_id,
                status="failed",
                summary_tr=f"Gece Ar-Ge hatasi: {str(exc)[:300]}",
                diagnostics={"error": str(exc)[:1000]},
            )

    async def run_cycle(
        self,
        project_slug: str | None = None,
        trigger_source: str = "manual",
        force: bool = False,
    ) -> dict[str, Any]:
        """Scan one or up to 3 registered repositories and produce verified nightly candidates."""
        ok, reason = await self.can_run_idle_cycle(force=force)
        if not ok:
            rec = await self._create_run(
                project_slug=project_slug,
                trigger_source=trigger_source,
                finding_kind="clean",
                title="Skipped nightly R&D cycle",
                status="skipped_busy",
            )
            await self._update_run(rec["id"], summary_tr=reason)
            return {"status": "skipped_busy", "reason": reason, "runs": [self._runs[rec["id"]]]}

        if project_slug:
            proj = await self._company.get_project(project_slug)
            if proj is None:
                raise ValueError(f"Kayitli proje bulunamadi: '{project_slug}'")
            targets = [proj]
        else:
            targets = (await self._company.list_projects())[:3]

        frictions = await self._list_open_frictions()
        if hasattr(self._company, "record_and_emit_agent_activity"):
            await self._company.record_and_emit_agent_activity(
                "altan",
                state="testing",
                event_type="nightly_scan_started",
                summary=f"Gece Otonom Ar-Ge taramasi ({len(targets)} proje)",
                bubble_text="AST bosluk & test taramasi...",
            )
        try:
            runs = [await self._process_project(p, frictions, trigger_source) for p in targets]
        finally:
            if hasattr(self._company, "record_and_emit_agent_activity"):
                await self._company.record_and_emit_agent_activity(
                    "altan",
                    state="idle",
                    event_type="nightly_scan_completed",
                    summary="Gece Ar-Ge dongusu tamamlandi",
                    bubble_text="Sabah adaylari hazir.",
                    packet_to="ceo_desk",
                    stat_increments={"tasks_completed": 1},
                )
        return {"status": "completed", "reason": "ok", "runs": runs}

    async def get_run(self, run_id: str) -> dict[str, Any] | None:
        if run_id in self._runs:
            return self._runs[run_id]
        if self._hippocampus:
            try:
                return await self._hippocampus.get_nightly_run(run_id)
            except Exception:
                return None
        return None

    async def list_runs(self, limit: int = 20) -> list[dict[str, Any]]:
        if self._hippocampus:
            try:
                db_rows = await self._hippocampus.list_nightly_runs(limit=limit)
                if db_rows or not self._runs:
                    return db_rows
            except Exception:
                pass
        rows = list(self._runs.values())
        rows.sort(key=lambda r: r.get("created_at", ""), reverse=True)
        return rows[:limit]

    async def review_candidate(self, run_id: str, approved: bool, reason: str | None = None) -> dict[str, Any]:
        """Merge (--no-ff) or dismiss a verified jarvis/nightly-* branch."""
        run = await self.get_run(run_id)
        if run is None or run.get("status") != "candidate_ready":
            raise ValueError(f"Onay bekleyen gece Ar-Ge adayi bulunamadi: '{run_id}'")
        slug = run.get("project_slug") or ""
        proj = await self._company.get_project(slug)
        if proj is None:
            raise ValueError(f"Proje bulunamadi: '{slug}'")

        self._runs.setdefault(run_id, run)
        repo_path = Path(proj["repo_path"])
        branch_name = run["branch_name"]

        if approved:
            merge_info = await self._wt.merge_existing_branch(
                repo_path=repo_path,
                branch_name=branch_name,
                base_branch=proj.get("default_branch", "main"),
                commit_message=f"chore(nightly-rnd): {run['title']}",
            )
            if self._hippocampus and run.get("friction_ids"):
                try:
                    await self._hippocampus.mark_frictions_resolved(run["friction_ids"])
                except Exception:
                    pass
            updated = await self._update_run(
                run_id,
                status="merged",
                diagnostics={**(run.get("diagnostics") or {}), "merge": merge_info, "note": reason},
            )
            return updated

        await self._wt.delete_branch(repo_path=repo_path, branch_name=branch_name)
        return await self._update_run(
            run_id,
            status="dismissed",
            diagnostics={**(run.get("diagnostics") or {}), "note": reason},
        )

    async def get_autonomy_snapshot(self) -> dict[str, Any]:
        """Return live autonomy KPIs, engineering lessons, and unresolved frictions."""
        analytics: dict[str, Any] = {
            "local_autonomy_pct": 100.0,
            "assistant_turns": 0,
            "cloud_calls": 0,
            "local_tool_calls": 0,
            "lessons_count": 0,
            "lesson_hits": 0,
            "cache_entries": 0,
            "cache_hits": 0,
            "playbooks_count": 0,
            "playbook_successes": 0,
            "open_frictions": 0,
            "resolved_frictions": 0,
            "missions_total": len(await self._company.list_missions(limit=100)),
            "missions_merged": 0,
            "avg_review_score": 0.0,
            "nightly_ready": sum(1 for r in self._runs.values() if r.get("status") == "candidate_ready"),
        }
        lessons: list[dict[str, Any]] = []
        frictions: list[dict[str, Any]] = []

        if self._hippocampus:
            try:
                analytics = await self._hippocampus.get_autonomy_analytics()
                lessons = await self._hippocampus.list_engineering_lessons(limit=15)
                frictions = await self._hippocampus.list_unresolved_frictions(limit=10)
            except Exception:
                pass

        return {
            "analytics": analytics,
            "lessons": lessons,
            "frictions": frictions,
        }
