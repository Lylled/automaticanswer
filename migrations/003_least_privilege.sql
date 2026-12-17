-- Narrow privileges after the RLS review of 2026-12-17.

-- By default every role (PUBLIC) may connect to every database and create temporary tables
-- in it. Only app_user needs to connect; the migrations connect as the superuser, who is
-- not limited by these privileges. The database name differs between environments, so it is
-- read from current_database(); format('%I') quotes it as an identifier.
DO $$
BEGIN
    EXECUTE format('REVOKE CONNECT, TEMPORARY ON DATABASE %I FROM PUBLIC', current_database());
    EXECUTE format('GRANT CONNECT ON DATABASE %I TO app_user', current_database());
END
$$;

-- Nothing in the application changes companies yet, so app_user may only read its own row.
-- Grant more when a feature needs it.
SET LOCAL ROLE guest_rag_owner;
REVOKE INSERT, UPDATE, DELETE ON companies FROM app_user;
