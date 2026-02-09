"""
AXIOM Urban V2.0 - Physics Engine Database Connection

Synchronous database access for the physics gRPC service.
Uses psycopg2 directly for simple queries.
"""

from contextlib import contextmanager
from datetime import datetime
from typing import Dict, Generator, List, Optional, Tuple

import psycopg2
from psycopg2.extras import RealDictCursor

from app.config import get_config


class DatabaseConnection:
    """
    Database connection manager for physics engine.
    
    Uses synchronous psycopg2 for simpler threading with gRPC.
    """
    
    def __init__(self, database_url: Optional[str] = None):
        """
        Initialize database connection.
        
        Args:
            database_url: PostgreSQL connection URL
        """
        config = get_config()
        self.database_url = database_url or config.database_url
        self._conn: Optional[psycopg2.extensions.connection] = None
    
    def connect(self) -> None:
        """Establish database connection."""
        if self._conn is None or self._conn.closed:
            self._conn = psycopg2.connect(self.database_url)
    
    def close(self) -> None:
        """Close database connection."""
        if self._conn and not self._conn.closed:
            self._conn.close()
            self._conn = None
    
    @contextmanager
    def cursor(self) -> Generator[RealDictCursor, None, None]:
        """
        Context manager for database cursor.
        
        Yields:
            RealDictCursor for dictionary-style row access
        """
        self.connect()
        cur = self._conn.cursor(cursor_factory=RealDictCursor)
        try:
            yield cur
            self._conn.commit()
        except Exception:
            self._conn.rollback()
            raise
        finally:
            cur.close()
    
    def get_corridor_by_job(self, job_id: str) -> Optional[Dict]:
        """
        Get corridor for a job.
        
        Args:
            job_id: UUID of the analysis job
        
        Returns:
            Corridor dict or None
        """
        with self.cursor() as cur:
            cur.execute(
                """
                SELECT id, job_id, node_count, edge_count, total_length_km
                FROM corridors
                WHERE job_id = %s
                """,
                (job_id,)
            )
            row = cur.fetchone()
            return dict(row) if row else None
    
    def get_links_for_corridor(self, corridor_id: str) -> List[Dict]:
        """
        Get all links for a corridor.
        
        Args:
            corridor_id: UUID of the corridor
        
        Returns:
            List of link dictionaries
        """
        with self.cursor() as cur:
            cur.execute(
                """
                SELECT 
                    cl.id,
                    cl.from_junction as from_junction_id,
                    cl.to_junction as to_junction_id,
                    cl.length_m,
                    cl.lane_count,
                    cl.capacity_vph,
                    cl.free_flow_speed,
                    cl.highway_type,
                    cl.current_aadt
                FROM corridor_links cl
                WHERE cl.corridor_id = %s
                ORDER BY cl.id
                """,
                (corridor_id,)
            )
            return [dict(row) for row in cur.fetchall()]
    
    def get_junctions_for_corridor(self, corridor_id: str) -> List[Dict]:
        """
        Get all junctions for a corridor.
        
        Args:
            corridor_id: UUID of the corridor
        
        Returns:
            List of junction dictionaries
        """
        with self.cursor() as cur:
            cur.execute(
                """
                SELECT 
                    cj.id,
                    cj.osm_node_id,
                    cj.junction_type,
                    cj.control_type,
                    cj.lane_count
                FROM corridor_junctions cj
                WHERE cj.corridor_id = %s
                ORDER BY cj.id
                """,
                (corridor_id,)
            )
            return [dict(row) for row in cur.fetchall()]

    def get_osm_raw_by_job(self, job_id: str) -> Optional[Dict]:
        """
        Get raw OSM JSON stored for a corridor by job.

        Args:
            job_id: UUID of the analysis job

        Returns:
            OSM JSON dict or None
        """
        with self.cursor() as cur:
            cur.execute(
                """
                SELECT osm_raw
                FROM corridors
                WHERE job_id = %s
                """,
                (job_id,)
            )
            row = cur.fetchone()
            if not row:
                return None
            return row.get("osm_raw")
    
    def save_physics_results(
        self,
        job_id: str,
        results: List[Dict],
    ) -> int:
        """
        Save physics calculation results.
        
        Args:
            job_id: UUID of the analysis job
            results: List of result dictionaries with:
                     link_id, wave_speed, density_crit, queue_length_m,
                     cascade_time_min, paradox_risk, system_cost_delta_pct
        
        Returns:
            Number of rows inserted
        """
        if not results:
            return 0

        def _coerce_numeric(value, as_int: bool = False):
            if value is None:
                return None
            try:
                if as_int:
                    return int(value)
                return float(value)
            except Exception:
                return value
        
        with self.cursor() as cur:
            # Delete existing results for this job
            cur.execute(
                "DELETE FROM physics_results WHERE job_id = %s",
                (job_id,)
            )

            now = datetime.utcnow()

            # Insert new results
            for r in results:
                calculated_at = r.get("calculated_at") or now
                model_version = r.get("model_version") or "LWR-v1.0"
                cur.execute(
                    """
                    INSERT INTO physics_results 
                    (job_id, link_id, density_crit, wave_speed, 
                     queue_length_m, cascade_time_min, paradox_risk, 
                     system_cost_delta_pct, calculated_at, model_version)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        job_id,
                        _coerce_numeric(r.get("link_id"), as_int=True),
                        _coerce_numeric(r.get("density_crit")),
                        _coerce_numeric(r.get("wave_speed")),
                        _coerce_numeric(r.get("queue_length_m")),
                        _coerce_numeric(r.get("cascade_time_min")),
                        _coerce_numeric(r.get("paradox_risk")),
                        _coerce_numeric(r.get("system_cost_delta_pct")),
                        calculated_at,
                        model_version,
                    )
                )
            
            return len(results)
    
    def generate_synthetic_demands(
        self,
        junctions: List[Dict],
        total_demand: float = 5000,
    ) -> Dict[Tuple[int, int], float]:
        """
        Generate synthetic OD demands for equilibrium analysis.
        
        Creates demands between major junctions based on centrality.
        
        Args:
            junctions: List of junction dictionaries
            total_demand: Total demand to distribute (vph)
        
        Returns:
            Dict mapping (origin_id, dest_id) to demand
        """
        demands = {}
        
        if len(junctions) < 2:
            return demands
        
        # Find signalized junctions (major intersections)
        major_junctions = [
            j for j in junctions 
            if j.get("junction_type") in ("signal", "4-way", "roundabout")
        ]
        
        if len(major_junctions) < 2:
            # Fall back to all junctions
            major_junctions = junctions[:min(5, len(junctions))]
        
        # Create demands between pairs
        n = len(major_junctions)
        demand_per_pair = total_demand / max(1, n * (n - 1))
        
        for i, origin in enumerate(major_junctions):
            for j, dest in enumerate(major_junctions):
                if i != j:
                    demands[(origin["id"], dest["id"])] = demand_per_pair
        
        return demands


# Global database instance
_db: Optional[DatabaseConnection] = None


def get_database() -> DatabaseConnection:
    """Get database connection singleton."""
    global _db
    if _db is None:
        _db = DatabaseConnection()
    return _db
