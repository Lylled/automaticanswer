-- pgvector for embeddings (used from phase 3 on).
CREATE EXTENSION IF NOT EXISTS vector;

-- Two roles, neither a superuser nor able to bypass row-level security (RLS):
--
-- guest_rag_owner owns the tables, views and functions. Migrations switch to it with
--   SET LOCAL ROLE guest_rag_owner before creating anything. Superusers always bypass RLS,
--   so if the superuser owned the tables, FORCE ROW LEVEL SECURITY would have no effect,
--   and a view the superuser owned would show every company's rows. It cannot log in.
--
-- app_user is the role the application connects as. It owns nothing. LOGIN and the password
--   are set by set_app_password() in the migration runner, because a SQL file cannot read
--   the password from the environment.
--
-- Roles belong to the whole server, not to one database, so they may already exist (for
-- example when two databases on one server are migrated). The ALTER ROLE statements make
-- sure an existing role has these attributes too.
DO $$
BEGIN
    CREATE ROLE guest_rag_owner;
EXCEPTION WHEN duplicate_object THEN NULL;
END
$$;
ALTER ROLE guest_rag_owner NOLOGIN NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE;

DO $$
BEGIN
    CREATE ROLE app_user;
EXCEPTION WHEN duplicate_object THEN NULL;
END
$$;
ALTER ROLE app_user NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE;

-- The owner may create objects in the public schema; the application may only use them.
GRANT USAGE, CREATE ON SCHEMA public TO guest_rag_owner;
GRANT USAGE ON SCHEMA public TO app_user;
