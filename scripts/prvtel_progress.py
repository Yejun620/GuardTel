"""Atomic live progress for PrvTel pilots; model/loss implementations stay upstream."""
from datetime import datetime
import json
import os
from pathlib import Path
import time


class RunProgress:
    active = None

    def __init__(self, directory, total_epochs):
        self.path = Path(directory) / 'progress.json'
        self.started = time.monotonic()
        self.last_write = 0.0
        self.session = os.environ.get('GUARDTEL_TMUX_SESSION', 'prvtel')
        self.data = dict(pid=os.getpid(), state='running', phase='preprocessing',
                         total_epochs=int(total_epochs), completed_epochs=0,
                         current_epoch=0, batch=0, batches=0, epoch_starts=[])
        RunProgress.active = self
        self.event('preprocessing start')
        self.save()

    def event(self, text):
        print(f"[{datetime.now():%Y-%m-%d %H:%M:%S}] [{self.session}] {text}", flush=True)

    def save(self, force=True, **values):
        self.data.update(values)
        now = time.monotonic()
        if not force and now - self.last_write < 1.0:
            return
        self.data.update(updated_at=datetime.now().isoformat(timespec='seconds'),
                         elapsed_seconds=now-self.started)
        temporary = self.path.with_suffix('.json.tmp')
        temporary.write_text(json.dumps(self.data, indent=2) + '\n')
        temporary.replace(self.path)
        self.last_write = now

    def phase(self, name):
        previous = self.data['phase']
        if name != previous:
            self.event(previous + ' done')
            self.data['phase'] = name
            self.event(name + ' start')
        self.save()

    def begin_epoch(self, epoch, batches):
        self.data['epoch_starts'].append([epoch, datetime.now().strftime('%Y-%m-%d %H:%M:%S')])
        self.save(current_epoch=epoch+1, batch=0, batches=batches)

    def end_epoch(self, epoch, batches):
        self.save(completed_epochs=epoch+1, batch=batches)
        self.event(f"epoch {epoch+1}/{self.data['total_epochs']} done")

    def complete(self):
        self.event(self.data['phase'] + ' done')
        self.save(state='completed', phase='completed')

    def fail(self, error):
        self.event(self.data['phase'] + ' FAILED')
        self.save(state='failed', error=str(error))


class ProgressLoader:
    def __init__(self, loader, progress):
        self.loader, self.progress, self.epoch = loader, progress, 0

    def __len__(self):
        return len(self.loader)

    def __iter__(self):
        epoch = self.epoch
        self.epoch += 1
        count = len(self.loader)
        self.progress.begin_epoch(epoch, count)
        for index, batch in enumerate(self.loader):
            yield batch
            self.progress.save(force=False, batch=index+1)
        self.progress.end_epoch(epoch, count)
