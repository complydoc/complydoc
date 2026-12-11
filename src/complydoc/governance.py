"""Team governance for `Gateway` and `complydoc mcp`: managed policy and audit log.

Configured via environment variables (`COMPLYDOC_MANAGED_POLICY`, `COMPLYDOC_AUDIT_LOG`)
or passed explicitly to `Gateway(...)`, so an organisation can enforce blocking rules
and keep a tamper-evident JSONL trail of every document read or filtered without
recording any sensitive values or document text.
"""

from __future__ import annotations

import getpass
import json
import os
import socket
import threading
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any

import yaml

from complydoc.ingest.base import sha256_of

if TYPE_CHECKING:
    from complydoc.gateway import GatewayResult

__all__ = ["AuditLog", "ManagedPolicy", "load_managed_policy"]


@dataclass(frozen=True, slots=True)
class ManagedPolicy:
    """Organisation-level blocking rules applied by `Gateway` even when `block=False`."""

    block_on_instruction: bool = False
    block_on_sensitive: bool = False
    block_on_unread: bool = False
    block_labels: tuple[str, ...] = ()

    def block_reason(self, result: GatewayResult) -> str | None:
        if self.block_on_instruction and result.instruction:
            return "managed_policy:instruction"
        if self.block_on_unread and result.verdict == "unread":
            return "managed_policy:unread"
        if self.block_on_sensitive and result.sensitive:
            return f"managed_policy:sensitive({','.join(result.sensitive)})"
        if self.block_labels:
            wanted = {label.lower() for label in self.block_labels}
            hit = sorted(label for label in result.identifiers if label.lower() in wanted)
            if hit:
                return f"managed_policy:label({','.join(hit)})"
        return None


def load_managed_policy(path: str | os.PathLike[str] | None = None) -> ManagedPolicy | None:
    raw_path = path if path is not None else os.environ.get("COMPLYDOC_MANAGED_POLICY")
    if not raw_path:
        return None
    target = Path(raw_path).expanduser()
    data = yaml.safe_load(target.read_text(encoding="utf-8")) or {}
    if not isinstance(data, dict):
        raise ValueError(f"managed policy in {target} must be a YAML mapping")
    labels = data.get("block_labels") or ()
    if isinstance(labels, str):
        labels = (labels,)
    return ManagedPolicy(
        block_on_instruction=bool(data.get("block_on_instruction", False)),
        block_on_sensitive=bool(data.get("block_on_sensitive", False)),
        block_on_unread=bool(data.get("block_on_unread", False)),
        block_labels=tuple(str(item) for item in labels),
    )


class AuditLog:
    """Append-only JSONL trail of Gateway reads/filters without any PII or document text."""

    def __init__(self, path: str | os.PathLike[str] | None) -> None:
        self.path: Path | None = Path(path).expanduser() if path else None
        self._lock = threading.Lock()

    def record(
        self,
        *,
        action: str,
        result: GatewayResult,
        engine: str | None,
        blocked: bool,
        block_reason: str | None = None,
    ) -> None:
        if self.path is None:
            return
        source_sha: str | None = None
        if result.source:
            src_path = Path(result.source)
            if src_path.is_file():
                source_sha = sha256_of(src_path)
        entry: dict[str, Any] = {
            "timestamp": datetime.now(UTC).isoformat(),
            "user": getpass.getuser(),
            "host": socket.gethostname(),
            "action": action,
            "source": result.source,
            "source_sha256": source_sha,
            "verdict": result.verdict,
            "blocked": blocked,
            "block_reason": block_reason,
            "masked": result.masked,
            "removed": result.removed,
            "instruction": result.instruction,
            "identifiers": dict(result.identifiers),
            "sensitive": list(result.sensitive),
            "engine": engine or "complydoc",
        }
        line = json.dumps(entry, sort_keys=True) + "\n"
        with self._lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.open("a", encoding="utf-8") as handle:
                handle.write(line)
            if os.name == "posix":
                os.chmod(self.path, 0o600)
