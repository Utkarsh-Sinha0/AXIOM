#!/usr/bin/env python
"""
Generate Python gRPC stubs from protocol buffer definitions.

Run from the physics directory:
    python generate_proto.py
"""

import subprocess
import sys
from pathlib import Path


def main():
    """Generate protobuf stubs."""
    physics_dir = Path(__file__).parent
    protos_dir = physics_dir / "protos"
    output_dir = physics_dir / "app"
    
    proto_file = protos_dir / "physics.proto"
    
    if not proto_file.exists():
        print(f"Error: Proto file not found: {proto_file}")
        sys.exit(1)
    
    print(f"Generating stubs from {proto_file}")
    print(f"Output directory: {output_dir}")
    
    # Run grpc_tools.protoc
    cmd = [
        sys.executable,
        "-m", "grpc_tools.protoc",
        f"-I{protos_dir}",
        f"--python_out={output_dir}",
        f"--grpc_python_out={output_dir}",
        str(proto_file),
    ]
    
    print(f"Running: {' '.join(cmd)}")
    
    result = subprocess.run(cmd, capture_output=True, text=True)
    
    if result.returncode != 0:
        print(f"Error generating stubs:")
        print(result.stderr)
        sys.exit(1)
    
    print("Successfully generated:")
    print(f"  - {output_dir / 'physics_pb2.py'}")
    print(f"  - {output_dir / 'physics_pb2_grpc.py'}")
    
    # Fix imports in generated file (grpc_tools issue)
    grpc_file = output_dir / "physics_pb2_grpc.py"
    if grpc_file.exists():
        content = grpc_file.read_text()
        # Fix the import statement
        content = content.replace(
            "import physics_pb2 as physics__pb2",
            "from app import physics_pb2 as physics__pb2"
        )
        grpc_file.write_text(content)
        print("Fixed imports in physics_pb2_grpc.py")


if __name__ == "__main__":
    main()
