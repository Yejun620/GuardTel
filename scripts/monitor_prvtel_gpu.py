"""Sample the pilot process's actual GPU memory in MiB once a second."""
import argparse
import csv
from datetime import datetime
import json
from pathlib import Path
import subprocess
import time

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--out', type=Path, required=True)
parser.add_argument('--stop', type=Path, required=True)
args = parser.parse_args()
samples, peak, pid, writer, handle = 0, 0.0, None, None, None
try:
    while not args.stop.exists():
        try:
            progress = json.loads((args.out / 'progress.json').read_text())
        except (OSError, ValueError):
            time.sleep(1)
            continue
        pid = progress.get('pid')
        result = subprocess.run(['nvidia-smi', '--query-compute-apps=pid,used_memory',
                                 '--format=csv,noheader,nounits'], capture_output=True, text=True, timeout=10)
        for line in result.stdout.splitlines():
            fields = [value.strip() for value in line.split(',')]
            if len(fields) == 2 and fields[0] == str(pid):
                try:
                    memory = float(fields[1])
                except ValueError:
                    continue
                if handle is None:
                    handle = (args.out / 'gpu_memory.csv').open('w', newline='')
                    writer = csv.writer(handle)
                    writer.writerow(['timestamp', 'pid', 'used_memory_mib', 'phase'])
                writer.writerow([datetime.now().isoformat(timespec='seconds'), pid, memory, progress.get('phase')])
                handle.flush()
                samples += 1
                peak = max(peak, memory)
        if progress.get('state') in ('completed', 'failed'):
            break
        time.sleep(1)
finally:
    if handle:
        handle.close()
    if args.out.exists():
        (args.out / 'gpu_monitor_summary.json').write_text(json.dumps({
            'pid': pid, 'samples': samples, 'peak_process_memory_mib': peak if samples else None,
            'source': 'nvidia-smi per-process used_memory; 1-second samples, not an exact peak counter',
        }, indent=2) + '\n')
