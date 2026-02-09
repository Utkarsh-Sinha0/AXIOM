"""
AXIOM Urban V3.0 - AI Junction Design Assistant

Sprint 6 Task S6-T5: Use Gemini to suggest modifications when no direct match exists.
"""

import logging
import os
from dataclasses import dataclass
from typing import Optional


@dataclass
class AIDesignSuggestion:
    """AI-generated design suggestion."""
    
    suggested_design: str
    modifications: list[str]
    hybrid_elements: list[str]
    rationale: str
    confidence: float
    irc_considerations: list[str]
    implementation_notes: list[str]
    estimated_cost_class: str  # "low", "medium", "high", "very_high"


@dataclass
class CustomDesignRequest:
    """Request for a custom design."""
    
    # Current conditions
    volume_vph: int
    approaches: int
    speed_kph: int
    pedestrian_volume_pph: int
    
    # Constraints
    max_width_m: float
    max_length_m: float
    budget_class: str  # "limited", "moderate", "flexible"
    
    # Requirements
    must_be_signalized: bool = False
    cycle_facilities_required: bool = False
    bus_priority_required: bool = False
    
    # Context
    location_type: str = "urban"  # "urban", "suburban", "rural"
    adjacent_land_use: str = "mixed"
    
    # Near misses from matcher
    near_match_designs: list[str] = None


class JunctionAI:
    """
    AI-powered junction design customization.
    
    Uses Gemini to suggest modifications when no direct match exists.
    Falls back to rule-based suggestions when API is unavailable.
    """
    
    def __init__(self, api_key: Optional[str] = None):
        """
        Initialize AI assistant.
        
        Args:
            api_key: Gemini API key (optional, uses env if not provided)
        """
        self.api_key = api_key or os.getenv("GEMINI_API_KEY")
        self.use_ai = bool(self.api_key)
    
    async def suggest_design(
        self,
        request: CustomDesignRequest,
    ) -> AIDesignSuggestion:
        """
        Generate AI-suggested design modifications.
        
        Args:
            request: Custom design request
            
        Returns:
            AIDesignSuggestion with recommendations
        """
        if self.use_ai:
            try:
                return await self._ai_suggest(request)
            except Exception:
                pass  # Fall back to rules
        
        return self._rule_based_suggest(request)
    
    async def _ai_suggest(self, request: CustomDesignRequest) -> AIDesignSuggestion:
        """
        Use Gemini API for suggestions.
        
        Gemini acts as PLANNER only - no physics calculations.
        All engineering calculations remain in Python.
        """
        # Build prompt for planning suggestions
        prompt = self._build_prompt(request)
        
        # Use existing Gemini client for planning only
        from app.agent.gemini_client import GeminiClient
        client = GeminiClient()
        
        try:
            # Gemini provides design suggestions (planning role)
            response = await client.generate_response(prompt)
            
            # Parse AI planning suggestions
            if response.text:
                return self._parse_ai_suggestions(response.text, request)
            else:
                logger.warning("Gemini returned empty response, falling back to rules")
                return self._rule_based_suggest(request)
                
        except Exception as e:
            logger.error(f"Gemini API planning failed: {e}")
            # Fallback to rule-based engineering suggestions
            return self._rule_based_suggest(request)
    
    def _build_prompt(self, request: CustomDesignRequest) -> str:
        """Build prompt for Gemini."""
        near_matches = ", ".join(request.near_match_designs or ["none"])
        
        return f"""
You are an expert traffic engineer specializing in Indian road design standards (IRC).

Design a junction solution for the following conditions:
- Traffic Volume: {request.volume_vph} vph
- Number of Approaches: {request.approaches}
- Design Speed: {request.speed_kph} km/h
- Pedestrian Volume: {request.pedestrian_volume_pph} pph
- Available Space: {request.max_width_m}m x {request.max_length_m}m
- Budget: {request.budget_class}
- Location: {request.location_type}

Requirements:
- Signalized: {"Required" if request.must_be_signalized else "Not required"}
- Cycle Facilities: {"Required" if request.cycle_facilities_required else "Not required"}
- Bus Priority: {"Required" if request.bus_priority_required else "Not required"}

Near-match designs that didn't fully fit: {near_matches}

Provide:
1. Recommended design type and modifications
2. Hybrid elements from multiple designs if needed
3. IRC compliance considerations
4. Implementation notes
5. Estimated cost class (low/medium/high/very_high)
"""
    
    def _rule_based_suggest(self, request: CustomDesignRequest) -> AIDesignSuggestion:
        """
        Rule-based fallback for design suggestions.
        
        Uses engineering heuristics when AI is unavailable.
        """
        modifications = []
        hybrid_elements = []
        irc_notes = []
        impl_notes = []
        
        # Determine base design
        if request.volume_vph < 800:
            base_design = "Priority Junction (IRC:119)"
            cost_class = "low"
            irc_notes.append("Refer IRC:119 Section 4 for priority junction design")
        elif request.volume_vph < 2000:
            if request.approaches == 4 and not request.must_be_signalized:
                base_design = "Mini/Normal Roundabout (IRC:106)"
                cost_class = "medium"
                irc_notes.append("Refer IRC:106 Section 5 for roundabout design")
            else:
                base_design = "Signalized Junction (IRC:92)"
                cost_class = "medium"
                irc_notes.append("Refer IRC:92 for signal design warrants")
        elif request.volume_vph < 4000:
            base_design = "4-Phase Signalized Junction (IRC:92)"
            cost_class = "medium"
            irc_notes.append("IRC:92 Section 4.2 for multi-phase signal design")
        else:
            base_design = "Grade Separated or Multi-Lane Roundabout"
            cost_class = "high" if request.volume_vph < 6000 else "very_high"
            irc_notes.append("IRC:119 Section 7 for grade separation warrants")
        
        # Space constraints
        if request.max_width_m < 40:
            modifications.append("Use compact geometry due to space constraints")
            modifications.append("Consider reduced lane widths (3.0m minimum)")
        
        if request.max_length_m < 50:
            modifications.append("Optimize approach taper lengths")
        
        # Pedestrian requirements
        if request.pedestrian_volume_pph > 200:
            if "Roundabout" in base_design:
                modifications.append("Add signalized pedestrian crossings on approaches")
                hybrid_elements.append("Signalized pedestrian phases from IRC:92")
            else:
                modifications.append("Include exclusive pedestrian phase")
            
            irc_notes.append("IRC:103 for pedestrian facility standards")
        
        # Cycle requirements
        if request.cycle_facilities_required:
            modifications.append("Add segregated cycle tracks")
            modifications.append("Include protected cycle crossings")
            hybrid_elements.append("NACTO protected intersection elements")
            impl_notes.append("Minimum 2.0m cycle track width")
        
        # Bus priority
        if request.bus_priority_required:
            modifications.append("Add bus priority signals (TSP)")
            modifications.append("Consider queue jump lanes")
            hybrid_elements.append("NACTO transit priority elements")
        
        # Location-specific
        if request.location_type == "rural":
            modifications.append("Ensure adequate sight distance")
            modifications.append("Consider higher design speeds")
        elif request.location_type == "urban":
            modifications.append("Prioritize pedestrian safety")
            modifications.append("Consider traffic calming measures")
        
        # Implementation notes
        impl_notes.append(f"Conduct detailed traffic study to confirm {request.volume_vph} vph")
        impl_notes.append("Obtain land survey for precise geometry design")
        impl_notes.append("Coordinate with utilities for relocation if needed")
        
        rationale = (
            f"Based on traffic volume of {request.volume_vph} vph and "
            f"{request.approaches}-arm geometry, {base_design} is recommended. "
            f"Space constraints of {request.max_width_m}x{request.max_length_m}m "
            f"have been considered in modifications."
        )
        
        return AIDesignSuggestion(
            suggested_design=base_design,
            modifications=modifications,
            hybrid_elements=hybrid_elements,
            rationale=rationale,
            confidence=0.75,  # Rule-based has lower confidence
            irc_considerations=irc_notes,
            implementation_notes=impl_notes,
            estimated_cost_class=cost_class,
        )
    
    def get_design_template_prompt(
        self,
        design_name: str,
        conditions: dict,
    ) -> str:
        """
        Get prompt for generating custom design template.
        
        Useful for generating SVG or CAD outlines.
        """
        return f"""
Generate a conceptual layout description for a {design_name} junction with:
- {conditions.get('approaches', 4)} approaches
- Volume: {conditions.get('volume_vph', 2000)} vph
- Available space: {conditions.get('width', 50)}m x {conditions.get('length', 50)}m

Describe:
1. Central island dimensions (if applicable)
2. Lane configurations per approach
3. Pedestrian crossing locations
4. Key dimensions and radii
"""
    
    def validate_irc_compliance(
        self,
        design_params: dict,
        irc_code: str,
    ) -> dict:
        """
        Validate design parameters against IRC standards.
        
        Returns dict with compliance status and notes.
        """
        compliance = {"compliant": True, "notes": [], "warnings": []}
        
        if irc_code == "IRC:92":
            # Signal design checks
            cycle_time = design_params.get("cycle_time_sec", 90)
            if cycle_time < 60:
                compliance["warnings"].append("Cycle time below IRC:92 minimum of 60s")
            elif cycle_time > 180:
                compliance["warnings"].append("Cycle time exceeds IRC:92 maximum of 180s")
            
            green_time = design_params.get("min_green_sec", 10)
            if green_time < 7:
                compliance["compliant"] = False
                compliance["notes"].append("Minimum green must be ≥7s per IRC:92")
        
        elif irc_code == "IRC:106":
            # Roundabout checks
            diameter = design_params.get("inscribed_diameter_m", 30)
            if diameter < 13:
                compliance["warnings"].append("Very small mini-roundabout")
            elif diameter > 60:
                compliance["notes"].append("Large roundabout - consider multiple lanes")
            
            entry_width = design_params.get("entry_width_m", 4.5)
            if entry_width < 4.0:
                compliance["compliant"] = False
                compliance["notes"].append("Entry width below IRC:106 minimum of 4.0m")
        
        return compliance
    
    def _parse_ai_suggestions(self, ai_response: str, request: CustomDesignRequest) -> AIDesignSuggestion:
        """
        Parse AI planning suggestions into structured format.
        
        AI provides suggestions, Python validates and calculates.
        """
        # Extract design recommendations from AI response
        suggested_design = self._extract_design_type(ai_response)
        modifications = self._extract_modifications(ai_response)
        hybrid_elements = self._extract_hybrid_elements(ai_response)
        rationale = self._extract_rationale(ai_response)
        
        # Python-based engineering validation
        irc_notes = self._validate_irc_compliance(suggested_design, request)
        impl_notes = self._generate_implementation_notes(request)
        cost_class = self._calculate_cost_class(suggested_design, request)
        
        # Calculate confidence based on AI response quality
        confidence = self._calculate_confidence(ai_response)
        
        return AIDesignSuggestion(
            suggested_design=suggested_design,
            modifications=modifications,
            hybrid_elements=hybrid_elements,
            rationale=rationale,
            confidence=confidence,
            irc_considerations=irc_notes,
            implementation_notes=impl_notes,
            estimated_cost_class=cost_class,
        )
    
    def _extract_design_type(self, ai_response: str) -> str:
        """Extract suggested design type from AI response."""
        response_lower = ai_response.lower()
        
        if "roundabout" in response_lower:
            return "Roundabout (IRC:106)"
        elif "signalized" in response_lower or "signal" in response_lower:
            return "Signalized Junction (IRC:92)"
        elif "grade separated" in response_lower or "flyover" in response_lower:
            return "Grade Separated Junction"
        else:
            return "Priority Junction (IRC:119)"
    
    def _extract_modifications(self, ai_response: str) -> list[str]:
        """Extract modifications from AI response."""
        modifications = []
        response_lower = ai_response.lower()
        
        # Extract common modification patterns
        if "space constraint" in response_lower or "limited space" in response_lower:
            modifications.append("Use compact geometry due to space constraints")
            modifications.append("Consider reduced lane widths (3.0m minimum)")
        
        if "pedestrian" in response_lower or "walking" in response_lower:
            modifications.append("Add pedestrian-friendly design elements")
        
        if "cycle" in response_lower or "bicycle" in response_lower:
            modifications.append("Include cycle-friendly infrastructure")
        
        if "bus" in response_lower or "transit" in response_lower:
            modifications.append("Add bus priority measures")
        
        return modifications
    
    def _extract_hybrid_elements(self, ai_response: str) -> list[str]:
        """Extract hybrid elements from AI response."""
        hybrid_elements = []
        response_lower = ai_response.lower()
        
        if "nacto" in response_lower or "modern" in response_lower:
            hybrid_elements.append("NACTO design principles")
        
        if "hybrid" in response_lower:
            hybrid_elements.append("Hybrid junction design elements")
        
        return hybrid_elements
    
    def _extract_rationale(self, ai_response: str) -> str:
        """Extract rationale from AI response."""
        # Simple extraction - in production, would use more sophisticated NLP
        sentences = ai_response.split('.')
        for sentence in sentences:
            if "recommend" in sentence.lower() or "suggest" in sentence.lower():
                return sentence.strip()
        
        return f"AI suggests design based on traffic volume and constraints: {ai_response[:100]}..."
    
    def _validate_irc_compliance(self, design: str, request: CustomDesignRequest) -> list[str]:
        """Python-based IRC compliance validation."""
        irc_notes = []
        
        if "Roundabout" in design:
            if request.max_width_m < 40:
                irc_notes.append("IRC:106 requires minimum 40m diameter for roundabout")
            irc_notes.append("Refer IRC:106 Section 5 for roundabout design standards")
        
        elif "Signalized" in design:
            irc_notes.append("Refer IRC:92 for signal design warrants")
            if request.volume_vph > 3000:
                irc_notes.append("IRC:92 recommends multi-phase signaling for high volume")
        
        else:
            irc_notes.append("Refer IRC:119 for priority junction design")
        
        return irc_notes
    
    def _generate_implementation_notes(self, request: CustomDesignRequest) -> list[str]:
        """Generate implementation notes using engineering calculations."""
        impl_notes = []
        
        impl_notes.append(f"Conduct detailed traffic study to confirm {request.volume_vph} vph")
        impl_notes.append("Obtain land survey for precise geometry design")
        impl_notes.append("Coordinate with utilities for relocation if needed")
        
        if request.max_width_m < 40:
            impl_notes.append("Consider land acquisition for adequate junction geometry")
        
        if request.pedestrian_volume_pph > 200:
            impl_notes.append("Design dedicated pedestrian crossing facilities")
        
        return impl_notes
    
    def _calculate_cost_class(self, design: str, request: CustomDesignRequest) -> str:
        """Python-based cost estimation."""
        if "Grade Separated" in design:
            return "very_high"
        elif "Roundabout" in design:
            return "medium"
        elif "Signalized" in design:
            return "medium"
        else:
            return "low"
    
    def _calculate_confidence(self, ai_response: str) -> float:
        """Calculate confidence based on AI response quality."""
        # Simple heuristic - in production, would use more sophisticated analysis
        if len(ai_response) < 50:
            return 0.3  # Very short response
        elif len(ai_response) < 200:
            return 0.6  # Moderate response
        else:
            return 0.8  # Detailed response


# Initialize logger
logger = logging.getLogger(__name__)
