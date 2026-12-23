import pytest

from app.validators.gstin import validate_gstin


def test_valid_gstin_passes() -> None:
    result = validate_gstin("27AAPFU0939F1ZV")
    assert result.is_valid is True
    assert result.normalized == "27AAPFU0939F1ZV"
    assert result.reason is None


def test_valid_gstin_lowercase_and_whitespace_passes() -> None:
    result = validate_gstin("  27aapfu0939f1zv  ")
    assert result.is_valid is True
    assert result.normalized == "27AAPFU0939F1ZV"


@pytest.mark.parametrize(
    "bad_last_char",
    [c for c in "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ" if c != "V"],
)
def test_mutated_last_character_fails(bad_last_char: str) -> None:
    mutated = f"27AAPFU0939F1Z{bad_last_char}"
    result = validate_gstin(mutated)
    assert result.is_valid is False
    assert result.reason == "GSTIN mod-36 check digit mismatch."


@pytest.mark.parametrize(
    "invalid_gstin",
    [
        None,
        "",
        "   ",
        "27AAPFU0939F1Z",       # too short (14)
        "27AAPFU0939F1ZVV",     # too long (16)
        "00AAPFU0939F1ZV",      # invalid state code 00
        "39AAPFU0939F1ZV",      # invalid state code 39
        "27AAPFU0939F1AV",      # 14th char must be Z
        "27AAPFU0939F0ZV",      # 13th char cannot be 0
        "27AAPFU0939F1Z!",      # non-alphanumeric
    ],
)
def test_invalid_gstin_formats_fail(invalid_gstin: str | None) -> None:
    result = validate_gstin(invalid_gstin)
    assert result.is_valid is False
