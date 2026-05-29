"""
mint_metadata.py — Keystone Rung 1 + Rung 2
Assembles ERC-721-compliant NFT metadata JSON and pins it to IPFS via Pinata.

Usage (live pin):
    python mint_metadata.py \
        --name "Piece Title" \
        --image-cid "ipfs://bafy..." \
        --audio-cid  "ipfs://bafy..." \
        --prompt-log "Full verbatim AI prompt used to generate this image."

Usage (dry run — no pin, no JWT required):
    python mint_metadata.py \
        --name "Piece Title" \
        --image-cid "ipfs://bafy..." \
        --audio-cid  "ipfs://bafy..." \
        --prompt-log "Full verbatim AI prompt." \
        --dry-run

Environment:
    PINATA_JWT — Pinata API JWT (Bearer token). Required for live pins only.
                 Never required in --dry-run mode. Never hardcode.

Exit codes:
    0 — success: live pin prints ipfs://<CID> to stdout;
                 dry run prints metadata JSON to stdout
    1 — any failure (validation, network, API error, missing IpfsHash)
"""

import argparse
import json
import os
import sys
import urllib.request
import urllib.error

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

PINATA_ENDPOINT = "https://api.pinata.cloud/pinning/pinJSONToIPFS"

# KS-TRACE: [AC-6] | assumption: JWT is always injected via env, never argv |
#           test: test_jwt_missing_exits_nonzero
ENV_JWT_KEY = "PINATA_JWT"

# KS-TRACE: [AC-1, AC-6-attr] | assumption: attributes are fixed for this
#           collection per locked contract; not user-configurable at CLI |
#           test: test_schema_attributes_present
FIXED_ATTRIBUTES = [
    {"trait_type": "Generator", "value": "AI Generative"},
    {"trait_type": "Audio Component", "value": "Interview Included"},
]


# ---------------------------------------------------------------------------
# Input validation
# ---------------------------------------------------------------------------

def validate_cid(value: str, field_name: str) -> str:
    # KS-TRACE: [AC-4] | assumption: valid CID starts with "ipfs://"; empty
    #           string or wrong scheme is a hard error |
    #           test: test_invalid_cid_exits_nonzero
    value = value.strip()
    if not value:
        _die(f"--{field_name} is required and must not be empty.")
    # KS-TRACE: [AC-4, Defect-D1-fix] | assumption: bare "ipfs://" with no hash
    #           is invalid; len guard added after startswith check |
    #           test: test_bare_ipfs_prefix_exits_nonzero
    if not value.startswith("ipfs://") or len(value) <= len("ipfs://"):
        _die(
            f"--{field_name} must be a pre-pinned ipfs:// CID with a hash "
            f"(got: {value!r}). Pin your media first."
        )
    return value


def validate_string(value: str, field_name: str) -> str:
    # KS-TRACE: [AC-4] | assumption: name and prompt-log are non-empty strings;
    #           whitespace-only is treated as empty |
    #           test: test_empty_name_exits_nonzero, test_empty_prompt_exits_nonzero
    value = value.strip()
    if not value:
        _die(f"--{field_name} is required and must not be empty.")
    return value


# ---------------------------------------------------------------------------
# JSON assembly
# ---------------------------------------------------------------------------

def build_metadata(name: str, image_cid: str, audio_cid: str, prompt_log: str) -> dict:
    # KS-TRACE: [AC-1, AC-5] | assumption: field order is fixed here so that
    #           identical inputs always produce identical JSON bytes (no dict
    #           insertion randomness); Python 3.7+ dicts are insertion-ordered |
    #           test: test_deterministic_json_output
    #
    # Schema source: docs.opensea.io/docs/metadata-standards (fetched 2026-05-29)
    # Standard: ERC-721, 1-of-1 fine art. No external_url per locked contract.
    return {
        "name": name,
        "description": prompt_log,
        "image": image_cid,
        "animation_url": audio_cid,
        "attributes": FIXED_ATTRIBUTES,
    }


def serialize_metadata(metadata: dict) -> str:
    # KS-TRACE: [AC-5] | assumption: sort_keys=False preserves insertion order
    #           from build_metadata; separators strip whitespace for
    #           byte-determinism across platforms |
    #           test: test_deterministic_json_output
    return json.dumps(metadata, separators=(",", ":"), ensure_ascii=True)


def format_metadata_pretty(metadata: dict) -> str:
    # KS-TRACE: [AC-RUN-4, AC-RUN-6] | assumption: pretty-print uses the same
    #           metadata dict produced by build_metadata, so content is
    #           byte-for-byte identical to what would reach pinataContent in a
    #           live run; indent=2 and ensure_ascii=True per locked contract Q1 |
    #           test: test_dry_run_json_matches_live_metadata
    return json.dumps(metadata, indent=2, ensure_ascii=True)


# ---------------------------------------------------------------------------
# Pinata API call
# ---------------------------------------------------------------------------

def pin_json(metadata: dict, name: str, jwt: str) -> str:
    # KS-TRACE: [AC-2] | assumption: Pinata endpoint is stable at
    #           api.pinata.cloud/pinning/pinJSONToIPFS (verified 2026-05-29);
    #           cidVersion=1 produces a CIDv1 hash |
    #           test: test_successful_pin_returns_cid
    payload = {
        "pinataOptions": {"cidVersion": 1},
        "pinataMetadata": {"name": f"{name}.json"},
        # KS-TRACE: [AC-1] | assumption: pinataContent carries the full
        #           ERC-721 metadata object verbatim |
        #           test: test_pinata_payload_structure
        "pinataContent": metadata,
    }

    body = json.dumps(payload).encode("utf-8")

    req = urllib.request.Request(
        PINATA_ENDPOINT,
        data=body,
        headers={
            "Content-Type": "application/json",
            # KS-TRACE: [AC-6] | assumption: JWT is Bearer token format per
            #           Pinata v1 API spec |
            #           test: test_jwt_sent_as_bearer
            "Authorization": f"Bearer {jwt}",
        },
        method="POST",
    )

    # KS-TRACE: [Defect-D2-fix] | assumption: raw initialized to "" so static
    #           analysers (mypy/pyright) do not flag it as possibly-unbound;
    #           at runtime _die() raises SystemExit before raw could be used
    #           unbound, but explicit init is safer and self-documenting |
    #           test: test_network_error_exits_nonzero (confirms no NameError)
    raw = ""
    try:
        with urllib.request.urlopen(req) as resp:
            raw = resp.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        # KS-TRACE: [AC-3] | assumption: any non-2xx is a hard, non-retrying
        #           error per locked contract Q1 |
        #           test: test_http_error_exits_nonzero
        body_detail = exc.read().decode("utf-8", errors="replace")
        _die(
            f"Pinata API error {exc.code} {exc.reason}.\n"
            f"Response body: {body_detail}"
        )
    except urllib.error.URLError as exc:
        # KS-TRACE: [AC-3] | assumption: network-level failure (DNS, timeout)
        #           is also a hard error |
        #           test: test_network_error_exits_nonzero
        _die(f"Network error reaching Pinata: {exc.reason}")

    try:
        response = json.loads(raw)
    except json.JSONDecodeError:
        _die(f"Pinata returned non-JSON response: {raw!r}")

    # KS-TRACE: [AC-2, Break-B1] | assumption: HTTP 200 does NOT guarantee
    #           IpfsHash is present; must explicitly guard against missing key |
    #           test: test_missing_ipfs_hash_exits_nonzero
    ipfs_hash = response.get("IpfsHash")
    if not ipfs_hash:
        _die(
            f"Pinata returned HTTP 200 but IpfsHash is absent or empty.\n"
            f"Full response: {raw}"
        )

    return f"ipfs://{ipfs_hash}"


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def parse_args() -> argparse.Namespace:
    # KS-TRACE: [AC-4] | assumption: all four arguments are mandatory; argparse
    #           enforces presence, validate_* functions enforce non-emptiness |
    #           test: test_missing_arg_exits_nonzero
    parser = argparse.ArgumentParser(
        prog="mint_metadata",
        description=(
            "Assemble ERC-721 metadata JSON for a 1-of-1 AI art piece "
            "and pin it to IPFS via Pinata."
        ),
    )
    parser.add_argument(
        "--name",
        required=True,
        help="Human-supplied title of the artwork (becomes metadata.name).",
    )
    parser.add_argument(
        "--image-cid",
        required=True,
        dest="image_cid",
        help="Pre-pinned IPFS CID of the generative AI image (ipfs://...).",
    )
    parser.add_argument(
        "--audio-cid",
        required=True,
        dest="audio_cid",
        help="Pre-pinned IPFS CID of the audio interview (ipfs://...).",
    )
    parser.add_argument(
        "--prompt-log",
        required=True,
        dest="prompt_log",
        help="Verbatim AI prompt log (mapped to metadata.description).",
    )
    # KS-TRACE: [AC-RUN-1] | assumption: --dry-run is a boolean flag defaulting
    #           to False; when absent all existing Rung 1 behaviour is unchanged |
    #           test: test_dry_run_flag_defaults_false
    parser.add_argument(
        "--dry-run",
        action="store_true",
        dest="dry_run",
        default=False,
        help=(
            "Assemble and print metadata JSON to stdout without calling "
            "the Pinata API. PINATA_JWT is not required in this mode."
        ),
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    # KS-TRACE: [AC-RUN-2, AC-4] | assumption: input validation runs in BOTH
    #           dry-run and live modes; invalid inputs always exit 1 regardless
    #           of --dry-run; JWT is NOT checked here — see branch below |
    #           test: test_dry_run_invalid_input_exits_nonzero
    name      = validate_string(args.name,      "name")
    image_cid = validate_cid(args.image_cid,    "image-cid")
    audio_cid = validate_cid(args.audio_cid,    "audio-cid")
    prompt    = validate_string(args.prompt_log, "prompt-log")

    # KS-TRACE: [AC-1, AC-5] — assemble metadata (shared by both paths)
    metadata = build_metadata(name, image_cid, audio_cid, prompt)

    if args.dry_run:
        # KS-TRACE: [AC-RUN-3] | assumption: pin_json is never called on this
        #           path; no socket is opened; no JWT is read |
        #           test: test_dry_run_no_pin_call
        #
        # KS-TRACE: [AC-RUN-4] | assumption: stdout receives ONLY the pretty
        #           JSON — no headers, no ipfs:// URI, no other text — so the
        #           output can be piped directly to jq or a schema validator |
        #           test: test_dry_run_stdout_only_clean_json
        #
        # KS-TRACE: [AC-RUN-6] | assumption: format_metadata_pretty uses the
        #           same metadata dict that would reach pinataContent in a live
        #           run, so content identity is guaranteed |
        #           test: test_dry_run_json_matches_live_metadata
        #
        # KS-TRACE: [Q3] | assumption: stderr diagnostic block is suppressed
        #           entirely in dry-run mode; stdout is clean JSON only |
        #           test: test_dry_run_stderr_diagnostic_suppressed
        print(format_metadata_pretty(metadata))
        # KS-TRACE: [AC-RUN-5] | assumption: successful dry run exits 0 |
        #           test: test_dry_run_exits_zero
        sys.exit(0)

    # --- Live pin path only below this line ---

    # KS-TRACE: [AC-6, Q2] | assumption: PINATA_JWT is only required for live
    #           pins; the check is intentionally placed AFTER the dry-run branch
    #           so --dry-run works with no credentials present |
    #           test: test_live_run_missing_jwt_exits_nonzero
    jwt = os.environ.get(ENV_JWT_KEY, "").strip()
    if not jwt:
        _die(
            f"Environment variable {ENV_JWT_KEY!r} is not set or is empty. "
            "Export your Pinata JWT before running this script."
        )

    # Diagnostic: show the exact JSON that will be pinned before the API call.
    # KS-TRACE: [Q3] | assumption: stderr diagnostic is emitted for live runs
    #           only; suppressed in dry-run mode (handled in branch above) |
    #           test: test_live_run_stderr_diagnostic_present
    print("--- Metadata to be pinned ---", file=sys.stderr)
    print(
        json.dumps(metadata, indent=2, ensure_ascii=True),
        file=sys.stderr,
    )
    print("-----------------------------", file=sys.stderr)

    # KS-TRACE: [AC-2, AC-3] — pin and hard-error on any failure
    cid_uri = pin_json(metadata, name, jwt)

    # AC-2: on success, print the ipfs:// URI to stdout for downstream use
    print(cid_uri)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _die(message: str) -> None:
    # KS-TRACE: [AC-3] | assumption: all fatal errors route through here so
    #           exit code 1 is guaranteed and message always goes to stderr |
    #           test: test_die_writes_stderr_and_exits_1
    print(f"ERROR: {message}", file=sys.stderr)
    sys.exit(1)


if __name__ == "__main__":
    main()
