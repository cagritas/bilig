"""Agentic IDE Workspace REST routes (/v1/workspace/*) for JARVIS Studio."""

from __future__ import annotations

import asyncio
import os
import re
from pathlib import Path
from typing import Any, Literal
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from brain.company.worktree_sandbox import WorktreeManager

_SKIP_TREE_DIRS = {
    ".git",
    ".venv",
    "venv",
    "node_modules",
    "__pycache__",
    ".pytest_cache",
    ".ruff_cache",
    ".mypy_cache",
    "dist",
    "build",
}

_EXT_LANG_MAP = {
    ".py": "python",
    ".js": "javascript",
    ".mjs": "javascript",
    ".ts": "typescript",
    ".tsx": "tsx",
    ".html": "html",
    ".css": "css",
    ".sql": "sql",
    ".json": "json",
    ".toml": "toml",
    ".yml": "yaml",
    ".yaml": "yaml",
    ".sh": "bash",
    ".md": "markdown",
    ".java": "java",
    ".rs": "rust",
    ".go": "go",
}

_ALLOWED_GIT_URL_RE = re.compile(r"^(https?://[^\s;&|`$]+|ssh://[^\s;&|`$]+|git@[\w.-]+:[^\s;&|`$]+)$")


class WorkspaceImportRequest(BaseModel):
    """Register an existing local directory or clone a git repository into JARVIS workspaces."""

    slug: str = Field(min_length=1, max_length=64, pattern=r"^[a-zA-Z0-9_-]+$")
    repo_path: str | None = None
    git_url: str | None = None
    default_branch: str = "main"
    test_cmd: list[str] = Field(default_factory=lambda: ["pytest", "-q"])
    lint_cmd: list[str] = Field(default_factory=lambda: ["ruff", "check", "."])


class WorkspaceRunCheckRequest(BaseModel):
    """Run sandboxed lint and/or test commands in an ephemeral git worktree."""

    kind: Literal["lint", "test", "both"] = "both"


class WorkspaceAgentTaskRequest(BaseModel):
    """Dispatch an IDE coding task to a specific DevCompany specialist."""

    prompt: str = Field(min_length=3)
    title: str | None = None
    active_file: str | None = None
    selection: str | None = None
    agent_id: str = "nova"
    target_files: list[str] = Field(default_factory=list)
    background: bool = True


def _resolve_safe_repo_path(repo_root: Path, rel_path: str) -> Path:
    root = repo_root.resolve()
    raw = rel_path.strip().lstrip("/")
    if not raw or "\x00" in raw or ".." in Path(raw).parts:
        raise HTTPException(status_code=403, detail=f"Gecersiz veya guvensiz dosya yolu: '{rel_path}'")
    candidate = (root / raw).resolve()
    root_str = str(root)
    cand_str = str(candidate)
    if cand_str != root_str and not cand_str.startswith(root_str.rstrip("/") + "/"):
        raise HTTPException(status_code=403, detail=f"Depo siniri disina cikis engellendi: '{rel_path}'")
    if ".git" in candidate.relative_to(root).parts:
        raise HTTPException(status_code=403, detail=".git dizinine dogrudan erisim engellendi.")
    return candidate


async def _run_git_capture(cwd: Path, args: list[str]) -> tuple[int, str, str]:
    proc = await asyncio.create_subprocess_exec(
        "git",
        *args,
        cwd=str(cwd),
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    out, err = await proc.communicate()
    return (
        proc.returncode or 0,
        out.decode("utf-8", errors="replace"),
        err.decode("utf-8", errors="replace"),
    )


def _scan_repo_tree(repo_root: Path, max_entries: int = 800) -> list[dict[str, Any]]:
    root = repo_root.resolve()
    entries: list[dict[str, Any]] = []
    for cur_dir, dirs, files in os.walk(root):
        dirs[:] = [d for d in sorted(dirs) if d not in _SKIP_TREE_DIRS and not d.startswith(".git")]
        rel_dir = Path(cur_dir).resolve().relative_to(root)
        if str(rel_dir) != ".":
            entries.append({"path": str(rel_dir).replace("\\", "/"), "type": "dir", "size": 0})
            if len(entries) >= max_entries:
                break
        for fname in sorted(files):
            full = Path(cur_dir) / fname
            rel = str(full.relative_to(root)).replace("\\", "/")
            try:
                sz = full.stat().st_size
            except OSError:
                sz = 0
            entries.append(
                {
                    "path": rel,
                    "type": "file",
                    "size": sz,
                    "language": _EXT_LANG_MAP.get(full.suffix.lower(), "text"),
                }
            )
            if len(entries) >= max_entries:
                break
        if len(entries) >= max_entries:
            break
    return entries


def build_workspace_router() -> APIRouter:
    """Build FastAPI router for /v1/workspace endpoints."""
    router = APIRouter(tags=["Workspace IDE"])

    async def _get_project_or_404(request: Request, slug: str) -> tuple[Any, dict[str, Any]]:
        runtime = request.app.state.runtime
        proj = await runtime.company.get_project(slug)
        if proj is None:
            raise HTTPException(status_code=404, detail=f"Kayitli proje bulunamadi: '{slug}'")
        repo_path = Path(proj["repo_path"])
        if not repo_path.exists():
            raise HTTPException(status_code=404, detail=f"Proje dizini diskte bulunamadi: '{repo_path}'")
        return runtime, proj

    @router.post("/v1/workspace/projects/import")
    async def import_workspace_project(request: Request, req: WorkspaceImportRequest) -> dict[str, Any]:
        runtime = request.app.state.runtime
        target_path: Path | None = None
        if req.git_url and req.git_url.strip():
            url = req.git_url.strip()
            if not _ALLOWED_GIT_URL_RE.match(url):
                raise HTTPException(status_code=400, detail="Gecersiz Git URL bicimi (yalnizca https/http/ssh/git@).")
            dest = (runtime.settings.company_projects_dir / req.slug).resolve()
            dest.parent.mkdir(parents=True, exist_ok=True)
            if dest.exists() and any(dest.iterdir()):
                raise HTTPException(status_code=409, detail=f"Hedef proje klasoru zaten dolu: '{dest}'")
            proc = await asyncio.create_subprocess_exec(
                "git",
                "clone",
                "--depth",
                "50",
                "--",
                url,
                str(dest),
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            _, err = await proc.communicate()
            if proc.returncode != 0:
                raise HTTPException(
                    status_code=400,
                    detail=f"git clone basarisiz: {err.decode('utf-8', errors='replace').strip()[:400]}",
                )
            target_path = dest
        elif req.repo_path and req.repo_path.strip():
            target_path = Path(req.repo_path).expanduser().resolve()
        else:
            target_path = (runtime.settings.company_projects_dir / req.slug).resolve()

        proj = await runtime.company.register_project(
            slug=req.slug,
            repo_path=str(target_path),
            default_branch=req.default_branch,
            test_cmd=req.test_cmd,
            lint_cmd=req.lint_cmd,
        )
        return {"status": "imported", "project": proj}

    @router.get("/v1/workspace/{slug}/tree")
    async def workspace_tree(request: Request, slug: str, max_entries: int = 800) -> dict[str, Any]:
        _, proj = await _get_project_or_404(request, slug)
        repo_root = Path(proj["repo_path"])
        entries = await asyncio.to_thread(_scan_repo_tree, repo_root, max(50, min(2000, max_entries)))
        _, branch_out, _ = await _run_git_capture(repo_root, ["rev-parse", "--abbrev-ref", "HEAD"])
        return {
            "slug": slug,
            "branch": branch_out.strip() or proj.get("default_branch", "main"),
            "repo_path": str(repo_root),
            "total": len(entries),
            "entries": entries,
        }

    @router.get("/v1/workspace/{slug}/file")
    async def workspace_read_file(request: Request, slug: str, path: str) -> dict[str, Any]:
        _, proj = await _get_project_or_404(request, slug)
        repo_root = Path(proj["repo_path"])
        target = _resolve_safe_repo_path(repo_root, path)
        if not target.exists() or not target.is_file():
            raise HTTPException(status_code=404, detail=f"Dosya bulunamadi: '{path}'")
        raw = target.read_bytes()
        if b"\x00" in raw[:2048]:
            raise HTTPException(status_code=415, detail="Ikili (binary) dosya editor icinde goruntulenemez.")
        truncated = len(raw) > 262144
        text = raw[:262144].decode("utf-8", errors="replace")
        return {
            "slug": slug,
            "path": str(target.relative_to(repo_root.resolve())).replace("\\", "/"),
            "language": _EXT_LANG_MAP.get(target.suffix.lower(), "text"),
            "size": len(raw),
            "line_count": text.count("\n") + (1 if text else 0),
            "truncated": truncated,
            "content": text,
        }

    @router.get("/v1/workspace/{slug}/git-status")
    async def workspace_git_status(request: Request, slug: str) -> dict[str, Any]:
        runtime, proj = await _get_project_or_404(request, slug)
        repo_root = Path(proj["repo_path"])
        _, st_out, _ = await _run_git_capture(repo_root, ["status", "--porcelain", "-b"])
        _, diff_out, _ = await _run_git_capture(repo_root, ["diff", "HEAD"])
        all_missions = await runtime.company.list_missions(limit=25)
        proj_missions = [m for m in all_missions if m.get("project_slug") == slug]
        lines = st_out.splitlines()
        branch_line = lines[0][3:].strip() if lines and lines[0].startswith("## ") else proj.get("default_branch", "main")
        changed = [ln.strip() for ln in lines[1:] if ln.strip()]
        return {
            "slug": slug,
            "branch": branch_line,
            "changed_files": changed,
            "working_diff": diff_out[:32000],
            "missions": proj_missions[:10],
        }

    @router.post("/v1/workspace/{slug}/run-check")
    async def workspace_run_check(request: Request, slug: str, req: WorkspaceRunCheckRequest) -> dict[str, Any]:
        runtime, proj = await _get_project_or_404(request, slug)
        wt_mgr: WorktreeManager = runtime.company._wt
        repo_path = Path(proj["repo_path"])
        check_id = uuid4().hex[:10]
        handle = await wt_mgr.create_worktree(
            repo_path=repo_path,
            mission_id=check_id,
            slug=f"check-{slug}",
            base_branch=proj.get("default_branch", "main"),
            branch_prefix="jarvis/check",
        )
        lint_cmd = list(proj.get("lint_cmd") or []) if req.kind in {"lint", "both"} else None
        test_cmd = list(proj.get("test_cmd") or []) if req.kind in {"test", "both"} else None
        try:
            report = await wt_mgr.run_verification(
                handle,
                sandbox=runtime.sandbox,
                lint_cmd=lint_cmd,
                test_cmd=test_cmd,
                compress_fn=None,
            )
            return {
                "slug": slug,
                "kind": req.kind,
                "passed": report.passed,
                "steps": [
                    {
                        "name": s.name,
                        "command": s.command,
                        "returncode": s.returncode,
                        "passed": s.passed,
                        "stdout": s.stdout,
                        "stderr": s.stderr,
                    }
                    for s in report.steps
                ],
            }
        finally:
            await wt_mgr.cleanup_worktree(handle, delete_branch=True)

    @router.post("/v1/workspace/{slug}/agent-task")
    async def workspace_agent_task(
        request: Request,
        slug: str,
        req: WorkspaceAgentTaskRequest,
    ) -> dict[str, Any]:
        runtime, _ = await _get_project_or_404(request, slug)
        brief_parts = [req.prompt.strip()]
        target_files = list(req.target_files)
        if req.active_file:
            brief_parts.append(f"\nOdak Dosya: {req.active_file}")
            if req.active_file not in target_files:
                target_files.insert(0, req.active_file)
        if req.selection:
            brief_parts.append(f"\nSecili Kod Bolgesi:\n```\n{req.selection[:2500]}\n```")
        title = (req.title or req.prompt.strip().splitlines()[0][:80] or "IDE Ajan Gorevi").strip()
        try:
            return await runtime.company.start_solo_task(
                agent_id=req.agent_id,
                project_slug=slug,
                title=title,
                brief="\n".join(brief_parts),
                target_files=target_files,
                background=req.background,
            )
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    return router
