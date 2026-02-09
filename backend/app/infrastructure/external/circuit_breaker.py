"""
AXIOM Urban V3.0 - Circuit Breaker Definitions

Provides async-compatible circuit breakers for external service calls
to prevent cascade failures when downstream services are unavailable.

Each breaker opens after ``fail_max`` consecutive failures and stays
open for ``reset_timeout`` seconds before moving to half-open state.
"""

import logging
import time
from enum import Enum, auto
from typing import Any

logger = logging.getLogger(__name__)


class CircuitState(Enum):
    CLOSED = auto()
    OPEN = auto()
    HALF_OPEN = auto()


class CircuitBreakerError(Exception):
    """Raised when a call is rejected because the circuit is open."""

    def __init__(self, name: str):
        super().__init__(f"Circuit breaker '{name}' is OPEN - call rejected")
        self.breaker_name = name


class AsyncCircuitBreaker:
    """
    Lightweight async-compatible circuit breaker.

    Usage::

        breaker = AsyncCircuitBreaker(name="osm", fail_max=5, reset_timeout=60)

        # Guard an async call:
        async with breaker:
            result = await some_external_call()
    """

    def __init__(self, name: str, fail_max: int = 5, reset_timeout: float = 60.0):
        self.name = name
        self.fail_max = fail_max
        self.reset_timeout = reset_timeout
        self._state = CircuitState.CLOSED
        self._failure_count = 0
        self._last_failure_time: float = 0.0

    @property
    def state(self) -> CircuitState:
        if self._state == CircuitState.OPEN:
            if time.monotonic() - self._last_failure_time >= self.reset_timeout:
                self._state = CircuitState.HALF_OPEN
                logger.info("Circuit breaker '%s' moved to HALF_OPEN", self.name)
        return self._state

    def record_success(self) -> None:
        """Record a successful call, resetting failure count."""
        if self._state != CircuitState.CLOSED:
            logger.info("Circuit breaker '%s' CLOSED after successful call", self.name)
        self._failure_count = 0
        self._state = CircuitState.CLOSED

    def record_failure(self) -> None:
        """Record a failed call, potentially opening the circuit."""
        self._failure_count += 1
        self._last_failure_time = time.monotonic()
        if self._failure_count >= self.fail_max:
            self._state = CircuitState.OPEN
            logger.warning(
                "Circuit breaker '%s' OPENED after %d consecutive failures",
                self.name,
                self._failure_count,
            )

    async def __aenter__(self) -> "AsyncCircuitBreaker":
        current = self.state
        if current == CircuitState.OPEN:
            raise CircuitBreakerError(self.name)
        return self

    async def __aexit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> bool:
        if exc_type is None:
            self.record_success()
        else:
            self.record_failure()
        return False  # Don't suppress exceptions


# ---------------------------------------------------------------------------
# Pre-configured breakers for external services
# ---------------------------------------------------------------------------

osm_breaker = AsyncCircuitBreaker(
    name="osm_overpass",
    fail_max=5,
    reset_timeout=60,
)

physics_breaker = AsyncCircuitBreaker(
    name="physics_grpc",
    fail_max=3,
    reset_timeout=30,
)

geocoding_breaker = AsyncCircuitBreaker(
    name="geocoding",
    fail_max=5,
    reset_timeout=60,
)
