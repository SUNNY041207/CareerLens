"""Process-local page count shared by FastAPI and the launcher window."""
import threading
import time
from math import ceil


class PageLifetime:
    def __init__(self, grace=30, clock=time.monotonic):
        self.grace = grace
        self.clock = clock
        self._lock = threading.Lock()
        self._count = 0
        self._deadline = None
        self._stopping = False

    def opening(self, seconds=None):
        """Allow time for the browser to launch or a new document to load."""
        with self._lock:
            if self._stopping:
                return False
            if not self._count:
                deadline = self.clock() + (self.grace if seconds is None else seconds)
                self._deadline = max(deadline, self._deadline or deadline)
            return True

    def enter(self):
        with self._lock:
            if self._stopping:
                return False
            self._count += 1
            self._deadline = None
            return True

    def leave(self):
        with self._lock:
            self._count -= 1
            if self._count == 0:
                self._deadline = self.clock() + self.grace

    def poll(self):
        """Claim shutdown under the same lock used for opening another page."""
        with self._lock:
            if self._deadline is None:
                return self._count, None
            remaining = max(0, ceil(self._deadline - self.clock()))
            if remaining == 0:
                self._stopping = True
            return self._count, remaining


pages = PageLifetime()
