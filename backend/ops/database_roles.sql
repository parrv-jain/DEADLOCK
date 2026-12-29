-- The role that the server uses, with no more rights than it needs. Run once, as the owner of the
-- database, after `alembic upgrade head`, and again after a migration that adds a table:
--
--     psql "<address of the owner>" -v app_role=deadlock_app -f ops/database_roles.sql
--
-- Create the role first and set its password with \password, so that it appears in no file or log:
--
--     CREATE ROLE deadlock_app LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION;
--     \password deadlock_app
--
-- Migrations need the owner. The server must not have the owner's password.

REVOKE ALL ON SCHEMA public FROM PUBLIC;
GRANT USAGE ON SCHEMA public TO :"app_role";
REVOKE ALL ON ALL TABLES IN SCHEMA public FROM :"app_role";

GRANT SELECT ON alembic_version TO :"app_role";
GRANT SELECT, INSERT, UPDATE, DELETE ON session_owners, recovery_sessions TO :"app_role";
-- History can be added, never changed. It goes with its case: the owner of the tables does that.
GRANT SELECT, INSERT ON case_revisions, plans, plan_options, plan_actions, replanning_events
    TO :"app_role";
GRANT SELECT, INSERT, DELETE ON rule_catalogues TO :"app_role";
