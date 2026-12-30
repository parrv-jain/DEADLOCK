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
ALTER ROLE :"app_role" WITH LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS
  PASSWORD :'app_password';
\ir database_roles.sql
