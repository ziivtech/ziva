#!/bin/sh
# Runs once, when the database volume is first created.
# Creates the DBOS system database and the test database beside the app database.
set -eu

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<-EOSQL
	CREATE DATABASE "${POSTGRES_DB}_dbos";
	CREATE DATABASE "${POSTGRES_DB}_test";
EOSQL
