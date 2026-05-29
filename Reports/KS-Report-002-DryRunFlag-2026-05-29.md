# KEYSTONE REPORT — Rung 2
## `--dry-run` Flag for mint_metadata.py

| Field | Value |
|---|---|
| Project | Keystone Rung 2 |
| Build | `mint_metadata.py` (modified) + `test_mint_metadata.py` (extended) |
| Parent build | Keystone Rung 1 — `KEYSTONE_REPORT_Rung1.md` |
| Network | Base (ERC-721, 1-of-1) |
| Report date | 2026-05-29 |
| Report version | 1.0 |
| Status | **VERIFIED — CLEARED FOR STAGE 5** |

---

## 1. Provenance

### AI-generated (Claude, claude-sonnet-4-6)

**New code in `mint_metadata.py`:**
- `format_metadata_pretty(metadata: dict) -> str` — new helper function, 2 lines of logic
- `--dry-run` argument block in `parse_args()` — 9 lines
- Dry-run branch in `main()` — 7 lines of logic + KS-TRACE comments
- JWT check relocated from top of `main()` to the live-only path — same logic, new position
- Docstring and exit-code table updated

**No existing functions were modified.** `validate_cid`, `validate_string`, `build_metadata`, `serialize_metadata`, `pin_json`, `_die` are byte-for-byte identical to Rung 1.

**New tests in `test_mint_metadata.py`:**
- `TestDryRunFlag` — 2 tests (AC-RUN-1)
- `TestDryRunBehavior` — 8 tests (AC-RUN-2 through AC-RUN-6)
- `TestLiveRunRegressions` — 3 tests (live-path regression coverage)
- Docstring updated to reflect Rung 2 scope

**This report** — `KEYSTONE_REPORT_Rung2.md`

### Human-authored (Yehor)
- All contract decisions locked in Stage 1 INTAKE:
  - Output format: pretty-print, `indent=2`, `ensure_ascii=True`
  - JWT not required in `--dry-run` mode
  - stderr diagnostic suppressed in `--dry-run` mode
  - Q4 adversarial case: valid inputs + `--dry-run` + no `PINATA_JWT` → exit 0
- Test execution: `python -m pytest test_mint_metadata.py -v` on Python 3.14.4

### Human-edited
- None. Zero lines of generated code were modified before test execution.

---

## 2. Verification Summary

### Test execution (Yehor, 2026-05-29)

```
platform win32 -- Python 3.14.4, pytest-9.0.3, pluggy-1.6.0
rootdir: D:\Keystone\Builds
collected 47 items

47 passed in 0.16s
```

### Coverage map — AC to test

| Acceptance Criterion | Test Class | Tests | Result |
|---|---|---|---|
| AC-RUN-1 Flag presence and default | `TestDryRunFlag` | 2 | PASSED |
| AC-RUN-2 Validation still runs in dry-run | `TestDryRunBehavior` | 1 | PASSED |
| AC-RUN-3 Pinata API never called | `TestDryRunBehavior` | 1 | PASSED |
| AC-RUN-4 Stdout is clean JSON only | `TestDryRunBehavior` | 3 | PASSED |
| AC-RUN-5 Exit code 0 on success | `TestDryRunBehavior` | 2 | PASSED |
| AC-RUN-6 Content identical to live metadata | `TestDryRunBehavior` | 1 | PASSED |
| Q2/Q4 No JWT required in dry-run | `TestDryRunBehavior` | 1 | PASSED |
| Live path regressions | `TestLiveRunRegressions` | 3 | PASSED |
| **Rung 2 subtotal** | | **13** | **13/13 PASSED** |
| **Rung 1 carry-forward** | all Rung 1 classes | 34 | PASSED |
| **Total** | | **47** | **47/47 PASSED** |

### Tools and methods used
- pytest 9.0.3, `unittest.mock.patch` and `patch.dict`
- `capsys` fixture for stdout/stderr isolation
- Manual adversarial trace (AI) executed before test run, covering all 13 new test paths
- `mock_urlopen.assert_not_called()` for AC-RUN-3 (no-socket guarantee)

### Scope note
The Rung 2 change set is narrow by design: one new helper function, one new argparse flag, one conditional branch in `main()`, and a relocated `if not jwt` guard. The functional core (`pin_json`, `build_metadata`, `validate_*`, `serialize_metadata`) is untouched. Test isolation between dry-run and live paths is verified by the `TestLiveRunRegressions` class, which confirms live behaviour is identical to Rung 1 after the restructuring of `main()`.

---

## 3. Defects Caught and Fixed

**No defects were found in this build.**

### Why zero defects is acceptable here

This requires a direct answer rather than silence, because "no defects found" can mean either "the build is clean" or "the verification was shallow."

In this case the explanation is structural: Rung 2 adds a branch, not logic. The dry-run path consists of three operations — validate inputs (existing, unmodified code), call `build_metadata` (existing, unmodified code), print the result and exit. There is no new algorithmic logic that could harbour a latent bug. The only new decision point is the `if args.dry_run:` branch itself, and its correctness is directly observable: if the branch is entered, exactly one `print` and one `sys.exit(0)` execute; nothing else can happen.

The one non-trivial design decision — relocating the JWT guard from the top of `main()` to the live-only path — was the primary target of adversarial scrutiny. The trace confirmed that `sys.exit(0)` fires on the dry-run path before the JWT block is reached under all valid-input conditions, and `test_dry_run_no_jwt_required` verifies this on live hardware. The inverse regression (`test_live_run_missing_jwt_exits_nonzero`) confirms the guard still fires correctly on the live path.

Zero defects found after genuine adversarial review of a narrow, well-bounded change is the expected outcome, not a suspicious one.

---

## 4. Known Limitations

Limitations L-1 through L-5 from `KEYSTONE_REPORT_Rung1.md` are inherited unchanged. Rung 2 does not address any of them.

**L-6 — `--dry-run` output is not schema-validated against the OpenSea standard.**
The dry-run JSON is printed and visually inspectable, but the script does not run the output through any automated schema validator. A developer using `--dry-run | python -m json.tool` will confirm valid JSON but not ERC-721 compliance. For Rung 3, consider piping dry-run output through a lightweight `jsonschema` check against the locked field contract.

**L-7 — Pretty-print and compact serializations are not tested for field-value equivalence.**
`test_dry_run_json_matches_live_metadata` confirms that `json.loads(format_metadata_pretty(m)) == m` (round-trip identity). It does not compare `format_metadata_pretty` output to `serialize_metadata` output byte-for-byte, because they are intentionally different formats. The content equivalence is guaranteed by Python's `json` module — `json.dumps` with different formatting options produces different bytes but identical parsed objects. This is a known and acceptable divergence, not a gap.

---

## 5. Accountability Statement

I, **Yehor**, have reviewed the Stage 1 INTAKE for Rung 2, approved all contract decisions (output format, JWT exemption, stderr suppression, Q4 adversarial case), and executed the complete test suite locally.

The output `47 passed in 0.16s` was produced on my machine (Python 3.14.4, pytest 9.0.3, Windows) and is recorded here as the authoritative verification result for Rung 2.

I accept responsibility for:
- The contract decisions locked in Rung 2 Stage 1 INTAKE
- The accuracy of the 47/47 test execution result above
- The decision to carry forward all five Rung 1 known limitations without resolution
- The decision to proceed to Stage 5 — DELIVER on the basis of this report

**Signed:** Yehor
**Date:** 2026-05-29

---

## 6. Methodology Note — Suggested Improvement

**Introduce a `KEYSTONE_REPORT_Template.md` and a report linter before Rung 3.**

Both Rung 1 and Rung 2 reports were written from the constitution prose description rather than a structured template file. The reports are consistent because the same author produced both, but consistency is currently enforced by convention, not by tooling. By Rung 3 — when the build will be more complex and the report sections more substantive — a machine-readable template with required section markers would allow a one-line lint check (`python lint_report.py KEYSTONE_REPORT_Rung3.md`) to confirm that no section is missing, that a test count is present, and that the accountability statement contains the expected fields.

Implementation cost: one template file + ~30 lines of linting script. Value: the Keystone Report becomes self-enforcing across rungs, contributors, and future projects. The standard survives the original author.

---

## Deliverables

| File | Rung | Description |
|---|---|---|
| `mint_metadata.py` | 1 + 2 | Production script — ERC-721 metadata compiler + Pinata pinner + `--dry-run` |
| `test_mint_metadata.py` | 1 + 2 | 47-test suite — full AC coverage, break cases, regressions |
| `KEYSTONE_REPORT_Rung1.md` | 1 | Rung 1 attestation |
| `KEYSTONE_REPORT_Rung2.md` | 2 | This report |

## Usage

```bash
# Dry run — inspect metadata before committing to a live pin
python mint_metadata.py \
  --name "Void Portrait #1" \
  --image-cid "ipfs://bafybeigdyrzt5sfp7udm7hu76uh7y26nf3efuylqabf3oclgtqy55fbzdi" \
  --audio-cid  "ipfs://bafybeihykld7uyxzogax6vgyvag42y7464eywpf55gxi54wydfpjbasrhe" \
  --prompt-log "A hyper-realist portrait dissolving into static, rendered at 8K." \
  --dry-run

# Pipe to jq for formatted inspection
python mint_metadata.py [args] --dry-run | jq .

# Live pin — requires PINATA_JWT
export PINATA_JWT="your-pinata-jwt-here"
python mint_metadata.py \
  --name "Void Portrait #1" \
  --image-cid "ipfs://bafybeig..." \
  --audio-cid  "ipfs://bafybei..." \
  --prompt-log "A hyper-realist portrait dissolving into static, rendered at 8K."

# On success, prints to stdout:
# ipfs://<CID>
# Use this as the tokenURI argument when minting on Base.
```
