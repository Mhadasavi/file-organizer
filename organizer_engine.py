"""
organizer_engine.py
-------------------
Core file-organization engine.  Mirrors the logic of Java's FileProcessor.java.

Supported modes
  "by_year"       → dest/<YYYY>/filename
  "by_month_year" → dest/<YYYY>/<MonthName>/filename
  "by_extension"  → dest/<ext>/filename   (e.g. "jpg", "mp4")
                    dest/no_extension/filename  (files without extension)

Action
  "move" → os.rename() first (atomic, same-filesystem); falls back to shutil.move()
  "copy" → shutil.copy2() (preserves metadata)

Date source (date-based modes only)
  "modified"  → os.path.getmtime()  — file system last-modified date (default)
  "filename"  → parse date embedded in filename (e.g. IMG_20171007_WA0004)
                falls back to "modified" if no date pattern is found in the name

Progress / messaging
  progress_callback(current: int, total: int, msg: str) – overall progress
  message_callback(msg: str)                             – per-file status line

Cancel
  Call engine.cancel() from any thread; current file finishes, then stops.
"""

import os
import re
import shutil
import calendar
from datetime import datetime
from typing import Callable, Optional


# Files that are always skipped (system/hidden artefacts)
_SKIP_FILES = {".nomedia", ".ds_store", "thumbs.db", "desktop.ini"}

# ---------------------------------------------------------------------------
# Filename date extraction
# ---------------------------------------------------------------------------

# Patterns tried in priority order.  Each must capture exactly three groups:
# (year, month, day) as plain digit strings.
_DATE_PATTERNS = [
    # Android camera / WhatsApp: IMG_20171007_... VID_20190814_... PANO_... BURST_...
    r'(?:IMG|VID|PANO|BURST|MVIMG|MVVID)_(\d{4})(\d{2})(\d{2})',
    # Android screenshots: Screenshot_20211225-143000
    r'Screenshot_(\d{4})(\d{2})(\d{2})',
    # Generic ISO with separators: 2023-04-15 or 2023_04_15
    r'(\d{4})[-_](\d{2})[-_](\d{2})',
    # Compact datetime block: 20180302_120045 — capture date part only
    r'(\d{4})(\d{2})(\d{2})_\d{6}',
    # Bare 8-digit date anywhere in name: 20160101
    r'(\d{4})(\d{2})(\d{2})',
]

_CURRENT_YEAR = datetime.now().year


def _extract_date_from_filename(filename: str) -> Optional[datetime]:
    """
    Try to parse a capture date from *filename* using common phone-camera
    naming conventions.

    Returns a ``datetime`` on success, or ``None`` if no valid date is found.
    """
    stem = os.path.splitext(filename)[0]   # strip extension before matching

    for pattern in _DATE_PATTERNS:
        m = re.search(pattern, stem)
        if not m:
            continue
        y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
        # Sanity-check the extracted values
        if not (1970 <= y <= _CURRENT_YEAR + 1 and 1 <= mo <= 12 and 1 <= d <= 31):
            continue
        try:
            return datetime(y, mo, d)
        except ValueError:
            continue   # e.g. Feb 30 — invalid calendar date

    return None


class OrganizerEngine:

    def __init__(self):
        self._cancel_flag: bool = False
        self.progress_callback: Optional[Callable[[int, int, str], None]] = None
        self.message_callback:  Optional[Callable[[str], None]] = None

    # ------------------------------------------------------------------
    # Public control API
    # ------------------------------------------------------------------

    def cancel(self):
        self._cancel_flag = True

    def reset_cancel(self):
        self._cancel_flag = False

    # ------------------------------------------------------------------
    # Main entry point
    # ------------------------------------------------------------------

    def organize(
        self,
        source: str,
        dest: str,
        mode: str,          # "by_year" | "by_month_year" | "by_extension"
        action: str,        # "move" | "copy"
        date_source: str = "modified",   # "modified" | "filename"
    ) -> dict:
        """
        Organize files from *source* into *dest*.

        Returns a summary dict:
          {"moved": int, "skipped": int, "errors": int, "size_mb": float}
        """
        source = os.path.normpath(source)
        dest   = os.path.normpath(dest)

        result = {"moved": 0, "skipped": 0, "errors": 0, "size_mb": 0.0}

        if not os.path.isdir(source):
            self._msg(f"ERROR: Source folder does not exist: {source}")
            return result

        # ── Step 1: pre-count total files for accurate progress bar ────
        total = self._count_files(source)
        processed = 0

        self._progress(0, total, "Starting…")

        # ── Step 2: walk and process ───────────────────────────────────
        for root, dirs, files in os.walk(source):
            # Skip hidden directories (e.g. .git, .Trash)
            dirs[:] = [d for d in dirs if not d.startswith('.')]

            for filename in files:
                if self._cancel_flag:
                    self._msg("⚠ Operation cancelled by user.")
                    return result

                # Skip system/hidden files
                if filename.lower() in _SKIP_FILES or filename.startswith('.'):
                    processed += 1
                    self._progress(processed, total, "Scanning…")
                    continue

                src_path = os.path.join(root, filename)

                try:
                    self._last_date_tag = ""   # reset before each file
                    target_dir = self._resolve_target_dir(
                        src_path, filename, dest, mode, date_source
                    )
                    os.makedirs(target_dir, exist_ok=True)

                    target_path = os.path.join(target_dir, filename)

                    # Skip if target already exists (non-destructive)
                    if os.path.exists(target_path):
                        self._msg(f"Skipped (exists): {target_path}")
                        result["skipped"] += 1
                    else:
                        file_size_mb = os.path.getsize(src_path) / 1_048_576

                        if action == "move":
                            self._move_file(src_path, target_path)
                        else:
                            shutil.copy2(src_path, target_path)

                        result["moved"]   += 1
                        result["size_mb"] += file_size_mb
                        self._msg(
                            f"{'Moved' if action == 'move' else 'Copied'}: "
                            f"{filename}  →  {target_path}  "
                            f"({file_size_mb:.2f} MB)"
                            f"{self._last_date_tag}"
                        )

                except PermissionError as e:
                    result["errors"] += 1
                    self._msg(f"Error (permission denied): {src_path} — {e}")
                except OSError as e:
                    result["errors"] += 1
                    self._msg(f"Error: {src_path} — {e}")

                processed += 1
                self._progress(processed, total, "Organizing…")

        result["size_mb"] = round(result["size_mb"], 2)
        self._progress(total, total, "Done.")
        self._msg(
            f"✔ Complete — Moved: {result['moved']}  "
            f"Skipped: {result['skipped']}  "
            f"Errors: {result['errors']}  "
            f"Size: {result['size_mb']:.1f} MB"
        )
        return result

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _resolve_target_dir(
        self,
        filepath: str,
        filename: str,
        dest: str,
        mode: str,
        date_source: str,
    ) -> str:
        """Return the absolute target directory for *filepath* based on *mode*."""

        if mode == "by_extension":
            _, ext = os.path.splitext(filename)
            subfolder = ext.lstrip('.').lower() if ext else "no_extension"
            return os.path.join(dest, subfolder)

        # ── Date resolution ────────────────────────────────────────────
        dt: Optional[datetime] = None
        date_tag = ""   # appended to the live-feed message

        if date_source == "filename":
            dt = _extract_date_from_filename(filename)
            if dt is not None:
                date_tag = f"  [date from filename: {dt.strftime('%Y-%m-%d')}]"
            else:
                # Fallback: notify via message then use file mtime
                self._msg(f"  ↳ No date pattern in filename, using file date: {filename}")
                dt = datetime.fromtimestamp(os.path.getmtime(filepath))
                date_tag = f"  [date from file: {dt.strftime('%Y-%m-%d')}]"
        else:
            dt = datetime.fromtimestamp(os.path.getmtime(filepath))
            date_tag = ""

        # Store tag so the caller (organize) can append it — we pass it back
        # via a tiny instance attribute so we don't need to change the public
        # message format in organize() itself.
        self._last_date_tag = date_tag

        year = str(dt.year)

        if mode == "by_year":
            return os.path.join(dest, year)

        if mode == "by_month_year":
            month = calendar.month_name[dt.month]   # e.g. "October"
            return os.path.join(dest, year, month)

        # Fallback — flat
        return dest

    @staticmethod
    def _move_file(src: str, dst: str):
        """
        Attempt an atomic rename first (works when src and dst are on the same
        filesystem).  Falls back to shutil.move() for cross-device moves.
        """
        try:
            os.rename(src, dst)
        except OSError:
            shutil.move(src, dst)

    @staticmethod
    def _count_files(source: str) -> int:
        """Quick pre-scan to count regular files (used for progress denominator)."""
        count = 0
        for _, _, files in os.walk(source):
            count += len(files)
        return max(count, 1)   # avoid division-by-zero

    def _progress(self, current: int, total: int, msg: str):
        if self.progress_callback:
            self.progress_callback(current, total, msg)

    def _msg(self, text: str):
        if self.message_callback:
            self.message_callback(text)
