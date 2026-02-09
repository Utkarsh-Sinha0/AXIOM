"""
AXIOM Urban V2.0 - gRPC Server Tests

Tests for the physics gRPC server skeleton (TASK-3.2).
"""

import pytest
import signal
import time
import threading
from unittest.mock import patch, MagicMock

from app.server import PhysicsServer, HealthServiceImpl, setup_logging


class TestPhysicsServer:
    """Tests for PhysicsServer class."""
    
    def test_server_initialization(self):
        """Server initializes with correct defaults."""
        server = PhysicsServer()
        
        assert server.port == 50051
        assert server.max_workers == 2
        assert server.server is None
        assert server._stopped is False
    
    def test_server_custom_port(self):
        """Server accepts custom port."""
        server = PhysicsServer(port=50055, max_workers=4)
        
        assert server.port == 50055
        assert server.max_workers == 4
    
    def test_stop_without_start(self):
        """Stopping server before start should not raise."""
        server = PhysicsServer()
        server.stop()  # Should not raise
        # _stopped only set when server.server exists
        # The key check is that stop() doesn't raise an exception
    
    @patch('app.server.PROTO_AVAILABLE', False)
    def test_development_mode_when_protos_missing(self):
        """Server runs in development mode when protos are missing."""
        server = PhysicsServer()
        
        # Start in background thread (will block in dev mode)
        def start_server():
            server.start()
        
        thread = threading.Thread(target=start_server)
        thread.daemon = True
        thread.start()
        
        # Give it a moment to start
        time.sleep(0.1)
        
        # Stop it
        server._stopped = True
        server.stop()
    
    @patch('app.server.PROTO_AVAILABLE', True)
    @patch('app.server.grpc')
    @patch('app.server.physics_pb2_grpc')
    def test_server_registers_services(self, mock_pb2_grpc, mock_grpc):
        """Server registers all services when starting."""
        mock_server = MagicMock()
        mock_grpc.server.return_value = mock_server
        
        server = PhysicsServer(port=50051)
        server.start()
        
        # Verify services registered
        assert mock_pb2_grpc.add_LWRServiceServicer_to_server.called
        assert mock_pb2_grpc.add_BraessServiceServicer_to_server.called
        assert mock_pb2_grpc.add_HealthServicer_to_server.called
        
        # Verify server started
        mock_server.start.assert_called_once()


class TestHealthService:
    """Tests for Health check service."""
    
    def test_health_check_returns_serving(self):
        """Health check returns SERVING status."""
        health = HealthServiceImpl()
        
        # Without protobuf available
        with patch('app.server.physics_pb2', None):
            result = health.Check(None, None)
            assert result["status"] == "SERVING"
    
    @patch('app.server.physics_pb2')
    def test_health_check_with_protobuf(self, mock_pb2):
        """Health check returns proper protobuf response."""
        mock_response = MagicMock()
        mock_pb2.HealthCheckResponse.return_value = mock_response
        mock_pb2.HealthCheckResponse.SERVING = 1
        
        health = HealthServiceImpl()
        result = health.Check(None, None)
        
        mock_pb2.HealthCheckResponse.assert_called_once_with(status=1)

    @patch('app.server.physics_pb2')
    def test_health_check_sumo_not_serving_when_binaries_missing(self, mock_pb2):
        mock_pb2.HealthCheckResponse.return_value = MagicMock()
        mock_pb2.HealthCheckResponse.SERVING = 1
        mock_pb2.HealthCheckResponse.NOT_SERVING = 2

        with patch('app.server.shutil.which', side_effect=[None, None]):
            health = HealthServiceImpl()
            req = MagicMock()
            req.service = "sumo"
            health.Check(req, None)

        mock_pb2.HealthCheckResponse.assert_called_with(status=2)


class TestSetupLogging:
    """Tests for logging configuration."""
    
    def test_setup_logging_info(self):
        """Logging setup works with INFO level."""
        setup_logging("INFO")
        # Should not raise
    
    def test_setup_logging_debug(self):
        """Logging setup works with DEBUG level."""
        setup_logging("DEBUG")
        # Should not raise
    
    def test_setup_logging_case_insensitive(self):
        """Logging setup is case insensitive."""
        setup_logging("info")
        setup_logging("dEbUg")
        # Should not raise


class TestSignalHandling:
    """Tests for graceful shutdown signal handling."""
    
    @patch('app.server.PROTO_AVAILABLE', True)
    @patch('app.server.grpc')
    @patch('app.server.physics_pb2_grpc')
    def test_stop_method_graceful(self, mock_pb2_grpc, mock_grpc):
        """Stop method waits for graceful shutdown."""
        mock_server = MagicMock()
        mock_grpc.server.return_value = mock_server
        
        server = PhysicsServer()
        server.start()
        server.stop(grace_period=2.0)
        
        mock_server.stop.assert_called_once_with(2.0)
        assert server._stopped is True
