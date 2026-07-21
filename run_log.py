"""
run_log.py
----------
Thread-safe, newline-delimited JSON operation history log.
Mirrors Java's LogWriter (singleton, synchronized append) and LogReader (regex parse → table rows).

Log file: run_log.json  (placed next to config.json in the project root)

Each line is one independent JSON object:
{
  "source":        "D:/Photos/Backup",
  "dest":          "D:/Photos/Organized",
  "mode":          "By Month & Year",
  "action":        "Move",
  "files_moved":   206,
  "files_skipped": 12,
  "files_error":   0,
  "size_mb":       731.7,
  "duration_ms":   4820,
  "datetime":      "2026-05-17 12:04:27"
}
"""

import json
import os
import threading
from typing import List


class RunLog:
    """
    Singleton-style operation log.  Safe to call from any thread.
    """

    LOG_FILE = "run_log.json"

    def __init__(self, log_path: str = None):
        self._path = log_path or os.path.join(
            os.path.dirname(os.path.abspath(__file__)), self.LOG_FILE
        )
        self._lock = threading.Lock()
        self._ensure_file()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def append(self, entry: dict) -> None:
        """Append one entry to the log (thread-safe)."""
        with self._lock:
            try:
                with open(self._path, "a", encoding="utf-8") as fh:
                    fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
            except OSError as e:
                print(f"[RunLog] Failed to write log: {e}")

    def read_all(self) -> List[dict]:
        """
        Return all entries as a list of dicts, newest-first.
        Corrupt / unparseable lines are silently skipped.
        """
        entries: List[dict] = []
        with self._lock:
            try:
                with open(self._path, "r", encoding="utf-8") as fh:
                    for line in fh:
                        line = line.strip()
                        if not line:
                            continue
                        try:
                            entries.append(json.loads(line))
                        except json.JSONDecodeError:
                            pass  # skip malformed lines
            except OSError:
                pass  # file missing or unreadable

        entries.reverse()  # newest first
        return entries

    def clear(self) -> None:
        """Wipe all log entries."""
        with self._lock:
            try:
                open(self._path, "w", encoding="utf-8").close()
            except OSError as e:
                print(f"[RunLog] Failed to clear log: {e}")

    @property
    def path(self) -> str:
        return self._path

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    def _ensure_file(self):
        """Create the log file if it doesn't exist yet."""
        try:
            if not os.path.exists(self._path):
                open(self._path, "w", encoding="utf-8").close()
        except OSError:
            pass
