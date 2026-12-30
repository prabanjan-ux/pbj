from contextlib import contextmanager
from contextvars import ContextVar
from threading import Event
import time


class ActionCancelled(RuntimeError):
    pass


class CancellationToken:
    def __init__(self):
        self._event = Event()

    @property
    def cancelled(self):
        return self._event.is_set()

    def cancel(self):
        self._event.set()

    def wait(self, timeout=None):
        return self._event.wait(timeout)

    def raise_if_cancelled(self):
        if self.cancelled:
            raise ActionCancelled("Action stopped by user.")


_active_token = ContextVar("pbj_cancellation_token", default=None)


@contextmanager
def cancellation_scope(token):
    current = _active_token.set(token)
    try:
        yield
    finally:
        _active_token.reset(current)


def action_cancelled():
    token = _active_token.get()
    return token is not None and token.cancelled


def wait_or_cancel(timeout):
    token = _active_token.get()
    if token is not None:
        return token.wait(timeout)
    time.sleep(timeout)
    return False
