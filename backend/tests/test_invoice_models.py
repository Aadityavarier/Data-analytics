import json
from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.models.invoice import InvoiceExtracted, InvoiceLineItem


def test_unreadable_fields_default_to_none() -> None:
    invoice = InvoiceExtracted()
    assert invoice.supplier_gstin is None
    assert invoice.buyer_gstin is None
    assert invoice.invoice_number is None
    assert invoice.invoice_date is None
    assert invoice.place_of_supply is None
    assert invoice.taxable_value is None
    assert invoice.cgst is None
    assert invoice.sgst is None
    assert invoice.igst is None
    assert invoice.cess is None
    assert invoice.freight is None
    assert invoice.discount is None
    assert invoice.round_off is None
    assert invoice.tcs is None
    assert invoice.total is None
    assert invoice.line_items == []


def test_string_money_accepted_and_serialized_as_strings() -> None:
    invoice = InvoiceExtracted(
        supplier_gstin="27AAPFU0939F1ZV",
        invoice_number="0042",
        taxable_value="1000.00",
        cgst="90.00",
        sgst="90.00",
        igst="0.00",
        cess="0",
        freight="50.5",
        discount="10.25",
        round_off="-0.25",
        tcs="0.00",
        total="1220.00",
        line_items=[
            InvoiceLineItem(
                line_number=1,
                description="Synthetic Widget",
                hsn_sac="0401",
                quantity=Decimal("2"),
                unit="NOS",
                unit_price="500.00",
                taxable_value="1000.00",
                gst_rate=Decimal("18.00"),
                cgst="90.00",
                sgst="90.00",
                total="1180.00",
            )
        ],
    )
    assert invoice.taxable_value == Decimal("1000.00")
    assert invoice.invoice_number == "0042"
    assert invoice.line_items[0].hsn_sac == "0401"

    dumped = json.loads(invoice.model_dump_json())
    assert dumped["taxable_value"] == "1000.00"
    assert dumped["freight"] == "50.5"
    assert dumped["round_off"] == "-0.25"
    assert dumped["total"] == "1220.00"
    assert dumped["line_items"][0]["unit_price"] == "500.00"


@pytest.mark.parametrize("bad_float", [100.0, 100.55, 0.1])
def test_float_money_is_rejected(bad_float: float) -> None:
    with pytest.raises(ValidationError, match="Float is not allowed"):
        InvoiceExtracted(taxable_value=bad_float)  # type: ignore[arg-type]


@pytest.mark.parametrize("bad_decimal", ["100.123", "0.001", "10.500", Decimal("1.999")])
def test_more_than_two_decimal_places_rejected_without_rounding(
    bad_decimal: str | Decimal,
) -> None:
    with pytest.raises(ValidationError, match="more than 2 decimal places"):
        InvoiceExtracted(total=bad_decimal)  # type: ignore[arg-type]


def test_boolean_money_is_rejected() -> None:
    with pytest.raises(ValidationError, match="Boolean is not a valid money value"):
        InvoiceExtracted(total=True)  # type: ignore[arg-type]
