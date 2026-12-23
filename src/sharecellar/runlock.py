"""One archiving pass at a time, across processes: web server, scheduler and command line."""

from __future__ import annotations

import os
import threading
import time
from pathlib import Path
from typing import IO

if os.name == "nt":
    import msvcrt

    def _try_lock(fh: IO[bytes]) -> bool:
        fh.seek(0)
        try:
            msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            return False
        return True

    def _unlock(fh: IO[bytes]) -> None:
        fh.seek(0)
        msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)

else:
    import fcntl

    def _try_lock(fh: IO[bytes]) -> bool:
        try:
            fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            return False
        return True

    def _unlock(fh: IO[bytes]) -> None:
        fcntl.flock(fh.fileno(), fcntl.LOCK_UN)


class RunLock:
    """A thread lock backed by a file lock. The system drops it if the process dies."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self._thread = threading.Lock()
        self._fh: IO[bytes] | None = None

    def _open(self) -> IO[bytes]:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        return open(self.path, "ab+")

    def acquire(self, blocking: bool = True) -> bool:
        if not self._thread.acquire(blocking=blocking):
            return False
        fh = self._open()
        tries = 0
        while not _try_lock(fh):
            tries += 1
            if not blocking and tries >= 5:  # a status check holds it for an instant only
                fh.close()
                self._thread.release()
                return False
            time.sleep(0.2)
        self._fh = fh
        return True

    def release(self) -> None:
        fh, self._fh = self._fh, None
        if fh:
            _unlock(fh)
            fh.close()
        self._thread.release()

    def locked(self) -> bool:
        """True while a pass runs, here or in another process."""
        if self._thread.locked():
            return True
        with self._open() as fh:
            if not _try_lock(fh):
                return True
            _unlock(fh)
        return False

    def __enter__(self) -> RunLock:
        self.acquire()
        return self

    def __exit__(self, *_exc: object) -> None:
        self.release()
