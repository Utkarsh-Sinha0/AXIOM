-- AXIOM Urban Performance Optimization - Database Indexes
-- This script creates optimized indexes for improved query performance

-- Enable pg_stat_statements for query monitoring
CREATE EXTENSION IF NOT EXISTS pg_stat_statements;

-- Jobs table indexes
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_jobs_status_created_at 
ON jobs(status, created_at DESC);

CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_jobs_user_status 
ON jobs(user_id, status);

CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_jobs_created_at 
ON jobs(created_at DESC);

CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_jobs_status_updated_at 
ON jobs(status, updated_at DESC);

-- Analysis results indexes
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_analysis_results_job_id 
ON analysis_results(job_id);

CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_analysis_results_created_at 
ON analysis_results(created_at DESC);

-- Corridors table indexes (geospatial)
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_corridors_geometry 
ON corridors USING GIST(geometry);

CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_corridors_name 
ON corridors(name);

CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_corridors_created_at 
ON corridors(created_at DESC);

-- Documents table indexes
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_documents_user_id 
ON documents(user_id);

CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_documents_created_at 
ON documents(created_at DESC);

CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_documents_title_search 
ON documents USING gin(to_tsvector('english', title));

CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_documents_content_search 
ON documents USING gin(to_tsvector('english', content));

-- Traffic metrics indexes
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_traffic_metrics_corridor_timestamp 
ON traffic_metrics(corridor_id, timestamp DESC);

CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_traffic_metrics_timestamp 
ON traffic_metrics(timestamp DESC);

CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_traffic_metrics_corridor_id 
ON traffic_metrics(corridor_id);

-- Optimization results indexes
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_optimization_results_job_id 
ON optimization_results(job_id);

CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_optimization_results_created_at 
ON optimization_results(created_at DESC);

-- Users table indexes
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_users_email 
ON users(email);

CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_users_created_at 
ON users(created_at DESC);

-- Agent thoughts indexes
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_thoughts_job_id_timestamp 
ON agent_thoughts(job_id, timestamp DESC);

CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_thoughts_job_id 
ON agent_thoughts(job_id);

CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_thoughts_timestamp 
ON agent_thoughts(timestamp DESC);

-- Reports table indexes
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_reports_job_id 
ON reports(job_id);

CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_reports_created_at 
ON reports(created_at DESC);

CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_reports_status 
ON reports(status);

-- Baseline analysis indexes
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_baseline_jobs_job_id 
ON baseline_jobs(job_id);

CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_baseline_jobs_created_at 
ON baseline_jobs(created_at DESC);

-- Composite indexes for common query patterns
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_jobs_user_status_created 
ON jobs(user_id, status, created_at DESC);

CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_analysis_results_job_created 
ON analysis_results(job_id, created_at DESC);

CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_documents_user_created 
ON documents(user_id, created_at DESC);

-- Partial indexes for better performance
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_jobs_active 
ON jobs(created_at DESC) WHERE status IN ('pending', 'running');

CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_jobs_completed 
ON jobs(created_at DESC) WHERE status = 'completed';

CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_traffic_metrics_recent 
ON traffic_metrics(corridor_id, timestamp DESC) 
WHERE timestamp > NOW() - INTERVAL '30 days';

-- Function to update table statistics
CREATE OR REPLACE FUNCTION update_table_statistics()
RETURNS void AS $$
BEGIN
    -- Update statistics for all tables
    ANALYZE jobs;
    ANALYZE analysis_results;
    ANALYZE corridors;
    ANALYZE documents;
    ANALYZE traffic_metrics;
    ANALYZE optimization_results;
    ANALYZE users;
    ANALYZE agent_thoughts;
    ANALYZE reports;
    ANALYZE baseline_jobs;
    
    -- Update pg_stat_statements
    SELECT pg_stat_statements_reset();
END;
$$ LANGUAGE plpgsql;

-- Create a view for monitoring index usage
CREATE OR REPLACE VIEW index_usage_stats AS
SELECT 
    schemaname,
    tablename,
    indexname,
    idx_tup_read,
    idx_tup_fetch,
    idx_scan,
    pg_size_pretty(pg_relation_size(indexrelid)) as index_size
FROM pg_stat_user_indexes 
JOIN pg_class ON pg_class.oid = indexrelid
ORDER BY idx_scan DESC;

-- Create a view for slow queries monitoring
CREATE OR REPLACE VIEW slow_queries AS
SELECT 
    query,
    mean_time::numeric(10,2) as avg_time_ms,
    calls,
    total_time::numeric(10,2) as total_time_ms,
    rows,
    100.0 * shared_blks_hit / nullif(shared_blks_hit + shared_blks_read, 0) as hit_percent
FROM pg_stat_statements 
WHERE mean_time > 100
ORDER BY mean_time DESC;

-- Create a function to rebuild fragmented indexes
CREATE OR REPLACE FUNCTION rebuild_fragmented_indexes()
RETURNS void AS $$
DECLARE
    index_record RECORD;
BEGIN
    -- Rebuild indexes with high fragmentation
    FOR index_record IN 
        SELECT 
            schemaname,
            tablename,
            indexname
        FROM pg_stat_user_indexes 
        WHERE idx_scan > 1000 
        AND (100.0 * pg_relation_size(indexrelid) / 
             nullif(pg_relation_size(indexrelid) + pg_total_relation_size(schemaname||'.'||tablename), 0)) > 10
    LOOP
        EXECUTE 'REINDEX INDEX CONCURRENTLY ' || quote_ident(index_record.schemaname) || '.' || quote_ident(index_record.indexname);
        RAISE NOTICE 'Rebuilt index: %.%', quote_ident(index_record.schemaname) || '.' || quote_ident(index_record.indexname);
    END LOOP;
END;
$$ LANGUAGE plpgsql;

-- Grant necessary permissions
GRANT SELECT ON index_usage_stats TO axiom_user;
GRANT SELECT ON slow_queries TO axiom_user;

-- Comments for documentation
COMMENT ON TABLE index_usage_stats IS 'Monitor index usage statistics for performance optimization';
COMMENT ON TABLE slow_queries IS 'View of slow queries from pg_stat_statements';
COMMENT ON FUNCTION update_table_statistics() IS 'Update table statistics for better query planning';
COMMENT ON FUNCTION rebuild_fragmented_indexes() IS 'Rebuild fragmented indexes to improve performance';
