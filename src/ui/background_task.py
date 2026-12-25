from PySide6.QtCore import QObject, QThread, Signal


class _Worker(QObject):
    """Lives on the background thread. Runs whatever callable it's given
    and reports back (still on the background thread - the signal
    crossing back to the GUI thread is handled by RenderQueue)."""

    request = Signal(object)  # a zero-arg callable "on_done(success, payload)"

    def __init__(self):
        super().__init__()
        self.request.connect(self._handle)

    def _handle(self, job):

        fn, on_done = job

        try:
            result = fn()
        except Exception as e:
            on_done(False, str(e))
            return

        on_done(True, result)


class RenderQueue(QObject):
    """
    A single persistent background thread that jobs are submitted to,
    rather than spinning up a new QThread per job.

    An earlier version of this created a brand new QThread for every
    preview render. In isolation that worked, but under rapid
    *overlapping* dispatch (a new render submitted from inside the
    success callback of the previous one, which happens whenever the
    debounce timer and an explicit refresh race each other) it reliably
    segfaulted - confirmed by bisecting the exact failure with a minimal
    reproduction. One long-lived thread, fed through a signal-based job
    queue, avoids the repeated create/teardown churn entirely.
    """

    _job_done = Signal(object, bool, object)

    def __init__(self, parent=None):

        super().__init__(parent)

        self._thread = QThread(parent)
        self._worker = _Worker()
        self._worker.moveToThread(self._thread)
        self._thread.start()

        self._callbacks = {}
        self._next_token = 0
        self._pending = 0

        self._job_done.connect(self._deliver)

    ####################################################

    def submit(self, fn, on_success=None, on_error=None):
        """Runs `fn` (zero-argument) on the background thread; calls
        on_success(result) or on_error(message) back on this (the GUI)
        thread once it completes."""

        token = self._next_token
        self._next_token += 1

        self._callbacks[token] = (on_success, on_error)
        self._pending += 1

        def on_done(success, payload):
            # Runs on the background thread; emitting is thread-safe and
            # Qt auto-queues delivery to _deliver on the GUI thread.
            self._job_done.emit(token, success, payload)

        self._worker.request.emit((fn, on_done))

        return token

    ####################################################

    def _deliver(self, token, success, payload):

        self._pending -= 1

        callbacks = self._callbacks.pop(token, None)

        if callbacks is None:
            return

        on_success, on_error = callbacks

        if success:
            if on_success:
                on_success(payload)
        else:
            if on_error:
                on_error(payload)

    ####################################################

    def has_pending(self):
        return self._pending > 0

    ####################################################

    def shutdown(self, timeout_ms=5000):

        self._thread.quit()
        self._thread.wait(timeout_ms)
