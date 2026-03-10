#!/bin/bash
set -e

# Create the database only if it doesn't exist
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "postgres" <<-EOSQL
    SELECT 'Database already exists' FROM pg_database WHERE datname='$POSTGRES_DB'
    \gset
    \if :{?}
        \echo 'Database $POSTGRES_DB already exists'
    \else
        CREATE DATABASE "$POSTGRES_DB" TEMPLATE template0 ENCODING 'UTF8' LC_COLLATE 'C' LC_CTYPE 'C';
        \echo 'Database $POSTGRES_DB created successfully'
    \endif
EOSQL

