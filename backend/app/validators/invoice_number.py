from __future__ import annotations

import re
from typing import Optional

_SEPARATOR_REGEX = re.compile(r"[\s/\-_.]+")


def normalize_invoice_number(invoice_number: Optional[str]) -> Optional[str]:
    """
    Normalize an invoice number for deterministic matching.

    Rules:
    - Strip leading/trailing whitespace and uppercase.
    - Strip common separators (spaces, '/', '-', '_', '.').
    - Preserve leading zeros (zero-stripped suggestions are handled separately later).
    """
    if invoice_number is None or not isinstance(invoice_number, str):
        return None

    stripped = _SEPARATOR_REGEX.sub("", invoice_number.strip().upper())
    return stripped or None
