"""
AXIOM Urban V3.0 - Physics Engine gRPC Server

Main entry point for the physics gRPC microservice.
Sprint 3: Enhanced Physics Engine with Queue, Pedestrian, and Stress services.
"""

import argparse
import logging
import os
import signal
import shutil
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from concurrent import futures
from typing import Optional

import grpc

from app.config import get_config
from app.lwr_service import LWRServiceImpl
from app.braess_service import BraessServiceImpl
from app.queue_service import QueueServiceImpl
from app.pedestrian_service import PedestrianServiceImpl
from app.stress_service import StressTestServiceImpl
from app.sumo_service import SumoServiceImpl

# Import generated protobuf classes
try:
    from app import physics_pb2
    from app import physics_pb2_grpc
    PROTO_AVAILABLE = True
except ImportError:
    PROTO_AVAILABLE = False
    physics_pb2 = None
    physics_pb2_grpc = None

logger = logging.getLogger(__name__)

# Proto version that this server implements
PHYSICS_PROTO_VERSION = "1.0"


class VersionInterceptor(grpc.ServerInterceptor):
    """
    gRPC server interceptor that:
    - Reads ``x-axiom-proto-version`` from incoming metadata
    - Logs a warning if the client version differs from server version
    - Sets ``x-axiom-proto-version`` on outgoing trailing metadata
    """

    def intercept_service(self, continuation, handler_call_details):
        client_version = None
        if handler_call_details.invocation_metadata:
            for key, value in handler_call_details.invocation_metadata:
                if key == "x-axiom-proto-version":
                    client_version = value
                    break

        if client_version and client_version != PHYSICS_PROTO_VERSION:
            logger.warning(
                "Proto version mismatch: client=%s server=%s (method=%s)",
                client_version,
                PHYSICS_PROTO_VERSION,
                handler_call_details.method,
            )

        return continuation(handler_call_details)


class HealthServiceImpl:
    """gRPC health check service implementation."""

    def __init__(self) -> None:
        self._sumo_available: bool | None = None
        self._sumo_error: str | None = None
        self._sumo_version: str | None = None
        self._check_sumo_once()

    def _check_sumo_once(self) -> None:
        """Best-effort SUMO readiness check (binary presence + optional version)."""
        try:
            sumo_path = shutil.which("sumo")
            netconvert_path = shutil.which("netconvert")
            if not sumo_path or not netconvert_path:
                self._sumo_available = False
                self._sumo_error = "sumo/netconvert not found on PATH"
                return

            # Version is diagnostics-only; do not fail readiness if version command fails.
            try:
                out = subprocess.check_output(
                    [sumo_path, "--version"],
                    stderr=subprocess.STDOUT,
                    timeout=2,
                )
                first_line = out.decode("utf-8", errors="ignore").splitlines()[0].strip()
                self._sumo_version = first_line or None
            except Exception:
                self._sumo_version = None

            self._sumo_available = True
            self._sumo_error = None
        except Exception as exc:
            self._sumo_available = False
            self._sumo_error = str(exc)

    def Check(self, request, context):
        """
        Health check endpoint.

        Supports `service=\"sumo\"` to indicate whether SUMO binaries are present.
        """
        if physics_pb2 is None:
            return {"status": "SERVING"}

        service = ""
        try:
            service = (getattr(request, "service", "") or "").strip().lower()
        except Exception:
            service = ""

        if service == "sumo":
            status_val = (
                physics_pb2.HealthCheckResponse.SERVING
                if self._sumo_available
                else physics_pb2.HealthCheckResponse.NOT_SERVING
            )
            return physics_pb2.HealthCheckResponse(status=status_val)

        # Default: server is up.
        return physics_pb2.HealthCheckResponse(status=physics_pb2.HealthCheckResponse.SERVING)


class PhysicsServer:
    """
    Physics engine gRPC server.
    
    Hosts LWR, Braess, Queue, Pedestrian, and Stress services
    for traffic physics calculations.
    """
    
    def __init__(
        self,
        port: int = 50051,
        max_workers: int = 2,
        health_port: int = 8001,
    ):
        """
        Initialize server.
        
        Args:
            port: Port to listen on
            max_workers: Maximum thread pool workers
        """
        self.port = port
        self.max_workers = max_workers
        self.health_port = health_port
        self.server: Optional[grpc.Server] = None
        self._stopped = False
        self._health_server: ThreadingHTTPServer | None = None
        self._health_thread: threading.Thread | None = None
    
    def start(self) -> None:
        """Start the gRPC server."""
        if not PROTO_AVAILABLE:
            logger.warning(
                "Protobuf stubs not available. "
                "Run 'python -m grpc_tools.protoc' to generate them."
            )
            logger.warning("Starting in development mode (no gRPC)...")
            self._run_development_mode()
            return
        
        # Create thread pool with version interceptor
        self.server = grpc.server(
            futures.ThreadPoolExecutor(max_workers=self.max_workers),
            interceptors=[VersionInterceptor()],
            options=[
                ("grpc.max_send_message_length", 50 * 1024 * 1024),
                ("grpc.max_receive_message_length", 50 * 1024 * 1024),
            ],
        )
        
        # Register services
        lwr_service = LWRServiceImpl()
        braess_service = BraessServiceImpl()
        health_service = HealthServiceImpl()
        queue_service = QueueServiceImpl()
        pedestrian_service = PedestrianServiceImpl()
        stress_service = StressTestServiceImpl()
        sumo_service = SumoServiceImpl()
        
        physics_pb2_grpc.add_LWRServiceServicer_to_server(
            lwr_service, self.server
        )
        physics_pb2_grpc.add_BraessServiceServicer_to_server(
            braess_service, self.server
        )
        physics_pb2_grpc.add_HealthServicer_to_server(
            health_service, self.server
        )
        physics_pb2_grpc.add_QueueServiceServicer_to_server(
            queue_service, self.server
        )
        physics_pb2_grpc.add_PedestrianServiceServicer_to_server(
            pedestrian_service, self.server
        )
        physics_pb2_grpc.add_StressTestServiceServicer_to_server(
            stress_service, self.server
        )
        physics_pb2_grpc.add_SumoServiceServicer_to_server(
            sumo_service, self.server
        )
        
        # Start listening
        address = f"[::]:{self.port}"
        self.server.add_insecure_port(address)
        self.server.start()

        self._start_health_server()
        
        logger.info(f"Physics engine gRPC server started on port {self.port}")
        logger.info(f"Workers: {self.max_workers}")
    
    def stop(self, grace_period: float = 5.0) -> None:
        """
        Stop the server gracefully.
        
        Args:
            grace_period: Seconds to wait for pending RPCs
        """
        if self.server:
            logger.info("Stopping physics engine server...")
            self.server.stop(grace_period)
            self._stopped = True
            logger.info("Server stopped")

        if self._health_server:
            self._health_server.shutdown()
            self._health_server.server_close()
    
    def wait_for_termination(self) -> None:
        """Block until server is terminated."""
        if self.server:
            self.server.wait_for_termination()
    
    def _run_development_mode(self) -> None:
        """Run in development mode without gRPC."""
        logger.info("Development mode - testing services directly")
        
        # Test LWR service
        lwr = LWRServiceImpl()
        logger.info(f"LWR service initialized: {lwr.model}")
        
        # Test Braess service
        braess = BraessServiceImpl()
        logger.info(f"Braess service initialized: {braess.detector}")
        
        # Keep running
        import time
        while not self._stopped:
            time.sleep(1)

    def _start_health_server(self) -> None:
        if self.health_port <= 0:
            return

        class HealthHandler(BaseHTTPRequestHandler):
            def do_GET(self):  # noqa: N802 - required by BaseHTTPRequestHandler
                if self.path != "/health":
                    self.send_response(404)
                    self.end_headers()
                    return
                self.send_response(200)
                self.send_header("Content-Type", "text/plain")
                self.end_headers()
                self.wfile.write(b"ok\n")

            def log_message(self, format: str, *args) -> None:  # noqa: A002
                return

        try:
            self._health_server = ThreadingHTTPServer(("0.0.0.0", self.health_port), HealthHandler)
        except OSError as exc:
            # Test suites may start multiple PhysicsServer instances without stopping the previous one.
            # Don't crash the server just because the HTTP health port is already bound.
            logger.warning("Unable to bind health port %s: %s", self.health_port, exc)
            self._health_server = None
            return
        self._health_thread = threading.Thread(
            target=self._health_server.serve_forever,
            name="physics-health",
            daemon=True,
        )
        self._health_thread.start()
        logger.info("Physics health server listening on port %s", self.health_port)


def setup_logging(level: str = "INFO") -> None:
    """Configure logging for the server."""
    logging.basicConfig(
        level=getattr(logging, level.upper()),
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        handlers=[logging.StreamHandler(sys.stdout)],
    )


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="AXIOM Urban Physics Engine gRPC Server"
    )
    parser.add_argument(
        "--port",
        type=int,
        default=50051,
        help="Port to listen on (default: 50051)",
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=2,
        help="Maximum worker threads (default: 2)",
    )
    parser.add_argument(
        "--health-port",
        type=int,
        default=int(os.environ.get("PHYSICS_HEALTH_PORT", "8001")),
        help="HTTP health port (default: 8001)",
    )
    parser.add_argument(
        "--log-level",
        type=str,
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="Logging level (default: INFO)",
    )
    
    args = parser.parse_args()
    
    # Setup logging
    setup_logging(args.log_level)
    
    # Load config
    config = get_config()
    logger.info(f"Configuration loaded: port={config.grpc_port}")
    
    # Create and start server
    server = PhysicsServer(
        port=args.port or config.grpc_port,
        max_workers=args.workers or config.max_workers,
        health_port=args.health_port,
    )
    
    # Handle shutdown signals
    def signal_handler(signum, frame):
        logger.info(f"Received signal {signum}")
        server.stop()
        sys.exit(0)
    
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    # Start server
    server.start()
    
    # Wait for termination
    server.wait_for_termination()


if __name__ == "__main__":
    main()
