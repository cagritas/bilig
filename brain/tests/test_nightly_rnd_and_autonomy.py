"""Tests for Phase 6 (v5.2.0): AST gap scanning, thermal/busy guards, Nightly R&D candidates, and autonomy analytics."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

import httpx
import pytest
from brain.api.server import create_app
from brain.company.nightly_rnd import NightlyRnDEngine, scan_repository_gaps
from brain.company.orchestrator import CompanyOrchestrator
from brain.company.worktree_sandbox import WorktreeManager
from brain.config import BrainSettings
from brain.mcp.jarvis_mcp_server import JarvisMcpServer
from brain.security.bwrap_sandbox import BwrapSandbox
from brain.security.policy_engine import PolicyEngine
from fastapi.testclient import TestClient


def _attach_nodb_stub(app: Any) -> None:
    class _NoDbHippo:
        async def connect(self, schema_path: Path | None = None) -> None:
            return None

        async def close(self) -> None:
            return None

        def _require_pool(self):
            raise RuntimeError("stub_no_db")

    app.state.runtime.hippocampus = _NoDbHippo()
    app.state.runtime.company._hippocampus = None
    app.state.runtime.loop._hippocampus = None


def _init_project_repo(repo_dir: Path, *, failing_test: bool = False) -> None:
    repo_dir.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", "-b", "main"], cwd=repo_dir, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.name", "jarvis-test"], cwd=repo_dir, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.email", "test@jarvis.local"], cwd=repo_dir, check=True, capture_output=True)
    (repo_dir / "math_utils.py").write_text(
        '"""Simple math helpers."""\n\n\n'
        "def clamp(val: int, lo: int, hi: int) -> int:\n"
        '    """Clamp val into [lo, hi]."""\n'
        "    return max(lo, min(hi, val))\n\n\n"
        "def _internal_helper(x: int) -> int:\n"
        "    return x * 2\n",
        encoding="utf-8",
    )
    tests_dir = repo_dir / "tests"
    tests_dir.mkdir(exist_ok=True)
    (tests_dir / "test_baseline.py").write_text(
        f"def test_sanity() -> None:\n    assert {'1 == 2' if failing_test else '1 + 1 == 2'}\n",
        encoding="utf-8",
    )
    subprocess.run(["git", "add", "."], cwd=repo_dir, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-m", "chore: initial baseline"], cwd=repo_dir, check=True, capture_output=True)


def test_scan_repository_gaps_detects_untested_public_symbols(tmp_path: Path) -> None:
    repo = tmp_path / "gap_repo"
    _init_project_repo(repo)
    (repo / "covered.py").write_text("def already_tested() -> int:\n    return 42\n", encoding="utf-8")
    (repo / "tests" / "test_covered.py").write_text(
        "from covered import already_tested\n\ndef test_cov() -> None:\n    assert already_tested() == 42\n",
        encoding="utf-8",
    )

    gaps = scan_repository_gaps(repo)
    assert len(gaps) == 1
    assert gaps[0]["rel_path"] == "math_utils.py"
    assert gaps[0]["untested_symbols"] == ["clamp"]


@pytest.mark.asyncio
async def test_nightly_rnd_thermal_and_busy_guard(tmp_path: Path) -> None:
    cfg = BrainSettings(
        hmac_secret_path=tmp_path / ".hmac_secret",
        hud_token_path=tmp_path / ".hud_token",
        runtime_dir=tmp_path / "rt",
        company_worktrees_dir=tmp_path / "worktrees",
        nightly_max_cpu_temp_c=58.0,
        enable_voice=False,
    )
    policy = PolicyEngine(hmac_secret=b"b" * 32)
    sandbox = BwrapSandbox(runtime_dir=tmp_path / "rt")
    company = CompanyOrchestrator(settings=cfg, policy=policy, sandbox=sandbox)

    temp_box = {"cpu_temp_c": 64.5}

    async def _tele() -> dict[str, Any]:
        return dict(temp_box)

    engine = NightlyRnDEngine(settings=cfg, company=company, sandbox=sandbox, telemetry_fn=_tele)

    # 1. Over thermal threshold -> scheduled run skips cleanly
    ok_hot, reason_hot = await engine.can_run_idle_cycle(force=False)
    assert ok_hot is False
    assert "sicakligi" in reason_hot.lower()

    res_skip = await engine.run_cycle(trigger_source="scheduled", force=False)
    assert res_skip["status"] == "skipped_busy"

    # 2. Cool CPU, but an active DevCompany mission is running -> skips cleanly
    temp_box["cpu_temp_c"] = 44.0
    repo = tmp_path / "busy_proj"
    _init_project_repo(repo)
    await company.register_project("busy", repo_path=str(repo))
    from brain.company.orchestrator import InMemoryMissionState

    company._missions["m1"] = InMemoryMissionState(id="m1", project_slug="busy", title="Busy", brief="Wait", status="coding")
    ok_busy, reason_busy = await engine.can_run_idle_cycle(force=False)
    assert ok_busy is False
    assert "gorevi" in reason_busy.lower()

    # 3. Manual override bypasses busy guard
    assert (await engine.can_run_idle_cycle(force=True))[0] is True
    await engine.close()
    await company.close()


@pytest.mark.asyncio
async def test_nightly_rnd_end_to_end_test_gap_prototype_and_stateless_merge(tmp_path: Path) -> None:
    repo = tmp_path / "math_proj"
    _init_project_repo(repo)

    async def _llm_handler(request: httpx.Request) -> httpx.Response:
        test_code = (
            '<<<FILE_WRITE path="tests/test_nightly_math_utils.py">>>\n'
            "from math_utils import clamp\n\n\n"
            "def test_clamp_bounds() -> None:\n"
            "    assert clamp(-5, 0, 10) == 0\n"
            "    assert clamp(5, 0, 10) == 5\n"
            "    assert clamp(99, 0, 10) == 10\n"
            "<<<END_FILE_WRITE>>>\n"
        )
        return httpx.Response(
            200,
            json={"choices": [{"message": {"role": "assistant", "content": test_code}}]},
        )

    cfg = BrainSettings(
        hmac_secret_path=tmp_path / ".hmac_secret",
        hud_token_path=tmp_path / ".hud_token",
        runtime_dir=tmp_path / "rt",
        company_worktrees_dir=tmp_path / "worktrees",
        enable_voice=False,
        enable_fast_llm=False,
    )
    app = create_app(cfg)
    _attach_nodb_stub(app)
    app.state.runtime.nightly = NightlyRnDEngine(
        settings=cfg,
        company=app.state.runtime.company,
        sandbox=app.state.runtime.sandbox,
        hippocampus=None,
        worktree_mgr=WorktreeManager(tmp_path / "worktrees"),
        llm_client=httpx.AsyncClient(base_url="http://llm/v1", transport=httpx.MockTransport(_llm_handler)),
        emit=app.state.runtime.bus.publish,
    )

    await app.state.runtime.company.register_project(
        "math_proj",
        repo_path=str(repo),
        test_cmd=["pytest", "-q"],
        lint_cmd=[],
    )

    cycle = await app.state.runtime.nightly.run_cycle(project_slug="math_proj", trigger_source="manual", force=True)
    assert cycle["status"] == "completed"
    assert len(cycle["runs"]) == 1
    run = cycle["runs"][0]
    assert run["status"] == "candidate_ready"
    assert run["finding_kind"] == "test_gap"
    assert run["verification_passed"] is True
    assert run["branch_name"].startswith("jarvis/nightly-")
    assert "test_clamp_bounds" in run["diff_preview"]

    # Temporary worktree directory was cleaned up while branch remains on repo
    assert list((tmp_path / "worktrees").iterdir()) == []
    assert not (repo / "tests" / "test_nightly_math_utils.py").exists()

    # Stateless CEO approval merges jarvis/nightly-* into main via --no-ff
    with TestClient(app) as client:
        rev_res = client.post(
            f"/v1/company/nightly/{run['id']}/review",
            json={"approved": True, "reason": "Morning CEO pass"},
        )
        assert rev_res.status_code == 200
        assert rev_res.json()["status"] == "merged"

    assert (repo / "tests" / "test_nightly_math_utils.py").exists()
    log_res = subprocess.run(["git", "-C", str(repo), "log", "--oneline", "-n", "3"], capture_output=True, text=True, check=True)
    assert "chore(nightly-rnd)" in log_res.stdout


@pytest.mark.asyncio
async def test_nightly_rnd_discards_failing_prototype_branch(tmp_path: Path) -> None:
    repo = tmp_path / "broken_proj"
    _init_project_repo(repo)

    async def _bad_llm_handler(request: httpx.Request) -> httpx.Response:
        bad_code = (
            '<<<FILE_WRITE path="tests/test_nightly_math_utils.py">>>\n'
            "from math_utils import clamp\n\n\n"
            "def test_broken_assertion() -> None:\n"
            "    assert clamp(5, 0, 10) == 999\n"
            "<<<END_FILE_WRITE>>>\n"
        )
        return httpx.Response(200, json={"choices": [{"message": {"role": "assistant", "content": bad_code}}]})

    cfg = BrainSettings(
        hmac_secret_path=tmp_path / ".hmac_secret",
        hud_token_path=tmp_path / ".hud_token",
        runtime_dir=tmp_path / "rt",
        company_worktrees_dir=tmp_path / "worktrees",
        enable_voice=False,
        enable_fast_llm=False,
    )
    policy = PolicyEngine(hmac_secret=b"c" * 32)
    sandbox = BwrapSandbox(runtime_dir=tmp_path / "rt")
    company = CompanyOrchestrator(settings=cfg, policy=policy, sandbox=sandbox)
    await company.register_project("broken_proj", repo_path=str(repo), lint_cmd=[], test_cmd=["pytest", "-q"])

    engine = NightlyRnDEngine(
        settings=cfg,
        company=company,
        sandbox=sandbox,
        worktree_mgr=WorktreeManager(tmp_path / "worktrees"),
        llm_client=httpx.AsyncClient(base_url="http://llm/v1", transport=httpx.MockTransport(_bad_llm_handler)),
    )
    cycle = await engine.run_cycle(project_slug="broken_proj", trigger_source="manual", force=True)
    run = cycle["runs"][0]
    assert run["status"] == "failed"
    assert run["verification_passed"] is False

    # Failed prototype leaves zero nightly branches behind
    branches = subprocess.run(["git", "-C", str(repo), "branch", "--list", "jarvis/nightly*"], capture_output=True, text=True, check=True)
    assert branches.stdout.strip() == ""
    await engine.close()
    await company.close()


@pytest.mark.asyncio
async def test_autonomy_endpoint_and_mcp_growth_tools(tmp_path: Path) -> None:
    cfg = BrainSettings(
        hmac_secret_path=tmp_path / ".hmac_secret",
        hud_token_path=tmp_path / ".hud_token",
        runtime_dir=tmp_path / "rt",
        company_worktrees_dir=tmp_path / "worktrees",
        enable_voice=False,
        enable_nightly_rnd=False,
    )
    app = create_app(cfg)
    _attach_nodb_stub(app)
    app.state.runtime.nightly._hippocampus = None
    mcp_http = httpx.AsyncClient(base_url="http://127.0.0.1:8000", transport=httpx.ASGITransport(app=app))
    srv = JarvisMcpServer(client=mcp_http, token=app.state.runtime.hud_token)

    auto_call = await srv.handle_message(
        {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "company_autonomy_analytics", "arguments": {}}}
    )
    assert auto_call["result"]["isError"] is False
    parsed = json.loads(auto_call["result"]["content"][0]["text"])
    assert parsed["analytics"]["local_autonomy_pct"] == 100.0

    runs_call = await srv.handle_message(
        {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "company_review_nightly", "arguments": {"limit": 5}}}
    )
    assert runs_call["result"]["isError"] is False
    assert "runs" in runs_call["result"]["content"][0]["text"]

    res_read = await srv.handle_message(
        {"jsonrpc": "2.0", "id": 3, "method": "resources/read", "params": {"uri": "jarvis://company/autonomy"}}
    )
    assert "local_autonomy_pct" in res_read["result"]["contents"][0]["text"]

    await mcp_http.aclose()
    await app.state.runtime.stop()
