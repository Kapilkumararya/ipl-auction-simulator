import asyncio
from collections.abc import Awaitable, Callable


class CountdownTimer:
    """Server-authoritative async countdown timer with token-based cancellation safety."""

    def __init__(self, tick_interval_seconds: float = 1.0) -> None:
        self.tick_interval_seconds = tick_interval_seconds
        self._task: asyncio.Task | None = None
        self.token: int = 0

    def cancel(self) -> int:
        """Cancel any active countdown and bump the generation token."""
        self.token += 1
        if self._task is not None and not self._task.done():
            self._task.cancel()
        self._task = None
        return self.token

    def start(
        self,
        on_tick: Callable[[int], Awaitable[bool]],
    ) -> int:
        """Start a new countdown loop calling `on_tick(token)` every interval until it returns False."""
        token = self.cancel()

        async def _runner() -> None:
            try:
                while True:
                    await asyncio.sleep(self.tick_interval_seconds)
                    should_continue = await on_tick(token)
                    if not should_continue:
                        break
            except asyncio.CancelledError:
                return

        self._task = asyncio.create_task(_runner())
        return token
