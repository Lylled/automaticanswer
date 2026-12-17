-- pgvector for embeddings (used from phase 3 on).
CREATE EXTENSION IF NOT EXISTS vector;

-- The role the application connects as. It is not a superuser and cannot bypass
-- row-level security, so the tenant policies always apply to it. It owns nothing:
-- the migrations run as the admin role, which owns every table.
--
-- Roles belong to the whole server, not to one database, so the role may already exist.
-- LOGIN and the password are set by set_app_password() in the migration runner, because
-- a SQL file cannot read the password from the environment.
DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'app_user') THEN
        CREATE ROLE app_user NOLOGIN NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE;
    END IF;
END
$$;
