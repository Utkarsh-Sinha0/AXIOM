"""
AXIOM Urban V3.0 - CSV Parser

Parses traffic survey CSV files and extracts structured data.
"""

import csv
import logging
from dataclasses import dataclass, field
from datetime import datetime, time
from io import StringIO
from pathlib import Path
from typing import Any, Optional

logger = logging.getLogger(__name__)


@dataclass
class TrafficCount:
    """Single traffic count record."""
    location: str
    timestamp: Optional[datetime] = None
    direction: str = ""
    vehicle_type: str = ""
    count: int = 0
    speed_kmph: Optional[float] = None
    lane: Optional[int] = None


@dataclass
class ParsedCSVData:
    """Result of CSV parsing."""
    success: bool
    records: list[TrafficCount] = field(default_factory=list)
    columns: list[str] = field(default_factory=list)
    row_count: int = 0
    errors: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)


class CSVParser:
    """
    Parser for traffic survey CSV files.
    
    Handles various CSV formats from traffic counting surveys.
    """
    
    # Common column name mappings
    COLUMN_MAPPINGS = {
        "location": ["location", "site", "junction", "intersection", "station"],
        "timestamp": ["timestamp", "datetime", "date_time", "time", "date"],
        "direction": ["direction", "dir", "movement", "approach"],
        "vehicle_type": ["vehicle_type", "type", "veh_type", "category", "class"],
        "count": ["count", "volume", "total", "vehicles", "no_of_vehicles"],
        "speed": ["speed", "speed_kmph", "avg_speed", "velocity"],
        "lane": ["lane", "lane_no", "lane_number"],
    }
    
    def __init__(self):
        """Initialize CSV parser."""
        self.supported_extensions = {".csv", ".txt"}
    
    def parse_file(self, file_path: Path) -> ParsedCSVData:
        """
        Parse CSV file.
        
        Args:
            file_path: Path to CSV file
            
        Returns:
            ParsedCSVData with extracted records
        """
        if not file_path.exists():
            return ParsedCSVData(
                success=False,
                errors=[f"File not found: {file_path}"],
            )
        
        if file_path.suffix.lower() not in self.supported_extensions:
            return ParsedCSVData(
                success=False,
                errors=[f"Unsupported file type: {file_path.suffix}"],
            )
        
        try:
            with open(file_path, "r", encoding="utf-8-sig") as f:
                return self.parse_content(f.read())
        except UnicodeDecodeError:
            # Try with different encoding
            try:
                with open(file_path, "r", encoding="latin-1") as f:
                    return self.parse_content(f.read())
            except Exception as e:
                return ParsedCSVData(
                    success=False,
                    errors=[f"Failed to read file: {e}"],
                )
        except Exception as e:
            return ParsedCSVData(
                success=False,
                errors=[f"Failed to parse file: {e}"],
            )
    
    def parse_content(self, content: str) -> ParsedCSVData:
        """
        Parse CSV content string.
        
        Args:
            content: CSV content as string
            
        Returns:
            ParsedCSVData with extracted records
        """
        if not content.strip():
            return ParsedCSVData(
                success=False,
                errors=["Empty content"],
            )
        
        try:
            # Detect delimiter
            dialect = csv.Sniffer().sniff(content[:1024], delimiters=",;\t")
            reader = csv.DictReader(StringIO(content), dialect=dialect)
            
            records = []
            errors = []
            columns = reader.fieldnames or []
            
            # Map columns
            column_map = self._map_columns(columns)
            
            for i, row in enumerate(reader):
                try:
                    record = self._parse_row(row, column_map)
                    if record:
                        records.append(record)
                except Exception as e:
                    errors.append(f"Row {i + 2}: {e}")
            
            return ParsedCSVData(
                success=True,
                records=records,
                columns=list(columns),
                row_count=len(records),
                errors=errors,
                metadata={"column_map": column_map},
            )
        except Exception as e:
            return ParsedCSVData(
                success=False,
                errors=[f"Parse error: {e}"],
            )
    
    def _map_columns(self, columns: list[str]) -> dict[str, str]:
        """Map actual column names to standard names."""
        result = {}
        
        for col in columns:
            col_lower = col.lower().strip()
            for standard, variants in self.COLUMN_MAPPINGS.items():
                if col_lower in variants or any(v in col_lower for v in variants):
                    result[standard] = col
                    break
        
        return result
    
    def _parse_row(self, row: dict, column_map: dict) -> Optional[TrafficCount]:
        """Parse a single row into TrafficCount."""
        location = row.get(column_map.get("location", ""), "Unknown")
        
        # Parse count
        count_col = column_map.get("count", "")
        count = 0
        if count_col and row.get(count_col):
            try:
                count = int(float(row[count_col]))
            except ValueError:
                pass
        
        # Parse speed
        speed = None
        speed_col = column_map.get("speed", "")
        if speed_col and row.get(speed_col):
            try:
                speed = float(row[speed_col])
            except ValueError:
                pass
        
        # Parse timestamp
        timestamp = None
        ts_col = column_map.get("timestamp", "")
        if ts_col and row.get(ts_col):
            timestamp = self._parse_timestamp(row[ts_col])
        
        return TrafficCount(
            location=location,
            timestamp=timestamp,
            direction=row.get(column_map.get("direction", ""), ""),
            vehicle_type=row.get(column_map.get("vehicle_type", ""), ""),
            count=count,
            speed_kmph=speed,
            lane=self._parse_int(row.get(column_map.get("lane", ""), "")),
        )
    
    def _parse_timestamp(self, value: str) -> Optional[datetime]:
        """Parse timestamp from various formats."""
        formats = [
            "%Y-%m-%d %H:%M:%S",
            "%Y-%m-%d %H:%M",
            "%d/%m/%Y %H:%M:%S",
            "%d/%m/%Y %H:%M",
            "%m/%d/%Y %H:%M:%S",
            "%d-%m-%Y %H:%M",
            "%Y%m%d%H%M",
        ]
        
        for fmt in formats:
            try:
                return datetime.strptime(value.strip(), fmt)
            except ValueError:
                continue
        
        return None
    
    def _parse_int(self, value: str) -> Optional[int]:
        """Parse integer from string."""
        if not value:
            return None
        try:
            return int(float(value))
        except ValueError:
            return None
