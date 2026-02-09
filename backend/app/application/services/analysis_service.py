"""
AXIOM Urban V2.0 - Analysis Service Layer

TASK-2.2: Service class for analysis job CRUD operations.
"""

import logging
from datetime import datetime
from typing import Any, Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.infrastructure.database.models.corridors import Corridor
from app.infrastructure.database.models.jobs import AnalysisJob, JobStatus
from app.infrastructure.database.models.reports import AgentThought
from app.infrastructure.database.models.physics import PhysicsResult
from app.application.services.osm_service import OSMService
from app.application.services.fusion_service import FusionService
from app.infrastructure.cache.redis import CacheService
from app.infrastructure.external.physics_client import get_physics_client

logger = logging.getLogger(__name__)


class AnalysisService:
    """
    Service layer for analysis job operations.
    
    Provides CRUD operations for AnalysisJob entities,
    abstracting database operations from endpoint handlers.
    
    Usage:
        service = AnalysisService(session)
        job = await service.create_job(lat=12.9172, lon=77.6412, radius_m=500)
    """

    def __init__(self, session: AsyncSession):
        """
        Initialize service with database session.
        
        Args:
            session: Async SQLAlchemy session
        """
        self.session = session

    async def create_job(
        self,
        lat: float,
        lon: float,
        radius_m: int = 500,
        proposed_improvement_link_id: Optional[int] = None,
        extra_params: Optional[dict[str, Any]] = None,
    ) -> AnalysisJob:
        """
        Create a new analysis job.
        
        Args:
            lat: Latitude of analysis center
            lon: Longitude of analysis center
            radius_m: Search radius in meters
            proposed_improvement_link_id: Optional link ID for Braess analysis
        
        Returns:
            Created AnalysisJob with generated UUID
        """
        input_params = {
            "lat": lat,
            "lon": lon,
            "radius_m": radius_m,
            "proposed_improvement_link_id": proposed_improvement_link_id,
        }
        if extra_params:
            input_params.update(extra_params)

        job = AnalysisJob(
            center_point=f"POINT({lon} {lat})",
            radius_m=radius_m,
            input_params=input_params,
            status="pending",
        )
        
        self.session.add(job)
        await self.session.commit()
        await self.session.refresh(job)
        
        logger.info(f"Created analysis job {job.id}")
        return job

    async def create_baseline(
        self,
        lat: float,
        lon: float,
        radius_m: int = 500,
        document_ids: Optional[list[UUID]] = None,
    ) -> AnalysisJob:
        """
        Create a baseline analysis job with OSM data and traffic fusion.
        
        Args:
            lat: Center latitude
            lon: Center longitude
            radius_m: Search radius
            document_ids: List of document UUIDs to fuse
            
        Returns:
            Created AnalysisJob with initialized corridor
        """
        # 1. Create Job
        job = await self.create_job(lat, lon, radius_m)
        job.start()
        await self.session.commit()
        
        try:
            # 2. Fetch OSM Data
            osm_service = OSMService(self.session)
            await osm_service.fetch_corridor_network(job.id, lat, lon, radius_m)
            
            # 3. Fuse Data (if docs provided)
            if document_ids:
                fusion_service = FusionService(self.session)
                # We need the corridor ID, which corresponds to the job ID (one-to-one)
                # Note: fetch_corridor_network persists using job_id, so corridor.job_id == job.id
                # The corridor ID itself might be different, let's fetch it
                corridor_q = select(Corridor).where(Corridor.job_id == job.id)
                c_result = await self.session.execute(corridor_q)
                corridor = c_result.scalar_one()
                
                await fusion_service.fuse_data(corridor.id, document_ids)
            
            # 4. Mark complete (for baseline creation phase)
            # Note: The *simulation* isn't done, but the baseline setup is.
            # Maybe keep it running? Or have a separate status?
            # For now, let's keep it 'running' until actual physics sim works?
            # Or 'completed' meaning "Baseline Ready"?
            # Let's say "completed" means the baseline model is ready.
            job.complete()
            await self.session.commit()
            
            return job
            
        except Exception as e:
            logger.exception(f"Failed to create baseline for job {job.id}: {e}")
            job.fail(str(e))
            await self.session.commit()
            raise

    async def run_simulation(self, job_id: UUID) -> AnalysisJob:
        """
        Run physics simulation for an existing job.
        
        Args:
            job_id: Job UUID
            
        Returns:
            Updated AnalysisJob
        """
        job = await self.get_job(job_id)
        if not job:
            raise ValueError(f"Job {job_id} not found")
            
        try:
            # Update status
            job.status = "running"
            await self.session.commit()
            
            client = get_physics_client()
            result = await client.calculate_lwr_batch(job.id)
            
            if result.error_message:
                raise RuntimeError(f"Physics engine error: {result.error_message}")
            
            # Store results
            for lwr in result.results:
                physics_result = PhysicsResult(
                    job_id=job.id,
                    link_id=lwr.link_id,
                    wave_speed=lwr.wave_speed,
                    density_crit=lwr.density_critical,
                    queue_length_m=lwr.queue_length_m,
                    cascade_time_min=lwr.cascade_time_min,
                    model_version="LWR-v1.0"
                )
                self.session.add(physics_result)
            
            job.complete()
            await self.session.commit()
            return job
            
        except Exception as e:
            logger.exception(f"Simulation failed for job {job.id}: {e}")
            job.fail(str(e))
            await self.session.commit()
            raise

    async def detect_braess_paradox(
        self,
        job_id: UUID,
        link_id: int,
        capacity_increase: float = 1.5,
    ) -> PhysicsResult:
        """
        Analyze a link for Braess's Paradox.
        
        Args:
            job_id: Job UUID
            link_id: Link to hypothetically improve
            capacity_increase: Multiplier
            
        Returns:
            PhysicsResult with paradox metrics
        """
        job = await self.get_job(job_id)
        if not job:
            raise ValueError(f"Job {job_id} not found")
            
        try:
            client = get_physics_client()
            result = await client.detect_paradox(job.id, link_id, capacity_increase)
            
            if result.error_message:
                raise RuntimeError(f"Physics engine error: {result.error_message}")
                
            # Store/Update result
            # Check if existing result exists
            q = select(PhysicsResult).where(
                PhysicsResult.job_id == job.id,
                PhysicsResult.link_id == link_id
            )
            existing = (await self.session.execute(q)).scalar_one_or_none()
            
            if existing:
                existing.paradox_risk = result.paradox_risk
                existing.system_cost_delta_pct = result.system_cost_delta_pct
                existing.calculated_at = datetime.utcnow()
                physics_result = existing
            else:
                physics_result = PhysicsResult(
                    job_id=job.id,
                    link_id=link_id,
                    paradox_risk=result.paradox_risk,
                    system_cost_delta_pct=result.system_cost_delta_pct,
                    model_version="Braess-v1.0"
                )
                self.session.add(physics_result)
            
            await self.session.commit()
            return physics_result
            
        except Exception as e:
            logger.exception(f"Braess analysis failed for job {job.id}: {e}")
            raise

    async def get_job(self, job_id: UUID) -> Optional[AnalysisJob]:
        """
        Get an analysis job by ID.
        
        Args:
            job_id: UUID of the job
        
        Returns:
            AnalysisJob if found, None otherwise
        """
        return await self.session.get(AnalysisJob, job_id)

    async def update_status(
        self,
        job_id: UUID,
        status: str,
        error_message: Optional[str] = None,
    ) -> Optional[AnalysisJob]:
        """
        Update job status.
        
        Args:
            job_id: UUID of the job
            status: New status (pending, running, completed, failed)
            error_message: Optional error message for failed jobs
        
        Returns:
            Updated AnalysisJob if found, None otherwise
        """
        job = await self.get_job(job_id)
        
        if not job:
            return None
        
        old_status = job.status
        job.status = status
        
        # Set timestamps based on status
        if status == "running" and not job.started_at:
            job.started_at = datetime.utcnow()
        elif status in ("completed", "failed"):
            job.completed_at = datetime.utcnow()
        
        if error_message:
            job.error_message = error_message
        
        await self.session.commit()
        
        logger.info(f"Job {job_id} status: {old_status} -> {status}")
        return job

    async def get_latest_thought(self, job_id: UUID) -> Optional[AgentThought]:
        """
        Get the latest thought for a job.
        
        Args:
            job_id: UUID of the job
        
        Returns:
            Latest AgentThought if any, None otherwise
        """
        result = await self.session.execute(
            select(AgentThought)
            .where(AgentThought.job_id == job_id)
            .order_by(AgentThought.step_number.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def list_jobs(
        self,
        status: Optional[str] = None,
        limit: int = 10,
        offset: int = 0,
    ) -> list[AnalysisJob]:
        """
        List analysis jobs with optional filtering.
        
        Args:
            status: Optional status filter
            limit: Maximum number of jobs to return
            offset: Pagination offset
        
        Returns:
            List of AnalysisJob records
        """
        query = select(AnalysisJob).order_by(AnalysisJob.created_at.desc())
        
        if status:
            query = query.where(AnalysisJob.status == status)
        
        query = query.limit(limit).offset(offset)
        
        result = await self.session.execute(query)
        return list(result.scalars().all())

    async def increment_retry_count(self, job_id: UUID) -> Optional[AnalysisJob]:
        """
        Increment the retry count for a job.
        
        Args:
            job_id: UUID of the job
        
        Returns:
            Updated AnalysisJob if found, None otherwise
        """
        job = await self.get_job(job_id)
        
        if not job:
            return None
        
        job.retry_count = (job.retry_count or 0) + 1
        await self.session.commit()
        
        return job

    async def get_corridor_geojson(self, job_id: UUID) -> Optional[dict]:
        """
        Get corridor data as GeoJSON feature collection.
        
        Args:
            job_id: Job UUID
            
        Returns:
            GeoJSON dict or None if not found
        """
        # Fetch corridor with links and junctions
        q = select(Corridor).where(Corridor.job_id == job_id)
        result = await self.session.execute(q)
        corridor = result.scalar_one_or_none()
        
        if not corridor:
            return None
            
        # Manually load links and junctions if lazy loading is an issue
        # Ideally use selectinload options in the query above
        # But let's assume we can fetch them separately for cleaner code here
        from app.infrastructure.database.models.corridors import CorridorLink, CorridorJunction
        
        links_q = select(CorridorLink).where(CorridorLink.corridor_id == corridor.id)
        links = (await self.session.execute(links_q)).scalars().all()
        
        junctions_q = select(CorridorJunction).where(CorridorJunction.corridor_id == corridor.id)
        junctions = (await self.session.execute(junctions_q)).scalars().all()
        
        features = []
        
        # Helper to convert WKB/WKT to Coords
        from geoalchemy2.shape import to_shape
        
        for link in links:
            try:
                shape = to_shape(link.path)
                coords = list(shape.coords)
                features.append({
                    "type": "Feature",
                    "properties": {
                        "id": link.id,
                        "type": "link",
                        "highway": link.highway_type,
                        "lanes": link.lane_count,
                        "speed": link.free_flow_speed,
                        "capacity": link.capacity_vph,
                        "aadt": link.current_aadt,
                        "from_node": link.from_junction,
                        "to_node": link.to_junction
                    },
                    "geometry": {
                        "type": "LineString",
                        "coordinates": list(coords)
                    }
                })
            except Exception as e:
                logger.warning(f"Error converting link {link.id} to GeoJSON: {e}")

        for junction in junctions:
            try:
                shape = to_shape(junction.location)
                features.append({
                    "type": "Feature",
                    "properties": {
                        "id": junction.id,
                        "type": "junction",
                        "control": junction.control_type,
                        "lanes": junction.lane_count
                    },
                    "geometry": {
                        "type": "Point",
                        "coordinates": [shape.x, shape.y]
                    }
                })
            except Exception as e:
                logger.warning(f"Error converting junction {junction.id} to GeoJSON: {e}")
                
        return {
            "type": "FeatureCollection",
            "features": features
        }
