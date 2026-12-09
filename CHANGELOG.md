# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/),
and this project adheres to [Semantic Versioning](https://semver.org/).

## [1.6.2] - 2026-12-08

- chore(security): harden for OpenSSF Scorecard & Best Practices (SHA-pinned GitHub Actions, Dependabot, `CONTRIBUTING.md`, `SECURITY.md`, Dockerfile/transport/proof-pack hardening, and OpenSSF Best Practices badge) (#51, #52, #53)
- test(fuzz): add fuzz harness and corpus regression tests (`fuzz/fuzz_xrpl_camp.py`, `tests/test_fuzz_corpus.py`) (#52)
- ci(release): gate npm publish on binary wait readiness, widen npm verify backoff, and make publish idempotent (#50)
- fix(security): clear HIGH npm advisories in `site/` lockfile and update Atlas map (`1.28.0`) (#48, #49)

## [1.6.1] - 2026-12-01

- feat(cli): add verified boolean to proof verify --json (#42) (#45)
- fix(reserve): mint/burn unresolved hints, simulate reserve_measured parity, and burn visibility (#33) (#46)

## [1.6.0] - 2026-11-13

Testnet and Devnet are wiped on 2026-11-25. This release is for that: a proof
pack made before the wipe is not reported as a forgery afterwards, and the
"history gone" verdict now says what it rests on.

Minor, not patch: `proof verify --online` has a new result status
(`history_unconfirmed`), a new lesson status (`miss_history_unconfirmed`) and a
new field (`history_signal`). A script that branches on the status string
should handle the new one. Exit codes are unchanged.

### Fixed

- **A proof pack from before a full network reset is no longer reported as a
  forgery.** Testnet and Devnet are wiped on 2026-11-25
  ([xrpl.org notice](https://xrpl.org/blog/2026/testnet-devnet-reset)): every
  ledger is deleted and the count starts again. `proof verify --online`
  recognised a missing transaction as "history gone" only when the recorded
  ledger was *older* than the endpoint's earliest one, which is what discarded
  history looks like. After a full reset the recorded ledger is far *newer*
  than anything on the new chain, so the check fell through to "no transaction
  with this hash is on the ledger".
  - A recorded ledger index more than 1,000 ledgers past the endpoint's newest
    one now also reads as history gone: the lesson is reported as
    unverifiable (exit code 3, as before for discarded history), not as
    contradicted (exit code 1). 1,000 ledgers is about an hour of closes, so a
    server a few ledgers behind is not mistaken for a reset.
  - The message now covers both cases: "this endpoint does not hold ledger N,
    where this transaction was recorded as closing: the network was reset or
    its old history was discarded".
  - This is not a pass. A pack whose lessons can't be checked is never
    reported as confirmed; only its hash is left as evidence.
  - A pack that recorded no ledger index for a lesson (made before 1.4.2)
    still can't tell a reset from a fabricated hash, and still says so.

### Changed

- **A "history gone" verdict now names what it rests on, and a claim only
  the pack makes is UNCONFIRMED.** `proof verify --online` decides "history
  gone" from the ledger index recorded in the pack, and anyone can write that
  number. So:
  - `history_signal` is on each lesson and on the result, in `--json`:
    - `announced`: an announced reset of the endpoint's network covers the
      time the lesson was completed (`xrpl_camp/resets.py` lists Testnet and
      Devnet, 2026-11-25). The verdict stays `ledger_history_gone`, shown as
      NO HISTORY, with the reset named.
    - `pack_claim`: only the pack's ledger number says so. New lesson status
      `miss_history_unconfirmed` and result status `history_unconfirmed`,
      shown as **UNCONFIRMED: the pack claims a ledger this endpoint does not
      hold, and nothing else confirms a reset**.
  - Both are exit code 3, as before. Neither is ever a pass, alone or in a
    folder run. When lessons rest on different signals, the weaker one names
    the result.
  - The network is the endpoint's, never one the pack names.
  - **Behaviour change:** before 2026-11-24 10:00 UTC (when the 25th begins
    anywhere), and for any lesson completed after 2026-11-26 12:00 UTC, a
    history miss that read `ledger_history_gone` now reads
    `history_unconfirmed`. The exit code is the same. The earlier wording
    "this is that, not a forgery" is gone: the tool could not know that.

## [1.5.2] - 2026-10-23

### Fixed

- **Signed NFT submissions no longer treat a missing `TransactionResult` as success.**
  When `submit_and_wait` returns without a `TransactionResult` in `meta` during
  `xrpl-camp reserve`, `_submit_signed` now looks up the signed transaction hash
  on the ledger (`_fetch_tx`) before returning: it returns only when the ledger
  confirms a validated `tesSUCCESS`, raises the matching engine failure on a
  validated non-`tesSUCCESS` result, and raises `XRPLSubmissionUnresolved` when
  the transaction is not found, not yet validated, or has no hash to look up.
  The unresolved hint now names the NFT rather than a payment and only offers a
  `verify --tx <txid>` lookup when there is a transaction hash (pointing to the
  account's NFTs on the explorer when there is no hash).
- **`xrpl-camp reserve --json` reports `"reserve_measured"` explicitly.**
  When the ledger read right after the mint does not yet show the new owner
  reserve (`not_yet_visible`), `reserve --json` now sets `"reserve_measured": false`
  (and `"reserve_measured": true` when the reserve change is measured), and the
  human-readable note says `"could not be measured this time"`.
- **`xrpl-camp proof verify` output consistency (`--online` and Windows paths).**
  `summarize_online` now counts every transaction lookup that received a ledger
  response in `online.checked` (not only `ok` lookups, so a contradicted pack no
  longer reports `checked: 0` alongside `total_lookups: 1`), `proof verify --online --json`
  replaces the offline-only `"Run this same command with --online..."` prompt in
  top-level `message` with the hash result plus the online verdict, and `file`
  (and `folder`) paths are formatted with forward slashes across platforms.
- **Standalone binary build recipe and CI runner parity.**
  `BUILD.md` now includes the `direct_url.json` cleanup step and `uv run --no-sync pyinstaller`
  invocation used in `.github/workflows/publish.yml`, `publish.yml` pins `uv`
  (`0.11.18`) and managed CPython (`3.12.13`) in `/opt/uv-python`, and
  `.polyglot-terms.json` lists the project's product, command, and protocol
  names.

## [1.5.1] - 2026-10-23

### Fixed

- **Standalone release binaries no longer bundle a PEP 610 `direct_url.json` build record.**
  `publish.yml` now strips `*.dist-info/direct_url.json` from the build virtual
  environment after `uv pip install .`, invokes PyInstaller via
  `uv run --no-sync pyinstaller` so `uv` does not re-sync the project as an
  editable install, and verifies each built binary archive with
  `scripts/check_bundle.py` to fail the build if any `direct_url.json` entry is
  present.

## [1.5.0] - 2026-10-22

Wires the remaining CLI surfaces from the 1.4.0 build (issue #14): the owner
reserve walkthrough, the plain-text keepsake certificate and share block, and
dated verification receipts in proof packs.

### Added

- **`xrpl-camp reserve`** — mints an `xrpl-camp` NFT and burns it in the same
  run so you can watch `OwnerCount`, total balance and spendable XRP move side
  by side. Balance moves only by the two transaction fees (~20 drops);
  spendable XRP drops by the owner reserve increment (`locked`) on the mint and
  returns (`released`) on the burn. Any leftover `xrpl-camp` NFT from an
  interrupted run is burned first. Supports `--dry-run` (simulated numbers,
  zero network calls) and `--json` (one JSON document, progress to stderr).
- **`xrpl-camp certificate --format json|text` and share block** — `--format text`
  writes `xrpl_camp_certificate.txt` (a human-readable narrative keepsake)
  alongside `xrpl_camp_certificate.json` and `xrpl_camp_proof_pack.json`, using
  the same seed-leak guard, atomic temp-file write and unique `.bak` backup
  path. Sealing a certificate (via `certificate` or Lesson 6 in `start`) now
  prints a plain-text copy-to-share block with the explorer link and `proof verify`
  command.
- **`xrpl-camp proof verify <file> --online --record`** — appends a dated,
  self-reported verification receipt to `pack["verifications"]` when the ledger
  confirms the pack (outside the SHA-256 seal, so the original `sha256` stays
  intact) and re-verifies the file after writing. Refuses tampered packs without
  modifying the file, and refuses `--record` without `--online`, on a folder, or
  under `--dry-run`.

### Changed

- `@mcptoolshop/npm-launcher` dependency range updated from `1.1.1` to
  `^1.2.0`, passing `--version` and `--help` through to the binary.
- `XRPLUnfundedAccount` now exits `1` (a user error) rather than `2`, matching
  `unfunded_error()` and the documented exit codes wherever an unfunded account
  is reported (including Lesson 4's `send` and `reserve`).
- `proof verify --online --record` appends a receipt only on a `confirmed`
  ledger check; unconfirmed outcomes (`contradicted`, `unknown`,
  `ledger_history_gone`, `nothing_to_check`) leave the pack untouched.
- `proof verify --json` errors that come before the hash check now report
  `"hash_match": null`, not `false`.

## [1.4.2] - 2026-10-22

From an outside review of v1.4.1 and a live run of the whole course on the XRPL
Testnet.

### Fixed

- **A payment is never sent twice.** Stopping the program (Ctrl-C) in the few
  seconds after lesson 4 submitted its payment lost the record of it. The
  payment still landed, and the next `start` sent the same memo to the ledger a
  second time. The payment's hash is now saved, in its own file, before it is
  submitted, and nothing is submitted without it. The next run looks it up
  first: if it landed, it is recorded; if it could still land, or the server
  no longer holds the ledgers it could be in, nothing new is sent; only once
  it can never land is it sent again.
- **`support-bundle` no longer includes your home folder.** With
  `XRPL_CAMP_HOME` set to a full path, the bundle's `environment.json` held
  that path, account name included, though the bundle said it had none. It is
  now redacted like every other path.
- **`proof verify <folder> --online` checks the ledger.** For a folder,
  `--online` and `--rpc-url` were ignored, so a forged pack with a recomputed
  hash passed a facilitator's batch check. Every pack whose hash holds is now
  checked against the ledger and marked VERIFIED, UNVERIFIABLE or FAILED. The
  exit code is 1 if any pack fails, 3 if some could not be checked, else 0.
- **`proof verify --online --json` prints one JSON document.** A single file
  printed two, and progress lines landed before the JSON; progress now goes to
  stderr. A pack the ledger contradicts is `"valid": false`, with
  `"hash_match": true`, and a folder counts it as failed.
- **`--dry-run` never goes online.** `proof verify --online` under `--dry-run`
  made network calls; it now says it skipped them. A dry run no longer says
  "Account funded" or "Written to the ledger".
- **Ctrl-C shows "Paused, your progress is saved"** again. The message had
  stopped appearing.
- **`fund` says when it didn't ask the faucet.** A wallet that already holds
  test XRP isn't funded again, but the output said it was.
- **Explorer links follow your endpoint.** Devnet links go to the Devnet
  explorer, and a custom endpoint gets no link instead of a Testnet one that
  leads nowhere. Testnet without a trailing slash, Clio and Devnet are no
  longer recorded as "custom" in the certificate and proof pack.
- **The real file paths are shown** when `XRPL_CAMP_HOME` is set, instead of
  `.xrpl-camp/`.
- **A newer proof pack format is checked, not refused.** `proof verify`
  accepts any `xrpl-camp-proof-pack-v*`, checks its hash, and says it doesn't
  know that version, for a file or a folder.
- **`reset` with no keyboard attached cancels** instead of crashing.
- **A damaged state file is a clear error**, and it is logged for
  `support-bundle`, instead of a crash.
- **`try`'s replay case explains its code.** The preview answers
  `telCAN_NOT_QUEUE`; a real resend is refused with `tefPAST_SEQ`.
- **Session state:**
  - a second send no longer claims it created the mailbox account;
  - a wallet created by another process is kept;
  - the state lock's file is always removed;
  - wallet files are written under the lock.

### Changed

- The pinned GitHub Actions are updated (#11).
- CI holds test coverage at its measured level, so it can't slip.

### Removed

- An unused second copy of the `try` experiments in `transport.py`.

## [1.4.1] - 2026-09-09

### Fixed

- The container's unmounted-`/work` warning went to **stdout**. It is a warning
  about the environment, not output of the command being run, and on stdout it
  corrupts anything piping the container — `docker run ... --version | awk` gets
  the second word of the warning instead of the version. It demonstrated this
  on the v1.4.0 release itself, failing that release's own image-verification
  step against an image that was perfectly good. Now on stderr.

  The v1.4.0 image is otherwise fine and was not re-pushed: a published tag
  should not mutate under anyone who already pulled it.

- The release check that this broke now matches the version line by name rather
  than by field position, so warning text on the stream cannot be mistaken for
  a version again.

- `.gitattributes` pins LF on `*.sh`, the `Dockerfile` and the entrypoint. A
  shell script checked out with CRLF on Windows makes the shebang
  `#!/bin/sh
`; Linux then fails with "no such file or directory" naming the
  *script*, so it reads like a missing file rather than a line-ending problem.
  CI never saw it — a Linux runner checks out LF and builds fine — so it was
  visible only to a contributor building the image on Windows.

## [1.4.0] - 2026-09-09

A dogfood swarm took this repo from "green CI, dead product" to something that
works. 166 findings audited, 150 fixed, across six waves.

### The three defects that made every shipped channel broken

- **Lesson 4 could not execute.** `send_memo_payment` built a Payment whose
  sender and destination were the same account. xrpl-py 5.x refuses to
  construct it and the ledger would reject it, so lessons 4, 5 and 6 were
  unreachable. Lesson 4 now pays a second "mailbox" wallet the learner also
  owns, funded at the live base reserve — so the payment *creates an account*,
  which the transaction metadata proves.
- **Lesson 5 rendered blank.** `lookup_tx` read `Amount`/`Destination`/
  `Account`/`Fee`/`Memos` from the top level of the `tx` response; under
  rippled API v2 they live in `tx_json`, and `Amount` is `DeliverMax`. The
  parser now reads the right level, keeps a v1 fallback, checks
  `is_successful()`, and pins `api_version` so the shape cannot drift silently
  again.
- **The guided flow had no failure gate.** Against a dead endpoint, all three
  network lessons failed and the tool still wrote a SHA-256-sealed proof pack
  and printed "you funded it, wrote to the ledger, and verified it" — exit 0.
  Lessons now return an explicit result, a failure halts the run, and the
  certificate refuses to seal a record whose prerequisites did not complete.

None of this was visible to CI, because no test in the suite imported `xrpl`
at all.

### Added

- `xrpl-camp read` — your entries read back **off the ledger**; an address
  reads anyone else's; a hash reads one transaction
- `xrpl-camp try` — seven deliberate failures against the live network via the
  `simulate` RPC: no signature, no submission, zero drops. The receipt is the
  lesson — which failures would have reached the ledger and cost you, and how
  the three-letter result prefix tells you which *before* you press send
- `xrpl-camp proof verify --online` — resolves every transaction the pack names
  and checks it exists, was sent by the pack's address, carries the claimed
  memo, and succeeded. Verification never queries the endpoint named inside the
  pack under test
- `proof verify <folder>` — verify a whole workshop at once
- Docker image at `ghcr.io/mcp-tool-shop-org/xrpl-camp`, which warns when
  `/work` is unmounted rather than silently discarding the learner's record
- `--version`, `--yes` (non-interactive), `--verbose`, `--memo` on `start`
- Python 3.13 support, tested in CI

### Changed

- Every transport exception carries a structured `CampError`. The layer above
  could previously distinguish two of eight and collapsed the rest into
  "the network is flaky, retry" — so a corrupt seed was reported as a faucet
  outage, and a wrong-network refusal as congestion
- Retry exists and is bounded, and only the faucet and reads go through it. A
  payment is never retried: a submission whose ledger window lapsed may already
  be on the ledger, and re-sending would write the learner's memo twice
- Lesson 5 credits only a transaction the learner actually sent. Previously a
  hash copied off the explorer completed the lesson
- The reserve is visible; the fee is described honestly as **destroyed**, not
  "paid to validators"
- `verify_proof_pack` no longer claims the pack "can't be faked" — the hash
  detects accidental edits, the ledger is the thing nobody can forge

### Fixed

- Corrupt state produced raw tracebacks from most commands; all 13 such paths
  now exit cleanly with a code and a hint
- `--memo "note [v1]"` displayed something different from what it wrote to the
  ledger
- Unicode output crashed on cp1252 consoles, including the shipped Windows
  binary
- Seed-leak guards were defined and never called; they now run fail-closed
- State writes are atomic; the seed file is 0600 on POSIX

### Release plumbing

`publish.yml` had not run since 2026-03-19. It was not failing — it was not
firing. `release-binaries.yml` created the GitHub Release as `GITHUB_TOKEN`,
and GitHub does not cascade workflow triggers from `GITHUB_TOKEN`-raised
events, so `on: release: published` never fired. Confirmed by authorship:
v1.3.1 and v1.0.6 were released by `github-actions[bot]` and neither published;
v1.1.0 was released by a human and did. Compounding it, the pinned SHA for
`pypa/gh-action-pypi-publish` did not exist in that repository at all (HTTP
422) — a fabricated 40-character value built from a correct 16-character
prefix, introduced after the last successful publish, so it had never run.

**What that meant for anyone installing this tool:**

- PyPI served **1.1.0** from 2026-03-19 until this release
- npm served **1.3.2**, a version that exists nowhere in git and has no tag,
  no release, and no changelog entry. Its launcher pinned the v1.3.1 binaries,
  so `npx` ran 1.3.1 while reporting 1.3.2
- Every channel shipped the broken lesson flow described above

Now: one tag push runs `publish.yml` (binaries → GitHub Release → PyPI →
**verify the registry actually serves it**) and `release.yml` (npm via OIDC
trusted publishing). Both filenames are load-bearing for their registry's
trusted publisher and are commented as such. A publish that silently no-ops
fails loudly instead.

## [1.3.1] - 2026-04-15

### Changed

- Lesson closers: replaced 6 identical "What you just proved:" lines with distinct progression markers (✓ Foundation set → ✓ Identity created → ✓ Account funded → ✓ Written to the ledger → ✓ Independently verified → ✓ Record sealed)
- Lesson 2 panel: added "Your seed stays on this machine" reassurance
- Lesson 3 panel: added "nothing at risk" to Testnet money description
- Guided flow welcome: "No sign-ups" replaces "No accounts"
- Completion banner: reworked as retrospective checklist with celebratory tone
- Dry-run completion: shortened and softened
- Reset: added Testnet-data reassurance, "Clean slate" replaces "Reset complete"
- README: added positioning section ("Why this instead of a generic tutorial") and workshop/classroom section
- Landing page: sharper hero copy, workshop-ready features, npx install, status/proof commands in table
- Handbook: updated voice across getting-started, lessons, and index pages
- GitHub repo metadata: updated description and topics

### Added

- `npm/` directory: @mcptoolshop/xrpl-camp npm wrapper for `npx` distribution
- Published @mcptoolshop/xrpl-camp v1.3.1 to npm

## [1.3.0] - 2026-04-15

### Added

- `status --detail` — expanded view with wallet state, session timing, last activity, txids, and next-step hint
- Lesson 6 completion bundle — certificate, proof pack, explorer link, and verify hint in one coherent panel
- 4 new tests for `status --detail` behavior

### Changed

- README: updated commands table (proof verify, status --detail), dry-run section (non-mutating semantics), proof pack section (verify command)
- Handbook: getting-started (dry-run semantics), reference (proof verify, status --detail), proof-pack (verification command)
- Lesson 6 output restructured from log lines to a green completion panel

## [1.2.1] - 2026-04-15

### Changed

- Lesson 4: memo triple-view shows plain text, hex encoding, and amount/fee explanation
- Lesson 5: explorer URL elevated as independent witness ("You don't have to trust this tool")
- Lesson 5: memo field labeled "Memo (readback)" to complete the encoding round trip

## [1.2.0] - 2026-04-15

### Added

- `DryRunSession` — dry-run is now a non-mutating execution mode with zero disk writes
- `ExecutionMode` enum — centralized mode gating instead of scattered conditionals
- `xrpl-camp proof verify <file>` — local proof pack integrity verification (pass/fail, hash, schema, address, lesson count)
- `--json` flag on `proof verify` for machine-readable output
- 5 typed transport exceptions: `XRPLConnectionError`, `XRPLAccountNotFound`, `XRPLUnfundedAccount`, `XRPLTransactionFailed`, `XRPLMalformedResponse`
- Wallet in-memory cache for dry-run mode (no `.xrpl-camp/` writes)
- Reset command guard — refuses to run in dry-run mode
- 27 new tests covering dry-run semantics, proof verification CLI, and transport exceptions

### Changed

- Dry-run no longer creates wallet files, session files, certificates, or proof packs
- Dry-run guided flow uses `DryRunSession` (ephemeral) instead of `Session` (persisted)
- Lesson 6 in dry-run explicitly refuses artifacts with `⚠ SIMULATION` message
- Completion banner in dry-run shows yellow "Simulation" panel instead of green "Complete"
- `get_balance()` raises typed exceptions instead of silently returning 0
- `fund_wallet()`, `send_memo_payment()`, `lookup_tx()` distinguish connection errors from transaction failures
- Lessons 3–5 map typed transport exceptions to specific `CampError` messages (connection vs faucet vs lookup vs balance)
- Standalone `--dry-run` commands (`fund`, `send`, `verify`) use `DryRunSession.from_existing()` to read but never write

### Fixed

- Dry-run `start` no longer creates `.xrpl-camp/wallet.json` during lesson 2
- Dry-run `start` no longer persists session progress or completion state
- Dry-run `start` no longer writes certificate or proof pack files in lesson 6
- `get_balance()` no longer hides connection failures, unfunded accounts, or malformed responses behind a zero balance

## [1.1.1] - 2026-03-25

### Added

- 3 version consistency tests (semver, >= 1.0.0, CHANGELOG)
- SHA-pinned GitHub Actions in all 4 workflows

## [1.1.0] - 2026-03-19

### Added

- Auto-resume: `start` skips completed lessons and picks up where you left off
- Interactive memo prompt: guided flow asks what you want to write on the ledger
- Lesson timing: each lesson tracks start time and duration
- `status` command: rich visual checklist with completion times and next-up marker
- Total training duration shown in certificate, proof pack, and completion banner
- `Session.total_duration()` and `Session.get_progress()` helpers
- 19 new tests covering timing, status, auto-resume, and backward compat

### Changed

- Certificate includes `duration_seconds` when timing data is available
- Guided flow shows "Welcome back" when resuming, early-exits when all 6 done
- Bumped to v1.1.0 (new features, fully backward-compatible session format)

## [1.0.0] - 2026-03-02

### Added

- Shipcheck compliance (SHIP_GATE.md, SCORECARD.md, verify script)
- Landing page via @mcptoolshop/site-theme
- README translations (8 languages)

### Changed

- Promoted to v1.0.0 (production-stable)
- Development Status classifier: Alpha → Production/Stable

## [0.2.0] - 2026-03-02

### Added

- Dry-run mode (`--dry-run`) for `start`, `fund`, `send`, and `verify` commands
- Proof pack generation (`xrpl_camp_proof_pack.json`) with SHA-256 integrity hash
- `reset` command with typed "RESET" confirmation
- Endpoint override via `XRPL_CAMP_RPC_URL` environment variable
- Structured error handling (`CampError` with code, message, hint, retryable)
- Brand logo in README

## [0.1.0] - 2026-03-02

### Added

- 6-lesson guided flow: mental model, create wallet, fund, send payment, verify, certificate
- CLI via Typer + Rich console output
- Testnet wallet creation and funding
- Self-payment with custom memo
- Transaction verification and lookup
- Certificate generation (no private keys exposed)
- Session persistence and state management
- SECURITY.md with threat model
- CI workflow (Python 3.11 + 3.12, ruff, pytest)
- 47 offline tests
