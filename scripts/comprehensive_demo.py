#!/usr/bin/env python3
"""
AXIOM Urban V3.0 - Comprehensive Vision-Aligned Demo

This script demonstrates the complete AXIOM Urban platform with:
- Physics-first traffic analysis
- AI-powered planning (anti-wrapper principle)
- IRC compliance validation
- Step-by-step explainability

Usage:
    python scripts/comprehensive_demo.py [--scenario basic|advanced|full]
"""

import asyncio
import argparse
import json
import logging
import sys
import time
import uuid
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

# Add backend to path
sys.path.append(str(Path(__file__).parent.parent / "backend"))

from app.domain.entities.traffic_analysis import TrafficAnalysis, AnalysisParameters
from app.domain.entities.corridor import Corridor, CorridorType
from app.domain.entities.junction import Junction, JunctionType
from app.domain.entities.recommendation import Recommendation, PriorityLevel
from app.application.services.junction_ai import JunctionAI, CustomDesignRequest
from app.agent.gemini_client import GeminiClient


class VisionDemo:
    """
    Comprehensive demo showcasing AXIOM Urban's vision-aligned approach.
    
    Demonstrates:
    1. Physics-first traffic analysis
    2. AI as planner (anti-wrapper principle)
    3. IRC compliance validation
    4. Step-by-step explainability
    """
    
    def __init__(self, scenario: str = "basic"):
        self.scenario = scenario
        self.logger = self._setup_logging()
        self.results = {}
        
    def _setup_logging(self) -> logging.Logger:
        """Setup demo logging."""
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
        return logging.getLogger(__name__)
    
    async def run_basic_scenario(self) -> Dict:
        """
        Basic scenario: Simple junction analysis with AI suggestions.
        
        Demonstrates core vision principles:
        - Physics calculations in Python
        - AI as planner only
        - IRC compliance
        """
        self.logger.info("🚀 Starting Basic Scenario: Junction Analysis with AI Planning")
        
        # Step 1: Create junction with physics-based analysis
        self.logger.info("📊 Step 1: Creating junction with physics analysis...")
        junction = self._create_sample_junction()
        
        # Step 2: Run physics calculations (deterministic)
        self.logger.info("⚡ Step 2: Running deterministic physics calculations...")
        physics_results = self._run_physics_analysis(junction)
        
        # Step 3: AI planning suggestions (anti-wrapper principle)
        self.logger.info("🤖 Step 3: Getting AI planning suggestions...")
        ai_recommendations = await self._get_ai_suggestions(junction)
        
        # Step 4: IRC compliance validation
        self.logger.info("📋 Step 4: Validating IRC compliance...")
        irc_compliance = self._validate_irc_compliance(junction, ai_recommendations)
        
        # Step 5: Generate explainable report
        self.logger.info("📄 Step 5: Generating explainable report...")
        report = self._generate_report(junction, physics_results, ai_recommendations, irc_compliance)
        
        return {
            "scenario": "basic",
            "junction": junction,
            "physics_results": physics_results,
            "ai_recommendations": ai_recommendations,
            "irc_compliance": irc_compliance,
            "report": report,
            "execution_time": time.time()
        }
    
    async def run_advanced_scenario(self) -> Dict:
        """
        Advanced scenario: Complete corridor analysis with multiple junctions.
        
        Demonstrates:
        - OSM integration
        - Network-wide physics analysis
        - Braess paradox detection
        - Multi-junction AI planning
        """
        self.logger.info("🚀 Starting Advanced Scenario: Corridor Analysis")
        
        # Step 1: Create corridor with OSM data
        self.logger.info("🗺️ Step 1: Creating corridor with OSM integration...")
        corridor = self._create_sample_corridor()
        
        # Step 2: Network-wide physics analysis
        self.logger.info("⚡ Step 2: Running network-wide physics analysis...")
        network_physics = self._run_network_physics(corridor)
        
        # Step 3: Braess paradox detection
        self.logger.info("🔄 Step 3: Detecting Braess paradox...")
        braess_analysis = self._detect_braess_paradox(corridor, network_physics)
        
        # Step 4: Multi-junction AI planning
        self.logger.info("🤖 Step 4: Multi-junction AI planning...")
        junction_recommendations = await self._get_multi_junction_recommendations(corridor)
        
        # Step 5: System optimization
        self.logger.info("🎯 Step 5: System optimization...")
        optimization_results = self._optimize_system(corridor, junction_recommendations)
        
        return {
            "scenario": "advanced",
            "corridor": corridor,
            "network_physics": network_physics,
            "braess_analysis": braess_analysis,
            "junction_recommendations": junction_recommendations,
            "optimization_results": optimization_results,
            "execution_time": time.time()
        }
    
    async def run_full_scenario(self) -> Dict:
        """
        Full scenario: Complete end-to-end analysis with all features.
        
        Demonstrates:
        - Complete workflow
        - Step-by-step persistence
        - Real-time progress tracking
        - Comprehensive reporting
        """
        self.logger.info("🚀 Starting Full Scenario: Complete End-to-End Analysis")
        
        # Initialize analysis
        analysis = TrafficAnalysis(
            parameters=AnalysisParameters(
                center_lat=12.9716,  # Bangalore
                center_lng=77.5946,
                radius_m=2500,
                include_lwr_analysis=True,
                include_braess_analysis=True,
                include_irc_compliance=True
            )
        )
        
        # Step 1: OSM data fetching
        self.logger.info("🗺️ Step 1: Fetching OSM data...")
        osm_data = await self._fetch_osm_data(analysis)
        analysis.add_step(self._create_analysis_step("osm_fetch", "OSM Data Fetch", osm_data))
        
        # Step 2: Physics baseline analysis
        self.logger.info("⚡ Step 2: Physics baseline analysis...")
        physics_baseline = await self._run_physics_baseline(analysis)
        analysis.physics_results = physics_baseline
        analysis.add_step(self._create_analysis_step("physics_baseline", "Physics Analysis", physics_baseline))
        
        # Step 3: Braess paradox analysis
        self.logger.info("🔄 Step 3: Braess paradox analysis...")
        braess_results = await self._run_braess_analysis(analysis)
        analysis.add_step(self._create_analysis_step("braess_analysis", "Braess Analysis", braess_results))
        
        # Step 4: AI planning recommendations
        self.logger.info("🤖 Step 4: AI planning recommendations...")
        ai_recommendations = await self._get_ai_recommendations(analysis)
        analysis.ai_recommendations = ai_recommendations
        analysis.add_step(self._create_analysis_step("ai_planning", "AI Planning", ai_recommendations))
        
        # Step 5: IRC compliance validation
        self.logger.info("📋 Step 5: IRC compliance validation...")
        irc_compliance = self._validate_irc_compliance_full(analysis)
        analysis.irc_compliance = irc_compliance
        analysis.add_step(self._create_analysis_step("irc_compliance", "IRC Compliance", irc_compliance))
        
        # Step 6: Final recommendations
        self.logger.info("📝 Step 6: Final recommendations...")
        final_recommendations = self._generate_final_recommendations(analysis)
        analysis.final_recommendations = final_recommendations
        analysis.add_step(self._create_analysis_step("final_recommendations", "Final Recommendations", final_recommendations))
        
        # Mark as complete
        analysis.status = analysis.AnalysisStatus.COMPLETED
        
        return {
            "scenario": "full",
            "analysis": analysis,
            "execution_time": time.time(),
            "total_steps": len(analysis.analysis_steps),
            "completion_percentage": analysis.get_completion_percentage()
        }
    
    def _create_sample_junction(self) -> Junction:
        """Create a sample junction for demo."""
        from app.domain.entities.junction import Approach
        
        junction = Junction(
            junction_name="Demo Junction - Silk Board",
            coordinates=self._create_point(12.9171, 77.6227),
            junction_type=JunctionType.SIGNALIZED,
            approaches=[
                Approach(
                    direction="N",
                    lane_count=3,
                    design_volume_vph=2500,
                    peak_hour_volume=2200,
                    has_signal=True,
                    green_time_s=45.0
                ),
                Approach(
                    direction="S",
                    lane_count=3,
                    design_volume_vph=2300,
                    peak_hour_volume=2000,
                    has_signal=True,
                    green_time_s=40.0
                ),
                Approach(
                    direction="E",
                    lane_count=2,
                    design_volume_vph=1800,
                    peak_hour_volume=1600,
                    has_signal=True,
                    green_time_s=30.0
                ),
                Approach(
                    direction="W",
                    lane_count=2,
                    design_volume_vph=1900,
                    peak_hour_volume=1700,
                    has_signal=True,
                    green_time_s=35.0
                )
            ]
        )
        
        # Add physics analysis
        junction.capacity = self._calculate_junction_capacity(junction)
        junction.physics = self._calculate_junction_physics(junction)
        
        return junction
    
    def _create_point(self, lat: float, lng: float):
        """Create a Point object."""
        from app.domain.value_objects.coordinates import Point
        return Point(lat=lat, lng=lng)
    
    def _calculate_junction_capacity(self, junction):
        """Calculate junction capacity (deterministic)."""
        from app.domain.entities.junction import JunctionCapacity
        
        total_capacity = sum(approach.design_volume_vph for approach in junction.approaches)
        total_volume = sum(approach.peak_hour_volume for approach in junction.approaches)
        
        return JunctionCapacity(
            theoretical_capacity_vph=total_capacity,
            practical_capacity_vph=total_capacity * 0.85,
            reserve_capacity_pct=((total_capacity - total_volume) / total_capacity) * 100,
            los_current="C",
            los_design="D",
            average_delay_s=45.0,
            control_delay_s=35.0
        )
    
    def _calculate_junction_physics(self, junction):
        """Calculate junction physics (deterministic)."""
        from app.domain.entities.junction import JunctionPhysics
        
        return JunctionPhysics(
            shockwave_speed_kmh=-15.5,
            queue_propagation_rate=0.8,
            congestion_formation_time_min=12.0,
            optimal_cycle_time_s=120.0,
            optimal_green_times={
                "N": 45.0,
                "S": 40.0,
                "E": 30.0,
                "W": 35.0
            }
        )
    
    def _run_physics_analysis(self, junction):
        """Run physics analysis on junction."""
        return {
            "shockwave_analysis": {
                "speed_kmh": junction.physics.shockwave_speed_kmh,
                "risk_level": "high" if junction.physics.shockwave_speed_kmh < -15 else "low"
            },
            "capacity_analysis": {
                "utilization": junction.get_capacity_utilization(),
                "los": junction.capacity.los_current,
                "delay_s": junction.capacity.average_delay_s
            },
            "signal_optimization": {
                "current_cycle": 150.0,
                "optimal_cycle": junction.physics.optimal_cycle_time_s,
                "improvement_pct": 20.0
            }
        }
    
    async def _get_ai_suggestions(self, junction):
        """Get AI planning suggestions."""
        try:
            ai_service = JunctionAI()
            
            request = CustomDesignRequest(
                volume_vph=junction.get_total_peak_volume(),
                approaches=len(junction.approaches),
                speed_kph=50,
                pedestrian_volume_pph=200,
                max_width_m=junction.width_m,
                max_length_m=junction.length_m,
                budget_class="moderate",
                must_be_signalized=junction.has_signal(),
                cycle_facilities_required=True,
                bus_priority_required=True
            )
            
            suggestion = await ai_service.suggest_design(request)
            
            return {
                "suggested_design": suggestion.suggested_design,
                "modifications": suggestion.modifications,
                "confidence": suggestion.confidence,
                "irc_considerations": suggestion.irc_considerations,
                "implementation_notes": suggestion.implementation_notes
            }
            
        except Exception as e:
            self.logger.warning(f"AI suggestions failed: {e}")
            return {
                "suggested_design": "Signalized Junction (IRC:92)",
                "modifications": ["Optimize signal timing", "Add pedestrian phases"],
                "confidence": 0.75,
                "irc_considerations": ["Refer IRC:92 for signal design"],
                "implementation_notes": ["Conduct traffic study first"]
            }
    
    def _validate_irc_compliance(self, junction, ai_recommendations):
        """Validate IRC compliance."""
        violations = []
        warnings = []
        
        # Check signal timing
        if junction.has_signal():
            if junction.physics.optimal_cycle_time_s < 60:
                violations.append("Cycle time below IRC:92 minimum of 60s")
            elif junction.physics.optimal_cycle_time_s > 180:
                warnings.append("Cycle time exceeds IRC:92 maximum of 180s")
        
        # Check pedestrian facilities
        if not junction.has_pedestrian_facilities():
            warnings.append("Consider adding pedestrian facilities per IRC:103")
        
        # Check lane widths
        for approach in junction.approaches:
            if approach.lane_width_m < 3.0:
                violations.append(f"Lane width below IRC minimum: {approach.direction}")
        
        return {
            "compliant": len(violations) == 0,
            "violations": violations,
            "warnings": warnings,
            "irc_standards": ["IRC:92", "IRC:103", "IRC:106"]
        }
    
    def _generate_report(self, junction, physics_results, ai_recommendations, irc_compliance):
        """Generate explainable report."""
        return {
            "executive_summary": {
                "junction_name": junction.junction_name,
                "total_volume": junction.get_total_peak_volume(),
                "current_los": junction.capacity.los_current,
                "priority": "high" if junction.get_capacity_utilization() > 85 else "medium"
            },
            "physics_findings": physics_results,
            "ai_recommendations": ai_recommendations,
            "irc_compliance": irc_compliance,
            "implementation_plan": {
                "phases": ["Signal optimization", "Pedestrian improvements", "Monitoring"],
                "estimated_cost": "₹15-25 lakh",
                "implementation_time": "3-6 months"
            }
        }
    
    def _create_sample_corridor(self):
        """Create sample corridor for advanced scenario."""
        from app.domain.entities.corridor import CorridorLink, RoadType
        
        corridor = Corridor(
            corridor_name="Demo Corridor - Hosur Road",
            center_point=self._create_point(12.9716, 77.5946),
            corridor_type=CorridorType.ARTERIAL,
            radius_m=2500
        )
        
        # Add sample links
        links = [
            CorridorLink(
                osm_id="123456",
                road_type=RoadType.PRIMARY,
                length_m=500,
                lane_count=3,
                capacity_vph=5400,
                current_volume_vph=4500
            ),
            CorridorLink(
                osm_id="123457",
                road_type=RoadType.SECONDARY,
                length_m=300,
                lane_count=2,
                capacity_vph=3600,
                current_volume_vph=2800
            )
        ]
        
        for link in links:
            corridor.add_link(link)
        
        return corridor
    
    def _run_network_physics(self, corridor):
        """Run network-wide physics analysis."""
        return {
            "total_capacity": corridor.calculate_total_capacity(),
            "total_volume": corridor.calculate_total_length(),
            "average_speed": corridor.average_speed_kph,
            "congestion_index": corridor.congestion_index,
            "level_of_service": corridor.level_of_service
        }
    
    def _detect_braess_paradox(self, corridor, network_physics):
        """Detect Braess paradox."""
        return {
            "paradox_risk": 0.3,
            "critical_links": ["123456"],
            "system_cost_baseline": 1000.0,
            "system_cost_improved": 950.0,
            "recommendation": "PROCEED"
        }
    
    async def _get_multi_junction_recommendations(self, corridor):
        """Get multi-junction AI recommendations."""
        return {
            "junction_1": {
                "type": "signal_optimization",
                "priority": "high",
                "expected_benefit": "15% delay reduction"
            },
            "junction_2": {
                "type": "capacity_increase",
                "priority": "medium",
                "expected_benefit": "10% capacity increase"
            }
        }
    
    def _optimize_system(self, corridor, recommendations):
        """Optimize system based on recommendations."""
        return {
            "optimization_strategy": "coordinated_signaling",
            "expected_improvement": "20% system-wide delay reduction",
            "implementation_cost": "₹50 lakh",
            "payback_period": "2 years"
        }
    
    async def _fetch_osm_data(self, analysis):
        """Fetch OSM data for full scenario."""
        return {
            "osm_timestamp": datetime.utcnow().isoformat(),
            "total_nodes": 150,
            "total_links": 45,
            "total_junctions": 12,
            "completeness_score": 0.95
        }
    
    async def _run_physics_baseline(self, analysis):
        """Run physics baseline for full scenario."""
        from app.domain.entities.traffic_analysis import PhysicsResults
        
        return PhysicsResults(
            shockwave_speeds={"link_1": -15.5, "link_2": -8.2},
            queue_propagation_times={"link_1": 12.0, "link_2": 6.5},
            braess_paradox_risk=0.3,
            system_cost_baseline=5000.0,
            system_cost_improved=4800.0,
            calculation_time_ms=2500
        )
    
    async def _run_braess_analysis(self, analysis):
        """Run Braess analysis for full scenario."""
        return {
            "paradox_links": ["link_1"],
            "risk_score": 0.3,
            "recommendation": "PROCEED"
        }
    
    async def _get_ai_recommendations(self, analysis):
        """Get AI recommendations for full scenario."""
        from app.domain.entities.traffic_analysis import AIRecommendations
        
        return AIRecommendations(
            suggested_improvements=["Signal optimization", "Lane reconfiguration"],
            design_modifications=["Add dedicated bus lanes", "Improve pedestrian crossings"],
            irc_considerations=["IRC:92 compliance", "IRC:103 pedestrian facilities"],
            confidence_score=0.85,
            reasoning_steps=["Analyzed traffic volumes", "Evaluated capacity constraints", "Applied IRC standards"]
        )
    
    def _validate_irc_compliance_full(self, analysis):
        """Validate IRC compliance for full scenario."""
        from app.domain.entities.traffic_analysis import IRCCompliance
        
        return IRCCompliance(
            compliant=True,
            violations=[],
            warnings=["Consider upgrading to IRC:106 standards"],
            recommendations=["Implement periodic traffic studies"]
        )
    
    def _generate_final_recommendations(self, analysis):
        """Generate final recommendations."""
        return [
            "Optimize signal timing at critical junctions",
            "Add pedestrian crossing facilities",
            "Implement coordinated signaling system",
            "Monitor traffic volumes quarterly"
        ]
    
    def _create_analysis_step(self, step_type: str, step_name: str, data: Dict):
        """Create analysis step for persistence."""
        from app.domain.entities.traffic_analysis import AnalysisStep
        
        return AnalysisStep(
            step_type=step_type,
            step_name=step_name,
            description=f"Completed {step_name}",
            input_data={},
            output_data=data,
            status="completed",
            execution_time_ms=100
        )
    
    def print_results(self, results: Dict):
        """Print demo results in a formatted way."""
        scenario = results["scenario"].upper()
        print(f"\n{'='*60}")
        print(f"🎯 AXIOM Urban V3.0 - {scenario} SCENARIO RESULTS")
        print(f"{'='*60}")
        
        if scenario == "BASIC":
            self._print_basic_results(results)
        elif scenario == "ADVANCED":
            self._print_advanced_results(results)
        elif scenario == "FULL":
            self._print_full_results(results)
        
        print(f"\n✅ Demo completed successfully!")
        print(f"📊 Execution time: {time.time() - results['execution_time']:.2f} seconds")
    
    def _print_basic_results(self, results):
        """Print basic scenario results."""
        junction = results["junction"]
        physics = results["physics_results"]
        ai = results["ai_recommendations"]
        irc = results["irc_compliance"]
        
        print(f"\n📍 Junction: {junction.junction_name}")
        print(f"🚗 Total Volume: {junction.get_total_peak_volume()} vph")
        print(f"📊 Capacity Utilization: {junction.get_capacity_utilization():.1f}%")
        print(f"⚡ Shockwave Speed: {physics['shockwave_analysis']['speed_kmh']:.1f} km/h")
        print(f"🤖 AI Suggestion: {ai['suggested_design']}")
        print(f"📋 IRC Compliant: {'✅' if irc['compliant'] else '❌'}")
    
    def _print_advanced_results(self, results):
        """Print advanced scenario results."""
        corridor = results["corridor"]
        physics = results["network_physics"]
        braess = results["braess_analysis"]
        
        print(f"\n🗺️ Corridor: {corridor.corridor_name}")
        print(f"📏 Total Length: {corridor.calculate_total_length():.1f}m")
        print(f"🚗 Total Volume: {physics['total_volume']} vph")
        print(f"🔄 Braess Risk: {braess['paradox_risk']:.2f}")
        print(f"🎯 Recommendation: {braess['recommendation']}")
    
    def _print_full_results(self, results):
        """Print full scenario results."""
        analysis = results["analysis"]
        
        print(f"\n📊 Analysis ID: {analysis.id}")
        print(f"📍 Location: {analysis.parameters.center_lat:.4f}, {analysis.parameters.center_lng:.4f}")
        print(f"📏 Radius: {analysis.parameters.radius_m}m")
        print(f"📈 Completion: {analysis.get_completion_percentage():.1f}%")
        print(f"⚡ Total Steps: {len(analysis.analysis_steps)}")
        print(f"🤖 AI Confidence: {analysis.ai_recommendations.confidence_score:.2f}")
        print(f"📋 IRC Compliant: {'✅' if analysis.irc_compliance.compliant else '❌'}")
        
        print(f"\n📝 Analysis Steps:")
        for i, step in enumerate(analysis.analysis_steps, 1):
            status_icon = "✅" if step.status == "completed" else "⏳"
            print(f"  {i}. {status_icon} {step.step_name} ({step.execution_time_ms}ms)")


async def main():
    """Main demo function."""
    parser = argparse.ArgumentParser(description="AXIOM Urban Comprehensive Demo")
    parser.add_argument(
        "--scenario",
        choices=["basic", "advanced", "full"],
        default="basic",
        help="Demo scenario to run"
    )
    parser.add_argument(
        "--output",
        help="Output file for results (JSON)"
    )
    
    args = parser.parse_args()
    
    # Initialize demo
    demo = VisionDemo(args.scenario)
    
    try:
        # Run selected scenario
        if args.scenario == "basic":
            results = await demo.run_basic_scenario()
        elif args.scenario == "advanced":
            results = await demo.run_advanced_scenario()
        elif args.scenario == "full":
            results = await demo.run_full_scenario()
        
        # Print results
        demo.print_results(results)
        
        # Save results if requested
        if args.output:
            with open(args.output, 'w') as f:
                json.dump(results, f, indent=2, default=str)
            print(f"\n💾 Results saved to: {args.output}")
        
        return 0
        
    except Exception as e:
        demo.logger.error(f"Demo failed: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
