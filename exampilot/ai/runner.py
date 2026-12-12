"""A background asyncio loop that reports results back to the Qt thread."""
import asyncio
import logging
import threading

from PySide6.QtCore import QObject, Signal

log = logging.getLogger(__name__)


class AsyncRunner(QObject):
    finished = Signal(int, object)  # request id, result
    failed = Signal(int, object)    # request id, exception

    def __init__(self, parent=None):
        super().__init__(parent)
        self._loop = asyncio.new_event_loop()
        self._thread = threading.Thread(target=self._loop.run_forever, daemon=True, name="ai-loop")
        self._thread.start()
        self._next_id = 0
        self._current = None

    def submit(self, coroutine) -> int:
        """Run a coroutine, cancelling any request still in flight."""
        self.cancel()
        self._next_id += 1
        request_id = self._next_id
        future = asyncio.run_coroutine_threadsafe(coroutine, self._loop)
        self._current = future

        def completed(done):
            if done.cancelled():
                return
            error = done.exception()
            if error is None:
                self.finished.emit(request_id, done.result())
            else:
                self.failed.emit(request_id, error)

        future.add_done_callback(completed)
        return request_id

    def cancel(self) -> bool:
        if self._current is not None and not self._current.done():
            self._current.cancel()
            return True
        return False

    def shutdown(self):
        if not self._thread.is_alive():
            return
        self.cancel()

        async def drain():
            tasks = [t for t in asyncio.all_tasks() if t is not asyncio.current_task()]
            await asyncio.gather(*tasks, return_exceptions=True)

        try:
            asyncio.run_coroutine_threadsafe(drain(), self._loop).result(timeout=3)
        except TimeoutError:
            log.warning("AI tasks did not stop in time")
        self._loop.call_soon_threadsafe(self._loop.stop)
        self._thread.join(timeout=3)
        if not self._thread.is_alive():
            self._loop.close()
