-- AXIOM Urban V3.0 - Database Initialization
-- This script runs on first container startup

-- Enable required extensions
CREATE EXTENSION IF NOT EXISTS postgis;
DO $$
BEGIN
    CREATE EXTENSION IF NOT EXISTS pg_stat_statements;
EXCEPTION
    WHEN others THEN
        RAISE NOTICE 'pg_stat_statements not available, skipping';
END
$$;
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- Create schemas (tables will be created by Alembic migrations)
-- This ensures extensions are available before migrations run

-- Grant permissions
GRANT ALL PRIVILEGES ON DATABASE axiom TO axiom;

-- Set default search path
ALTER DATABASE axiom SET search_path TO public, postgis;

-- Performance tuning (examples for production tuning)
-- These settings are applied via postgresql.conf in production
-- ALTER SYSTEM SET shared_buffers = '1536MB';
-- ALTER SYSTEM SET effective_cache_size = '4GB';
-- ALTER SYSTEM SET work_mem = '32MB';
-- ALTER SYSTEM SET maintenance_work_mem = '512MB';
