-- Creates the role, the database and the one extension the schema needs.
-- It creates no table: every table comes from an Alembic revision (S-7.11).
\set qp_role   `echo "${QP_DB_ROLE:-quant}"`
\set qp_pass   `echo "${QP_DB_PASSWORD:-quant}"`
\set qp_db     `echo "${QP_DB_NAME:-quant_platform}"`

SELECT format('CREATE ROLE %I LOGIN PASSWORD %L', :'qp_role', :'qp_pass')
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = :'qp_role') \gexec

SELECT format('CREATE DATABASE %I OWNER %I', :'qp_db', :'qp_role')
WHERE NOT EXISTS (SELECT 1 FROM pg_database WHERE datname = :'qp_db') \gexec

\connect :"qp_db"
CREATE EXTENSION IF NOT EXISTS pgcrypto;
