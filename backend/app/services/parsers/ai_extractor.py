import os
import json
import logging
from typing import Dict, Any, Optional
from google import genai
from google.genai import types

logger = logging.getLogger(__name__)

class AIExtractor:
    """
    Service to extract structured data from unstructured documents using Google Gemini.
    """
    
    def __init__(self):
        self.api_key = os.environ.get("GEMINI_API_KEY")
        if not self.api_key:
            logger.warning("GEMINI_API_KEY not found in environment variables.")
            self.client = None
        else:
            self.client = genai.Client(api_key=self.api_key)

    async def extract_traffic_data(self, file_content: bytes, mime_type: str) -> Dict[str, Any]:
        """
        Extracts traffic volume counts, peak hours, and geometry from a document.
        """
        if not self.client:
            return {"error": "AI Service unavailable (Missing API Key)"}

        prompt = """
        Analyze this traffic engineering document. Extract the following in JSON:
        1. "volumes": List of traffic counts (e.g., {"vehicle": "Car", "count": 120}).
        2. "peak_hour": Time range (e.g., "09:00 - 10:00").
        3. "junction_name": Name of the location if present.
        4. "geometry": Any visible lane counts or road widths.
        
        Return ONLY valid JSON.
        """
        
        try:
            # Create a B64 part (conceptually, SDK handles bytes directly usually)
            # For the new google-genai SDK 1.0, we pass content directly
            
            response = self.client.models.generate_content(
                model="gemini-2.0-flash",
                contents=[
                    prompt,
                    types.Part.from_bytes(data=file_content, mime_type=mime_type)
                ],
                config=types.GenerateContentConfig(
                    response_mime_type="application/json"
                )
            )
            
            return json.loads(response.text)
            
        except Exception as e:
            logger.error(f"AI Extraction failed: {e}")
            return {"error": str(e)}

ai_extractor = AIExtractor()
