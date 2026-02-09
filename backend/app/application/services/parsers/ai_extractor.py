"""
AXIOM Urban V4.0 - AI Data Extractor

Sprint 2 Task S2-T3: Use Gemini to extract structured data from unstructured text.
"""

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional
from uuid import UUID

from google import genai
from google.genai import types

from app.core.config import get_settings
from app.core.logging import get_logger
from app.infrastructure.database.models.data_trust import ExtractedField, TrafficDataExtraction, TrustLevel
from app.application.services.parsers.base import BaseParser, ParseResult

logger = get_logger(__name__)


EXTRACTION_PROMPT = """You are a traffic data extraction expert. Extract structured traffic data from the following text.

Text to analyze:
{text}

Extract the following fields if present:
- location_name: The name or description of the location
- latitude: Latitude coordinate (if available)
- longitude: Longitude coordinate (if available)
- aadt: Annual Average Daily Traffic count
- peak_hour_volume: Peak hour traffic volume
- vehicle_count: Total vehicle count
- observation_date: Date of observation (in YYYY-MM-DD format)
- observation_time: Time of observation
- average_speed_kmph: Average speed in km/h
- speed_limit_kmph: Speed limit in km/h
- notes: Any additional relevant notes

For each field, also provide a confidence score from 0.0 to 1.0 indicating how confident you are in the extraction.

Return ONLY valid JSON in this exact format:
{{
    "location_name": {{"value": "...", "confidence": 0.9}},
    "latitude": {{"value": 12.9172, "confidence": 0.8}},
    "longitude": {{"value": 77.6412, "confidence": 0.8}},
    "aadt": {{"value": 50000, "confidence": 0.7}},
    "peak_hour_volume": {{"value": 3200, "confidence": 0.6}},
    "vehicle_count": {{"value": null, "confidence": 0.0}},
    "observation_date": {{"value": "2024-01-15", "confidence": 0.9}},
    "observation_time": {{"value": "08:00-09:00", "confidence": 0.5}},
    "average_speed_kmph": {{"value": 45.5, "confidence": 0.6}},
    "speed_limit_kmph": {{"value": 60, "confidence": 0.8}},
    "notes": {{"value": "Survey conducted during weekday peak hours", "confidence": 0.9}}
}}

If a field is not present, set value to null and confidence to 0.0.
Return ONLY the JSON, no additional text."""


class AIDataExtractor(BaseParser):
    """
    AI-powered data extractor using Gemini.
    
    Extracts structured traffic data from unstructured text
    with confidence scores for each field.
    """
    
    def __init__(self):
        self.settings = get_settings()
        self._gemini_available = bool(self.settings.gemini_api_key_list)
        api_key = self.settings.gemini_api_key_list[0] if self._gemini_available else ""
        self._client = (
            genai.Client(api_key=api_key)
            if self._gemini_available
            else None
        )
    
    async def parse_file(self, file_path: Path) -> ParseResult:
        """Parse text file using AI."""
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                content = f.read()
            return await self.extract_traffic_data(content)
        except Exception as e:
            return ParseResult(
                success=False,
                data=None,
                fields=[],
                errors=[f"Failed to read file: {e}"],
            )

    async def parse_content(self, content: bytes, mime_type: str = "text/plain") -> ParseResult:
        """Parse raw content bytes using AI."""
        return await self.extract_traffic_data(content, mime_type=mime_type)

    async def extract_traffic_data(
        self,
        content: bytes | str,
        trust_level: TrustLevel = TrustLevel.MEDIUM,
        document_id: Optional[UUID] = None,
        mime_type: str = "text/plain",
    ) -> ParseResult:
        """
        Extract structured traffic data from text using AI.
        
        Args:
            text: Unstructured text to analyze
            trust_level: Trust level for the source
            document_id: Optional document ID for tracking
            
        Returns:
            ParseResult with extracted data
        """
        text: Optional[str] = None
        if isinstance(content, bytes):
            try:
                text = content.decode("utf-8")
            except UnicodeDecodeError:
                text = None
        else:
            text = content

        if text is not None and len(text.strip()) < 10:
            return ParseResult(
                success=False,
                data=None,
                fields=[],
                errors=["Text too short for extraction"],
            )
        
        if not self._gemini_available:
            if self.settings.engine_strict_mode:
                return ParseResult(
                    success=False,
                    data=None,
                    fields=[],
                    errors=["Gemini API key not configured (required for production ingestion)"],
                )
            if text is None:
                return ParseResult(
                    success=False,
                    data=None,
                    fields=[],
                    errors=["Gemini API key not configured and content is not text"],
                )
            return self._fallback_extraction(text, trust_level, document_id)
        
        try:
            response = self._call_gemini(text, content if isinstance(content, bytes) else None, mime_type)
            return self._parse_response(response, trust_level, document_id)
        except Exception as e:
            logger.error(f"AI extraction failed: {e}")
            if self.settings.engine_strict_mode:
                return ParseResult(
                    success=False,
                    data=None,
                    fields=[],
                    errors=[f"Gemini extraction failed (strict mode): {e}"],
                )
            if text is None:
                return ParseResult(
                    success=False,
                    data=None,
                    fields=[],
                    errors=[str(e)],
                )
            return self._fallback_extraction(text, trust_level, document_id)
    
    def _call_gemini(self, text: Optional[str], content: Optional[bytes], mime_type: str) -> str:
        """Call Gemini API for extraction."""
        if not self._client:
            raise RuntimeError("Gemini client not configured")

        # Truncate text if too long to avoid token limits
        prompt_text = EXTRACTION_PROMPT.format(text=(text or "")[:30000])
        contents = [prompt_text]
        if content:
            contents.append(types.Part.from_bytes(data=content, mime_type=mime_type))

        response = self._client.models.generate_content(
            model=(self.settings.gemini_model or "gemini-3-pro"),
            contents=contents,
            config=types.GenerateContentConfig(
                response_mime_type="application/json"
            ),
        )
        return response.text
    
    def _parse_response(
        self,
        response: str,
        trust_level: TrustLevel,
        document_id: Optional[UUID],
    ) -> ParseResult:
        """Parse Gemini response into structured data."""
        errors = []
        
        # Extract JSON from response
        json_match = re.search(r'\{[\s\S]*\}', response)
        if not json_match:
            return ParseResult(
                success=False,
                data=None,
                fields=[],
                metadata={"raw_response": response},
                errors=["No JSON found in AI response"],
            )
        
        try:
            data = json.loads(json_match.group())
        except json.JSONDecodeError as e:
            return ParseResult(
                success=False,
                data=None,
                fields=[],
                metadata={"raw_response": response},
                errors=[f"Failed to parse JSON: {e}"],
            )
        
        # Extract fields
        fields = []
        field_confidences = {}
        
        for field_name, field_data in data.items():
            if isinstance(field_data, dict):
                value = field_data.get("value")
                confidence = field_data.get("confidence", 0.0)
            else:
                value = field_data
                confidence = 0.5
            
            if value is not None:
                fields.append(ExtractedField(
                    field_name=field_name,
                    value=value,
                    confidence=float(confidence),
                ))
                field_confidences[field_name] = float(confidence)
        
        # Flatten data for simple JSON storage
        flat_data = {
            "location_name": self._get_value(data, "location_name"),
            "latitude": self._get_float(data, "latitude"),
            "longitude": self._get_float(data, "longitude"),
            "aadt": self._get_int(data, "aadt"),
            "peak_hour_volume": self._get_int(data, "peak_hour_volume"),
            "vehicle_count": self._get_int(data, "vehicle_count"),
            "observation_date": self._get_value(data, "observation_date"),
            "observation_time": self._get_value(data, "observation_time"),
            "average_speed_kmph": self._get_float(data, "average_speed_kmph"),
            "speed_limit_kmph": self._get_int(data, "speed_limit_kmph"),
            "notes": self._get_value(data, "notes"),
        }

        # Also create TrafficDataExtraction object validation? 
        # For now, just returning the flat dict as data is fine for ParseResult.
        
        return ParseResult(
            success=True,
            data=flat_data,
            fields=fields,
            metadata={
                "raw_response": response,
                "field_confidences": field_confidences,
                "trust_level": trust_level.value if trust_level else None
            },
            errors=errors,
        )
    
    def _fallback_extraction(
        self,
        text: str,
        trust_level: TrustLevel,
        document_id: Optional[UUID],
    ) -> ParseResult:
        """
        Fallback extraction using regex patterns when Gemini is unavailable.
        """
        fields = []
        field_confidences = {}
        data = {}
        
        # Extract numbers that might be traffic volumes
        volume_patterns = [
            (r'(\d{1,3}(?:,\d{3})*)\s*(?:vehicles?|veh|vpd|aadt)', "volume"),
            (r'traffic\s*(?:volume|count)[:\s]+(\d{1,3}(?:,\d{3})*)', "volume"),
        ]
        
        for pattern, field_name in volume_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                value = int(match.group(1).replace(",", ""))
                fields.append(ExtractedField(
                    field_name=field_name,
                    value=value,
                    confidence=0.5,
                    source_text=match.group(0),
                ))
                field_confidences[field_name] = 0.5
                data["vehicle_count"] = value
                break
        
        # Extract coordinates
        coord_pattern = r'(\d+\.\d+)[°,\s]+[NS]?\s*[,\s]+\s*(\d+\.\d+)[°,\s]+[EW]?'
        coord_match = re.search(coord_pattern, text)
        if coord_match:
            fields.append(ExtractedField(
                field_name="latitude",
                value=float(coord_match.group(1)),
                confidence=0.6,
            ))
            fields.append(ExtractedField(
                field_name="longitude",
                value=float(coord_match.group(2)),
                confidence=0.6,
            ))
            data["latitude"] = float(coord_match.group(1))
            data["longitude"] = float(coord_match.group(2))
        
        # Extract speed
        speed_pattern = r'(\d+(?:\.\d+)?)\s*(?:km/?h|kmph|kph)'
        speed_match = re.search(speed_pattern, text, re.IGNORECASE)
        if speed_match:
            fields.append(ExtractedField(
                field_name="average_speed_kmph",
                value=float(speed_match.group(1)),
                confidence=0.5,
            ))
            data["average_speed_kmph"] = float(speed_match.group(1))
        
        return ParseResult(
            success=len(fields) > 0,
            data=data,
            fields=fields,
            metadata={
                "raw_response": "[Fallback regex extraction]",
                "field_confidences": field_confidences,
                "trust_level": trust_level.value if trust_level else None,
                "extraction_method": "regex_fallback"
            },
            errors=["Using fallback extraction - Gemini API key not configured"] if not self._gemini_available else [],
        )
    
    def _get_value(self, data: dict, key: str) -> Optional[str]:
        """Get string value from extraction data."""
        field = data.get(key)
        if isinstance(field, dict):
            return field.get("value")
        return field if field else None
    
    def _get_float(self, data: dict, key: str) -> Optional[float]:
        """Get float value from extraction data."""
        value = self._get_value(data, key)
        if value is not None:
            try:
                return float(value)
            except (ValueError, TypeError):
                return None
        return None
    
    def _get_int(self, data: dict, key: str) -> Optional[int]:
        """Get int value from extraction data."""
        value = self._get_value(data, key)
        if value is not None:
            try:
                return int(value)
            except (ValueError, TypeError):
                return None
        return None
    
    @property
    def is_available(self) -> bool:
        """Check if AI extraction is available."""
        return self._gemini_available
