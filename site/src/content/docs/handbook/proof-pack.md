---
title: Proof Pack
description: What the certificate and proof pack prove — and what they don't.
sidebar:
  order: 3
---

Finishing XRPL Camp writes two files into your working directory:

- `xrpl_camp_certificate.json` — the human-readable record of what you did
- `xrpl_camp_proof_pack.json` — the same events plus a SHA-256 hash and the ledger references needed to check them

Both are safe to share. Neither contains your seed; generation refuses to write a file that appears to contain one.

## The honest version of what the hash does

The proof pack carries a SHA-256 hash computed over its own contents.

That hash detects an **accidental** edit — a truncated download, a text editor that reformatted the JSON, a field someone changed by hand and forgot to account for.

It is **not a signature**, and on its own it does not prove the pack is genuine. Anyone can change a field and recompute the hash using the same public function this tool uses. That was demonstrated during development: a pack was edited to claim a different address, its hash was re-sealed, and offline verification reported it as valid.

An earlier version of this tool claimed the certificate was "SHA-256 verifiable so it can't be faked." That was false, and it has been removed rather than softened.

## What actually cannot be faked

The transactions.

```bash
xrpl-camp proof verify xrpl_camp_proof_pack.json --online
```

This resolves every transaction the pack names against the XRP Ledger and checks four things per transaction:

1. it exists
2. it was sent by the address the pack claims
3. it carries the memo the pack claims
4. it closed successfully and is validated

The forged pack above — the one that passes the offline hash check — fails this immediately, because the ledger says the transaction was sent by somebody else.

## Two things this check gets right that are easy to get wrong

**It never trusts the endpoint named in the pack.** The pack records which RPC endpoint the run used, and that is displayed as context. It is not used as the oracle. A forged pack can name a server its author controls, and such a server will happily confirm a transaction that never existed — this was tested. Verification queries the public Testnet, or an endpoint you pass with `--rpc-url`.

**A missing transaction is not automatically fraud.** The XRPL Testnet is periodically reset (next on **2026-11-25**, [xrpl.org notice](https://xrpl.org/blog/2026/testnet-devnet-reset)), and when that happens perfectly honest transactions stop resolving. The pack records each transaction's ledger index, so the tool can see that the endpoint no longer holds that ledger. It cannot see whether the transaction was ever in it: the ledger index is the pack's own word. So the outcome names what it rests on:

| Outcome | Exit code | Meaning |
|---------|-----------|---------|
| confirmed | 0 | the ledger agrees with the pack |
| contradicted | 1 | the ledger disagrees — something in this pack is not true |
| ledger history gone | 3 | an announced reset covers the time the lesson was completed, and the endpoint does not hold its ledger; unverifiable, not disproven (`history_signal: announced`) |
| history unconfirmed | 3 | the endpoint does not hold the ledger the pack records, and only the pack says so; shown as **UNCONFIRMED** (`history_signal: pack_claim`) |
| unknown | 3 | the endpoint could not be reached |

Neither history outcome is a pass. A pack listing made-up transactions dated before a reset reads the same as an honest one, and anyone can write a ledger number into a pack, so in both cases only the pack's hash is left as evidence. `--json` carries `history_signal` on each lesson and on the result; when lessons rest on different signals, the weaker one (`pack_claim`) names the result.

Exit 3 means *could not check*, and it is deliberately not the same as *checked and failed*. Conflating them would make a flaky wifi connection look like an accusation.

## Offline stays the default

```bash
xrpl-camp proof verify xrpl_camp_proof_pack.json
```

Plain `proof verify` makes **zero network calls**. It works on a plane, in a locked-down classroom, and in an air-gapped lab. `--online` is strictly opt-in, and under `--dry-run` it says it skipped the network instead of calling it.

Add `--json` to either form for machine-readable output.

## For facilitators

```bash
xrpl-camp proof verify ./submissions --online
```

Point it at a folder and it verifies every pack in it. With `--online`, every pack whose hash holds is also checked against the ledger and marked VERIFIED, UNVERIFIABLE, UNCONFIRMED or FAILED. The exit code is 1 if any pack fails, 3 if some could not be checked, and 0 otherwise. That is how you confirm a room of thirty people finished without trusting thirty screenshots.

With `--json`, a file or a folder prints exactly one JSON document, and progress goes to stderr. A pack the ledger contradicts reads `"valid": false` with `"hash_match": true`.

**`valid` means "not contradicted". It does not mean "verified".** `valid` is `false` only when the hash does not match or the ledger contradicts the pack. It stays `true` whenever the ledger could not confirm the pack: an unreachable endpoint (`unknown`), ledger history gone, or history unconfirmed. To know that the ledger confirmed every lesson, read the exit code (`0`) or `online.status` (`confirmed`). Do not read `valid` alone: a pack with made-up transactions can be `"valid": true` with exit code 3.

`"verified"` says that directly, next to `"valid"`, for a single file and for each pack in a folder's `"packs"` array. It is `true` only when `--online` ran and the ledger answered `confirmed` (and the hash held — a tampered pack is never `"verified": true`). It is `false` for `contradicted` (where `"valid"` is also `false`) and for `unknown`, `ledger_history_gone`, `history_unconfirmed`, and `nothing_to_check` (which stay `"valid": true`) — so `"verified"` is the field to read when "the ledger actually confirmed this" is the question. Run `proof verify` **without** `--online` and the key is **omitted** entirely, rather than printing a `false` that would misreport "not checked" as "checked and failed".

A pack in a newer format than this version knows (`xrpl-camp-proof-pack-v*`) is still checked: its hash is verified, and the output says the version is unknown.

## Verification receipts (`--record`)

```bash
xrpl-camp proof verify xrpl_camp_proof_pack.json --online --record
```

Passing `--record` alongside `--online` on a single valid proof pack appends a dated entry to `verifications` inside the file and writes it back atomically **only when the ledger confirms the pack** (`confirmed`). If the online check is `contradicted`, `unknown`, `ledger_history_gone`, or `nothing_to_check`, no receipt is added and the file is left untouched.

Because `verifications` sits outside the SHA-256 hash, appending a receipt leaves `sha256` unchanged, and the file continues to pass `xrpl-camp proof verify`. A tampered pack whose hash does not match is refused before any network call and is left byte-for-byte unchanged.

Receipts are **self-reported log lines**, not cryptographic signatures:

- Each receipt records when a copy of the tool ran `--online`, which endpoint it queried, and what the ledger answered on that date.
- Every receipt carries a built-in disclaimer (`"self_reported": true`), stating explicitly that it sits outside the seal and proves nothing on its own.
- Having more receipts is never a score or a level. Its only use is historical context after a Testnet reset, when someone who checked the pack while the ledger history was still live wants a dated note of what they saw.

## Longevity

The Testnet is reset from time to time, and the transactions in your pack will eventually stop resolving. That is a property of a test network, not a flaw in the record — the pack keeps the ledger indices and close times, so a reader years from now can tell that these events were real and that the network they lived on has since been rebuilt.

On Mainnet, the same mechanism would be permanent. That is the thing the lessons are actually teaching.
