"""Run slow backend calls (key derivation, embedding) off the GUI thread."""
from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal

from stegno.utils.errors import StegoError

_alive: set = set()


class _Signals(QObject):
    progress = Signal(int, str)
    done = Signal(object)
    failed = Signal(str)


class _Task(QRunnable):
    def __init__(self, fn, args):
        super().__init__()
        self.setAutoDelete(False)
        self.fn, self.args = fn, args
        self.signals = _Signals()

    def run(self):
        try:
            result = self.fn(*self.args, progress=self.signals.progress.emit)
        except StegoError as err:
            self.signals.failed.emit(str(err))
        except FileNotFoundError:
            self.signals.failed.emit("File not found.")
        except Exception as err:  # unexpected: show it instead of crashing silently
            self.signals.failed.emit(f"Unexpected error: {err}")
        else:
            self.signals.done.emit(result)


def run_task(fn, args, on_progress, on_done, on_failed):
    """Callbacks must be bound methods of QObjects so Qt delivers them on the GUI thread."""
    task = _Task(fn, args)
    _alive.add(task)
    task.signals.progress.connect(on_progress)
    task.signals.done.connect(on_done)
    task.signals.failed.connect(on_failed)
    task.signals.done.connect(lambda *_: _alive.discard(task))
    task.signals.failed.connect(lambda *_: _alive.discard(task))
    QThreadPool.globalInstance().start(task)
