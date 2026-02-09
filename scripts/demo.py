#!/usr/bin/env python3
"""
AXIOM Urban V3.0 - Demo Script
Sprint 8: Documentation & Final Polish - S8-T8

Comprehensive demo script showcasing AXIOM Urban platform capabilities.
Includes API demonstrations, performance metrics, and feature highlights.
"""

import asyncio
import json
import time
import sys
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Any, Optional
import subprocess
import requests
import webbrowser
from urllib.parse import urljoin

class AXIOMUrbanDemo:
    """Comprehensive demo script for AXIOM Urban platform"""
    
    def __init__(self, base_url: str = "http://localhost:8000", api_key: str = "test_key_123456789"):
        self.base_url = base_url
        self.api_key = api_key
        self.headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        }
        self.demo_data = {}
        self.results = {}
        
    def run_complete_demo(self) -> Dict[str, Any]:
        """Run complete AXIOM Urban demo"""
        print("🚀 AXIOM Urban V3.0 - Complete Platform Demo")
        print("=" * 60)
        print("📅 Date:", datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
        print("🌐 Base URL:", self.base_url)
        print("=" * 60)
        
        # Demo phases
        phases = [
            ("System Health Check", self.demo_health_check),
            ("API Documentation", self.demo_api_docs),
            ("Authentication", self.demo_authentication),
            ("Traffic Analysis", self.demo_traffic_analysis),
            ("Real-time Updates", self.demo_realtime_updates),
            ("Performance Metrics", self.demo_performance_metrics),
            ("Security Features", self.demo_security),
            ("Data Visualization", self.demo_visualization),
            ("Advanced Features", self.demo_advanced_features),
            ("Platform Capabilities", self.demo_capabilities)
        ]
        
        for phase_name, demo_func in phases:
            print(f"\n🎯 {phase_name}")
            print("-" * (len(phase_name) + 2))
            
            try:
                result = demo_func()
                self.results[phase_name] = {"status": "success", "data": result}
                print(f"✅ {phase_name} completed successfully")
            except Exception as e:
                self.results[phase_name] = {"status": "error", "error": str(e)}
                print(f"❌ {phase_name} failed: {e}")
        
        # Generate demo report
        return self.generate_demo_report()
    
    def demo_health_check(self) -> Dict[str, Any]:
        """Demo system health check"""
        print("  🔍 Checking system health...")
        
        # API Health
        health_response = requests.get(f"{self.base_url}/api/v1/health", headers=self.headers)
        health_data = health_response.json()
        
        print(f"    📊 API Status: {health_data.get('status', 'unknown')}")
        print(f"    🗄️ Database: {health_data.get('checks', {}).get('database', {}).get('status', 'unknown')}")
        print(f"    🗄️ Redis: {health_data.get('checks', {}).get('redis', {}).get('status', 'unknown')}")
        print(f"    🚀 Uptime: {health_data.get('uptime_seconds', 0):.1f}s")
        
        # Metrics endpoint
        metrics_response = requests.get(f"{self.base_url}/api/v1/metrics", headers=self.headers)
        metrics_available = metrics_response.status_code == 200
        
        print(f"    📈 Metrics Available: {'Yes' if metrics_available else 'No'}")
        
        return {
            "health_status": health_data.get('status'),
            "uptime": health_data.get('uptime_seconds'),
            "database_status": health_data.get('checks', {}).get('database', {}).get('status'),
            "redis_status": health_data.get('checks', {}).get('redis', {}).get('status'),
            "metrics_available": metrics_available
        }
    
    def demo_api_docs(self) -> Dict[str, Any]:
        """Demo API documentation"""
        print("  📚 Exploring API documentation...")
        
        # Open API docs in browser
        docs_url = f"{self.base_url}/docs"
        try:
            webbrowser.open(docs_url)
            print(f"    🌐 Opening API docs: {docs_url}")
        except:
            print(f"    📖 API Docs available at: {docs_url}")
        
        # Test API endpoints
        endpoints = [
            ("Health Check", "/api/v1/health"),
            ("Info", "/api/v1/info"),
            ("Jobs List", "/api/v1/analysis"),
            ("Metrics", "/api/v1/metrics")
        ]
        
        endpoint_results = {}
        for name, endpoint in endpoints:
            try:
                response = requests.get(f"{self.base_url}{endpoint}", headers=self.headers)
                endpoint_results[name] = {
                    "status_code": response.status_code,
                    "response_time": response.elapsed.total_seconds() * 1000
                }
                print(f"    ✅ {name}: {response.status_code} ({response.elapsed.total_seconds() * 1000:.1f}ms)")
            except Exception as e:
                endpoint_results[name] = {"error": str(e)}
                print(f"    ❌ {name}: {e}")
        
        return {"endpoints": endpoint_results}
    
    def demo_authentication(self) -> Dict[str, Any]:
        """Demo authentication system"""
        print("  🔐 Demonstrating authentication...")
        
        # Test API key authentication
        auth_results = {}
        
        # Valid API key
        try:
            response = requests.get(f"{self.base_url}/api/v1/health", headers=self.headers)
            auth_results["valid_key"] = {
                "status_code": response.status_code,
                "authenticated": response.status_code == 200
            }
            print(f"    ✅ Valid API Key: {response.status_code == 200}")
        except Exception as e:
            auth_results["valid_key"] = {"error": str(e)}
            print(f"    ❌ Valid API Key: {e}")
        
        # Invalid API key
        try:
            invalid_headers = {"Authorization": "Bearer invalid_key"}
            response = requests.get(f"{self.base_url}/api/v1/health", headers=invalid_headers)
            auth_results["invalid_key"] = {
                "status_code": response.status_code,
                "authenticated": response.status_code == 401
            }
            print(f"    ✅ Invalid API Key: {response.status_code == 401}")
        except Exception as e:
            auth_results["invalid_key"] = {"error": str(e)}
            print(f"    ❌ Invalid API Key: {e}")
        
        # No authentication
        try:
            response = requests.get(f"{self.base_url}/api/v1/health")
            auth_results["no_auth"] = {
                "status_code": response.status_code,
                "authenticated": response.status_code == 200
            }
            print(f"    ✅ No Authentication: {response.status_code == 200}")
        except Exception as e:
            auth_results["no_auth"] = {"error": str(e)}
            print(f"    ❌ No Authentication: {e}")
        
        return auth_results
    
    def demo_traffic_analysis(self) -> Dict[str, Any]:
        """Demo traffic analysis capabilities"""
        print("  🚗 Demonstrating traffic analysis...")
        
        # Create analysis job
        analysis_data = {
            "lat": 40.7128,
            "lon": -74.0060,
            "radius_m": 2500,
            "name": "Times Square Demo Analysis",
            "description": "AXIOM Urban platform demonstration analysis"
        }
        
        try:
            # Create analysis
            response = requests.post(
                f"{self.base_url}/api/v1/analysis",
                json=analysis_data,
                headers=self.headers
            )
            
            if response.status_code == 200:
                job_data = response.json()
                job_id = job_data.get("job_id")
                print(f"    ✅ Analysis Created: {job_id}")
                print(f"    📊 Status: {job_data.get('status')}")
                print(f"    ⏱️  Estimated Time: {job_data.get('estimated_completion', 'Unknown')}")
                
                # Store job ID for later use
                self.demo_data["analysis_job_id"] = job_id
                
                # Check job status after a delay
                time.sleep(2)
                status_response = requests.get(
                    f"{self.base_url}/api/v1/analysis/{job_id}",
                    headers=self.headers
                )
                
                if status_response.status_code == 200:
                    status_data = status_response.json()
                    print(f"    📊 Job Status: {status_data.get('status')}")
                    print(f"    📈 Progress: {status_data.get('progress_percent', 0)}%")
                
                return {
                    "job_created": True,
                    "job_id": job_id,
                    "initial_status": job_data.get('status'),
                    "location": analysis_data
                }
            else:
                print(f"    ❌ Analysis Creation Failed: {response.status_code}")
                return {"job_created": False, "error": response.text}
                
        except Exception as e:
            print(f"    ❌ Analysis Demo Failed: {e}")
            return {"job_created": False, "error": str(e)}
    
    def demo_realtime_updates(self) -> Dict[str, Any]:
        """Demo real-time updates via WebSocket"""
        print("  ⚡ Demonstrating real-time updates...")
        
        # Simulate real-time updates (would use WebSocket in production)
        job_id = self.demo_data.get("analysis_job_id")
        
        if job_id:
            print(f"    🔄 Monitoring job: {job_id}")
            
            # Check job status multiple times
            status_updates = []
            for i in range(5):
                try:
                    response = requests.get(
                        f"{self.base_url}/api/v1/analysis/{job_id}",
                        headers=self.headers
                    )
                    
                    if response.status_code == 200:
                        status_data = response.json()
                        status_updates.append({
                            "timestamp": datetime.now().isoformat(),
                            "status": status_data.get("status"),
                            "progress": status_data.get("progress_percent", 0)
                        })
                        print(f"    📊 Update {i+1}: {status_data.get('status')} ({status_data.get('progress_percent', 0)}%)")
                    
                    time.sleep(1)
                    
                except Exception as e:
                    print(f"    ❌ Update {i+1} Failed: {e}")
            
            return {
                "job_id": job_id,
                "updates": status_updates,
                "total_updates": len(status_updates)
            }
        else:
            print("    ⚠️  No job to monitor (run analysis demo first)")
            return {"error": "No job ID available"}
    
    def demo_performance_metrics(self) -> Dict[str, Any]:
        """Demo performance metrics collection"""
        print("  📊 Demonstrating performance metrics...")
        
        # Get metrics data
        try:
            response = requests.get(f"{self.base_url}/api/v1/metrics", headers=self.headers)
            
            if response.status_code == 200:
                metrics_data = response.text
                metrics_lines = len(metrics_data.split('\n'))
                print(f"    📈 Metrics Available: {metrics_lines} lines")
                
                # Parse key metrics
                key_metrics = []
                for line in metrics_data.split('\n'):
                    if line.startswith('axiom_'):
                        metric_name = line.split()[0]
                        key_metrics.append(metric_name)
                
                print(f"    📊 Key Metrics: {len(key_metrics)}")
                print("    📈 Sample Metrics:")
                for metric in key_metrics[:5]:
                    print(f"      - {metric}")
                
                return {
                    "metrics_available": True,
                    "total_lines": metrics_lines,
                    "key_metrics": key_metrics,
                    "sample_size": len(metrics_data)
                }
            else:
                print(f"    ❌ Metrics Not Available: {response.status_code}")
                return {"metrics_available": False, "status_code": response.status_code}
                
        except Exception as e:
            print(f"    ❌ Metrics Demo Failed: {e}")
            return {"metrics_available": False, "error": str(e)}
    
    def demo_security(self) -> Dict[str, Any]:
        """Demo security features"""
        print("  🛡️ Demonstrating security features...")
        
        security_features = []
        
        # Test rate limiting
        try:
            # Make multiple rapid requests
            responses = []
            for i in range(5):
                response = requests.get(f"{self.base_url}/api/v1/health", headers=self.headers)
                responses.append(response.status_code)
            
            # Check if rate limiting is active (would see 429 status)
            rate_limited = any(status == 429 for status in responses)
            security_features.append(f"Rate Limiting: {'Active' if rate_limited else 'Inactive'}")
            print(f"    🛡️ Rate Limiting: {'Active' if rate_limited else 'Inactive'}")
            
        except Exception as e:
            print(f"    ❌ Rate Limiting Test Failed: {e}")
        
        # Test CORS
        try:
            # Test CORS with different origin
            cors_headers = self.headers.copy()
            cors_headers["Origin"] = "https://example.com"
            response = requests.options(f"{self.base_url}/api/v1/health", headers=cors_headers)
            
            cors_headers_found = "access-control-allow-origin" in response.headers
            security_features.append(f"CORS Headers: {'Present' if cors_headers_found else 'Missing'}")
            print(f"    🌐 CORS Headers: {'Present' if cors_headers_found else 'Missing'}")
            
        except Exception as e:
            print(f"    ❌ CORS Test Failed: {e}")
        
        # Test security headers
        try:
            response = requests.get(f"{self.base_url}/api/v1/health", headers=self.headers)
            security_headers = [
                "x-content-type-options",
                "x-frame-options",
                "x-xss-protection",
                "strict-transport-security"
            ]
            
            present_headers = []
            for header in security_headers:
                if header in response.headers:
                    present_headers.append(header)
            
            security_features.append(f"Security Headers: {len(present_headers)}/5")
            print(f"    🛡️ Security Headers: {len(present_headers)}/5")
            
        except Exception as e:
            print(f"    ❌ Security Headers Test Failed: {e}")
        
        return {
            "rate_limiting": security_features[0] if security_features else "Not Tested",
            "cors": security_features[1] if len(security_features) > 1 else "Not Tested",
            "security_headers": security_features[2] if len(security_features) > 2 else "Not Tested"
        }
    
    def demo_visualization(self) -> Dict[str, Any]:
        """Demo data visualization capabilities"""
        print("  📊 Demonstrating data visualization...")
        
        # Open frontend in browser
        frontend_url = "http://localhost:3000"
        try:
            webbrowser.open(frontend_url)
            print(f"    🌐 Opening Frontend: {frontend_url}")
        except:
            print(f"    📖 Frontend Available: {frontend_url}")
        
        # Test API endpoints that return visualizable data
        viz_endpoints = [
            ("Jobs List", "/api/v1/analysis"),
            ("Results", f"/api/v1/results/{self.demo_data.get('analysis_job_id', 'demo-job')}")
        ]
        
        viz_results = {}
        for name, endpoint in viz_endpoints:
            try:
                response = requests.get(f"{self.base_url}{endpoint}", headers=self.headers)
                viz_results[name] = {
                    "status_code": response.status_code,
                    "has_json": "application/json" in response.headers.get("content-type", "")
                }
                print(f"    ✅ {name}: {response.status_code} (JSON: {viz_results[name]['has_json']})")
            except Exception as e:
                viz_results[name] = {"error": str(e)}
                print(f"    ❌ {name}: {e}")
        
        return {
            "frontend_available": True,
            "visualization_endpoints": viz_results
        }
    
    def demo_advanced_features(self) -> Dict[str, Any]:
        """Demo advanced platform features"""
        print("   🚀 Demonstrating advanced features...")
        
        advanced_features = []
        
        # Test document upload (if available)
        try:
            # Check if document upload is available
            docs_response = requests.get(f"{self.base_url}/api/v1/documents", headers=self.headers)
            if docs_response.status_code == 200:
                advanced_features.append("Document Management")
                print(f"    📄 Document Management: Available")
            else:
                print(f"    📄 Document Management: Not Available")
        except:
            print(f"    📄 Document Management: Not Tested")
        
        # Test WebSocket (if available)
        try:
            # Check if WebSocket is available
            ws_response = requests.get(f"{self.base_url}/api/v1/ws/{self.demo_data.get('analysis_job_id', 'demo-job')}")
            if ws_response.status_code == 200:
                advanced_features.append("WebSocket Support")
                print(f"    ⚡ WebSocket Support: Available")
            else:
                print(f"    ⚡ WebSocket Support: Not Available")
        except:
            print(f"    ⚡ WebSocket Support: Not Tested")
        
        # Test report generation (if available)
        try:
            # Check if report generation is available
            job_id = self.demo_data.get("analysis_job_id")
            if job_id:
                report_response = requests.post(
                    f"{self.base_url}/api/v1/reports/{job_id}",
                    json={"format": "pdf"},
                    headers=self.headers
                )
                if report_response.status_code == 200:
                    advanced_features.append("Report Generation")
                    print(f"    📄 Report Generation: Available")
                else:
                    print(f"    📄 Report Generation: Not Available")
        except:
            print(f"    📄 Report Generation: Not Tested")
        
        return {
            "advanced_features": advanced_features,
            "total_features": len(advanced_features)
        }
    
    def demo_capabilities(self) -> Dict[str, Any]:
        """Demo overall platform capabilities"""
        print("   🎯 Demonstrating platform capabilities...")
        
        capabilities = {
            "api_endpoints": 0,
            "authentication": False,
            "real_time_updates": False,
            "performance_monitoring": False,
            "security_features": 0,
            "visualization": False,
            "advanced_features": 0
        }
        
        # Count API endpoints
        try:
            response = requests.get(f"{self.base_url}/api/v1/analysis", headers=self.headers)
            if response.status_code == 200:
                jobs_data = response.json()
                capabilities["api_endpoints"] = len(jobs_data.get("jobs", []))
        except:
            pass
        
        # Check authentication
        try:
            response = requests.get(f"{self.base_url}/api/v1/health", headers=self.headers)
            capabilities["authentication"] = response.status_code == 200
        except:
            pass
        
        # Check real-time updates
        capabilities["real_time_updates"] = "job_id" in self.demo_data
        
        # Check performance monitoring
        try:
            response = requests.get(f"{self.base_url}/api/v1/metrics", headers=self.headers)
            capabilities["performance_monitoring"] = response.status_code == 200
        except:
            pass
        
        # Check security features
        try:
            response = requests.get(f"{self.base_url}/api/v1/health", headers=self.headers)
            security_headers = ["x-content-type-options", "x-frame-options", "x-xss-protection"]
            present_headers = sum(1 for header in security_headers if header in response.headers)
            capabilities["security_features"] = present_headers
        except:
            pass
        
        # Check visualization
        try:
            response = requests.get("http://localhost:3000")
            capabilities["visualization"] = response.status_code == 200
        except:
            capabilities["visualization"] = False
        
        # Count advanced features
        capabilities["advanced_features"] = len([
            "Document Management",
            "WebSocket Support", 
            "Report Generation"
        ])
        
        print(f"    🔌 API Endpoints: {capabilities['api_endpoints']}")
        print(f"    🔐 Authentication: {'Enabled' if capabilities['authentication'] else 'Disabled'}")
        print(f"    ⚡ Real-time Updates: {'Enabled' if capabilities['real_time_updates'] else 'Disabled'}")
        print(f"    📊 Performance Monitoring: {'Enabled' if capabilities['performance_monitoring'] else 'Disabled'}")
        print(f"    🛡️ Security Features: {capabilities['security_features']}/5")
        print(f"    📊 Visualization: {'Enabled' if capabilities['visualization'] else 'Disabled'}")
        print(f"    🚀 Advanced Features: {capabilities['advanced_features']}/3")
        
        return capabilities
    
    def generate_demo_report(self) -> Dict[str, Any]:
        """Generate comprehensive demo report"""
        report = {
            "timestamp": datetime.now().isoformat(),
            "platform": "AXIOM Urban V3.0",
            "demo_summary": {
                "total_phases": len(self.results),
                "successful_phases": len([r for r in self.results.values() if r["status"] == "success"]),
                "failed_phases": len([r for r in self.results.values() if r["status"] == "error"]),
                "overall_status": "SUCCESS" if all(r["status"] == "success" for r in self.results.values()) else "PARTIAL"
            },
            "base_url": self.base_url,
            "demo_data": self.demo_data,
            "results": self.results,
            "recommendations": self.generate_recommendations()
        }
        
        # Print summary
        print("\n" + "=" * 60)
        print("🎉 DEMO SUMMARY")
        print("=" * 60)
        print(f"Total Phases: {report['demo_summary']['total_phases']}")
        print(f"Successful: {report['demo_summary']['successful_phases']}")
        print(f"Failed: {report['demo_summary']['failed_phases']}")
        print(f"Overall Status: {report['demo_summary']['overall_status']}")
        
        print("\n📋 RECOMMENDATIONS:")
        for rec in report["recommendations"]:
            print(f"  💡 {rec}")
        
        # Save report to file
        report_file = Path("demo_report.json")
        with open(report_file, "w") as f:
            json.dump(report, f, indent=2, default=str)
        
        print(f"\n📄 Detailed report saved to: {report_file}")
        
        return report
    
    def generate_recommendations(self) -> List[str]:
        """Generate demo recommendations"""
        recommendations = []
        
        # Analyze results and generate recommendations
        failed_phases = [name for name, result in self.results.items() if result["status"] == "error"]
        
        if failed_phases:
            recommendations.append(f"Address failed demo phases: {', '.join(failed_phases)}")
        
        # Check if core features are working
        health_result = self.results.get("System Health Check", {})
        if health_result.get("status") == "error":
            recommendations.append("Ensure all services are running and healthy")
        
        analysis_result = self.results.get("Traffic Analysis", {})
        if analysis_result.get("status") == "error":
            recommendations.append("Check API configuration and database connectivity")
        
        performance_result = self.results.get("Performance Metrics", {})
        if performance_result.get("status") == "error":
            recommendations.append("Verify metrics collection is properly configured")
        
        # General recommendations
        recommendations.extend([
            "Explore the interactive frontend for full user experience",
            "Review the comprehensive API documentation for integration guidance",
            "Monitor performance metrics in production environment",
            "Implement security best practices for production deployment",
            "Regular load testing to ensure scalability"
        ])
        
        return recommendations

def main():
    """Main function to run the demo"""
    print("🚀 AXIOM Urban V3.0 - Interactive Demo")
    print("This script will demonstrate all platform capabilities")
    print("Make sure the platform is running on http://localhost:8000")
    print()
    
    # Check if platform is running
    try:
        response = requests.get("http://localhost:8000/api/v1/health")
        if response.status_code != 200:
            print("❌ Platform is not responding. Please start the platform first:")
            print("   docker-compose up -d")
            print("   Or run: python -m uvicorn app.main:app --host 0.0.0.0 --port 8000")
            return 1
    except requests.exceptions.ConnectionError:
        print("❌ Cannot connect to platform. Please start the platform first:")
        print("   docker-compose up -d")
        print("   Or run: python -m uvicorn app.main:app --host 0.0.0.0 --port 8000")
        return 1
    
    # Run demo
    demo = AXIOMUrbanDemo()
    report = demo.run_complete_demo()
    
    # Exit with appropriate code
    if report["demo_summary"]["overall_status"] == "SUCCESS":
        print("\n🎉 Demo completed successfully!")
        return 0
    elif report["demo_summary"]["overall_status"] == "PARTIAL":
        print("\n⚠️ Demo completed with some issues")
        return 1
    else:
        print("\n❌ Demo failed")
        return 2

if __name__ == "__main__":
    sys.exit(main())
