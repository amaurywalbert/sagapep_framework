"""Terminal-only progress for external validation, with throttled item counts."""
from time import monotonic


class ValidationProgress:
    def __init__(self, status, stages):
        self.status = status
        self.stages = stages
        self.started = monotonic()

    def elapsed(self):
        seconds = max(0, int(monotonic() - self.started))
        minutes, seconds = divmod(seconds, 60)
        return f'{minutes:02d}:{seconds:02d}'

    def message(self, text):
        if self.status is print:
            print(text, flush=True)
        else:
            self.status(text)

    def stage(self, number, text):
        self.message(f'[{number}/{self.stages}] {text} [decorrido {self.elapsed()}]')

    def iterate(self, items, label):
        """Report completed work every 15 seconds and once at the end; preserve order."""
        total = len(items)
        last = monotonic()
        for done, item in enumerate(items, 1):
            yield item
            current = monotonic()
            if done == total or current - last >= 15:
                self.message(f'  {label}: {done}/{total} ({done * 100 // total}%) [decorrido {self.elapsed()}]')
                last = current
