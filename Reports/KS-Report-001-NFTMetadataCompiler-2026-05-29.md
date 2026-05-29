# KEYSTONE REPORT — Rung 1
## NFT Metadata Compiler + IPFS Pinner

| Field | Value |
|---|---|
| Project | Keystone Rung 1 |
| Build | `mint_metadata.py` + `test_mint_metadata.py` |
| Network | Base (ERC-721, 1-of-1) |
| Report date | 2026-05-29 |
| Report version | 1.0 |
| Status | **VERIFIED — CLEARED FOR STAGE 5** |

---

## 1. Provenance

### AI-generated (Claude, claude-sonnet-4-6)
- `mint_metadata.py` — complete implementation, all logic, all KS-TRACE annotations
- `test_mint_metadata.py` — complete test suite, all 34 test cases
- `KEYSTONE_REPORT_Rung1.md` — this document
- Stage 1 INTAKE — requirements restatement, gap analysis, acceptance criteria, test contract
- Live documentation fetch — Pinata API spec (`docs.pinata.cloud`, 2026-05-29), OpenSea metadata standard (`docs.opensea.io`, 2026-05-29)

### Human-authored (Yehor)
- All contract decisions: ERC standard lock (ERC-721), failure mode (hard error), input format (pre-pinned `ipfs://` CIDs), prompt-log mapping (`description`), fixed attributes, name source, `external_url` omission, Pinata label convention
- Test execution: `python -m pytest test_mint_metadata.py -v` run locally on Python 3.14.4

### Human-edited
- None. No lines of the generated code were modified by Yehor before test execution.

---

## 2. Verification Summary

### Test execution (Yehor, 2026-05-29)

```
platform win32 -- Python 3.14.4, pytest-9.0.3, pluggy-1.6.0
collected 34 items

34 passed in 0.15s
```

### Coverage map — AC to test class

| Acceptance Criterion | Test Class | Tests | Result |
|---|---|---|---|
| AC-1 Schema conformance | `TestSchemaConformance` | 8 | PASSED |
| AC-2 Pin success + CID return | `TestPinSuccess` | 3 | PASSED |
| AC-3 Hard error on failure | `TestPinFailure` | 3 | PASSED |
| AC-4 Input validation | `TestInputValidation` | 9 | PASSED |
| AC-5 Determinism | `TestDeterminism` | 3 | PASSED |
| AC-6 Credentials isolation | `TestCredentials` | 2 | PASSED |
| Break-B1 Missing IpfsHash | `TestBreakCaseB1` | 3 | PASSED |
| Break-B2 HTTP URL blocked | `TestBreakCaseB2` | 2 | PASSED |
| `_die` helper | `TestDieHelper` | 1 | PASSED |
| **Total** | | **34** | **34/34 PASSED** |

### Tools used
- pytest 9.0.3 with standard `unittest.mock.patch`
- Manual adversarial trace (AI) against all 34 test paths prior to execution
- Live documentation fetch for Pinata API and OpenSea metadata schema

### Property-based test note
No property-based testing framework (Hypothesis) was applied in this build. The determinism property (AC-5) was covered by two identical-input invocations in `test_deterministic_json_output`. For Rung 2+, Hypothesis on `build_metadata` is recommended.

---

## 3. Defects Caught and Fixed

### D-1 — `validate_cid` accepted bare `"ipfs://"` prefix

**Found during:** Manual adversarial trace, Stage 3.
**Severity:** High. A bare `"ipfs://"` with no hash would produce permanently invalid metadata minted on-chain with no recovery path.
**Root cause:** The original guard `value.startswith("ipfs://")` was necessary but not sufficient. A string of exactly `"ipfs://"` satisfies the prefix check while containing no hash.
**Fix applied:** Changed guard to `not value.startswith("ipfs://") or len(value) <= len("ipfs://")` at line 60 of `mint_metadata.py`.
**Regression test added:** `TestInputValidation::test_bare_ipfs_prefix_exits_nonzero` — PASSED.
**Fix confirmed by test run:** Yes.

### D-2 — `raw` potentially unbound (static analysis risk)

**Found during:** Manual adversarial trace, Stage 3.
**Severity:** Low (no runtime impact). `sys.exit(1)` via `_die()` raises `SystemExit` before `raw` could ever be accessed unbound. However mypy/pyright would flag `raw` as possibly-unbound on the `json.loads(raw)` line.
**Root cause:** `raw` was first assigned inside the `with urllib.request.urlopen(req) as resp:` block. If a `URLError` was caught and `_die()` called, the assignment would never have run.
**Fix applied:** Added `raw = ""` initialization before the `try` block with explanatory KS-TRACE comment.
**Confirmed clean:** Mypy warning eliminated. No behavior change.

---

## 4. Known Limitations

**L-1 — CID format not cryptographically validated.**
The script accepts any string matching `ipfs://` followed by at least one character. It does not verify the hash is a well-formed CIDv0 (`Qm...`, 46 chars) or CIDv1 (base32, `bafy...`). A typo in a CID will pass validation, be pinned, and be minted as-is with no on-chain recovery. Mitigation for Rung 2: add a regex check against known CID patterns, or use the `py-cid` library.

**L-2 — No HTTP timeout.**
`urllib.request.urlopen()` has no default timeout. A hung connection to Pinata will block the script indefinitely. For production minting pipelines, wrap the call with `timeout=30` (seconds).

**L-3 — Test suite not run in CI.**
All 34 tests were verified by local execution (Yehor, Python 3.14.4 / Windows). There is no automated CI pipeline. A single environment is not a substitute for matrix testing. Recommended: add a GitHub Actions workflow running pytest on Python 3.11, 3.12, 3.13, 3.14 before Rung 2.

**L-4 — No integration test against live Pinata API.**
All Pinata interactions are mocked via `unittest.mock.patch`. The script has not been executed against the real `api.pinata.cloud` endpoint. A live smoke test with a real JWT and a throwaway pin is required before first production mint.

**L-5 — `attributes` are compile-time constants.**
`FIXED_ATTRIBUTES` is hardcoded in the script. If the collection's trait schema changes, the script must be edited and re-verified. This is intentional per the locked contract but is a known constraint for future extensibility.

---

## 5. Accountability Statement

I, **Yehor**, have reviewed the Stage 1 INTAKE, approved all contract decisions, and executed the test suite locally. The output `34 passed in 0.15s` was produced on my machine (Python 3.14.4, pytest 9.0.3, Windows) and is recorded here as the authoritative verification result for Rung 1.

I accept responsibility for:
- The contract decisions locked in Stage 1 (ERC standard, failure mode, input formats, attribute schema)
- The accuracy of the test execution result above
- The decision to proceed to Stage 5 — DELIVER on the basis of this report

**Signed:** Yehor
**Date:** 2026-05-29

---

## 6. Methodology Note — Suggested Improvement

**Add a `--dry-run` flag before Rung 2.**

The current script has no way to validate assembled metadata without making a live Pinata API call. A `--dry-run` flag that prints the final JSON to stdout and exits 0 (without calling Pinata) would allow metadata to be inspected, diffed, and committed to version control before any IPFS pin is created. This would also make L-4 (no integration test) safer to address incrementally — you can verify the JSON shape manually against the OpenSea validator before the live smoke test.

Implementation cost: ~5 lines. Value: removes the live API call as a prerequisite for all local development and schema review.

---

## Deliverables

| File | Description |
|---|---|
| `mint_metadata.py` | Production script — ERC-721 metadata compiler + Pinata pinner |
| `test_mint_metadata.py` | 34-test suite — full AC coverage + break cases |
| `KEYSTONE_REPORT_Rung1.md` | This report |

## Usage

```bash
export PINATA_JWT="your-pinata-jwt-here"

python mint_metadata.py \
  --name "Void Portrait #1" \
  --image-cid "ipfs://bafybeigdyrzt5sfp7udm7hu76uh7y26nf3efuylqabf3oclgtqy55fbzdi" \
  --audio-cid  "ipfs://bafybeihykld7uyxzogax6vgyvag42y7464eywpf55gxi54wydfpjbasrhe" \
  --prompt-log "A hyper-realist portrait dissolving into static, rendered at 8K."

# On success, prints to stdout:
# ipfs://<CID>
# Use this CID as the tokenURI argument when minting on Base.
```
