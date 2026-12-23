-- =============================================================================
-- 0001_initial_schema.sql
-- GST Purchase Invoice Intake & Verification MVP
--
-- Security model:
--   - Signed-in users (authenticated) have SELECT-only access scoped by client_id.
--   - All INSERT / UPDATE / DELETE privileges are revoked from anon & authenticated.
--   - All writes go through FastAPI using SUPABASE_SERVICE_ROLE_KEY after
--     verifying the user's JWT and client_members membership.
--   - clients and client_members are admin-provisioned only.
-- =============================================================================

CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- -----------------------------------------------------------------------------
-- 1. Tables
-- -----------------------------------------------------------------------------

CREATE TABLE public.clients (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    name text NOT NULL,
    gstin text,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE public.client_members (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    client_id uuid NOT NULL REFERENCES public.clients(id) ON DELETE CASCADE,
    user_id uuid NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    role text NOT NULL DEFAULT 'member' CHECK (role IN ('owner', 'admin', 'member')),
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (client_id, user_id)
);

CREATE INDEX idx_client_members_user_id ON public.client_members (user_id);

CREATE TABLE public.invoices (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    client_id uuid NOT NULL REFERENCES public.clients(id) ON DELETE CASCADE,
    storage_path text,
    file_hash text,
    supplier_gstin text,
    supplier_name text,
    buyer_gstin text,
    invoice_number text,
    normalized_invoice_number text,
    financial_year text,
    invoice_date date,
    place_of_supply text,
    taxable_value numeric(14, 2),
    cgst numeric(14, 2),
    sgst numeric(14, 2),
    igst numeric(14, 2),
    cess numeric(14, 2),
    freight numeric(14, 2),
    discount numeric(14, 2),
    round_off numeric(14, 2),
    tcs numeric(14, 2),
    total numeric(14, 2),
    validation_status text NOT NULL DEFAULT 'PENDING'
        CHECK (validation_status IN ('PENDING', 'GREEN', 'AMBER', 'REJECTED')),
    validation_reasons jsonb NOT NULL DEFAULT '[]'::jsonb,
    reviewed_by uuid REFERENCES auth.users(id),
    reviewed_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT uq_invoices_id_client_id UNIQUE (id, client_id)
);

CREATE INDEX idx_invoices_client_id ON public.invoices (client_id);
CREATE INDEX idx_invoices_lookup
    ON public.invoices (client_id, supplier_gstin, normalized_invoice_number, financial_year);

CREATE TABLE public.invoice_line_items (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    invoice_id uuid NOT NULL,
    client_id uuid NOT NULL,
    line_number integer,
    description text,
    hsn_sac text,
    quantity numeric(14, 4),
    unit text,
    unit_price numeric(14, 2),
    discount numeric(14, 2),
    taxable_value numeric(14, 2),
    gst_rate numeric(5, 2),
    cgst numeric(14, 2),
    sgst numeric(14, 2),
    igst numeric(14, 2),
    cess numeric(14, 2),
    total numeric(14, 2),
    created_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT fk_line_items_invoice_client
        FOREIGN KEY (invoice_id, client_id)
        REFERENCES public.invoices (id, client_id)
        ON DELETE CASCADE
);

CREATE INDEX idx_invoice_line_items_client_invoice
    ON public.invoice_line_items (client_id, invoice_id);

CREATE TABLE public.gstr2b_records (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    client_id uuid NOT NULL REFERENCES public.clients(id) ON DELETE CASCADE,
    return_period text NOT NULL,
    supplier_gstin text NOT NULL,
    supplier_name text,
    invoice_number text NOT NULL,
    normalized_invoice_number text NOT NULL,
    invoice_date date,
    place_of_supply text,
    taxable_value numeric(14, 2),
    cgst numeric(14, 2),
    sgst numeric(14, 2),
    igst numeric(14, 2),
    cess numeric(14, 2),
    total numeric(14, 2),
    itc_availability text,
    source_file_name text,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX idx_gstr2b_records_lookup
    ON public.gstr2b_records (client_id, supplier_gstin, normalized_invoice_number, return_period);

CREATE TABLE public.extraction_logs (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    client_id uuid NOT NULL REFERENCES public.clients(id) ON DELETE CASCADE,
    invoice_id uuid,
    file_hash text,
    model_name text,
    prompt_version text,
    status text NOT NULL CHECK (status IN ('STARTED', 'SUCCEEDED', 'FAILED')),
    raw_response jsonb,
    error_message text,
    failed_rules jsonb NOT NULL DEFAULT '[]'::jsonb,
    human_corrections jsonb NOT NULL DEFAULT '{}'::jsonb,
    duration_ms integer,
    created_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT fk_extraction_logs_invoice_client
        FOREIGN KEY (invoice_id, client_id)
        REFERENCES public.invoices (id, client_id)
        ON DELETE CASCADE
);

CREATE INDEX idx_extraction_logs_client_invoice
    ON public.extraction_logs (client_id, invoice_id);

-- -----------------------------------------------------------------------------
-- 2. Explicit Privileges (do not rely on default grants)
-- -----------------------------------------------------------------------------

REVOKE ALL ON TABLE
    public.clients,
    public.client_members,
    public.invoices,
    public.invoice_line_items,
    public.gstr2b_records,
    public.extraction_logs
FROM PUBLIC, anon, authenticated;

GRANT SELECT ON TABLE
    public.clients,
    public.client_members,
    public.invoices,
    public.invoice_line_items,
    public.gstr2b_records,
    public.extraction_logs
TO authenticated;

GRANT ALL ON TABLE
    public.clients,
    public.client_members,
    public.invoices,
    public.invoice_line_items,
    public.gstr2b_records,
    public.extraction_logs
TO service_role;

-- -----------------------------------------------------------------------------
-- 3. Helper Function for RLS (avoids recursion on client_members)
-- -----------------------------------------------------------------------------

CREATE OR REPLACE FUNCTION public.get_my_client_ids()
RETURNS SETOF uuid
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
    SELECT cm.client_id
    FROM public.client_members cm
    WHERE cm.user_id = auth.uid();
$$;

REVOKE ALL ON FUNCTION public.get_my_client_ids() FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.get_my_client_ids() TO authenticated, service_role;

-- -----------------------------------------------------------------------------
-- 4. Row-Level Security (SELECT-only for authenticated, scoped by client_id)
-- -----------------------------------------------------------------------------

ALTER TABLE public.clients ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.client_members ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.invoices ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.invoice_line_items ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.gstr2b_records ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.extraction_logs ENABLE ROW LEVEL SECURITY;

CREATE POLICY "clients_select_member"
    ON public.clients
    FOR SELECT
    TO authenticated
    USING (id IN (SELECT public.get_my_client_ids()));

CREATE POLICY "client_members_select_member"
    ON public.client_members
    FOR SELECT
    TO authenticated
    USING (client_id IN (SELECT public.get_my_client_ids()));

CREATE POLICY "invoices_select_member"
    ON public.invoices
    FOR SELECT
    TO authenticated
    USING (client_id IN (SELECT public.get_my_client_ids()));

CREATE POLICY "invoice_line_items_select_member"
    ON public.invoice_line_items
    FOR SELECT
    TO authenticated
    USING (client_id IN (SELECT public.get_my_client_ids()));

CREATE POLICY "gstr2b_records_select_member"
    ON public.gstr2b_records
    FOR SELECT
    TO authenticated
    USING (client_id IN (SELECT public.get_my_client_ids()));

CREATE POLICY "extraction_logs_select_member"
    ON public.extraction_logs
    FOR SELECT
    TO authenticated
    USING (client_id IN (SELECT public.get_my_client_ids()));

-- -----------------------------------------------------------------------------
-- 5. Storage Bucket & SELECT-only RLS (path: <client_id>/<invoice_id>/<file>)
-- -----------------------------------------------------------------------------

INSERT INTO storage.buckets (id, name, public)
VALUES ('invoices', 'invoices', false)
ON CONFLICT (id) DO UPDATE SET public = false;

CREATE POLICY "invoices_storage_select_member"
    ON storage.objects
    FOR SELECT
    TO authenticated
    USING (
        bucket_id = 'invoices'
        AND (storage.foldername(name))[1] ~* '^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$'
        AND ((storage.foldername(name))[1])::uuid IN (SELECT public.get_my_client_ids())
    );
