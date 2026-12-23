from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Annotated, Any, Optional
from uuid import UUID

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, PlainSerializer


def _validate_money(value: Any) -> Decimal:
    """Parse and validate a monetary value without ever accepting floats or rounding."""
    if isinstance(value, bool):
        raise ValueError("Boolean is not a valid money value.")
    if isinstance(value, float):
        raise ValueError("Float is not allowed for money; pass a string or Decimal.")

    if isinstance(value, Decimal):
        dec = value
    elif isinstance(value, (str, int)):
        raw = value.strip() if isinstance(value, str) else value
        if raw == "":
            raise ValueError("Empty string is not a valid money value.")
        try:
            dec = Decimal(raw)
        except InvalidOperation as exc:
            raise ValueError(f"Invalid decimal money value: {value!r}") from exc
    else:
        raise ValueError(f"Unsupported type for money: {type(value).__name__}")

    if not dec.is_finite():
        raise ValueError("Money value must be finite.")

    exponent = dec.as_tuple().exponent
    if isinstance(exponent, int) and exponent < -2:
        raise ValueError(
            "Money value cannot have more than 2 decimal places; never round silently."
        )

    return dec


def _serialize_money(value: Optional[Decimal]) -> Optional[str]:
    """Serialize Decimal money values as exact strings in JSON responses."""
    if value is None:
        return None
    return format(value, "f")


Money = Annotated[
    Decimal,
    BeforeValidator(_validate_money),
    PlainSerializer(_serialize_money, return_type=Optional[str], when_used="json"),
]


class HealthResponse(BaseModel):
    status: str


class InvoiceLineItem(BaseModel):
    """Extracted or validated invoice line item. Unreadable values are None."""

    model_config = ConfigDict(extra="forbid")

    line_number: Optional[int] = None
    description: Optional[str] = None
    hsn_sac: Optional[str] = None
    quantity: Optional[Decimal] = None
    unit: Optional[str] = None
    unit_price: Optional[Money] = None
    discount: Optional[Money] = None
    taxable_value: Optional[Money] = None
    gst_rate: Optional[Decimal] = None
    cgst: Optional[Money] = None
    sgst: Optional[Money] = None
    igst: Optional[Money] = None
    cess: Optional[Money] = None
    total: Optional[Money] = None


class InvoiceExtracted(BaseModel):
    """
    Purchase invoice payload.

    Contract:
    - Gemini extraction must emit money fields as strings so float rejection applies.
    - Unreadable values must be null (None), never guessed.
    - GSTIN, invoice_number, and hsn_sac are always strings.
    """

    model_config = ConfigDict(extra="forbid")

    supplier_gstin: Optional[str] = None
    supplier_name: Optional[str] = None
    buyer_gstin: Optional[str] = None
    invoice_number: Optional[str] = None
    invoice_date: Optional[date] = None
    place_of_supply: Optional[str] = None
    taxable_value: Optional[Money] = None
    cgst: Optional[Money] = None
    sgst: Optional[Money] = None
    igst: Optional[Money] = None
    cess: Optional[Money] = None
    freight: Optional[Money] = None
    discount: Optional[Money] = None
    round_off: Optional[Money] = None
    tcs: Optional[Money] = None
    total: Optional[Money] = None
    line_items: list[InvoiceLineItem] = Field(default_factory=list)


class InvoiceLineItemResponse(InvoiceLineItem):
    """Typed API response model for persisted line items (numeric read as text)."""

    id: UUID
    invoice_id: UUID
    client_id: UUID
    created_at: datetime


class InvoiceResponse(InvoiceExtracted):
    """Typed API response model for persisted invoices (numeric read as text)."""

    id: UUID
    client_id: UUID
    normalized_invoice_number: Optional[str] = None
    financial_year: Optional[str] = None
    file_hash: Optional[str] = None
    storage_path: Optional[str] = None
    validation_status: str
    validation_reasons: list[str] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime
    line_items: list[InvoiceLineItemResponse] = Field(default_factory=list)
