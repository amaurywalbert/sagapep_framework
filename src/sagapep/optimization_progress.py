"""Terminal-only GA progress; no access to models, arrays or random generators."""
from contextlib import contextmanager
from threading import Event, RLock, Thread
from time import monotonic


class OptimizationProgress:
    def __init__(self, status=print, *, interval=15):
        self.status = status
        self.interval = interval
        self.started = monotonic()
        self._lock = RLock()
        self._label = ''
        self._phase = ''
        self._generation = None
        self._last = 0.

    def _message(self, text):
        if self.status is print:
            print(text, flush=True)
        else:
            self.status(text)

    def message(self, text):
        with self._lock:
            self._message(text)

    def phase(self, text):
        with self._lock:
            self._phase = text

    def _emit(self):
        elapsed = max(0, int(monotonic() - self.started))
        hours, remainder = divmod(elapsed, 3600)
        minutes, seconds = divmod(remainder, 60)
        generation = (f'; geração concluída {self._generation[0]}/{self._generation[1]}'
                      if self._generation is not None else '; população inicial ainda em avaliação')
        self._message(f'  {self._label}{generation}; {self._phase} '
                      f'[decorrido {hours:02d}:{minutes:02d}:{seconds:02d}]')
        self._last = monotonic()

    def generation(self, completed, total):
        with self._lock:
            self._generation = completed, total
            self._phase = 'geração avaliada'
            if completed in (0, total) or monotonic() - self._last >= self.interval:
                self._emit()

    def _heartbeat(self, stopped):
        while not stopped.wait(self.interval):
            with self._lock:
                self._emit()

    @contextmanager
    def running(self, label):
        with self._lock:
            self._label = label
            self._phase = 'preparando população inicial e atributos'
            self._generation = None
            self._last = monotonic()
            self._message(label)
        stopped = Event()
        thread = Thread(target=self._heartbeat, args=(stopped,), name='sagapep-ga-progress', daemon=True)
        thread.start()
        try:
            yield
        finally:
            stopped.set()
            thread.join()
