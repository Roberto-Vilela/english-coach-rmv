"""Connection-owned inference tasks. Contains no model or audio dependencies."""

import asyncio
from collections.abc import Coroutine
from typing import Any


class VoiceLifecycle:
    def __init__(self) -> None:
        self.connected = True
        self._tasks: set[asyncio.Task] = set()

    async def run(self, coroutine: Coroutine[Any, Any, Any], *, timeout: float):
        if not self.connected:
            coroutine.close()
            raise asyncio.CancelledError
        task = asyncio.create_task(coroutine)
        self._tasks.add(task)
        try:
            return await asyncio.wait_for(task, timeout=timeout)
        finally:
            self._tasks.discard(task)

    def close(self) -> None:
        self.connected = False
        for task in tuple(self._tasks):
            task.cancel()

    async def send(self, sender, payload) -> None:
        if self.connected:
            await sender(payload)
