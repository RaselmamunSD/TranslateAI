"""Exponential backoff, circuit breaker, and service health tracking."""

from __future__ import annotations

import asyncio
import random
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import TypeVar

from app.core.logging import get_logger

logger = get_logger("linguabridge.recovery")
T = TypeVar("T")


@dataclass
class BackoffPolicy:
    base_delay_sec: float = 1.0
    max_delay_sec: float = 30.0
    max_retries: int = 5
    jitter_ratio: float = 0.2

    def delay_for_attempt(self, attempt: int) -> float:
        exp = min(self.max_delay_sec, self.base_delay_sec * (2 ** max(0, attempt)))
        jitter = exp * self.jitter_ratio * random.uniform(-1.0, 1.0)
        return max(0.1, min(self.max_delay_sec, exp + jitter))


@dataclass
class ComponentHealth:
    name: str
    status: str = "healthy"  # healthy | degraded | error | idle
    message: str = "Ready"
    consecutive_failures: int = 0
    last_error: str | None = None
    last_updated: float = field(default_factory=time.time)

    def to_dict(self) -> dict[str, object]:
        return {
            "name": self.name,
            "status": self.status,
            "message": self.message,
            "consecutive_failures": self.consecutive_failures,
            "last_error": self.last_error,
            "last_updated": self.last_updated,
        }


class ErrorRecoveryService:
    """Tracks subsystem health and executes retryable async operations safely."""

    def __init__(self) -> None:
        self._components: dict[str, ComponentHealth] = {
            "gemini_outgoing": ComponentHealth(
                name="gemini_outgoing", status="idle", message="Standby"
            ),
            "gemini_incoming": ComponentHealth(
                name="gemini_incoming", status="idle", message="Standby"
            ),
            "audio_input": ComponentHealth(name="audio_input", status="idle", message="Standby"),
            "audio_output": ComponentHealth(name="audio_output", status="idle", message="Standby"),
            "database": ComponentHealth(name="database", status="healthy", message="Connected"),
        }

    def mark_status(
        self,
        component: str,
        status: str,
        message: str,
        *,
        error: str | None = None,
    ) -> None:
        health = self._components.setdefault(component, ComponentHealth(name=component))
        health.status = status
        health.message = message
        health.last_updated = time.time()
        if error:
            health.consecutive_failures += 1
            health.last_error = error
        elif status == "healthy":
            health.consecutive_failures = 0
            health.last_error = None

    def snapshot(self) -> dict[str, dict[str, object]]:
        return {k: v.to_dict() for k, v in self._components.items()}

    async def retry_async(
        self,
        component: str,
        operation: Callable[[], Awaitable[T]],
        policy: BackoffPolicy | None = None,
        *,
        should_abort: Callable[[], bool] | None = None,
    ) -> T:
        pol = policy or BackoffPolicy()
        last_exc: Exception | None = None
        for attempt in range(pol.max_retries):
            if should_abort and should_abort():
                raise asyncio.CancelledError(f"Aborted retry loop for {component}")
            try:
                result = await operation()
                self.mark_status(component, "healthy", "Connected")
                return result
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                last_exc = exc
                delay = pol.delay_for_attempt(attempt)
                self.mark_status(
                    component,
                    "degraded",
                    f"Reconnecting (attempt {attempt + 1}/{pol.max_retries})",
                    error=str(exc),
                )
                logger.warning(
                    "Operation failed, scheduling backoff retry",
                    component=component,
                    attempt=attempt + 1,
                    delay_sec=round(delay, 2),
                    error=str(exc),
                )
                await asyncio.sleep(delay)
        self.mark_status(component, "error", "Failed after retries", error=str(last_exc))
        assert last_exc is not None
        raise last_exc
