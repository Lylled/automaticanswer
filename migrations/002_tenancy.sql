-- Companies (tenants) and their properties, isolated with row-level security (RLS).
--
-- The application sets the current company for one transaction at a time:
--     SELECT set_config('app.company_id', '<id>', true)
-- and the policies below compare each row with that setting.

-- Create everything as guest_rag_owner (see 001), not as the superuser running the
-- migration. LOCAL: the role switch ends with this migration's transaction.
SET LOCAL ROLE guest_rag_owner;

CREATE TABLE companies (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name text NOT NULL UNIQUE
);

CREATE TABLE properties (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    company_id bigint NOT NULL REFERENCES companies (id),
    name text NOT NULL
);

CREATE INDEX properties_company_id_idx ON properties (company_id);

-- ENABLE turns RLS on. FORCE applies it to the table owner (guest_rag_owner) too, so the
-- owner's views and functions cannot see other companies' rows either. Superusers always
-- bypass RLS, which is why neither the owner nor the application is one.
ALTER TABLE companies ENABLE ROW LEVEL SECURITY;
ALTER TABLE companies FORCE ROW LEVEL SECURITY;
ALTER TABLE properties ENABLE ROW LEVEL SECURITY;
ALTER TABLE properties FORCE ROW LEVEL SECURITY;

-- current_setting(..., true) returns NULL if the setting was never set on this connection,
-- but '' (not NULL) after a transaction that set it has ended. NULLIF turns '' into NULL,
-- which avoids the error ''::bigint and makes the comparison NULL, so no rows match.
-- USING filters the rows a query can see; WITH CHECK rejects rows an INSERT or UPDATE
-- would write for another company.
CREATE POLICY company_isolation ON companies
    USING (id = NULLIF(current_setting('app.company_id', true), '')::bigint)
    WITH CHECK (id = NULLIF(current_setting('app.company_id', true), '')::bigint);

CREATE POLICY company_isolation ON properties
    USING (company_id = NULLIF(current_setting('app.company_id', true), '')::bigint)
    WITH CHECK (company_id = NULLIF(current_setting('app.company_id', true), '')::bigint);

GRANT SELECT, INSERT, UPDATE, DELETE ON companies, properties TO app_user;
GRANT USAGE ON ALL SEQUENCES IN SCHEMA public TO app_user;
