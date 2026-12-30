import errno
import os
from pathlib import Path

try:
    import fcntl
except ImportError:
    fcntl = None

try:
    import msvcrt
except ImportError:
    msvcrt = None


class ActingLockError(RuntimeError):
    pass


class ActingLockLease:
    def __init__(self, descriptor):
        self._descriptor = descriptor
        self._released = False

    def release(self):
        if self._released:
            return
        self._released = True
        try:
            if fcntl is not None:
                fcntl.flock(self._descriptor, fcntl.LOCK_UN)
            elif msvcrt is not None:
                os.lseek(self._descriptor, 0, os.SEEK_SET)
                msvcrt.locking(self._descriptor, msvcrt.LK_UNLCK, 1)
        finally:
            os.close(self._descriptor)


class ActingLock:
    """A non-blocking per-user lock shared by PBJ processes."""

    def __init__(self, path=None):
        self.path = Path(path) if path else Path.home() / ".pbj" / "acting.lock"

    def acquire(self):
        try:
            self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            descriptor = os.open(self.path, os.O_CREAT | os.O_RDWR, 0o600)
        except OSError as error:
            raise ActingLockError(
                f"PBJ cannot create its acting lock: {error.strerror or type(error).__name__}."
            ) from error

        try:
            if fcntl is not None:
                fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
            elif msvcrt is not None:
                if os.fstat(descriptor).st_size == 0:
                    os.write(descriptor, b"\0")
                os.lseek(descriptor, 0, os.SEEK_SET)
                msvcrt.locking(descriptor, msvcrt.LK_NBLCK, 1)
            else:
                raise ActingLockError("PBJ cannot safely lock actions on this platform.")
        except OSError as error:
            os.close(descriptor)
            if error.errno in {errno.EACCES, errno.EAGAIN, errno.EDEADLK}:
                raise ActingLockError(
                    "Another PBJ agent is already acting on this computer."
                ) from error
            raise ActingLockError(
                f"PBJ could not acquire its acting lock: {error.strerror or type(error).__name__}."
            ) from error
        except Exception:
            os.close(descriptor)
            raise

        return ActingLockLease(descriptor)
