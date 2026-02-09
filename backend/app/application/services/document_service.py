"""
AXIOM Urban V3.0 - Document Service

Sprint 2: Service layer for document management (upload, storage, retrieval).
"""

import csv
import json
import logging
import zipfile
from datetime import datetime
from pathlib import Path
from typing import Optional, Iterable, Any
from uuid import UUID

from fastapi import UploadFile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.database.models.documents import Document
from app.infrastructure.database.models.data_trust import DataSource, TrustLevel
from app.infrastructure.storage.local import LocalStorageService
from app.application.services.parsers.ai_extractor import AIDataExtractor
from app.application.services.parsers.base import ParseResult
from app.application.services.parsers.csv_parser import CSVParser, ColumnType, CSVParseResult
from app.application.services.parsers.ocr_service import OCRService

logger = logging.getLogger(__name__)


class DocumentService:
    """
    Service for managing document lifecycle.
    
    Coordinates:
    - File storage (via LocalStorageService)
    - Metadata persistence (via SQLAlchemy)
    - Processing triggers (TBD)
    """

    def __init__(self, session: AsyncSession):
        self.session = session
        self.storage = LocalStorageService()
        self.ai_extractor = AIDataExtractor()
        self.csv_parser = CSVParser()
        self.ocr_service = OCRService()

    async def upload_document(
        self,
        file: UploadFile,
        trust_level: TrustLevel = TrustLevel.MEDIUM,
    ) -> Document:
        """
        Handle document upload.
        
        1. Validates file type.
        2. Determines source type.
        3. Saves file to local storage.
        4. Creates database record.
        """
        filename = file.filename or "unknown_file"
        content_type = file.content_type or "application/octet-stream"
        extension = Path(filename).suffix.lower()

        if extension != ".zip":
            raise ValueError("Only .zip uploads are supported. Bundle all datasets into a single ZIP file.")
        
        # Determine source type based on content type/extension
        source_type = self._determine_source_type(content_type, filename)
        
        # Generate generic filename for storage to avoid collisions/issues
        # We use a temp name first or just let the DB ID generation happen first?
        # Actually we need DB ID to make a unique filename, or just use UUID4 
        # But we create the DB record usually to get the ID.
        # Alternatively, we can just generate a UUID here for the filename.
        
        import uuid
        file_uuid = uuid.uuid4()
        storage_filename = f"{file_uuid}{extension}"
        
        # Save file to storage
        try:
            saved_path = await self.storage.save_file(file.file, storage_filename)
            file_size = file.size if file.size else 0 # file.size might be None depending on spooled file
             # If file.size is missing (chunked upload), we might need to check os.stat of saved file
            
            if file_size == 0:
                 # Check actual saved size
                 full_path = self.storage.get_file_path(saved_path)
                 file_size = full_path.stat().st_size
            
            # Create DB Record
            doc = Document(
                id=file_uuid, # Use the same UUID for DB ID
                filename=filename,
                content_type=content_type,
                file_size_bytes=file_size,
                storage_path=saved_path,
                trust_level=trust_level,
                source_type=source_type,
                status="processing", # Set to processing initially
            )
            
            self.session.add(doc)
            await self.session.commit()
            
            # --- ZIP Extraction + Parsing ---
            try:
                from app.infrastructure.database.models.documents import DocumentExtraction

                zip_result = await self._extract_zip_payload(saved_path, trust_level, doc.id)
                if not zip_result.success:
                    doc.status = "failed"
                    doc.error_message = "; ".join(zip_result.errors) if zip_result.errors else "Extraction failed"
                else:
                    extraction = DocumentExtraction(
                        document_id=doc.id,
                        extracted_data=zip_result.data if isinstance(zip_result.data, dict) else {},
                        overall_confidence=self._estimate_overall_confidence(zip_result),
                        field_confidences=zip_result.metadata.get("field_confidences"),
                        extractor_version="axiom-zip-v1",
                    )
                    self.session.add(extraction)
                    doc.status = "completed"
                    if zip_result.warnings:
                        doc.error_message = "; ".join(zip_result.warnings)

                await self.session.commit()

            except Exception as e:
                logger.error(f"ZIP extraction failed for {doc.id}: {e}")
                doc.status = "failed"
                doc.error_message = str(e)
                await self.session.commit()

            await self.session.refresh(doc)
            
            logger.info(f"Document uploaded: {doc.id} ({filename})")
            return doc
            
        except Exception as e:
            logger.error(f"Upload failed for {filename}: {e}")
            # Try to cleanup file if saved
            try:
                self.storage.delete_file(storage_filename)
            except Exception:
                pass
            raise

    async def get_document(self, document_id: UUID) -> Optional[Document]:
        """Get document by ID."""
        return await self.session.get(Document, document_id)

    async def delete_document(self, document_id: UUID) -> bool:
        """
        Delete document and associated file.
        """
        doc = await self.get_document(document_id)
        if not doc:
            return False
        
        # Delete file from storage
        self.storage.delete_file(doc.storage_path)
        
        # Delete from DB
        await self.session.delete(doc)
        await self.session.commit()
        
        logger.info(f"Document deleted: {document_id}")
        return True

    async def list_documents(
        self,
        limit: int = 10,
        offset: int = 0
    ) -> list[Document]:
        """List documents ordered by creation time."""
        result = await self.session.execute(
            select(Document)
            .order_by(Document.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(result.scalars().all())

    def _determine_source_type(self, content_type: str, filename: str) -> DataSource:
        """Determine DataSource enum from mime type or extension."""
        ct = content_type.lower()
        if "zip" in ct:
            return DataSource.MANUAL_ENTRY
        if "csv" in ct:
            return DataSource.CSV_UPLOAD
        if "pdf" in ct:
            return DataSource.PDF_SCAN
        if "image" in ct or "png" in ct or "jpeg" in ct:
            return DataSource.IMAGE_OCR
        
        # Fallback to extension
        ext = Path(filename).suffix.lower()
        if ext == ".zip":
            return DataSource.MANUAL_ENTRY
        if ext == ".csv":
            return DataSource.CSV_UPLOAD
        if ext == ".pdf":
            return DataSource.PDF_SCAN
        if ext in [".png", ".jpg", ".jpeg", ".tiff"]:
            return DataSource.IMAGE_OCR
            
        return DataSource.MANUAL_ENTRY # Default fallback

    def _estimate_overall_confidence(self, result: ParseResult) -> float:
        """Estimate a coarse confidence score for aggregated extractions."""
        try:
            field_conf = result.metadata.get("field_confidences", {})
            if isinstance(field_conf, dict) and field_conf:
                return max(0.3, min(0.95, sum(field_conf.values()) / len(field_conf)))
        except Exception:
            pass
        if result.fields:
            try:
                return max(0.3, min(0.95, sum(f.confidence for f in result.fields) / len(result.fields)))
            except Exception:
                pass
        if isinstance(result.data, dict) and result.data.get("traffic_data"):
            return 0.7
        return 0.55

    async def _extract_zip_payload(
        self,
        storage_path: str,
        trust_level: TrustLevel,
        document_id: UUID,
    ) -> ParseResult:
        """Extract and parse a ZIP bundle into structured traffic data."""
        zip_path = self.storage.get_file_path(storage_path)
        extract_root = self.storage.base_path / f"{document_id}_unzipped"
        extract_root.mkdir(parents=True, exist_ok=True)

        errors: list[str] = []
        warnings: list[str] = []
        files: list[Path] = []

        try:
            files = self._safe_extract_zip(zip_path, extract_root)
        except Exception as exc:
            return ParseResult(
                success=False,
                data=None,
                fields=[],
                errors=[f"ZIP extraction failed: {exc}"],
            )

        traffic_data: list[dict[str, Any]] = []
        file_summaries: list[dict[str, Any]] = []
        field_confidences: dict[str, float] = {}

        gtfs_summary, gtfs_errors = self._summarize_gtfs(files)
        geo_summaries: list[dict[str, Any]] = []
        osm_summaries: list[dict[str, Any]] = []
        shapefile_sets: dict[str, list[str]] = {}

        for path in files:
            rel_path = str(path.relative_to(extract_root))
            ext = path.suffix.lower()
            file_entry: dict[str, Any] = {"path": rel_path, "type": ext.lstrip(".")}

            if path.name in {"stops.txt", "routes.txt", "trips.txt", "stop_times.txt"}:
                file_entry["category"] = "gtfs"
                file_summaries.append(file_entry)
                continue

            if ext == ".csv":
                parse_result = self.csv_parser.parse_file(path, strict_schema=True)
                entries = self._normalize_csv_entries(parse_result)
                for entry in entries:
                    entry["source_file"] = rel_path
                traffic_data.extend(entries)
                file_entry.update({
                    "category": "csv",
                    "rows": parse_result.rows_parsed,
                    "schema_ok": parse_result.success,
                    "schema_id": parse_result.schema_id,
                    "warnings": parse_result.warnings,
                    "errors": parse_result.errors,
                })
                file_summaries.append(file_entry)
                continue

            if ext in {".pdf", ".png", ".jpg", ".jpeg", ".tiff", ".bmp"}:
                try:
                    ocr_result = await self.ocr_service.parse_file(path)
                    if ocr_result.success and isinstance(ocr_result.data, dict) and ocr_result.data.get("text"):
                        ai_result = await self.ai_extractor.extract_traffic_data(
                            ocr_result.data["text"],
                            trust_level=trust_level,
                            document_id=document_id,
                        )
                    else:
                        content_bytes = path.read_bytes()
                        ai_result = await self.ai_extractor.extract_traffic_data(
                            content_bytes,
                            trust_level=trust_level,
                            document_id=document_id,
                            mime_type="application/pdf" if ext == ".pdf" else "image/*",
                        )
                    if ai_result.success and isinstance(ai_result.data, dict):
                        entry = dict(ai_result.data)
                        entry["source_file"] = rel_path
                        traffic_data.append(entry)
                    if isinstance(ai_result.metadata, dict):
                        conf = ai_result.metadata.get("field_confidences")
                        if isinstance(conf, dict):
                            for key, value in conf.items():
                                try:
                                    value_f = float(value)
                                except Exception:
                                    continue
                                field_confidences[key] = max(field_confidences.get(key, 0.0), value_f)
                    if ai_result.errors:
                        warnings.extend(ai_result.errors)
                except Exception as exc:
                    warnings.append(f"{rel_path}: AI/OCR extraction failed ({exc})")
                file_entry["category"] = "scan"
                file_summaries.append(file_entry)
                continue

            if ext in {".geojson", ".json"}:
                try:
                    geo_summary = self._summarize_geojson(path)
                    if geo_summary:
                        geo_summary["source_file"] = rel_path
                        geo_summaries.append(geo_summary)
                except Exception as exc:
                    warnings.append(f"{rel_path}: GeoJSON parse failed ({exc})")
                file_entry["category"] = "geojson"
                file_summaries.append(file_entry)
                continue

            if ext in {".osm", ".xml"}:
                try:
                    osm_summary = self._summarize_osm_xml(path)
                    if osm_summary:
                        osm_summary["source_file"] = rel_path
                        osm_summaries.append(osm_summary)
                except Exception as exc:
                    warnings.append(f"{rel_path}: OSM XML parse failed ({exc})")
                file_entry["category"] = "osm"
                file_summaries.append(file_entry)
                continue

            if ext in {".shp", ".shx", ".dbf", ".prj"}:
                stem = path.stem
                shapefile_sets.setdefault(stem, []).append(path.name)
                file_entry["category"] = "shapefile"
                file_summaries.append(file_entry)
                continue

            file_entry["category"] = "other"
            file_summaries.append(file_entry)

        payload: dict[str, Any] = {
            "schema_version": "axiom-traffic-v1",
            "schema": {
                "strict": True,
                "interval_counts": {
                    "required": ["latitude", "longitude", "interval_start", "interval_end", "volume_veh"],
                    "optional": ["avg_speed_kph", "vehicle_type", "direction", "road_class", "lane_count", "location_name", "source"],
                    "units": {
                        "latitude": "degrees",
                        "longitude": "degrees",
                        "interval_start": "YYYY-MM-DDTHH:MM",
                        "interval_end": "YYYY-MM-DDTHH:MM",
                        "volume_veh": "vehicles per interval",
                        "avg_speed_kph": "km/h",
                    },
                },
                "aadt_summary": {
                    "required": ["latitude", "longitude", "aadt"],
                    "optional": ["road_class", "lane_count", "location_name", "source"],
                    "units": {
                        "latitude": "degrees",
                        "longitude": "degrees",
                        "aadt": "vehicles per day",
                    },
                },
                "gtfs_required": {
                    "stops.txt": ["stop_id", "stop_name", "stop_lat", "stop_lon"],
                    "routes.txt": ["route_id", "route_type", "route_short_name|route_long_name"],
                    "trips.txt": ["route_id", "service_id", "trip_id"],
                    "stop_times.txt": ["trip_id", "arrival_time", "departure_time", "stop_id", "stop_sequence"],
                },
            },
            "traffic_data": traffic_data,
            "files": file_summaries,
            "gtfs_summary": gtfs_summary,
            "geo_summaries": geo_summaries,
            "osm_summaries": osm_summaries,
            "shapefile_sets": shapefile_sets,
        }

        # Promote a single entry to top-level for fusion compatibility.
        if traffic_data:
            payload.update({k: v for k, v in traffic_data[0].items() if k in {
                "location_name",
                "latitude",
                "longitude",
                "aadt",
                "peak_hour_volume",
                "vehicle_count",
                "average_speed_kmph",
                "speed_limit_kmph",
                "observation_date",
                "observation_time",
            }})

        success = len(traffic_data) > 0 or bool(gtfs_summary) or bool(geo_summaries) or bool(osm_summaries)

        if gtfs_errors:
            errors.extend(gtfs_errors)

        if not success and not errors:
            errors.append("No supported datasets found inside ZIP bundle.")

        return ParseResult(
            success=success,
            data=payload,
            fields=[],
            errors=errors,
            warnings=warnings,
            metadata={"field_confidences": field_confidences},
        )

    def _safe_extract_zip(self, zip_path: Path, extract_root: Path, max_files: int = 200) -> list[Path]:
        """Safely extract zip contents with basic path traversal checks."""
        extracted: list[Path] = []
        with zipfile.ZipFile(zip_path, "r") as zf:
            for idx, member in enumerate(zf.infolist()):
                if idx >= max_files:
                    break
                if member.is_dir():
                    continue
                member_path = Path(member.filename)
                if member_path.is_absolute() or ".." in member_path.parts:
                    continue
                target = extract_root / member_path
                target.parent.mkdir(parents=True, exist_ok=True)
                with zf.open(member) as src, open(target, "wb") as dst:
                    dst.write(src.read())
                extracted.append(target)
        return extracted

    def _normalize_csv_entries(self, parse_result: CSVParseResult) -> list[dict[str, Any]]:
        """Normalize CSV parser output into traffic data entries."""
        entries: list[dict[str, Any]] = []
        if not parse_result.data:
            return entries

        for row in parse_result.data:
            entry: dict[str, Any] = {}
            for col, col_type in parse_result.columns_detected.items():
                value = row.get(col)
                if value is None:
                    continue
                col_lower = col.lower()
                if col_lower == "interval_start":
                    entry["interval_start"] = value
                    continue
                if col_lower == "interval_end":
                    entry["interval_end"] = value
                    continue
                if col_lower == "volume_veh":
                    entry["vehicle_count"] = value
                    continue
                if col_type == ColumnType.LATITUDE:
                    entry["latitude"] = value
                elif col_type == ColumnType.LONGITUDE:
                    entry["longitude"] = value
                elif col_type == ColumnType.LOCATION:
                    entry["location_name"] = value
                elif col_type == ColumnType.DATE:
                    entry["observation_date"] = value
                elif col_type == ColumnType.TIME:
                    entry["observation_time"] = value
                elif col_type == ColumnType.SPEED:
                    entry["average_speed_kmph"] = value
                elif col_type == ColumnType.VOLUME:
                    if "aadt" in col_lower:
                        entry["aadt"] = value
                    elif "peak" in col_lower or "vph" in col_lower:
                        entry["peak_hour_volume"] = value
                    else:
                        entry["vehicle_count"] = value
                elif col_type == ColumnType.VEHICLE_TYPE:
                    entry["vehicle_type"] = value
                elif col_type == ColumnType.DIRECTION:
                    entry["direction"] = value

            if entry:
                entries.append(entry)
        return entries

    def _summarize_gtfs(self, files: Iterable[Path]) -> tuple[dict[str, Any] | None, list[str]]:
        """Summarize GTFS bundle if present, enforcing required fields."""
        gtfs_files = {f.name: f for f in files if f.name in {"stops.txt", "routes.txt", "trips.txt", "stop_times.txt"}}
        if not gtfs_files:
            return None, []

        required_fields = {
            "stops.txt": {"stop_id", "stop_name", "stop_lat", "stop_lon"},
            "routes.txt": {"route_id", "route_type"},
            "trips.txt": {"route_id", "service_id", "trip_id"},
            "stop_times.txt": {"trip_id", "arrival_time", "departure_time", "stop_id", "stop_sequence"},
        }
        errors: list[str] = []

        def _count_rows(path: Path) -> int:
            try:
                with open(path, "r", encoding="utf-8") as f:
                    return max(0, sum(1 for _ in f) - 1)
            except Exception:
                return 0

        def _read_header(path: Path) -> list[str]:
            try:
                with open(path, "r", encoding="utf-8") as f:
                    header = f.readline().strip()
                return [h.strip() for h in header.split(",") if h.strip()]
            except Exception:
                return []

        schema_ok = True
        missing_fields: dict[str, list[str]] = {}

        for fname, required in required_fields.items():
            path = gtfs_files.get(fname)
            if not path:
                schema_ok = False
                missing_fields[fname] = sorted(required)
                errors.append(f"GTFS missing required file: {fname}")
                continue
            headers = {h.lower() for h in _read_header(path)}
            missing = sorted({f.lower() for f in required} - headers)
            if fname == "routes.txt" and "route_id" in headers and "route_type" in headers:
                # route_short_name or route_long_name is required
                if "route_short_name" not in headers and "route_long_name" not in headers:
                    missing.append("route_short_name|route_long_name")
            if missing:
                schema_ok = False
                missing_fields[fname] = missing
                errors.append(f"GTFS {fname} missing fields: {', '.join(missing)}")

        return {
            "stops": _count_rows(gtfs_files.get("stops.txt")) if gtfs_files.get("stops.txt") else None,
            "routes": _count_rows(gtfs_files.get("routes.txt")) if gtfs_files.get("routes.txt") else None,
            "trips": _count_rows(gtfs_files.get("trips.txt")) if gtfs_files.get("trips.txt") else None,
            "stop_times": _count_rows(gtfs_files.get("stop_times.txt")) if gtfs_files.get("stop_times.txt") else None,
            "files_present": sorted(gtfs_files.keys()),
            "schema_ok": schema_ok,
            "missing_fields": missing_fields,
        }, errors

    def _summarize_geojson(self, path: Path) -> dict[str, Any] | None:
        """Summarize GeoJSON features and bounding box."""
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            return None
        features = data.get("features") or []
        bbox = data.get("bbox")
        if not bbox and isinstance(features, list):
            coords = []
            for feature in features:
                geom = feature.get("geometry") if isinstance(feature, dict) else None
                if not geom:
                    continue
                coords.extend(self._flatten_coordinates(geom.get("coordinates")))
            if coords:
                lons, lats = zip(*coords)
                bbox = [min(lons), min(lats), max(lons), max(lats)]
        return {
            "feature_count": len(features) if isinstance(features, list) else 0,
            "bbox": bbox,
        }

    def _summarize_osm_xml(self, path: Path) -> dict[str, Any] | None:
        """Summarize OSM XML nodes/ways."""
        import xml.etree.ElementTree as ET
        tree = ET.parse(path)
        root = tree.getroot()
        nodes = root.findall("node")
        ways = root.findall("way")
        bounds = root.find("bounds")
        bbox = None
        if bounds is not None:
            try:
                bbox = [
                    float(bounds.get("minlon", 0)),
                    float(bounds.get("minlat", 0)),
                    float(bounds.get("maxlon", 0)),
                    float(bounds.get("maxlat", 0)),
                ]
            except Exception:
                bbox = None
        return {
            "node_count": len(nodes),
            "way_count": len(ways),
            "bbox": bbox,
        }

    def _flatten_coordinates(self, coords: Any) -> list[tuple[float, float]]:
        """Flatten nested coordinate arrays into lon/lat pairs."""
        if coords is None:
            return []
        if isinstance(coords, (list, tuple)) and len(coords) == 2 and all(isinstance(v, (int, float)) for v in coords):
            return [(float(coords[0]), float(coords[1]))]
        flattened: list[tuple[float, float]] = []
        if isinstance(coords, (list, tuple)):
            for item in coords:
                flattened.extend(self._flatten_coordinates(item))
        return flattened
