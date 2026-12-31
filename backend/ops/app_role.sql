-- Creates the role `deadlock_app` for the server, or gives it a new password, and sets its rights.
-- Run as the owner of the database, after the migrations. It can be repeated.
--
--     APP_PASSWORD=... psql "<address of the owner>" -f ops/app_role.sql
--
-- The password comes from the environment, because others could read it among the arguments.
\set ON_ERROR_STOP on
\if :{?app_role}
\else
  \set app_role deadlock_app
\endif
\getenv app_password APP_PASSWORD
SELECT :{?app_password} AS has_password \gset
\if :has_password
\else
  \warn 'APP_PASSWORD is not set. Nothing was changed.'
  SELECT 1 / 0;
\endif

SELECT NOT EXISTS (SELECT FROM pg_roles WHERE rolname = :'app_role') AS is_new \gset
\if :is_new
  CREATE ROLE :"app_role";
\endif
ALTER ROLE :"app_role" WITH LOGIN PASSWORD :'app_password';

-- Only an administrator may take such rights away. The owner at a host like Neon is none, but a new
-- role has none of them either. If this one does, stop.
SELECT rolsuper AS is_admin FROM pg_roles WHERE rolname = current_user \gset
\if :is_admin
  ALTER ROLE :"app_role" WITH NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
\endif
SELECT rolsuper OR rolcreatedb OR rolcreaterole OR rolreplication OR rolbypassrls AS too_strong
  FROM pg_roles WHERE rolname = :'app_role' \gset
\if :too_strong
  \warn 'The role has rights that the server must not have. Drop it, and run this again.'
  SELECT 1 / 0;
\endif
\ir database_roles.sql
