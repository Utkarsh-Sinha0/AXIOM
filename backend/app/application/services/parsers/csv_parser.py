"""
AXIOM Urban V3.0 - CSV Parser Service

Sprint 2 Task S2-T2: Parse CSV files with column auto-detection.
"""

import csv
import io
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any, Optional

from app.core.logging import get_logger
from app.infrastructure.database.models.data_trust import (
    DataSource,
    ExtractedField,
    TrafficDataExtraction,
    TrustLevel,
)

logger = get_logger(__name__)


class ColumnType(str, Enum):
    """Detected column types for traffic data."""
    
    LOCATION = "location"
    LATITUDE = "latitude"
    LONGITUDE = "longitude"
    DATE = "date"
    TIME = "time"
    VOLUME = "volume"
    SPEED = "speed"
    VEHICLE_TYPE = "vehicle_type"
    DIRECTION = "direction"
    UNKNOWN = "unknown"


# Column name patterns for auto-detection (ordered by specificity)
# More specific patterns should be checked first
COLUMN_PATTERNS_ORDERED = [
    # Speed must come before lat/lon due to overlapping patterns
    (ColumnType.SPEED, [
        "speed", "velocity", "kmph", "mph", "avg_speed",
    ]),
    (ColumnType.VOLUME, [
        "volume", "count", "traffic", "vehicles", "aadt",
        "pcu", "vph", "flow", "total",
    ]),
    (ColumnType.DATE, [
        "date", "day", "observation_date", "survey_date",
    ]),
    (ColumnType.TIME, [
        "time", "hour", "observation_time", "timestamp", "interval_start", "interval_end",
    ]),
    (ColumnType.LATITUDE, [
        "latitude", "lat_deg", "_lat",
    ]),
    (ColumnType.LONGITUDE, [
        "longitude", "lon_deg", "_lon", "_lng",
    ]),
    (ColumnType.LOCATION, [
        "location", "place", "site", "junction", "intersection",
        "road", "street", "name", "station",
    ]),
    (ColumnType.VEHICLE_TYPE, [
        "vehicle", "type", "class", "category", "mode",
    ]),
    (ColumnType.DIRECTION, [
        "direction", "dir", "bound", "movement", "approach",
    ]),
]

# Special exact matches for short patterns
EXACT_MATCHES = {
    "lat": ColumnType.LATITUDE,
    "lon": ColumnType.LONGITUDE,
    "lng": ColumnType.LONGITUDE,
    "x": ColumnType.LONGITUDE,
    "y": ColumnType.LATITUDE,
}


@dataclass
class CSVParseResult:
    """Result of parsing a CSV file."""
    
    success: bool
    rows_parsed: int
    columns_detected: dict[str, ColumnType]
    data: list[dict[str, Any]]
    fields: list[ExtractedField]
    errors: list[str]
    warnings: list[str]
    schema_id: Optional[str] = None


class CSVParser:
    """
    Parser for CSV traffic data files.
    
    Features:
    - Auto-detects delimiters (comma, semicolon, tab)
    - Auto-detects column types based on naming patterns
    - Handles various encodings
    - Validates and transforms data
    """
    
    def __init__(self):
        self.supported_encodings = ["utf-8", "utf-8-sig", "latin-1", "cp1252"]
        self.supported_delimiters = [",", ";", "\t", "|"]
    
    def detect_column_type(self, column_name: str) -> ColumnType:
        """
        Detect column type from column name.
        
        Args:
            column_name: The column header name
            
        Returns:
            Detected ColumnType
        """
        name_lower = column_name.lower().strip()
        
        # Check exact matches first (for short patterns like 'lat', 'lon')
        if name_lower in EXACT_MATCHES:
            return EXACT_MATCHES[name_lower]
        
        # Check patterns in order (more specific first)
        for col_type, patterns in COLUMN_PATTERNS_ORDERED:
            for pattern in patterns:
                if pattern in name_lower:
                    return col_type
        
        return ColumnType.UNKNOWN
    
    def detect_delimiter(self, sample: str) -> str:
        """
        Detect CSV delimiter from sample content.
        
        Args:
            sample: First few lines of the CSV
            
        Returns:
            Detected delimiter character
        """
        try:
            sniffer = csv.Sniffer()
            dialect = sniffer.sniff(sample, delimiters=",;\t|")
            return dialect.delimiter
        except csv.Error:
            # Default to comma if detection fails
            return ","
    
    def parse_file(
        self,
        file_path: Path,
        max_rows: int = 10000,
        strict_schema: bool = False,
    ) -> CSVParseResult:
        """
        Parse a CSV file and extract traffic data.
        
        Args:
            file_path: Path to the CSV file
            max_rows: Maximum rows to parse
            
        Returns:
            CSVParseResult with parsed data
        """
        errors = []
        warnings = []
        
        if not file_path.exists():
            return CSVParseResult(
                success=False,
                rows_parsed=0,
                columns_detected={},
                data=[],
                fields=[],
                errors=[f"File not found: {file_path}"],
                warnings=[],
            )
        
        # Try different encodings
        content = None
        used_encoding = None
        
        for encoding in self.supported_encodings:
            try:
                with open(file_path, "r", encoding=encoding) as f:
                    content = f.read()
                    used_encoding = encoding
                    break
            except UnicodeDecodeError:
                continue
        
        if content is None:
            return CSVParseResult(
                success=False,
                rows_parsed=0,
                columns_detected={},
                data=[],
                fields=[],
                errors=["Failed to decode file with any supported encoding"],
                warnings=[],
            )
        
        return self.parse_content(content, max_rows=max_rows, strict_schema=strict_schema)
    
    def parse_content(
        self,
        content: str,
        max_rows: int = 10000,
        strict_schema: bool = False,
    ) -> CSVParseResult:
        """
        Parse CSV content string.
        
        Args:
            content: CSV content as string
            max_rows: Maximum rows to parse
            
        Returns:
            CSVParseResult with parsed data
        """
        errors = []
        warnings = []
        
        if not content.strip():
            return CSVParseResult(
                success=False,
                rows_parsed=0,
                columns_detected={},
                data=[],
                fields=[],
                errors=["Empty CSV content"],
                warnings=[],
            )
        
        # Detect delimiter
        sample = "\n".join(content.split("\n")[:5])
        delimiter = self.detect_delimiter(sample)
        
        # Parse CSV
        reader = csv.DictReader(io.StringIO(content), delimiter=delimiter)
        
        if not reader.fieldnames:
            return CSVParseResult(
                success=False,
                rows_parsed=0,
                columns_detected={},
                data=[],
                fields=[],
                errors=["No column headers found"],
                warnings=[],
            )
        
        # Detect column types
        columns_detected = {
            col: self.detect_column_type(col)
            for col in reader.fieldnames
        }
        
        # Log detected columns
        logger.info(
            f"Detected columns: {columns_detected}",
            extra={"delimiter": delimiter}
        )
        
        schema_id = None
        if strict_schema:
            valid, schema_id, schema_errors = self._validate_strict_schema(reader.fieldnames)
            if not valid:
                return CSVParseResult(
                    success=False,
                    rows_parsed=0,
                    columns_detected=columns_detected,
                    data=[],
                    fields=[],
                    errors=schema_errors,
                    warnings=[],
                    schema_id=None,
                )

        # Parse rows
        data = []
        row_errors = 0
        
        for i, row in enumerate(reader):
            if i >= max_rows:
                warnings.append(f"Truncated at {max_rows} rows")
                break
            
            try:
                parsed_row = self._parse_row(row, columns_detected)
                data.append(parsed_row)
            except Exception as e:
                row_errors += 1
                if row_errors <= 5:
                    errors.append(f"Row {i+2}: {str(e)}")
        
        if row_errors > 5:
            warnings.append(f"... and {row_errors - 5} more row errors")
        
        # Extract fields with confidence
        fields = self._extract_fields(data, columns_detected)
        
        return CSVParseResult(
            success=len(errors) == 0,
            rows_parsed=len(data),
            columns_detected=columns_detected,
            data=data,
            fields=fields,
            errors=errors,
            warnings=warnings,
            schema_id=schema_id,
        )

    def _validate_strict_schema(self, fieldnames: list[str]) -> tuple[bool, Optional[str], list[str]]:
        """Validate CSV field names against strict schemas (interval or AADT)."""
        if not fieldnames:
            return False, None, ["No column headers found."]

        lowered = {name.strip().lower() for name in fieldnames}
        interval_required = {"latitude", "longitude", "interval_start", "interval_end", "volume_veh"}
        aadt_required = {"latitude", "longitude", "aadt"}

        if interval_required.issubset(lowered):
            return True, "interval_counts", []
        if aadt_required.issubset(lowered):
            return True, "aadt_summary", []

        missing_interval = sorted(interval_required - lowered)
        missing_aadt = sorted(aadt_required - lowered)
        errors = [
            "Strict CSV schema validation failed. Use one of the allowed schemas:",
            f"Interval schema requires: {', '.join(sorted(interval_required))}. Missing: {', '.join(missing_interval) or 'none'}.",
            f"AADT schema requires: {', '.join(sorted(aadt_required))}. Missing: {', '.join(missing_aadt) or 'none'}.",
        ]
        return False, None, errors
    
    def _parse_row(
        self,
        row: dict[str, str],
        column_types: dict[str, ColumnType],
    ) -> dict[str, Any]:
        """Parse and validate a single row."""
        parsed = {}
        
        for col_name, col_type in column_types.items():
            value = row.get(col_name, "").strip()
            
            if not value:
                parsed[col_name] = None
                continue
            
            try:
                if col_type in (ColumnType.LATITUDE, ColumnType.LONGITUDE):
                    parsed[col_name] = float(value)
                elif col_type == ColumnType.VOLUME:
                    # Handle values with commas (e.g., "1,234")
                    parsed[col_name] = int(value.replace(",", ""))
                elif col_type == ColumnType.SPEED:
                    parsed[col_name] = float(value.replace(",", ""))
                elif col_type == ColumnType.DATE:
                    parsed[col_name] = self._parse_date(value)
                else:
                    parsed[col_name] = value
            except (ValueError, TypeError):
                parsed[col_name] = value  # Keep as string if parse fails
        
        return parsed
    
    def _parse_date(self, value: str) -> Optional[str]:
        """Try to parse date string into ISO format."""
        formats = [
            "%Y-%m-%d", "%d-%m-%Y", "%m/%d/%Y", "%d/%m/%Y",
            "%Y/%m/%d", "%d %b %Y", "%B %d, %Y",
        ]
        
        for fmt in formats:
            try:
                dt = datetime.strptime(value, fmt)
                return dt.strftime("%Y-%m-%d")
            except ValueError:
                continue
        
        return value  # Return as-is if parsing fails
    
    def _extract_fields(
        self,
        data: list[dict[str, Any]],
        column_types: dict[str, ColumnType],
    ) -> list[ExtractedField]:
        """Extract summary fields from parsed data."""
        fields = []
        
        if not data:
            return fields
        
        # Count unique locations
        location_cols = [k for k, v in column_types.items() if v == ColumnType.LOCATION]
        if location_cols:
            locations = set()
            for row in data:
                for col in location_cols:
                    if row.get(col):
                        locations.add(row[col])
            
            fields.append(ExtractedField(
                field_name="unique_locations",
                value=len(locations),
                confidence=0.9,
            ))
        
        # Sum volumes
        volume_cols = [k for k, v in column_types.items() if v == ColumnType.VOLUME]
        if volume_cols:
            total_volume = 0
            for row in data:
                for col in volume_cols:
                    val = row.get(col)
                    if isinstance(val, (int, float)):
                        total_volume += val
            
            fields.append(ExtractedField(
                field_name="total_volume",
                value=total_volume,
                confidence=0.85,
            ))
        
        # Average speed
        speed_cols = [k for k, v in column_types.items() if v == ColumnType.SPEED]
        if speed_cols:
            speeds = []
            for row in data:
                for col in speed_cols:
                    val = row.get(col)
                    if isinstance(val, (int, float)) and val > 0:
                        speeds.append(val)
            
            if speeds:
                fields.append(ExtractedField(
                    field_name="average_speed",
                    value=round(sum(speeds) / len(speeds), 1),
                    confidence=0.85,
                ))
        
        return fields
