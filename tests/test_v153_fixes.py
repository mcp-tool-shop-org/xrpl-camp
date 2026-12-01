"""Tests for xrpl-camp 1.5.3 (issue #33):

1. `reserve`'s unresolved-submission hints are leg-specific: a mint whose
   outcome is unknown is told it "could mint a second NFT"; a burn whose
   outcome is unknown is told the burn "may have already settled" — never
   "payment", and never "mint a second NFT" on the burn leg. Covered for
   both the with-txid and without-txid branches, in both the human-readable
   and `--json` error output.
2. `reserve --simulate --json` now carries `reserve_measured` (parity with
   the live `--json` doc), set to `False` — see the rationale comment next
   to the key in `lessons.py`.
3. `not_yet_visible` (and therefore `reserve_measured`) now also catches a
   STALE ledger read on the BURN leg, not only the mint leg.
"""

from __future__ import annotations

import json

import pytest
from typer.testing import CliRunner

from tests.helpers import make_response, strip_ansi
from xrpl_camp import lessons, transport, wallet
from xrpl_camp.cli import app

runner = CliRunner()

MINT_TXID = "A" * 64
BURN_TXID = "B" * 64
NFTOKEN_ID = "00080000" + "1" * 56


def _fresh_wallet() -> tuple[str, str]:
    """A real, validly-encoded (address, seed) pair.

    Tests in this module drive the REAL `mint_nft()`/`burn_nft()` over a
    stubbed xrpl client rather than mocking them, so the seed has to decode
    through `_wallet_from_seed()` for real — a placeholder string like
    "sEdTestSeed..." is not valid base58-and-checksum xrpl seed, and would
    fail before the thing under test ever ran.
    """
    from xrpl.wallet import Wallet

    w = Wallet.create()
    return w.address, w.seed


# ---------------------------------------------------------------------------
# Shared plumbing: drive the REAL mint_nft()/burn_nft() -> _submit_signed()
# over a stubbed xrpl client, never mocking the unit under test.
# ---------------------------------------------------------------------------


def _common_reserve_stubs(monkeypatch) -> tuple[str, str]:
    """Everything every reserve test needs that is not the thing under test:
    a safe-network no-op, a funded-looking spendable read, no leftover
    xrpl-camp tokens on the account, and a saved, REAL wallet. Returns
    `(address, seed)`."""
    import xrpl.clients

    class DummyClient:
        def __init__(self, url: str) -> None:
            self.url = url

    monkeypatch.setattr(xrpl.clients, "JsonRpcClient", DummyClient)
    monkeypatch.setattr(transport, "assert_safe_network", lambda url=None: None)
    monkeypatch.setattr(transport, "account_nfts", lambda address, url=None: [])
    monkeypatch.setattr(
        transport,
        "_spendable_detail",
        lambda address, url=None, *, fee_drops=0: (
            99_000_000,
            True,
            transport.AccountSummary(100_000_000, 50000, 0, 7),
            1_000_000,
            200_000,
        ),
    )
    address, seed = _fresh_wallet()
    wallet.save_wallet(address, seed)
    return address, seed


def _stub_empty_result_submission(monkeypatch, tx_cls, *, presign_ok: bool):
    """Make the REAL `_submit_signed()` submission return a response whose
    `meta` has no `TransactionResult` — the "empty result" unresolved path.

    `presign_ok=False` additionally fails pre-signing, so there is no hash at
    all (the no-txid branch); `presign_ok=True` signs successfully but the
    ledger lookup afterwards (stubbed separately per test) decides the rest.
    """
    import xrpl.transaction

    signed_state: dict[str, object] = {"txid": "", "last_ledger": 0}

    if presign_ok:
        def fake_autofill(tx, client, w, **kwargs):
            filled = tx_cls.from_dict(
                {**tx.to_dict(), "fee": "10", "sequence": 7, "last_ledger_sequence": 910},
            )
            signed = xrpl.transaction.sign(filled, w)
            signed_state["txid"] = str(signed.get_hash())
            signed_state["last_ledger"] = 910
            return signed
    else:
        def fake_autofill(tx, client, w, **kwargs):
            raise RuntimeError("pre-sign autofill failed")

    monkeypatch.setattr(xrpl.transaction, "autofill_and_sign", fake_autofill)
    monkeypatch.setattr(
        xrpl.transaction,
        "submit_and_wait",
        lambda tx, client, w, **kwargs: make_response({"meta": {}}),
    )
    return signed_state


def _stub_not_found_lookup(monkeypatch):
    """`_fetch_tx` answers "transaction not found" for every hash."""
    payload = {"error": "txnNotFound", "error_message": "Transaction not found."}
    monkeypatch.setattr(
        transport,
        "_fetch_tx",
        lambda txid, url: (make_response(payload, successful=False), payload),
    )


def _fail_fetch_tx_if_called(monkeypatch):
    monkeypatch.setattr(
        transport,
        "_fetch_tx",
        lambda *a, **k: pytest.fail("_fetch_tx must not run when there is no hash"),
    )


def _successful_mint_move() -> transport.ReserveMove:
    """A plain, already-measured mint, for tests whose subject is the burn leg."""
    return transport.ReserveMove(
        txid=MINT_TXID,
        engine_result="tesSUCCESS",
        owner_count_before=0,
        owner_count_after=1,
        balance_before=100_000_000,
        balance_after=99_999_990,
        spendable_before=99_000_000,
        spendable_after=98_799_990,
        ledger_index=50001,
        close_time_iso="2026-11-20T00:00:00Z",
        nftoken_id=NFTOKEN_ID,
    )


# ---------------------------------------------------------------------------
# 1a. Mint unresolved WITH a txid
# ---------------------------------------------------------------------------


def test_reserve_mint_unresolved_with_txid_hints_nft_not_payment_human_and_json(
    monkeypatch,
):
    from xrpl.models import NFTokenMint

    _common_reserve_stubs(monkeypatch)
    signed_state = _stub_empty_result_submission(monkeypatch, NFTokenMint, presign_ok=True)
    _stub_not_found_lookup(monkeypatch)

    result = runner.invoke(app, ["reserve"])
    human = strip_ansi(result.output)
    real_txid = str(signed_state["txid"])
    assert real_txid
    assert result.exit_code != 0, human
    assert "mint a second NFT" in human
    assert "payment" not in human.lower()
    assert "<hash>" not in human
    assert f"xrpl-camp verify --tx {real_txid}" in human

    result_json = runner.invoke(app, ["reserve", "--json"])
    doc = json.loads(result_json.stdout)
    assert doc["ok"] is False
    hint = doc["hint"]
    assert "mint a second NFT" in hint
    assert "payment" not in hint.lower()
    assert "<hash>" not in hint
    assert f"xrpl-camp verify --tx {real_txid}" in hint


# ---------------------------------------------------------------------------
# 1b. Mint unresolved WITHOUT a txid
# ---------------------------------------------------------------------------


def test_reserve_mint_unresolved_without_txid_hints_nft_and_explorer_human_and_json(
    monkeypatch,
):
    from xrpl.models import NFTokenMint

    _common_reserve_stubs(monkeypatch)
    _stub_empty_result_submission(monkeypatch, NFTokenMint, presign_ok=False)
    _fail_fetch_tx_if_called(monkeypatch)

    result = runner.invoke(app, ["reserve"])
    human = strip_ansi(result.output)
    assert result.exit_code != 0, human
    assert "mint a second NFT" in human
    assert "payment" not in human.lower()
    assert "verify --tx" not in human
    assert "<hash>" not in human
    assert "explorer" in human.lower() or "NFTs" in human

    result_json = runner.invoke(app, ["reserve", "--json"])
    doc = json.loads(result_json.stdout)
    assert doc["ok"] is False
    hint = doc["hint"]
    assert "mint a second NFT" in hint
    assert "payment" not in hint.lower()
    assert "verify --tx" not in hint
    assert "<hash>" not in hint
    assert "explorer" in hint.lower() or "NFTs" in hint


# ---------------------------------------------------------------------------
# 1c. Burn unresolved WITH a txid
# ---------------------------------------------------------------------------


def test_reserve_burn_unresolved_with_txid_hints_burn_not_mint_or_payment(
    monkeypatch,
):
    from xrpl.models import NFTokenBurn

    _common_reserve_stubs(monkeypatch)
    monkeypatch.setattr(
        transport,
        "mint_nft",
        lambda seed, uri="xrpl-camp", url=None, *, taxon=0: _successful_mint_move(),
    )
    signed_state = _stub_empty_result_submission(monkeypatch, NFTokenBurn, presign_ok=True)
    _stub_not_found_lookup(monkeypatch)

    result = runner.invoke(app, ["reserve"])
    human = strip_ansi(result.output)
    real_txid = str(signed_state["txid"])
    assert real_txid
    assert result.exit_code != 0, human
    assert "settled" in human.lower() or "burn" in human.lower()
    assert "mint a second NFT" not in human
    assert "payment" not in human.lower()
    assert f"xrpl-camp verify --tx {real_txid}" in human

    result_json = runner.invoke(app, ["reserve", "--json"])
    doc = json.loads(result_json.stdout)
    assert doc["ok"] is False
    hint = doc["hint"]
    assert "mint a second NFT" not in hint
    assert "payment" not in hint.lower()
    assert f"xrpl-camp verify --tx {real_txid}" in hint


# ---------------------------------------------------------------------------
# 1d. Burn unresolved WITHOUT a txid
# ---------------------------------------------------------------------------


def test_reserve_burn_unresolved_without_txid_hints_burn_and_explorer(
    monkeypatch,
):
    from xrpl.models import NFTokenBurn

    _common_reserve_stubs(monkeypatch)
    monkeypatch.setattr(
        transport,
        "mint_nft",
        lambda seed, uri="xrpl-camp", url=None, *, taxon=0: _successful_mint_move(),
    )
    _stub_empty_result_submission(monkeypatch, NFTokenBurn, presign_ok=False)
    _fail_fetch_tx_if_called(monkeypatch)

    result = runner.invoke(app, ["reserve"])
    human = strip_ansi(result.output)
    assert result.exit_code != 0, human
    assert "mint a second NFT" not in human
    assert "payment" not in human.lower()
    assert "verify --tx" not in human
    assert "<hash>" not in human
    assert "explorer" in human.lower() or "NFTs" in human

    result_json = runner.invoke(app, ["reserve", "--json"])
    doc = json.loads(result_json.stdout)
    assert doc["ok"] is False
    hint = doc["hint"]
    assert "mint a second NFT" not in hint
    assert "payment" not in hint.lower()
    assert "verify --tx" not in hint
    assert "<hash>" not in hint
    assert "explorer" in hint.lower() or "NFTs" in hint


# ---------------------------------------------------------------------------
# 1 (unit level). `_nft_unresolved_hint` itself, mint vs burn, both branches.
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("operation", ["mint", "burn"])
def test_nft_unresolved_hint_never_mixes_mint_and_burn_wording(operation):
    # `_nft_unresolved_hint` is a pure string-builder (no network, no wallet
    # decoding), so a syntactically valid-looking placeholder address is fine
    # here — unlike the CLI-level tests above, which drive the real wallet
    # and submission path and need a REAL seed.
    account = "rHb9CJAWyB4rj91VRWn96DkukG4bwdtyTh"
    with_txid = transport._nft_unresolved_hint(
        "F" * 64, account=account, operation=operation,
    )
    without_txid = transport._nft_unresolved_hint(
        "", account=account, operation=operation,
    )
    for hint in (with_txid, without_txid):
        assert "payment" not in hint.lower()
        if operation == "mint":
            assert "mint a second NFT" in hint
            assert "settled" not in hint.lower()
        else:
            assert "mint a second NFT" not in hint
            assert "settled" in hint.lower()
    assert f"xrpl-camp verify --tx {'F' * 64}" in with_txid
    assert "verify --tx" not in without_txid
    assert "explorer" in without_txid.lower()


# ---------------------------------------------------------------------------
# 2. `reserve --simulate --json` carries `reserve_measured` (key parity).
# ---------------------------------------------------------------------------


def test_reserve_simulate_json_has_reserve_measured_key_parity_with_live_json(
    monkeypatch, capsys,
):
    # Live path (measured): reuse the plain "everything measured" scenario.
    mint_move = _successful_mint_move()
    burn_move = transport.ReserveMove(
        txid=BURN_TXID,
        engine_result="tesSUCCESS",
        owner_count_before=1,
        owner_count_after=0,
        balance_before=99_999_990,
        balance_after=99_999_980,
        spendable_before=98_799_990,
        spendable_after=98_999_980,
        ledger_index=50002,
        close_time_iso="2026-11-20T00:00:04Z",
        nftoken_id=NFTOKEN_ID,
    )
    monkeypatch.setattr(transport, "assert_safe_network", lambda url=None: 1)
    monkeypatch.setattr(transport, "account_nfts", lambda address, url=None: [])
    monkeypatch.setattr(
        transport, "mint_nft", lambda seed, uri="xrpl-camp", url=None, *, taxon=0: mint_move,
    )
    monkeypatch.setattr(transport, "burn_nft", lambda seed, nftoken_id, url=None: burn_move)
    wallet.save_wallet("rHb9CJAWyB4rj91VRWn96DkukG4bwdtyTh", "sEdV153ReserveTestSeed1234567890")

    live_code = lessons.run_reserve(json_output=True)
    live_doc = json.loads(capsys.readouterr().out)
    assert live_code == 0
    assert live_doc["ok"] is True
    assert live_doc["reserve_measured"] is True

    # Simulate path: no wallet, no network calls at all.
    simulate_code = lessons.run_reserve(dry_run=True, json_output=True)
    simulate_doc = json.loads(capsys.readouterr().out)
    assert simulate_code == 0
    assert simulate_doc["ok"] is True
    assert simulate_doc["simulated"] is True

    # Key parity: both docs carry `reserve_measured` — that was the bug
    # (--simulate --json used to omit the key entirely).
    assert "reserve_measured" in simulate_doc
    assert "reserve_measured" in live_doc

    # Semantics (documented in lessons.py next to the key): `--simulate`
    # makes NO network calls, so nothing was actually measured on a live
    # ledger — False, never True, so a caller cannot mistake the canned
    # simulated numbers for a live observation.
    assert simulate_doc["reserve_measured"] is False


def test_reserve_simulate_json_also_matches_cli_invocation(monkeypatch):
    # The CLI's flag for "simulate" is `--dry-run` (see `cli.py`'s
    # `reserve_cmd`); `run_reserve(dry_run=...)` is what it calls.
    result = runner.invoke(app, ["reserve", "--dry-run", "--json"])
    assert result.exit_code == 0, result.output
    doc = json.loads(result.stdout)
    assert doc["simulated"] is True
    assert doc["reserve_measured"] is False


# ---------------------------------------------------------------------------
# 3. `not_yet_visible` now also catches a stale BURN read.
# ---------------------------------------------------------------------------


def test_reserve_mint_locked_but_burn_stale_sets_not_yet_visible_and_explains_burn(
    monkeypatch, capsys,
):
    # Mint shows the lock correctly (reserve_delta > 0)...
    mint_move = _successful_mint_move()
    # ...but the read right after the burn is stale: owner count and
    # balances look unchanged, as if nothing happened (reserve_delta == 0),
    # even though the burn itself reported tesSUCCESS.
    stale_burn = transport.ReserveMove(
        txid=BURN_TXID,
        engine_result="tesSUCCESS",
        owner_count_before=1,
        owner_count_after=1,
        balance_before=99_999_990,
        balance_after=99_999_990,
        spendable_before=98_799_990,
        spendable_after=98_799_990,
        ledger_index=50002,
        close_time_iso="2026-11-20T00:00:04Z",
        nftoken_id=NFTOKEN_ID,
    )

    monkeypatch.setattr(transport, "assert_safe_network", lambda url=None: 1)
    monkeypatch.setattr(transport, "account_nfts", lambda address, url=None: [])
    monkeypatch.setattr(
        transport, "mint_nft", lambda seed, uri="xrpl-camp", url=None, *, taxon=0: mint_move,
    )
    monkeypatch.setattr(
        transport, "burn_nft", lambda seed, nftoken_id, url=None: stale_burn,
    )
    wallet.save_wallet("rHb9CJAWyB4rj91VRWn96DkukG4bwdtyTh", "sEdV153ReserveTestSeed1234567890")

    result = runner.invoke(app, ["reserve"])
    human = " ".join(strip_ansi(result.output).split())
    assert result.exit_code == 0, human

    # The mint step still shows its own lock correctly...
    mint_section = human[human.index("Step 1: Mint NFT"):human.index("Step 2: Burn NFT")]
    assert "locked" in mint_section

    # ...and the closing note is specific to the burn leg, not the mint leg,
    # and it does not claim the burn released anything it could not see.
    assert "did not show the release yet" in human
    assert "could not be fully measured" in human

    capsys.readouterr()
    code = lessons.run_reserve(json_output=True)
    doc = json.loads(capsys.readouterr().out)
    assert code == 0
    assert doc["ok"] is True
    assert doc["reserve_measured"] is False
    assert doc["reserve_note"] == "not_yet_visible"
