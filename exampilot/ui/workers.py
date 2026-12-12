"""Run blocking work off the UI thread."""
import logging

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal

log = logging.getLogger(__name__)


class _Signals(QObject):
    done = Signal(object)
    failed = Signal(object)


class Worker(QRunnable):
    def __init__(self, function, *args):
        super().__init__()
        self.setAutoDelete(False)
        self.function, self.args = function, args
        self.signals = _Signals()

    def run(self):
        try:
            result = self.function(*self.args)
        except Exception as exc:  # reported to the UI, never swallowed
            log.warning("Background task failed: %s", exc)
            self.signals.failed.emit(exc)
        else:
            self.signals.done.emit(result)


def start(worker: Worker) -> None:
    QThreadPool.globalInstance().start(worker)
