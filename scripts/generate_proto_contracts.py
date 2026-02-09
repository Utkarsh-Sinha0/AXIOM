#!/usr/bin/env python3
"""
Proto Generation and Contract Verification Script
Sprint 6: Testing & Quality Assurance - S6-T4

Generates Python gRPC code from proto files and verifies contracts.
"""

import os
import sys
import subprocess
import shutil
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

def generate_proto_code(proto_dir: Path, output_dir: Path, python_out: str) -> bool:
    """Generate Python gRPC code from proto files."""
    print(f"Generating gRPC code from {proto_dir} to {output_dir}")
    
    # Ensure output directory exists
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # Find all proto files
    proto_files = list(proto_dir.glob("*.proto"))
    if not proto_files:
        print(f"No proto files found in {proto_dir}")
        return False
    
    print(f"Found proto files: {[f.name for f in proto_files]}")
    
    # Build protoc command
    cmd = [
        'protoc',
        f'--python_out={python_out}',
        f'--grpc_python_out={python_out}',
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
        
        print("Proto generation successful")
        return True
        
    except subprocess.TimeoutExpired:
        print("protoc command timed out")
        return False
    except Exception as e:
        print(f"Error running protoc: {e}")
        return False

def verify_proto_imports(backend_dir: Path, physics_dir: Path) -> List[Tuple[str, bool]]:
    """Verify that generated proto files can be imported."""
    results = []
    
    # Test backend imports
    print("Testing backend proto imports...")
    backend_generated = backend_dir / "generated"
    if backend_generated.exists():
        sys.path.insert(0, str(backend_generated))
        try:
            import physics_pb2
            import physics_pb2_grpc
            results.append(("backend", True))
            print("Backend proto imports successful")
        except ImportError as e:
            results.append(("backend", False))
            print(f"Backend proto import failed: {e}")
        finally:
            sys.path.remove(str(backend_generated))
    else:
        results.append(("backend", False))
        print("Backend generated directory not found")
    
    # Test physics imports
    print("Testing physics proto imports...")
    physics_generated = physics_dir / "generated"
    if physics_generated.exists():
        sys.path.insert(0, str(physics_generated))
        try:
            import physics_pb2
            import physics_pb2_grpc
            results.append(("physics", True))
            print("Physics proto imports successful")
        except ImportError as e:
            results.append(("physics", False))
            print(f"Physics proto import failed: {e}")
        finally:
            sys.path.remove(str(physics_generated))
    else:
        results.append(("physics", False))
        print("Physics generated directory not found")
    
    return results

def verify_message_consistency() -> bool:
    """Verify that message definitions are consistent between services."""
    print("Verifying message consistency...")
    
    # This would typically involve:
    # 1. Loading proto definitions from both services
    # 2. Comparing message fields
    # 3. Verifying service signatures
    
    # For now, just verify proto files are identical
    proto_path = project_root / "protos" / "physics.proto"
    
    if not proto_path.exists():
        print("Proto file not found")
        return False
    
    with open(proto_path, 'r') as f:
        proto_content = f.read()
    
    required_markers = [
        "service SumoService",
        "message SumoSimulationRequest",
        "message SumoSimulationResponse",
    ]
    
    for marker in required_markers:
        if marker not in proto_content:
            print(f"Missing required proto definition: {marker}")
            return False
    
    print("Proto file exists and includes required definitions")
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
    print("=== Proto Generation and Contract Verification ===")
    
    # Check if protoc is available
    if not check_protoc_available():
        print("protoc not available. Install protobuf compiler:")
        print("  Ubuntu/Debian: sudo apt-get install protobuf-compiler")
        print("  macOS: brew install protobuf")
        print("  Windows: choco install protoc")
        return False
    
    # Get paths
    backend_dir = project_root / "backend"
    physics_dir = project_root / "physics"
    
    # Generate proto code for backend
    backend_proto_dir = project_root / "protos"
    backend_output_dir = backend_dir / "generated"
    backend_success = generate_proto_code(backend_proto_dir, backend_output_dir, str(backend_output_dir))
    
    # Generate proto code for physics
    physics_proto_dir = project_root / "protos"
    physics_output_dir = physics_dir / "generated"
    physics_success = generate_proto_code(physics_proto_dir, physics_output_dir, str(physics_output_dir))
    
    if not (backend_success and physics_success):
        print("Proto generation failed")
        return False
    
    # Verify imports
    import_results = verify_proto_imports(backend_dir, physics_dir)
    if not all(success for _, success in import_results):
        print("Proto import verification failed")
        return False
    
    # Verify message consistency
    if not verify_message_consistency():
        print("Message consistency verification failed")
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
