#!/usr/bin/env python3
"""
Proto Contract Verification Script
Sprint 6: Testing & Quality Assurance - S6-T4

Verifies proto compatibility between backend and physics services
without requiring gRPC plugin installation.
"""

import os
import sys
import subprocess
from pathlib import Path
from typing import List, Tuple

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

def check_protoc_available() -> bool:
    """Check if protoc compiler is available."""
    try:
        result = subprocess.run(
            ['protoc', '--version'],
            capture_output=True,
            text=True,
            timeout=10
        )
        print(f"protoc version: {result.stdout.strip()}")
        return True
    except (subprocess.TimeoutExpired, FileNotFoundError) as e:
        print(f"protoc not available: {e}")
        return False

def generate_basic_proto_code(proto_dir: Path, output_dir: Path) -> bool:
    """Generate basic Python proto code (without gRPC)."""
    print(f"Generating basic proto code from {proto_dir} to {output_dir}")
    
    # Ensure output directory exists
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # Find all proto files
    proto_files = list(proto_dir.glob("*.proto"))
    if not proto_files:
        print(f"No proto files found in {proto_dir}")
        return False
    
    print(f"Found proto files: {[f.name for f in proto_files]}")
    
    # Build protoc command (without gRPC plugin)
    cmd = [
        'protoc',
        f'--python_out={output_dir}',
        f'--proto_path={proto_dir}'
    ] + [str(f) for f in proto_files]
    
    print(f"Running command: {' '.join(cmd)}")
    
    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=30
        )
        
        if result.returncode != 0:
            print(f"protoc failed with return code {result.returncode}")
            print(f"stderr: {result.stderr}")
            return False
        
        print("Basic proto generation successful")
        return True
        
    except subprocess.TimeoutExpired:
        print("protoc command timed out")
        return False
    except Exception as e:
        print(f"Error running protoc: {e}")
        return False

def verify_proto_file_structure() -> bool:
    """Verify proto file structure without compilation."""
    print("Verifying proto file structure...")
    
    # Get proto file paths
    proto_path = project_root / "protos" / "physics.proto"
    
    if not proto_path.exists():
        print("Proto file not found")
        return False
    
    with open(proto_path, 'r') as f:
        proto_content = f.read()
    
    # Verify proto structure
    required_elements = {
        'syntax': 'syntax = "proto3";',
        'package': 'package physics;',
        'go_package': 'option go_package = "physics/";',
        'services': [
            'service LWRService',
            'service BraessService',
            'service Health',
            'service QueueService',
            'service PedestrianService',
            'service StressTestService',
            'service SumoService'
        ],
        'messages': [
            'message JobRequest',
            'message LinkRequest',
            'message LinkResult',
            'message LWRBatchResponse',
            'message ParadoxRequest',
            'message ParadoxResponse',
            'message EquilibriumRequest',
            'message EquilibriumResponse',
            'message ODPair',
            'message LinkFlow',
            'message HealthCheckRequest',
            'message HealthCheckResponse',
            'message QueueRequest',
            'message QueueResponse',
            'message SpillbackRequest',
            'message SpillbackResponse',
            'message PedestrianRequest',
            'message PedestrianResponse',
            'message PedestrianLOSRequest',
            'message PedestrianLOSResponse',
            'message StressTestRequest',
            'message StressTestResponse',
            'message StressAllRequest',
            'message StressAllResponse',
            'message BreakdownRequest',
            'message BreakdownResponse',
            'message SumoSimulationRequest',
            'message SumoScenarioResult',
            'message SumoSimulationResponse'
        ],
        'enums': [
            'enum StressScenario',
            'enum ServingStatus'
        ],
        'rpc_methods': [
            'rpc CalculateShockwaveBatch',
            'rpc CalculateShockwave',
            'rpc DetectParadox',
            'rpc CalculateEquilibrium',
            'rpc Check',
            'rpc CalculateQueue',
            'rpc DetectSpillback',
            'rpc CalculateCrossingTime',
            'rpc CalculatePedestrianLOS',
            'rpc RunStressTest',
            'rpc RunAllScenarios',
            'rpc FindBreakdownPoint',
            'rpc RunSimulation'
        ]
    }
    
    # Check syntax
    if required_elements['syntax'] not in proto_content:
        print(f"Missing syntax declaration")
        return False
    
    # Check package
    if required_elements['package'] not in proto_content:
        print(f"Missing package declaration")
        return False
    
    # Check go_package
    if required_elements['go_package'] not in proto_content:
        print(f"Missing go_package option")
        return False
    
    # Check services
    for service in required_elements['services']:
        if service not in proto_content:
            print(f"Missing service: {service}")
            return False
    
    # Check messages
    for message in required_elements['messages']:
        if message not in proto_content:
            print(f"Missing message: {message}")
            return False
    
    # Check enums
    for enum in required_elements['enums']:
        if enum not in proto_content:
            print(f"Missing enum: {enum}")
            return False
    
    # Check RPC methods
    for rpc in required_elements['rpc_methods']:
        if rpc not in proto_content:
            print(f"Missing RPC method: {rpc}")
            return False
    
    print("All required proto elements found")
    return True

def verify_message_field_consistency() -> bool:
    """Verify message field consistency by parsing proto content."""
    print("Verifying message field consistency...")
    
    proto_path = project_root / "protos" / "physics.proto"
    
    with open(proto_path, 'r') as f:
        content = f.read()
    
    # Define expected field structures
    expected_fields = {
        'JobRequest': ['string job_id = 1'],
        'LinkRequest': [
            'int32 link_id = 1',
            'double flow_in_vph = 2',
            'double flow_out_vph = 3',
            'double length_m = 4',
            'int32 lane_count = 5',
            'double free_flow_speed = 6',
            'double jam_density = 7'
        ],
        'LinkResult': [
            'int32 link_id = 1',
            'double wave_speed = 2',
            'double density_critical = 3',
            'double queue_length_m = 4',
            'double cascade_time_min = 5',
            'bool is_critical = 6'
        ],
        'LWRBatchResponse': [
            'string job_id = 1',
            'int32 total_links_analyzed = 2',
            'repeated int32 critical_link_ids = 3',
            'repeated LinkResult results = 4',
            'int64 execution_time_ms = 5',
            'string error_message = 6'
        ],
        'QueueRequest': [
            'double arrival_rate_vph = 1',
            'double service_rate_vph = 2',
            'double red_time_sec = 3',
            'double cycle_time_sec = 4',
            'int32 num_lanes = 5',
            'double avg_vehicle_length_m = 6',
            'string model = 7'
        ],
        'QueueResponse': [
            'double v_c_ratio = 1',
            'double max_queue_length_veh = 2',
            'double max_queue_length_m = 3',
            'double avg_delay_sec = 4',
            'string los_grade = 5',
            'bool spillback_risk = 6',
            'string model_used = 7',
            'string error_message = 8'
        ]
    }
    
    # Verify each message has expected fields
    for message_name, expected_field_list in expected_fields.items():
        message_start = content.find(f"message {message_name} {{")
        if message_start == -1:
            print(f"Message {message_name} not found")
            return False
        
        # Find the end of the message
        message_end = content.find("}", message_start)
        if message_end == -1:
            print(f"End of message {message_name} not found")
            return False
        
        message_content = content[message_start:message_end]
        
        # Check each expected field
        for field in expected_field_list:
            if field not in message_content:
                print(f"Field '{field}' not found in message {message_name}")
                return False
    
    print("Message field consistency verified")
    return True

def run_contract_tests() -> bool:
    """Run the contract tests."""
    print("Running contract tests...")
    
    contract_test_dir = project_root / "tests" / "contract"
    if not contract_test_dir.exists():
        print("Contract test directory not found")
        return False
    
    try:
        result = subprocess.run(
            [sys.executable, '-m', 'pytest', str(contract_test_dir), '-v'],
            capture_output=True,
            text=True,
            timeout=60,
            cwd=project_root
        )
        
        print("Contract test output:")
        print(result.stdout)
        if result.stderr:
            print("Contract test errors:")
            print(result.stderr)
        
        return result.returncode == 0
        
    except subprocess.TimeoutExpired:
        print("Contract tests timed out")
        return False
    except Exception as e:
        print(f"Error running contract tests: {e}")
        return False

def main():
    """Main function."""
    print("=== Proto Contract Verification ===")
    
    # Check if protoc is available
    if not check_protoc_available():
        print("protoc not available. Install protobuf compiler:")
        print("  Ubuntu/Debian: sudo apt-get install protobuf-compiler")
        print("  macOS: brew install protobuf")
        print("  Windows: choco install protoc")
        print("Continuing with basic verification...")
    
    # Get paths
    backend_dir = project_root / "backend"
    physics_dir = project_root / "physics"
    
    # Try to generate basic proto code (optional)
    backend_proto_dir = project_root / "protos"
    backend_output_dir = backend_dir / "generated"
    backend_success = generate_basic_proto_code(backend_proto_dir, backend_output_dir)
    
    physics_proto_dir = project_root / "protos"
    physics_output_dir = physics_dir / "generated"
    physics_success = generate_basic_proto_code(physics_proto_dir, physics_output_dir)
    
    if not (backend_success and physics_success):
        print("Basic proto generation failed, but continuing with verification...")
    
    # Verify proto file structure
    if not verify_proto_file_structure():
        print("Proto file structure verification failed")
        return False
    
    # Verify message field consistency
    if not verify_message_field_consistency():
        print("Message field consistency verification failed")
        return False
    
    # Run contract tests
    if not run_contract_tests():
        print("Contract tests failed")
        return False
    
    print("=== All verifications passed successfully ===")
    return True

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
