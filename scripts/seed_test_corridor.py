#!/usr/bin/env python
"""
AXIOM Urban V2.0 - Seed Test Corridor Data

Creates sample corridor data for testing the physics engine.
Run after database migrations are complete.

Usage:
    python scripts/seed_test_corridor.py
"""

import asyncio
import sys
import os

# Add backend to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from uuid import uuid4
from datetime import datetime, timezone

from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker


DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+asyncpg://axiom:axiom_secret@localhost:5432/axiom"
)


async def seed_test_data():
    """Seed test corridor data."""
    
    engine = create_async_engine(DATABASE_URL, echo=True)
    async_session = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    
    async with async_session() as session:
        # Create test job
        job_id = uuid4()
        print(f"Creating test job: {job_id}")
        
        await session.execute(
            text("""
                INSERT INTO analysis_jobs (id, status, center_point, radius_m, input_params, created_at)
                VALUES (:id, 'completed', ST_GeogFromText('POINT(77.6412 12.9172)'), 2500, 
                        :params::jsonb, :created_at)
                ON CONFLICT (id) DO NOTHING
            """),
            {
                "id": str(job_id),
                "params": '{"lat": 12.9172, "lon": 77.6412, "radius_m": 2500}',
                "created_at": datetime.now(timezone.utc),
            }
        )
        
        # Create corridor
        corridor_id = uuid4()
        print(f"Creating corridor: {corridor_id}")
        
        await session.execute(
            text("""
                INSERT INTO corridors (id, job_id, node_count, edge_count, total_length_km, 
                                       center, imported_at)
                VALUES (:id, :job_id, 10, 15, 5.2, 
                        ST_GeogFromText('POINT(77.6412 12.9172)'), :imported_at)
                ON CONFLICT (id) DO NOTHING
            """),
            {
                "id": str(corridor_id),
                "job_id": str(job_id),
                "imported_at": datetime.now(timezone.utc),
            }
        )
        
        # Create junctions
        junctions = [
            {"osm_node_id": 1001, "lat": 12.9170, "lon": 77.6400, "type": "signal"},
            {"osm_node_id": 1002, "lat": 12.9175, "lon": 77.6410, "type": "4-way"},
            {"osm_node_id": 1003, "lat": 12.9180, "lon": 77.6420, "type": "roundabout"},
            {"osm_node_id": 1004, "lat": 12.9172, "lon": 77.6430, "type": "signal"},
            {"osm_node_id": 1005, "lat": 12.9165, "lon": 77.6415, "type": "T"},
        ]
        
        junction_ids = []
        for j in junctions:
            result = await session.execute(
                text("""
                    INSERT INTO corridor_junctions (corridor_id, osm_node_id, location, 
                                                    junction_type, control_type)
                    VALUES (:corridor_id, :osm_node_id, 
                            ST_GeogFromText(:location), :junction_type, :control_type)
                    RETURNING id
                """),
                {
                    "corridor_id": str(corridor_id),
                    "osm_node_id": j["osm_node_id"],
                    "location": f"POINT({j['lon']} {j['lat']})",
                    "junction_type": j["type"],
                    "control_type": "signal" if j["type"] == "signal" else "uncontrolled",
                }
            )
            row = result.fetchone()
            junction_ids.append(row[0])
            print(f"Created junction {row[0]}")
        
        # Create links between junctions
        links = [
            {"from": 0, "to": 1, "length": 500, "lanes": 2, "type": "primary", "aadt": 15000},
            {"from": 1, "to": 2, "length": 600, "lanes": 3, "type": "primary", "aadt": 18000},
            {"from": 2, "to": 3, "length": 550, "lanes": 2, "type": "primary", "aadt": 16000},
            {"from": 0, "to": 4, "length": 400, "lanes": 2, "type": "secondary", "aadt": 8000},
            {"from": 4, "to": 2, "length": 450, "lanes": 2, "type": "secondary", "aadt": 9000},
            {"from": 1, "to": 4, "length": 350, "lanes": 1, "type": "tertiary", "aadt": 5000},
        ]
        
        for i, link in enumerate(links):
            from_j = junctions[link["from"]]
            to_j = junctions[link["to"]]
            
            # Create LineString from junction coordinates
            path = f"LINESTRING({from_j['lon']} {from_j['lat']}, {to_j['lon']} {to_j['lat']})"
            
            await session.execute(
                text("""
                    INSERT INTO corridor_links (corridor_id, from_junction, to_junction,
                                               path, length_m, highway_type, lane_count,
                                               capacity_vph, free_flow_speed, current_aadt)
                    VALUES (:corridor_id, :from_j, :to_j, ST_GeomFromText(:path, 4326),
                            :length, :highway_type, :lanes, :capacity, :speed, :aadt)
                """),
                {
                    "corridor_id": str(corridor_id),
                    "from_j": junction_ids[link["from"]],
                    "to_j": junction_ids[link["to"]],
                    "path": path,
                    "length": link["length"],
                    "highway_type": link["type"],
                    "lanes": link["lanes"],
                    "capacity": link["lanes"] * 1800,
                    "speed": 50 if link["type"] == "primary" else 40,
                    "aadt": link["aadt"],
                }
            )
            print(f"Created link {i+1}: {link['from']} -> {link['to']}")
        
        await session.commit()
        
        print(f"\nTest data seeded successfully!")
        print(f"Job ID: {job_id}")
        print(f"Corridor ID: {corridor_id}")
        print(f"Junctions: {len(junctions)}")
        print(f"Links: {len(links)}")


if __name__ == "__main__":
    asyncio.run(seed_test_data())
