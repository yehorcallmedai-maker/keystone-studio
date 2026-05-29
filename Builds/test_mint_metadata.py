"""
test_mint_metadata.py — Keystone Rung 1 + Rung 2 Test Contract
Rung 1: AC-1 through AC-6, Break cases B-1 and B-2 (34 tests)
Rung 2: AC-RUN-1 through AC-RUN-6 (11 tests)

Run:
    pip install pytest --break-system-packages
    pytest test_mint_metadata.py -v
"""

import json
import os
import sys
import unittest
from io import StringIO
from unittest.mock import MagicMock, patch

import pytest

# ---------------------------------------------------------------------------
# Import the module under test
# ---------------------------------------------------------------------------
sys.path.insert(0, os.path.dirname(__file__))
import mint_metadata as mm


# ---------------------------------------------------------------------------
# Fixtures / helpers
# ---------------------------------------------------------------------------

VALID_NAME      = "Void Portrait #1"
VALID_IMAGE     = "ipfs://bafybeigdyrzt5sfp7udm7hu76uh7y26nf3efuylqabf3oclgtqy55fbzdi"
VALID_AUDIO     = "ipfs://bafybeihykld7uyxzogax6vgyvag42y7464eywpf55gxi54wydfpjbasrhe"
VALID_PROMPT    = "A hyper-realist portrait dissolving into static, rendered at 8K."
VALID_IPFS_HASH = "QmVLwvmGehsrNEvhcCnnsw5RQNseohgEkFNN1848zNzdng"


def make_mock_response(body: dict, status: int = 200):
    """Returns a mock urllib response context manager."""
    raw = json.dumps(body).encode("utf-8")
    mock_resp = MagicMock()
    mock_resp.read.return_value = raw
    mock_resp.__enter__ = lambda s: s
    mock_resp.__exit__ = MagicMock(return_value=False)
    return mock_resp


# ---------------------------------------------------------------------------
# AC-1 — Schema conformance
# ---------------------------------------------------------------------------

class TestSchemaConformance:
    """AC-1: Output JSON must contain required fields in correct types."""

    def test_required_fields_present(self):
        meta = mm.build_metadata(VALID_NAME, VALID_IMAGE, VALID_AUDIO, VALID_PROMPT)
        for field in ("name", "description", "image", "animation_url", "attributes"):
            assert field in meta, f"Missing required field: {field}"

    def test_name_is_string(self):
        meta = mm.build_metadata(VALID_NAME, VALID_IMAGE, VALID_AUDIO, VALID_PROMPT)
        assert isinstance(meta["name"], str)

    def test_description_is_prompt_log(self):
        meta = mm.build_metadata(VALID_NAME, VALID_IMAGE, VALID_AUDIO, VALID_PROMPT)
        assert meta["description"] == VALID_PROMPT

    def test_image_is_ipfs_uri(self):
        meta = mm.build_metadata(VALID_NAME, VALID_IMAGE, VALID_AUDIO, VALID_PROMPT)
        assert meta["image"].startswith("ipfs://")

    def test_animation_url_is_ipfs_uri(self):
        meta = mm.build_metadata(VALID_NAME, VALID_IMAGE, VALID_AUDIO, VALID_PROMPT)
        assert meta["animation_url"].startswith("ipfs://")

    def test_no_external_url(self):
        """Locked contract: external_url must be omitted."""
        meta = mm.build_metadata(VALID_NAME, VALID_IMAGE, VALID_AUDIO, VALID_PROMPT)
        assert "external_url" not in meta

    def test_schema_attributes_present(self):
        """AC-1, AC-6-attr: Fixed attributes must be present verbatim."""
        meta = mm.build_metadata(VALID_NAME, VALID_IMAGE, VALID_AUDIO, VALID_PROMPT)
        assert meta["attributes"] == mm.FIXED_ATTRIBUTES

    def test_attributes_are_list_of_dicts(self):
        meta = mm.build_metadata(VALID_NAME, VALID_IMAGE, VALID_AUDIO, VALID_PROMPT)
        assert isinstance(meta["attributes"], list)
        for attr in meta["attributes"]:
            assert "trait_type" in attr and "value" in attr


# ---------------------------------------------------------------------------
# AC-2 — Pin success + CID return
# ---------------------------------------------------------------------------

class TestPinSuccess:
    """AC-2: HTTP 200 + IpfsHash present → returns ipfs://<hash>."""

    def test_successful_pin_returns_cid(self):
        mock_resp = make_mock_response({"IpfsHash": VALID_IPFS_HASH, "PinSize": 512})
        with patch("urllib.request.urlopen", return_value=mock_resp):
            result = mm.pin_json(
                mm.build_metadata(VALID_NAME, VALID_IMAGE, VALID_AUDIO, VALID_PROMPT),
                VALID_NAME,
                "test-jwt",
            )
        assert result == f"ipfs://{VALID_IPFS_HASH}"

    def test_pinata_payload_structure(self):
        """AC-2: Payload sent to Pinata must contain pinataContent, pinataOptions, pinataMetadata."""
        captured_body = {}

        def fake_urlopen(req):
            captured_body["data"] = json.loads(req.data.decode("utf-8"))
            return make_mock_response({"IpfsHash": VALID_IPFS_HASH})

        with patch("urllib.request.urlopen", side_effect=fake_urlopen):
            mm.pin_json(
                mm.build_metadata(VALID_NAME, VALID_IMAGE, VALID_AUDIO, VALID_PROMPT),
                VALID_NAME,
                "test-jwt",
            )

        body = captured_body["data"]
        assert "pinataContent" in body
        assert "pinataOptions" in body
        assert "pinataMetadata" in body
        assert body["pinataMetadata"]["name"] == f"{VALID_NAME}.json"
        assert body["pinataOptions"]["cidVersion"] == 1

    def test_jwt_sent_as_bearer(self):
        """AC-6: Authorization header must be 'Bearer <jwt>'."""
        captured_headers = {}

        def fake_urlopen(req):
            captured_headers["auth"] = req.get_header("Authorization")
            return make_mock_response({"IpfsHash": VALID_IPFS_HASH})

        with patch("urllib.request.urlopen", side_effect=fake_urlopen):
            mm.pin_json(
                mm.build_metadata(VALID_NAME, VALID_IMAGE, VALID_AUDIO, VALID_PROMPT),
                VALID_NAME,
                "my-secret-jwt",
            )

        assert captured_headers["auth"] == "Bearer my-secret-jwt"


# ---------------------------------------------------------------------------
# AC-3 — Hard error on pin failure
# ---------------------------------------------------------------------------

class TestPinFailure:
    """AC-3: Any failure must exit non-zero. No retries."""

    def test_http_error_exits_nonzero(self):
        import urllib.error
        http_err = urllib.error.HTTPError(
            url=mm.PINATA_ENDPOINT,
            code=401,
            msg="Unauthorized",
            hdrs={},
            fp=MagicMock(read=lambda: b'{"error":"invalid JWT"}'),
        )
        with patch("urllib.request.urlopen", side_effect=http_err):
            with pytest.raises(SystemExit) as exc_info:
                mm.pin_json(
                    mm.build_metadata(VALID_NAME, VALID_IMAGE, VALID_AUDIO, VALID_PROMPT),
                    VALID_NAME,
                    "bad-jwt",
                )
        assert exc_info.value.code == 1

    def test_network_error_exits_nonzero(self):
        import urllib.error
        net_err = urllib.error.URLError(reason="Name or service not known")
        with patch("urllib.request.urlopen", side_effect=net_err):
            with pytest.raises(SystemExit) as exc_info:
                mm.pin_json(
                    mm.build_metadata(VALID_NAME, VALID_IMAGE, VALID_AUDIO, VALID_PROMPT),
                    VALID_NAME,
                    "test-jwt",
                )
        assert exc_info.value.code == 1

    def test_non_json_response_exits_nonzero(self):
        mock_resp = MagicMock()
        mock_resp.read.return_value = b"<html>Bad Gateway</html>"
        mock_resp.__enter__ = lambda s: s
        mock_resp.__exit__ = MagicMock(return_value=False)
        with patch("urllib.request.urlopen", return_value=mock_resp):
            with pytest.raises(SystemExit) as exc_info:
                mm.pin_json(
                    mm.build_metadata(VALID_NAME, VALID_IMAGE, VALID_AUDIO, VALID_PROMPT),
                    VALID_NAME,
                    "test-jwt",
                )
        assert exc_info.value.code == 1


# ---------------------------------------------------------------------------
# AC-4 — Input validation
# ---------------------------------------------------------------------------

class TestInputValidation:
    """AC-4: Empty or malformed inputs must hard-error before network activity."""

    def test_empty_name_exits_nonzero(self):
        with pytest.raises(SystemExit) as exc_info:
            mm.validate_string("", "name")
        assert exc_info.value.code == 1

    def test_whitespace_name_exits_nonzero(self):
        with pytest.raises(SystemExit) as exc_info:
            mm.validate_string("   ", "name")
        assert exc_info.value.code == 1

    def test_empty_prompt_exits_nonzero(self):
        with pytest.raises(SystemExit) as exc_info:
            mm.validate_string("", "prompt-log")
        assert exc_info.value.code == 1

    def test_invalid_cid_exits_nonzero(self):
        """CID without ipfs:// prefix must fail."""
        with pytest.raises(SystemExit) as exc_info:
            mm.validate_cid("QmSomethingWithoutScheme", "image-cid")
        assert exc_info.value.code == 1

    def test_http_url_as_cid_exits_nonzero(self):
        """HTTP URL must not be accepted as a CID — images must be pre-pinned."""
        with pytest.raises(SystemExit) as exc_info:
            mm.validate_cid("https://cdn.midjourney.com/some-image.png", "image-cid")
        assert exc_info.value.code == 1

    def test_empty_cid_exits_nonzero(self):
        with pytest.raises(SystemExit) as exc_info:
            mm.validate_cid("", "audio-cid")
        assert exc_info.value.code == 1

    def test_bare_ipfs_prefix_exits_nonzero(self):
        """Regression: D-1 — 'ipfs://' with no hash must be rejected."""
        with pytest.raises(SystemExit) as exc_info:
            mm.validate_cid("ipfs://", "image-cid")
        assert exc_info.value.code == 1

    def test_valid_cid_passes(self):
        result = mm.validate_cid(VALID_IMAGE, "image-cid")
        assert result == VALID_IMAGE

    def test_valid_string_passes(self):
        result = mm.validate_string(VALID_NAME, "name")
        assert result == VALID_NAME


# ---------------------------------------------------------------------------
# AC-5 — Determinism
# ---------------------------------------------------------------------------

class TestDeterminism:
    """AC-5: Identical inputs must produce byte-for-byte identical JSON."""

    def test_deterministic_json_output(self):
        args = (VALID_NAME, VALID_IMAGE, VALID_AUDIO, VALID_PROMPT)
        first  = mm.serialize_metadata(mm.build_metadata(*args))
        second = mm.serialize_metadata(mm.build_metadata(*args))
        assert first == second

    def test_field_order_is_stable(self):
        """name must appear before description must appear before image, etc."""
        meta = mm.build_metadata(VALID_NAME, VALID_IMAGE, VALID_AUDIO, VALID_PROMPT)
        keys = list(meta.keys())
        assert keys == ["name", "description", "image", "animation_url", "attributes"]

    def test_no_trailing_whitespace_in_serialized_json(self):
        meta = mm.build_metadata(VALID_NAME, VALID_IMAGE, VALID_AUDIO, VALID_PROMPT)
        s = mm.serialize_metadata(meta)
        assert " " not in s.split(":")[0]  # no spaces around separators


# ---------------------------------------------------------------------------
# AC-6 — Credentials isolation
# ---------------------------------------------------------------------------

class TestCredentials:
    """AC-6: JWT must come from env var, never be hardcoded."""

    def test_jwt_missing_exits_nonzero(self):
        env = os.environ.copy()
        env.pop("PINATA_JWT", None)
        with patch.dict(os.environ, env, clear=True):
            with pytest.raises(SystemExit) as exc_info:
                # Simulate main() credential check inline
                jwt = os.environ.get(mm.ENV_JWT_KEY, "").strip()
                if not jwt:
                    mm._die(f"{mm.ENV_JWT_KEY!r} is not set")
        assert exc_info.value.code == 1

    def test_jwt_empty_string_exits_nonzero(self):
        with patch.dict(os.environ, {"PINATA_JWT": "   "}):
            with pytest.raises(SystemExit) as exc_info:
                jwt = os.environ.get(mm.ENV_JWT_KEY, "").strip()
                if not jwt:
                    mm._die(f"{mm.ENV_JWT_KEY!r} is empty")
        assert exc_info.value.code == 1


# ---------------------------------------------------------------------------
# Break case B-1 — IpfsHash absent in HTTP 200 response
# ---------------------------------------------------------------------------

class TestBreakCaseB1:
    """Break-B1: HTTP 200 with no IpfsHash must exit non-zero, never return ipfs://undefined."""

    def test_missing_ipfs_hash_exits_nonzero(self):
        mock_resp = make_mock_response({"PinSize": 512})  # IpfsHash intentionally absent
        with patch("urllib.request.urlopen", return_value=mock_resp):
            with pytest.raises(SystemExit) as exc_info:
                mm.pin_json(
                    mm.build_metadata(VALID_NAME, VALID_IMAGE, VALID_AUDIO, VALID_PROMPT),
                    VALID_NAME,
                    "test-jwt",
                )
        assert exc_info.value.code == 1

    def test_null_ipfs_hash_exits_nonzero(self):
        mock_resp = make_mock_response({"IpfsHash": None})
        with patch("urllib.request.urlopen", return_value=mock_resp):
            with pytest.raises(SystemExit) as exc_info:
                mm.pin_json(
                    mm.build_metadata(VALID_NAME, VALID_IMAGE, VALID_AUDIO, VALID_PROMPT),
                    VALID_NAME,
                    "test-jwt",
                )
        assert exc_info.value.code == 1

    def test_empty_string_ipfs_hash_exits_nonzero(self):
        mock_resp = make_mock_response({"IpfsHash": ""})
        with patch("urllib.request.urlopen", return_value=mock_resp):
            with pytest.raises(SystemExit) as exc_info:
                mm.pin_json(
                    mm.build_metadata(VALID_NAME, VALID_IMAGE, VALID_AUDIO, VALID_PROMPT),
                    VALID_NAME,
                    "test-jwt",
                )
        assert exc_info.value.code == 1


# ---------------------------------------------------------------------------
# Break case B-2 — Policy assertion (non-executable, documented)
# ---------------------------------------------------------------------------

class TestBreakCaseB2:
    """
    Break-B2: HTTP URLs as image/audio inputs are a data integrity risk.
    The script enforces ipfs:// scheme validation (AC-4) which PREVENTS
    HTTP CDN URLs from reaching the pin call. This test confirms the guard
    is in place. The underlying policy risk (CDN URL expiry) is documented
    in the Keystone Report under Known Limitations.
    """

    def test_http_image_url_blocked_before_pin(self):
        with pytest.raises(SystemExit):
            mm.validate_cid("https://cdn.midjourney.com/volatile-image.png", "image-cid")

    def test_http_audio_url_blocked_before_pin(self):
        with pytest.raises(SystemExit):
            mm.validate_cid("https://storage.example.com/interview.mp3", "audio-cid")


# ---------------------------------------------------------------------------
# _die helper
# ---------------------------------------------------------------------------

class TestDieHelper:
    """AC-3: _die must write to stderr and exit with code 1."""

    def test_die_writes_stderr_and_exits_1(self, capsys):
        with pytest.raises(SystemExit) as exc_info:
            mm._die("Something went wrong")
        assert exc_info.value.code == 1
        captured = capsys.readouterr()
        assert "Something went wrong" in captured.err
        assert "ERROR:" in captured.err


# ---------------------------------------------------------------------------
# Rung 2 — AC-RUN-1 through AC-RUN-6: --dry-run flag
# ---------------------------------------------------------------------------

# Helper: build a sys.argv list for main() calls
def _argv(*extra):
    return [
        "mint_metadata",
        "--name",      VALID_NAME,
        "--image-cid", VALID_IMAGE,
        "--audio-cid", VALID_AUDIO,
        "--prompt-log", VALID_PROMPT,
        *extra,
    ]


class TestDryRunFlag:
    """AC-RUN-1: --dry-run is a boolean flag; absent = False; present = True."""

    def test_dry_run_flag_defaults_false(self):
        # KS-TRACE: [AC-RUN-1] | parse_args with no --dry-run → dry_run is False
        with patch("sys.argv", _argv()):
            args = mm.parse_args()
        assert args.dry_run is False

    def test_dry_run_flag_true_when_passed(self):
        # KS-TRACE: [AC-RUN-1] | parse_args with --dry-run → dry_run is True
        with patch("sys.argv", _argv("--dry-run")):
            args = mm.parse_args()
        assert args.dry_run is True


class TestDryRunBehavior:
    """AC-RUN-2 through AC-RUN-6: full behavior of the dry-run path."""

    def test_dry_run_exits_zero(self):
        # KS-TRACE: [AC-RUN-5] | successful dry run must exit 0
        with patch("sys.argv", _argv("--dry-run")):
            with patch.dict(os.environ, {}, clear=True):   # no JWT at all
                with pytest.raises(SystemExit) as exc_info:
                    mm.main()
        assert exc_info.value.code == 0

    def test_dry_run_no_jwt_required(self):
        # KS-TRACE: [AC-RUN-2, Q2, Q4] | dry run with no PINATA_JWT must exit 0,
        #           not exit 1 with a missing-JWT error
        with patch("sys.argv", _argv("--dry-run")):
            with patch.dict(os.environ, {}, clear=True):
                with pytest.raises(SystemExit) as exc_info:
                    mm.main()
        assert exc_info.value.code == 0

    def test_dry_run_prints_json_to_stdout(self, capsys):
        # KS-TRACE: [AC-RUN-4] | stdout must be valid, parseable JSON
        with patch("sys.argv", _argv("--dry-run")):
            with patch.dict(os.environ, {}, clear=True):
                with pytest.raises(SystemExit):
                    mm.main()
        captured = capsys.readouterr()
        parsed = json.loads(captured.out)   # raises if not valid JSON
        assert isinstance(parsed, dict)

    def test_dry_run_stdout_only_clean_json(self, capsys):
        # KS-TRACE: [AC-RUN-4] | stdout must contain NO extra text beyond the
        #           JSON object — no ipfs:// URI, no banners
        with patch("sys.argv", _argv("--dry-run")):
            with patch.dict(os.environ, {}, clear=True):
                with pytest.raises(SystemExit):
                    mm.main()
        captured = capsys.readouterr()
        # Strip trailing newline from print(), then attempt full parse
        stripped = captured.out.strip()
        parsed = json.loads(stripped)
        # Confirm it starts with '{' and ends with '}' — no prefix text
        assert stripped.startswith("{")
        assert stripped.endswith("}")
        # Confirm no ipfs:// URI leaked into stdout
        assert "ipfs://" not in captured.out or parsed.get("image", "").startswith("ipfs://")
        # More specifically: the only ipfs:// strings are field values, not a bare CID line
        lines = [l.strip() for l in captured.out.splitlines() if l.strip()]
        for line in lines:
            # Every line must be part of valid JSON structure, not a bare CID
            assert not line.startswith("ipfs://Qm"), \
                f"Bare CID found on stdout in dry-run: {line!r}"

    def test_dry_run_no_pin_call(self):
        # KS-TRACE: [AC-RUN-3] | urlopen must never be called in dry-run mode
        with patch("sys.argv", _argv("--dry-run")):
            with patch.dict(os.environ, {}, clear=True):
                with patch("urllib.request.urlopen") as mock_urlopen:
                    with pytest.raises(SystemExit):
                        mm.main()
        mock_urlopen.assert_not_called()

    def test_dry_run_json_matches_live_metadata(self, capsys):
        # KS-TRACE: [AC-RUN-6] | JSON printed in dry-run must be content-identical
        #           to what build_metadata returns (same dict, same field values)
        expected = mm.build_metadata(VALID_NAME, VALID_IMAGE, VALID_AUDIO, VALID_PROMPT)
        with patch("sys.argv", _argv("--dry-run")):
            with patch.dict(os.environ, {}, clear=True):
                with pytest.raises(SystemExit):
                    mm.main()
        captured = capsys.readouterr()
        actual = json.loads(captured.out)
        assert actual == expected

    def test_dry_run_stderr_diagnostic_suppressed(self, capsys):
        # KS-TRACE: [Q3, AC-RUN-4] | "--- Metadata to be pinned ---" banner
        #           must NOT appear on stderr in dry-run mode
        with patch("sys.argv", _argv("--dry-run")):
            with patch.dict(os.environ, {}, clear=True):
                with pytest.raises(SystemExit):
                    mm.main()
        captured = capsys.readouterr()
        assert "--- Metadata to be pinned ---" not in captured.err

    def test_dry_run_invalid_input_exits_nonzero(self):
        # KS-TRACE: [AC-RUN-2] | validation still runs in dry-run mode;
        #           invalid CID must exit 1 even with --dry-run present
        with patch("sys.argv", [
            "mint_metadata",
            "--name",      VALID_NAME,
            "--image-cid", "https://not-an-ipfs-cid.com/img.png",  # invalid
            "--audio-cid", VALID_AUDIO,
            "--prompt-log", VALID_PROMPT,
            "--dry-run",
        ]):
            with patch.dict(os.environ, {}, clear=True):
                with pytest.raises(SystemExit) as exc_info:
                    mm.main()
        assert exc_info.value.code == 1


class TestLiveRunRegressions:
    """Regression: live-run behaviour unchanged after Rung 2 changes."""

    def test_live_run_missing_jwt_exits_nonzero(self):
        # KS-TRACE: [AC-6, Q2] | missing JWT is still a hard error on live path
        with patch("sys.argv", _argv()):   # no --dry-run
            with patch.dict(os.environ, {}, clear=True):
                with pytest.raises(SystemExit) as exc_info:
                    mm.main()
        assert exc_info.value.code == 1

    def test_live_run_stderr_diagnostic_present(self, capsys):
        # KS-TRACE: [Q3] | stderr diagnostic IS printed for live runs
        mock_resp = make_mock_response({"IpfsHash": VALID_IPFS_HASH})
        with patch("sys.argv", _argv()):
            with patch.dict(os.environ, {"PINATA_JWT": "test-jwt"}):
                with patch("urllib.request.urlopen", return_value=mock_resp):
                    mm.main()
        captured = capsys.readouterr()
        assert "--- Metadata to be pinned ---" in captured.err

    def test_live_run_prints_cid_to_stdout(self, capsys):
        # Regression: live run still prints ipfs:// CID to stdout
        mock_resp = make_mock_response({"IpfsHash": VALID_IPFS_HASH})
        with patch("sys.argv", _argv()):
            with patch.dict(os.environ, {"PINATA_JWT": "test-jwt"}):
                with patch("urllib.request.urlopen", return_value=mock_resp):
                    mm.main()
        captured = capsys.readouterr()
        assert captured.out.strip() == f"ipfs://{VALID_IPFS_HASH}"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
