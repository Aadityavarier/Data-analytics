from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional

_GSTIN_CHARSET = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
_GSTIN_REGEX = re.compile(r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]$")

# Valid Indian GST state/jurisdiction codes: 01-38, 97 (Other Territory), 99 (Centre)
_VALID_STATE_CODES = {f"{i:02d}" for i in range(1, 39)} | {"97", "99"}


@dataclass(frozen=True)
class GstinValidationResult:
    is_valid: bool
    normalized: Optional[str]
    reason: Optional[str] = None


def compute_gstin_check_digit(gstin_prefix_14: str) -> str:
    """Compute the mod-36 check digit for the first 14 characters of a GSTIN."""
    if len(gstin_prefix_14) != 14:
        raise ValueError("Expected exactly 14 characters for GSTIN prefix.")

    total = 0
    for idx, ch in enumerate(gstin_prefix_14):
        code_point = _GSTIN_CHARSET.find(ch)
        if code_point == -1:
            raise ValueError(f"Invalid character in GSTIN: {ch!r}")
        factor = 1 if idx % 2 == 0 else 2
        product = code_point * factor
        quotient, remainder = divmod(product, 36)
        total += quotient + remainder

    check_code = (36 - (total % 36)) % 36
    return _GSTIN_CHARSET[check_code]


def validate_gstin(gstin: Optional[str]) -> GstinValidationResult:
    """Validate Indian GSTIN format, state code, and mod-36 check digit."""
    if gstin is None or not isinstance(gstin, str):
        return GstinValidationResult(is_valid=False, normalized=None, reason="GSTIN is missing.")

    cleaned = gstin.strip().upper()
    if not cleaned:
        return GstinValidationResult(is_valid=False, normalized=None, reason="GSTIN is empty.")

    if len(cleaned) != 15:
        return GstinValidationResult(
            is_valid=False,
            normalized=cleaned,
            reason=f"GSTIN must be 15 characters, got {len(cleaned)}.",
        )

    if not _GSTIN_REGEX.match(cleaned):
        return GstinValidationResult(
            is_valid=False,
            normalized=cleaned,
            reason="GSTIN does not match required alphanumeric structure.",
        )

    state_code = cleaned[:2]
    if state_code not in _VALID_STATE_CODES:
        return GstinValidationResult(
            is_valid=False,
            normalized=cleaned,
            reason=f"Invalid GSTIN state code: {state_code}.",
        )

    expected_check = compute_gstin_check_digit(cleaned[:14])
    if cleaned[14] != expected_check:
        return GstinValidationResult(
            is_valid=False,
            normalized=cleaned,
            reason="GSTIN mod-36 check digit mismatch.",
        )

    return GstinValidationResult(is_valid=True, normalized=cleaned, reason=None)
