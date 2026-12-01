"""Issue #42: `proof verify --json` adds `"verified"` next to `"valid"`.

`valid` has meant "the hash holds and the ledger did not contradict it"
since 1.4.2, and that meaning (and the exit codes that go with it) is
pinned elsewhere (test_v142_audit_fixes.py, test_history_signal.py) and
must not move here. `verified` is a narrower, additional claim: true only
when `--online` ran and the ledger itself said `confirmed`. Every other
online outcome -- contradicted, unknown, ledger_history_gone,
history_unconfirmed, nothing_to_check -- is `verified: false` even though
several of those are still `valid: true`. Running fully offline omits the
key entirely rather than printing a dishonest `false`.
"""

from __future__ import annotations

import json

import pytest
from typer.testing import CliRunner

from xrpl_camp import cli, proof_pack
from xrpl_camp.cli import app
from xrpl_camp.models import Session

runner = CliRunner()

#: Every status `summarize_online()` can produce, and whether a pack that
#: the ledger answered with that status should ever read `verified: true`.
ONLINE_STATUSES = [
    "confirmed",
    "contradicted",
    "unknown",
    "ledger_history_gone",
    "history_unconfirmed",
    "nothing_to_check",
]


def _summary(status):
    return [], {"status": status, "message": status}


def _pack(tmp_path, name="xrpl_camp_proof_pack.json", address="rCamp"):
    s = Session(started_at="2026-01-01T00:00:00Z", wallet_address=address)
    s.mark_complete(1, "Mental Model")
    pack = proof_pack.generate_proof_pack(s)
    path = tmp_path / name
    proof_pack.save_proof_pack(pack, str(path))
    return path


def _tamper(path):
    """Flip a field so the pack's own hash no longer matches its contents."""
    data = json.loads(path.read_text(encoding="utf-8"))
    data["address"] = "rForgedAddressDoesNotMatchHash"
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


# ── single file, --online --json, every status ────────────────────────


@pytest.mark.parametrize("status", ONLINE_STATUSES)
def test_single_file_online_json_reports_verified_per_status(tmp_path, monkeypatch, status):
    path = _pack(tmp_path)
    monkeypatch.setattr(cli, "_online_check", lambda pack, endpoint, **k: _summary(status))
    result = runner.invoke(app, ["proof", "verify", str(path), "--online", "--json"])
    data = json.loads(result.stdout)

    assert data["online"]["status"] == status
    if status == "confirmed":
        assert data["verified"] is True
    else:
        assert data["verified"] is False


def test_confirmed_single_file_is_both_valid_and_verified(tmp_path, monkeypatch):
    path = _pack(tmp_path)
    monkeypatch.setattr(cli, "_online_check", lambda pack, endpoint, **k: _summary("confirmed"))
    result = runner.invoke(app, ["proof", "verify", str(path), "--online", "--json"])
    data = json.loads(result.stdout)
    assert result.exit_code == 0
    assert data["valid"] is True
    assert data["verified"] is True


@pytest.mark.parametrize(("status", "code"), [
    ("contradicted", 1),
    ("unknown", 3),
    ("ledger_history_gone", 3),
    ("history_unconfirmed", 3),
    ("nothing_to_check", 0),
])
def test_unconfirmed_single_file_is_never_verified_but_exit_code_is_unchanged(
    tmp_path, monkeypatch, status, code,
):
    """Pinning that adding `verified` changed neither `valid` nor exit codes."""
    path = _pack(tmp_path)
    monkeypatch.setattr(cli, "_online_check", lambda pack, endpoint, **k: _summary(status))
    result = runner.invoke(app, ["proof", "verify", str(path), "--online", "--json"])
    data = json.loads(result.stdout)
    assert result.exit_code == code
    assert data["verified"] is False
    if status == "contradicted":
        assert data["valid"] is False
    else:
        # 1.4.2's documented meaning: still "valid" even though not verified.
        assert data["valid"] is True


# ── single file, offline, `verified` is omitted ────────────────────────


def test_single_file_offline_json_omits_verified(tmp_path):
    path = _pack(tmp_path)
    result = runner.invoke(app, ["proof", "verify", str(path), "--json"])
    data = json.loads(result.stdout)
    assert result.exit_code == 0
    assert data["valid"] is True
    assert "verified" not in data


def test_single_file_offline_json_omits_verified_even_for_a_tampered_pack(tmp_path):
    path = _tamper(_pack(tmp_path))
    result = runner.invoke(app, ["proof", "verify", str(path), "--json"])
    data = json.loads(result.stdout)
    assert result.exit_code == 1
    assert data["valid"] is False
    assert "verified" not in data


# ── single file, tampered pack, --online --json: never verified ───────


def test_a_tampered_single_file_is_never_verified_even_with_online(tmp_path, monkeypatch):
    path = _tamper(_pack(tmp_path))
    monkeypatch.setattr(
        cli, "_online_check",
        lambda *a, **k: pytest.fail("a pack that fails its own hash must never reach the ledger"),
    )
    result = runner.invoke(app, ["proof", "verify", str(path), "--online", "--json"])
    data = json.loads(result.stdout)
    assert result.exit_code == 1
    assert data["valid"] is False
    assert data["verified"] is False


# ── dry-run: --online is skipped, never verified ───────────────────────


def test_dry_run_single_file_online_json_is_never_verified(tmp_path, monkeypatch):
    path = _pack(tmp_path)
    monkeypatch.setattr(cli, "_online_check", lambda *a, **k: pytest.fail("went online"))
    result = runner.invoke(
        app, ["--dry-run", "proof", "verify", str(path), "--online", "--json"],
    )
    data = json.loads(result.stdout)
    assert result.exit_code == 0
    assert data["online"]["status"] == "skipped"
    assert data["verified"] is False


# ── folder run, --online --json, mixed statuses ────────────────────────


@pytest.fixture
def folder(tmp_path):
    d = tmp_path / "packs"
    d.mkdir()
    _pack(d, "a_xrpl_camp_proof_pack.json", "rAlice")
    _pack(d, "b_xrpl_camp_proof_pack.json", "rBob")
    _pack(d, "c_xrpl_camp_proof_pack.json", "rCara")
    return d


def test_folder_online_json_carries_verified_per_pack_mixed_statuses(folder, monkeypatch):
    answers = iter([_summary("confirmed"), _summary("contradicted"), _summary("unknown")])
    monkeypatch.setattr(cli, "_online_check", lambda pack, endpoint, **k: next(answers))
    result = runner.invoke(app, ["proof", "verify", str(folder), "--online", "--json"])
    data = json.loads(result.stdout)

    packs = {p["address"]: p for p in data["packs"]}
    assert packs["rAlice"]["online"]["status"] == "confirmed"
    assert packs["rAlice"]["verified"] is True

    assert packs["rBob"]["online"]["status"] == "contradicted"
    assert packs["rBob"]["verified"] is False
    assert packs["rBob"]["valid"] is False  # contradicted is also not valid

    assert packs["rCara"]["online"]["status"] == "unknown"
    assert packs["rCara"]["verified"] is False
    assert packs["rCara"]["valid"] is True  # unknown stays valid, just not verified


def test_folder_offline_json_omits_verified_for_every_pack(folder):
    result = runner.invoke(app, ["proof", "verify", str(folder), "--json"])
    data = json.loads(result.stdout)
    assert result.exit_code == 0
    assert len(data["packs"]) == 3
    for pack in data["packs"]:
        assert pack["valid"] is True
        assert "verified" not in pack


def test_folder_online_json_tampered_pack_is_never_verified(folder, monkeypatch):
    _tamper(folder / "a_xrpl_camp_proof_pack.json")
    seen = []
    monkeypatch.setattr(
        cli, "_online_check",
        lambda pack, endpoint, **k: seen.append(pack["address"]) or _summary("confirmed"),
    )
    result = runner.invoke(app, ["proof", "verify", str(folder), "--online", "--json"])
    data = json.loads(result.stdout)

    assert result.exit_code == 1
    # The tampered pack's address was rewritten but never reached the ledger.
    assert "rAlice" not in seen
    packs = {p["address"]: p for p in data["packs"]}
    tampered = next(p for p in data["packs"] if p["file"].endswith("a_xrpl_camp_proof_pack.json"))
    assert tampered["valid"] is False
    assert tampered["verified"] is False
    assert packs["rBob"]["verified"] is True


def test_folder_dry_run_online_json_is_never_verified(folder, monkeypatch):
    monkeypatch.setattr(cli, "_online_check", lambda *a, **k: pytest.fail("went online"))
    result = runner.invoke(
        app, ["--dry-run", "proof", "verify", str(folder), "--online", "--json"],
    )
    data = json.loads(result.stdout)
    assert result.exit_code == 0
    assert data["online"]["status"] == "skipped"
    for pack in data["packs"]:
        assert pack["verified"] is False
