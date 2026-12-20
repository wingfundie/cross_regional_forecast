"""Disk-budget guard, SHA-256 provenance helpers, and stage decision ledger."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from bidstack.config import DATA_DIR, EXECUTION_DIR, HARD_DISK_CAP_BYTES, SAFETY_RESERVE_BYTES


class DiskBudgetExceededError(RuntimeError):
    """Raised when a pending download or write would breach the 5 GB hard disk cap."""


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def sha256_file(path: Path, chunk_size: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(chunk_size)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def dir_size_bytes(root: Path) -> int:
    if not root.exists():
        return 0
    total = 0
    for p in root.rglob("*"):
        if p.is_file():
            try:
                total += p.stat().st_size
            except OSError:
                continue
    return total


@dataclass
class DiskGuard:
    """Enforces the locked 5,000,000,000-byte peak storage cap across data/bidstack_v1/."""

    root: Path = DATA_DIR
    hard_cap_bytes: int = HARD_DISK_CAP_BYTES
    safety_reserve_bytes: int = SAFETY_RESERVE_BYTES

    def current_bytes(self) -> int:
        return dir_size_bytes(self.root)

    def reserve(
        self,
        pending_bytes: int,
        *,
        label: str = "write",
        include_safety_reserve: bool = True,
    ) -> dict[str, int | str]:
        if pending_bytes < 0:
            raise ValueError(f"pending_bytes must be >= 0, got {pending_bytes}")
        used = self.current_bytes()
        reserve = self.safety_reserve_bytes if include_safety_reserve else 0
        projected = used + pending_bytes + reserve
        if projected > self.hard_cap_bytes:
            raise DiskBudgetExceededError(
                f"Disk budget breach blocked for {label}: "
                f"used={used / 1e6:.2f} MB + pending={pending_bytes / 1e6:.2f} MB "
                f"+ reserve={reserve / 1e6:.2f} MB = {projected / 1e6:.2f} MB "
                f"> hard_cap={self.hard_cap_bytes / 1e6:.2f} MB"
            )
        return {
            "label": label,
            "used_bytes": used,
            "pending_bytes": pending_bytes,
            "reserve_bytes": reserve,
            "projected_bytes": projected,
            "headroom_bytes": self.hard_cap_bytes - projected,
        }


def write_json_manifest(path: Path, payload: dict[str, Any]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    tmp.replace(path)
    return path


def append_decision(
    stage: str,
    decision: str,
    evidence: str,
    status: str = "LOCKED",
    ledger_path: Path | None = None,
) -> Path:
    """Append an auditable decision row to execution/bidstack_v1/decisions.tsv."""
    path = ledger_path or (EXECUTION_DIR / "decisions.tsv")
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        path.write_text("timestamp_utc\tstage\tstatus\tdecision\tevidence\n", encoding="utf-8")
    clean = lambda s: " ".join(str(s).replace("\t", " ").splitlines())
    row = f"{utc_now_iso()}\t{clean(stage)}\t{clean(status)}\t{clean(decision)}\t{clean(evidence)}\n"
    with path.open("a", encoding="utf-8") as fh:
        fh.write(row)
    return path
