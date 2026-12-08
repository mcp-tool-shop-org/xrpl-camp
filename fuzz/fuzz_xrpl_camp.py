"""Atheris fuzzing harness for xrpl-camp parsers, validators, proof packs, and state loaders."""

from __future__ import annotations

import contextlib
import json
import os
import sys
import tempfile
from pathlib import Path

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

try:
    import atheris  # type: ignore[import-not-found]
except ImportError:  # pragma: no cover
    atheris = None

if atheris is not None:
    with atheris.instrument_imports():
        from xrpl_camp import (
            certificate,
            cli,
            errors,
            lessons,
            models,
            proof_pack,
            resets,
            transport,
        )
else:
    from xrpl_camp import (
        certificate,
        cli,
        errors,
        lessons,
        models,
        proof_pack,
        resets,
        transport,
    )


def _decode_text(data: bytes) -> str:
    return data.decode("utf-8", errors="replace")


def _try_json(text: str) -> object:
    try:
        return json.loads(text)
    except (json.JSONDecodeError, RecursionError, ValueError):
        return None


def TestOneInput(data: bytes) -> None:
    """Fuzz xrpl-camp offline parsers, validators, proof-pack checks, and state loaders."""
    if not data:
        return

    selector = data[0] % 6
    payload = data[1:]
    text = _decode_text(payload)

    if selector == 0:
        obj = _try_json(text)
        proof_pack.verify_proof_pack(obj)
        proof_pack.online_lookup_plan(obj)
        proof_pack.endpoint_claim(obj, transport.TESTNET_URL)
        if isinstance(obj, dict):
            proof_pack.proof_pack_has_seed(obj)
            lessons_val = obj.get("lessons")
            results = lessons_val if isinstance(lessons_val, list) else []
            with contextlib.suppress(proof_pack.PackGenerationError):
                proof_pack.apply_attestation_warnings(dict(obj), results)
            proof_pack.summarize_online(results)
            proof_pack.batch_summary(results)
            proof_pack.online_exit_code(obj)
            proof_pack.classify_lesson_online(obj, str(obj.get("address", "")), obj)
        return

    if selector == 1:
        obj = _try_json(text)
        certificate._contains_xrpl_seed(obj if obj is not None else text)
        certificate._format_duration(obj if isinstance(obj, (int, float, str)) else text)
        if isinstance(obj, dict):
            with contextlib.suppress(TypeError, ValueError, UnicodeError, RecursionError):
                proof_pack.canonical_json(obj)
            certificate.share_text(obj)
            certificate.render_certificate_text(obj)
        return

    if selector == 2:
        transport.network_label_for_url(text)
        transport.explorer_url_for(text[:64], text)
        transport.explorer_account_url_for(text[:40], text)
        transport.faucet_label(text)
        transport.is_valid_address(text)
        transport._from_hex(text)
        transport._engine_code(text)
        obj = _try_json(text)
        if obj is not None:
            transport._decode_memos(obj)
            transport._decode_memo_type(obj)
            if isinstance(obj, dict):
                transport._ledger_entry_from_tx(obj, "rHb9CJAWyB4rj91VRWn96DkukG4bwdtyTh")
                transport._minted_nftoken_id(obj)
                transport._holds_window(obj, 100)
        return

    if selector == 3:
        dt = resets.parse_time(text)
        resets.announced_reset_after("testnet", dt)
        lessons.validate_memo(text)
        lessons.is_valid_address(text)
        lessons.is_tx_hash(text)
        return

    if selector == 4:
        obj = _try_json(text)
        if isinstance(obj, dict):
            models.LedgerEntry.from_dict(obj)
            models.LessonProgress.from_dict(obj)
        with tempfile.TemporaryDirectory() as tmp:
            state_dir = Path(tmp) / ".xrpl-camp"
            state_dir.mkdir(parents=True, exist_ok=True)
            session_path = state_dir / "session.json"
            session_path.write_bytes(payload)
            old_dir = models.STATE_DIR
            old_session = models.SESSION_FILE
            old_wallet = models.WALLET_FILE
            old_mailbox = models.MAILBOX_FILE
            try:
                models.STATE_DIR = state_dir
                models.SESSION_FILE = session_path
                models.WALLET_FILE = state_dir / "wallet.json"
                models.MAILBOX_FILE = state_dir / "mailbox.json"
                with contextlib.suppress(models.StateFileError):
                    models.Session.load()
            finally:
                models.STATE_DIR = old_dir
                models.SESSION_FILE = old_session
                models.WALLET_FILE = old_wallet
                models.MAILBOX_FILE = old_mailbox
        return

    cli._redact(text)
    err = errors.CampError(
        code=text[:16] or "ERR",
        message=text[:128],
        hint=text[128:256],
        detail=text[256:512],
    )
    err.user_message()
    errors.format_error(err)


def main() -> None:
    if atheris is None:
        raise RuntimeError("atheris is required to run the fuzzer")
    atheris.Setup(sys.argv, TestOneInput)
    atheris.Fuzz()


if __name__ == "__main__":
    main()
