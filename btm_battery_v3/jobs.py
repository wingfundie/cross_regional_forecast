"""Stage leases held by the OS and an append-only record of work."""

import os
import socket
import json
import time
import warnings
from contextlib import contextmanager
from pathlib import Path
from .storage import ROOT, canonical, now, save, read

CONFIG = ROOT / "configs/btm_battery_v3.json"


def config():
    return read(CONFIG)


def last_event(path):
    """Read the most recent complete ledger record, even during an append."""
    lines = Path(path).read_bytes().splitlines(keepends=True)
    for line in reversed(lines):
        if line.endswith(b"\n"):
            return json.loads(line)
    raise ValueError(f"No complete stage entry in {path}")


def event(root, stage, state, **fields):
    log = Path(root) / "jobs" / stage
    log.mkdir(parents=True, exist_ok=True)
    entry = dict(
        at=now(),
        pid=os.getpid(),
        host=socket.gethostname(),
        stage=stage,
        state=state,
        **fields,
    )
    with (log / "events.jsonl").open("ab") as f:
        f.write(canonical(entry) + b"\n")
    # A Windows reader can hold the replace target without delete sharing.
    # The ledger already contains the event, so a locked convenience copy
    # must not abort a large run or mask the exception that interrupted it.
    for delay in (0, 0.025, 0.05, 0.1, 0.2, 0.4, 0.8, 1.6):
        if delay:
            time.sleep(delay)
        try:
            save(log / "status.json", entry)
            return
        except PermissionError:
            continue
    warnings.warn(
        f"Locked status mirror. Read {log / 'events.jsonl'} for current progress.",
        RuntimeWarning,
        stacklevel=2,
    )


@contextmanager
def stage(root, name):
    log = Path(root) / "jobs" / name
    log.mkdir(parents=True, exist_ok=True)
    with (log / "owner.lock").open("a+b") as f:
        f.seek(0)
        try:
            if os.name == "nt":
                import msvcrt

                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise RuntimeError(
                f"Stage {name} already has a worker. Inspect {log}"
            ) from exc
        event(root, name, "active")
        result = {}
        try:
            yield result
        except BaseException as exc:
            event(root, name, "interrupted", reason=str(exc), **result)
            raise
        else:
            event(root, name, "complete", **result)
