"""
AXIOM Urban V3.0 - Data Fusion Service

Fusion engine that maps extracted traffic data (from documents) onto
the OSM road network graph.
"""

import logging
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from geoalchemy2.functions import ST_Distance, ST_DWithin
from geoalchemy2.elements import WKTElement

from app.infrastructure.database.models.documents import Document, DocumentExtraction
from app.infrastructure.database.models.corridors import Corridor, CorridorLink
from app.infrastructure.database.models.data_trust import TrafficDataExtraction

logger = logging.getLogger(__name__)


class FusionService:
    """
    Service to map extracted traffic data to OSM edges.
    """

    def __init__(self, session: AsyncSession):
        self.session = session

    async def fuse_data(
        self,
        corridor_id: UUID,
        document_ids: list[UUID],
    ) -> dict[str, Any]:
        """
        Fuse data from valid documents onto the corridor links.
        
        Args:
            corridor_id: Target corridor UUID
            document_ids: List of document UUIDs to use as sources
            
        Returns:
            Fusion report summary
        """
        logger.info(f"Starting data fusion for corridor {corridor_id} with {len(document_ids)} docs")
        
        # 1. Fetch extractions
        query = select(DocumentExtraction).where(DocumentExtraction.document_id.in_(document_ids))
        result = await self.session.execute(query)
        extractions = result.scalars().all()
        
        if not extractions:
            return {"success": False, "message": "No extractions found for provided documents"}
            
        updated_links = 0
        
        # 2. Iterate extractions and find matching links
        for extraction in extractions:
            # Skip low confidence extractions
            if extraction.overall_confidence < 0.7:
                logger.info(f"Skipping low confidence extraction {extraction.id} ({extraction.overall_confidence})")
                continue
                
            data = extraction.extracted_data or {}

            entries: list[dict[str, Any]] = []
            if isinstance(data, dict) and isinstance(data.get("traffic_data"), list):
                entries = [e for e in data.get("traffic_data") if isinstance(e, dict)]
            elif isinstance(data, dict):
                entries = [data]

            for entry in entries:
                # We need at least location and some volume data
                lat = entry.get("latitude")
                lon = entry.get("longitude")

                if not lat or not lon:
                    logger.warning(f"Skipping extraction {extraction.id}: No coordinates")
                    continue

                # Create point for query
                point = WKTElement(f"POINT({lon} {lat})", srid=4326)

                # Find nearest link within 50 meters
                link_query = (
                    select(CorridorLink)
                    .where(CorridorLink.corridor_id == corridor_id)
                    .where(ST_DWithin(CorridorLink.path, point, 50))  # 50 meters tolerance
                    .order_by(ST_Distance(CorridorLink.path, point))
                    .limit(1)
                )

                link_result = await self.session.execute(link_query)
                link = link_result.scalar_one_or_none()

                if link:
                    # Update link attributes
                    aadt = entry.get("aadt")
                    if aadt:
                        link.current_aadt = int(aadt)
                        updated_links += 1

                    peak_vol = entry.get("peak_hour_volume") or entry.get("peak_volume")
                    if peak_vol and not link.capacity_vph:
                        link.capacity_vph = int(peak_vol * 1.2)

                    logger.info(f"Mapped traffic data from doc {extraction.document_id} to link {link.id}")
                else:
                    logger.warning(f"No matching link found for extraction at {lat}, {lon}")

        await self.session.commit()
        
        return {
            "success": True, 
            "updated_links": updated_links, 
            "documents_processed": len(extractions)
        }
