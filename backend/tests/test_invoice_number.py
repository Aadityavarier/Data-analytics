import pytest

from app.validators.invoice_number import normalize_invoice_number


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("INV/2025-26/0042", "INV2025260042"),
        ("  inv - 2025 / 0042 ", "INV20250042"),
        ("000123", "000123"),
        ("FY25.INV_009", "FY25INV009"),
        ("abc123", "ABC123"),
    ],
)
def test_normalize_invoice_number_strips_separators_and_preserves_zeros(
    raw: str, expected: str
) -> None:
    assert normalize_invoice_number(raw) == expected


@pytest.mark.parametrize("raw", [None, "", "   ", "---///   "])
def test_normalize_invoice_number_empty_returns_none(raw: str | None) -> None:
    assert normalize_invoice_number(raw) is None
