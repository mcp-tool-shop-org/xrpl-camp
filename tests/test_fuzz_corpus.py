"""Deterministic CPU fuzz corpus and regression tests for xrpl-camp."""

from __future__ import annotations

import json
import random

import pytest
from typer.testing import CliRunner

from fuzz.fuzz_xrpl_camp import TestOneInput
from xrpl_camp import certificate, lessons, models, proof_pack, resets, transport
from xrpl_camp.cli import app


def test_fuzz_harness_deterministic_corpus():
    """Run TestOneInput deterministically across structured seeds and PRNG payloads."""
    rng = random.Random(20261208)
    structured_seeds = [
        b"",
        b"\x00{}",
        b'\x00{"lessons": null, "sha256": "x"}',
        b'\x00{"lessons": [{"lesson": [1]}, {"lesson": {}}], "sha256": 123}',
        b'\x00{"ledger_index": 1e309, "found": true}',
        b'\x01{"completed": [{"txid": [1, 2]}], "duration_seconds": 1e309}',
        b"\x01Infinity",
        b"\x01NaN",
        b"\x02http://[::1",
        b"\x02http://foo]bar:99999",
        b'\x02{"meta": {"AffectedNodes": 123}}',
        b'\x02{"meta": {"AffectedNodes": [{"CreatedNode": {"LedgerEntryType": '
        b'"NFTokenPage", "NewFields": {"NFTokens": 123}}}]}}',
        b'\x02{"ledger_index": 1e309, "tx_json": {"DeliverMax": 1e309}}',
        b"\x032026-11-25T00:00:00Z+00:00",
        b"\x03sEdTM1uX8pu2do5XvTnutH6HsouMaM2",
        b'\x04{"schema_version": 1e309}',
        b'\x04{"completed_lessons": [true, false, 1], '
        b'"progress": [{"lesson": true, "duration_seconds": NaN}]}',
        b"\x05[red]markup[/red]",
    ]
    for seed in structured_seeds:
        TestOneInput(seed)

    json_fragments = [
        b"{}",
        b"[]",
        b"null",
        b"1e309",
        b"-1e309",
        b"NaN",
        b'{"lessons":null}',
        b'{"lessons":[{"lesson":{}}]}',
        b'{"txid":"' + b"A" * 64 + b'","ledger_index":1e309}',
        b'{"meta":{"AffectedNodes":"bad"}}',
        b'{"complete_ledgers":"100-50,empty"}',
        b"http://[::1",
        b"https://[::1]:bad",
    ]
    for i in range(600):
        selector = bytes([i % 6])
        if i % 3 == 0:
            body = rng.choice(json_fragments)
        else:
            body = bytes(rng.getrandbits(8) for _ in range(rng.randint(0, 128)))
        TestOneInput(selector + body)


def test_apply_attestation_warnings_handles_null_and_unhashable_lessons():
    pack = {"schema": proof_pack.PROOF_PACK_SCHEMA, "lessons": None}
    sealed = proof_pack.apply_attestation_warnings(pack, [{"lesson": [1], "status": "mismatch"}])
    assert sealed["sha256"].startswith("sha256:")

    pack2 = {
        "schema": proof_pack.PROOF_PACK_SCHEMA,
        "lessons": [{"lesson": [1]}, {"lesson": {"nested": 1}}],
    }
    sealed2 = proof_pack.apply_attestation_warnings(
        pack2,
        [{"lesson": [1], "status": "mismatch"}, {"lesson": {"nested": 1}, "status": "ok"}],
    )
    assert sealed2["sha256"].startswith("sha256:")


def test_verify_proof_pack_handles_nonstring_hash_nan_and_deep_nesting():
    ok, msg = proof_pack.verify_proof_pack({"sha256": ["bad"]})
    assert ok is False
    assert "No sha256" in msg

    ok_nan, _ = proof_pack.verify_proof_pack({"sha256": "sha256:x", "val": float("nan")})
    assert ok_nan is False

    deep: dict = {"a": "x"}
    cur = deep
    for _ in range(1200):
        nxt: dict = {}
        cur["child"] = nxt
        cur = nxt
    ok_deep, _ = proof_pack.verify_proof_pack({"sha256": "sha256:x", "deep": deep})
    assert ok_deep is False


def test_overflow_numbers_do_not_crash_parsers():
    plan = proof_pack.online_lookup_plan({
        "lessons": [{"lesson": 1, "txid": "A" * 64, "ledger_index": float("inf")}],
    })
    assert plan[0]["recorded_ledger_index"] == 0

    classified = proof_pack.classify_lesson_online(
        {"lesson": 1, "txid": "A" * 64, "ledger_index": float("inf")},
        "rAddr",
        {
            "found": True,
            "ledger_index": float("inf"),
            "account": "rAddr",
            "validated": True,
            "result": "tesSUCCESS",
        },
    )
    assert classified["ledger_index_seen"] == 0

    assert certificate._format_duration(float("inf")) == ""
    assert certificate._format_duration(float("nan")) == ""
    assert transport._int_or_none(float("inf")) is None
    assert transport._int_or_none(True) is None


def test_malformed_ipv6_urls_do_not_crash_url_helpers(monkeypatch):
    for bad in ("http://[::1", "http://foo]bar:99999", "https://[::1]:bad"):
        assert transport.network_label_for_url(bad).startswith("custom:")
        assert transport.explorer_url_for("A" * 64, bad) == ""
        assert transport.explorer_account_url_for("rHb9CJAWyB4rj91VRWn96DkukG4bwdtyTh", bad) == ""

    monkeypatch.setenv("XRPL_CAMP_RPC_URL", "http://[::1")
    err = lessons.check_endpoint()
    assert err is not None
    assert err.code == "NET_ENDPOINT"


def test_minted_nftoken_id_handles_malformed_metadata():
    assert transport._minted_nftoken_id({"meta": {"AffectedNodes": 123}}) == ""
    assert transport._minted_nftoken_id({
        "meta": {
            "AffectedNodes": [
                {"CreatedNode": {"LedgerEntryType": "NFTokenPage", "NewFields": {"NFTokens": 123}}},
            ],
        },
    }) == ""


def test_models_reject_bool_lessons_and_nonfinite_floats(tmp_path, monkeypatch):
    assert models.LedgerEntry.from_dict({"lesson": True}) is None
    assert models.LessonProgress.from_dict({"lesson": False}) is None
    assert models._as_int(float("inf"), 7) == 7
    assert models._as_int(True, 7) == 7
    assert models._as_float(float("nan"), 2.5) == 2.5
    assert models._as_float(float("inf"), 2.5) == 2.5

    session_path = tmp_path / "session.json"
    session_path.write_text(
        '{"schema_version": 1, "completed_lessons": [true, 1], '
        '"progress": [{"lesson": true}, {"lesson": 1, "name": "Mental Model", '
        '"completed_at": "2026-01-01T00:00:00Z", "duration_seconds": NaN}]}',
        encoding="utf-8",
    )
    monkeypatch.setattr(models, "SESSION_FILE", session_path)
    monkeypatch.setattr(models, "WALLET_FILE", tmp_path / "wallet.json")
    loaded = models.Session.load()
    assert loaded is not None
    assert loaded.completed_lessons == [1]
    assert len(loaded.progress) == 1
    assert loaded.progress[0].duration_seconds == 0.0


def test_validate_memo_rejects_surrogates_cleanly():
    err = lessons.validate_memo("hello \ud800 world")
    assert err is not None
    assert err.code == "MEMO_INVALID"


def test_proof_verify_cli_handles_null_lessons(tmp_path):
    pack = {
        "schema": proof_pack.PROOF_PACK_SCHEMA,
        "lessons": None,
        "sha256": "sha256:0000",
    }
    path = tmp_path / "bad_lessons_pack.json"
    path.write_text(json.dumps(pack), encoding="utf-8")
    runner = CliRunner()
    res = runner.invoke(app, ["proof", "verify", str(path), "--json"])
    assert res.exit_code == 1
    parsed = json.loads(res.stdout)
    assert parsed["valid"] is False
    assert parsed["lessons_completed"] == 0


def test_retry_after_rejects_nonfinite_values():
    class _Resp:
        status_code = 429
        headers = {"Retry-After": "inf"}

    class _Exc(Exception):
        response = _Resp()

    assert transport._retry_after(_Exc()) == 0.0


@pytest.mark.parametrize("raw", ["", "not-a-date", "2026-11-25T00:00:00Z+00:00", None, 123])
def test_resets_parse_time_handles_invalid_inputs(raw):
    assert resets.parse_time(raw) is None
