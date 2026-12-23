"""
Two-client RLS & Storage isolation tests against a dedicated test Supabase project.

Requires:
  SUPABASE_TEST_URL
  SUPABASE_TEST_ANON_KEY
  SUPABASE_TEST_SERVICE_ROLE_KEY

Skipped automatically when those env vars are not set.
"""

from __future__ import annotations

import os
import uuid
from typing import Any

import httpx
import pytest

SUPABASE_URL = os.getenv("SUPABASE_TEST_URL", "").rstrip("/")
ANON_KEY = os.getenv("SUPABASE_TEST_ANON_KEY", "")
SERVICE_KEY = os.getenv("SUPABASE_TEST_SERVICE_ROLE_KEY", "")

pytestmark = pytest.mark.skipif(
    not (SUPABASE_URL and ANON_KEY and SERVICE_KEY),
    reason="SUPABASE_TEST_URL, SUPABASE_TEST_ANON_KEY, and SUPABASE_TEST_SERVICE_ROLE_KEY must be set.",
)


def _service_headers() -> dict[str, str]:
    return {
        "apikey": SERVICE_KEY,
        "Authorization": f"Bearer {SERVICE_KEY}",
        "Content-Type": "application/json",
    }


def _user_headers(jwt: str) -> dict[str, str]:
    return {
        "apikey": ANON_KEY,
        "Authorization": f"Bearer {jwt}",
        "Content-Type": "application/json",
    }


def _create_test_user(http: httpx.Client, email: str, password: str) -> tuple[str, str]:
    resp = http.post(
        f"{SUPABASE_URL}/auth/v1/admin/users",
        headers=_service_headers(),
        json={"email": email, "password": password, "email_confirm": True},
    )
    resp.raise_for_status()
    user_id = resp.json()["id"]

    token_resp = http.post(
        f"{SUPABASE_URL}/auth/v1/token?grant_type=password",
        headers={"apikey": ANON_KEY, "Content-Type": "application/json"},
        json={"email": email, "password": password},
    )
    token_resp.raise_for_status()
    return user_id, token_resp.json()["access_token"]


def _rest_insert(
    http: httpx.Client, table: str, payload: dict[str, Any], headers: dict[str, str]
) -> httpx.Response:
    return http.post(
        f"{SUPABASE_URL}/rest/v1/{table}",
        headers={**headers, "Prefer": "return=representation"},
        json=payload,
    )


def _rest_select(
    http: httpx.Client, table: str, query: str, headers: dict[str, str]
) -> httpx.Response:
    return http.get(f"{SUPABASE_URL}/rest/v1/{table}?{query}", headers=headers)


def test_two_client_rls_and_storage_isolation() -> None:
    suffix = uuid.uuid4().hex[:8]
    user_a_id: str | None = None
    user_b_id: str | None = None
    client_a_id: str | None = None
    client_b_id: str | None = None
    storage_paths: list[str] = []

    with httpx.Client(timeout=20.0) as http:
        try:
            # 1. Create two users and sign them in
            user_a_id, jwt_a = _create_test_user(
                http, f"rls-a-{suffix}@example.com", "SyntheticPass!123"
            )
            user_b_id, jwt_b = _create_test_user(
                http, f"rls-b-{suffix}@example.com", "SyntheticPass!123"
            )

            # 2. Seed two clients, memberships, invoices, line items, gstr2b, logs, and storage files
            c_a = _rest_insert(
                http,
                "clients",
                {"name": f"Synthetic Client A {suffix}", "gstin": "27AAPFU0939F1ZV"},
                _service_headers(),
            )
            c_a.raise_for_status()
            client_a_id = c_a.json()[0]["id"]

            c_b = _rest_insert(
                http,
                "clients",
                {"name": f"Synthetic Client B {suffix}", "gstin": "27AAPFU0939F1ZV"},
                _service_headers(),
            )
            c_b.raise_for_status()
            client_b_id = c_b.json()[0]["id"]

            for cid, uid in [(client_a_id, user_a_id), (client_b_id, user_b_id)]:
                m = _rest_insert(
                    http,
                    "client_members",
                    {"client_id": cid, "user_id": uid, "role": "owner"},
                    _service_headers(),
                )
                m.raise_for_status()

            inv_a_id = str(uuid.uuid4())
            inv_b_id = str(uuid.uuid4())

            for inv_id, cid, label in [
                (inv_a_id, client_a_id, "SYN-A-001"),
                (inv_b_id, client_b_id, "SYN-B-001"),
            ]:
                storage_path = f"{cid}/{inv_id}/synthetic.txt"
                storage_paths.append(storage_path)
                up = http.post(
                    f"{SUPABASE_URL}/storage/v1/object/invoices/{storage_path}",
                    headers={
                        "apikey": SERVICE_KEY,
                        "Authorization": f"Bearer {SERVICE_KEY}",
                        "Content-Type": "text/plain",
                    },
                    content=f"synthetic-invoice-{label}".encode(),
                )
                up.raise_for_status()

                inv_resp = _rest_insert(
                    http,
                    "invoices",
                    {
                        "id": inv_id,
                        "client_id": cid,
                        "storage_path": storage_path,
                        "invoice_number": label,
                        "normalized_invoice_number": label.replace("-", ""),
                        "financial_year": "2025-26",
                        "total": "118.00",
                    },
                    _service_headers(),
                )
                inv_resp.raise_for_status()

                li_resp = _rest_insert(
                    http,
                    "invoice_line_items",
                    {
                        "invoice_id": inv_id,
                        "client_id": cid,
                        "line_number": 1,
                        "description": f"Item {label}",
                        "hsn_sac": "998314",
                        "total": "118.00",
                    },
                    _service_headers(),
                )
                li_resp.raise_for_status()

                g2b_resp = _rest_insert(
                    http,
                    "gstr2b_records",
                    {
                        "client_id": cid,
                        "return_period": "2025-11",
                        "supplier_gstin": "27AAPFU0939F1ZV",
                        "invoice_number": label,
                        "normalized_invoice_number": label.replace("-", ""),
                        "total": "118.00",
                    },
                    _service_headers(),
                )
                g2b_resp.raise_for_status()

                log_resp = _rest_insert(
                    http,
                    "extraction_logs",
                    {
                        "client_id": cid,
                        "invoice_id": inv_id,
                        "status": "SUCCEEDED",
                        "model_name": "synthetic-test",
                    },
                    _service_headers(),
                )
                log_resp.raise_for_status()

            # 3. Verify each user CAN read their own seeded rows & storage file
            for jwt, own_cid, other_cid, own_inv, other_inv in [
                (jwt_a, client_a_id, client_b_id, inv_a_id, inv_b_id),
                (jwt_b, client_b_id, client_a_id, inv_b_id, inv_a_id),
            ]:
                hdrs = _user_headers(jwt)
                assert len(_rest_select(http, "clients", f"id=eq.{own_cid}", hdrs).json()) == 1
                assert len(_rest_select(http, "client_members", f"client_id=eq.{own_cid}", hdrs).json()) == 1
                assert len(_rest_select(http, "invoices", f"client_id=eq.{own_cid}", hdrs).json()) == 1
                assert len(_rest_select(http, "invoice_line_items", f"client_id=eq.{own_cid}", hdrs).json()) == 1
                assert len(_rest_select(http, "gstr2b_records", f"client_id=eq.{own_cid}", hdrs).json()) == 1
                assert len(_rest_select(http, "extraction_logs", f"client_id=eq.{own_cid}", hdrs).json()) == 1

                own_file = http.get(
                    f"{SUPABASE_URL}/storage/v1/object/invoices/{own_cid}/{own_inv}/synthetic.txt",
                    headers=hdrs,
                )
                assert own_file.status_code == 200

                # 4. Verify neither user can read the other client's rows or storage file
                assert _rest_select(http, "clients", f"id=eq.{other_cid}", hdrs).json() == []
                assert _rest_select(http, "client_members", f"client_id=eq.{other_cid}", hdrs).json() == []
                assert _rest_select(http, "invoices", f"client_id=eq.{other_cid}", hdrs).json() == []
                assert _rest_select(http, "invoice_line_items", f"client_id=eq.{other_cid}", hdrs).json() == []
                assert _rest_select(http, "gstr2b_records", f"client_id=eq.{other_cid}", hdrs).json() == []
                assert _rest_select(http, "extraction_logs", f"client_id=eq.{other_cid}", hdrs).json() == []

                other_file = http.get(
                    f"{SUPABASE_URL}/storage/v1/object/invoices/{other_cid}/{other_inv}/synthetic.txt",
                    headers=hdrs,
                )
                assert other_file.status_code in (400, 403, 404)

                # 5. Verify neither user can INSERT, UPDATE, or DELETE directly (even on own client)
                ins_inv = _rest_insert(
                    http,
                    "invoices",
                    {"client_id": own_cid, "invoice_number": "HACK-1"},
                    hdrs,
                )
                assert ins_inv.status_code in (401, 403)

                upd_inv = http.patch(
                    f"{SUPABASE_URL}/rest/v1/invoices?id=eq.{own_inv}",
                    headers=hdrs,
                    json={"validation_status": "GREEN"},
                )
                assert upd_inv.status_code in (200, 204, 401, 403)

                del_inv = http.delete(
                    f"{SUPABASE_URL}/rest/v1/invoices?id=eq.{own_inv}",
                    headers=hdrs,
                )
                assert del_inv.status_code in (200, 204, 401, 403)

                # Re-read with service role to confirm data is unchanged
                check = _rest_select(
                    http, "invoices", f"id=eq.{own_inv}", _service_headers()
                ).json()
                assert len(check) == 1
                assert check[0]["validation_status"] == "PENDING"

                # Storage upload & delete must also be blocked
                up_blocked = http.post(
                    f"{SUPABASE_URL}/storage/v1/object/invoices/{own_cid}/{own_inv}/hack.txt",
                    headers={**hdrs, "Content-Type": "text/plain"},
                    content=b"hack",
                )
                assert up_blocked.status_code in (400, 401, 403)

                del_blocked = http.delete(
                    f"{SUPABASE_URL}/storage/v1/object/invoices/{own_cid}/{own_inv}/synthetic.txt",
                    headers=hdrs,
                )
                assert del_blocked.status_code in (400, 401, 403)

        finally:
            for sp in storage_paths:
                http.delete(
                    f"{SUPABASE_URL}/storage/v1/object/invoices/{sp}",
                    headers=_service_headers(),
                )
            for cid in (client_a_id, client_b_id):
                if cid:
                    http.delete(
                        f"{SUPABASE_URL}/rest/v1/clients?id=eq.{cid}",
                        headers=_service_headers(),
                    )
            for uid in (user_a_id, user_b_id):
                if uid:
                    http.delete(
                        f"{SUPABASE_URL}/auth/v1/admin/users/{uid}",
                        headers=_service_headers(),
                    )
