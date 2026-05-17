# 🗂️ Smart File Manager

> A fast, privacy-first desktop utility for **organizing**, **deduplicating**, and **cleaning** your files — with perceptual image hashing, smart bulk-cleanup rules, file organization by date or type, and a modern dark UI.

---

## Table of Contents

- [Features](#features)
- [Requirements](#requirements)
- [Installation](#installation)
- [Usage](#usage)
- [Project Structure](#project-structure)
- [Configuration](#configuration)
- [How It Works](#how-it-works)
- [Contributing](#contributing)
- [License](#license)

---

## Features

### 🧹 Duplicate Cleaner

| Feature | Details |
|---|---|
| **Compare Two Folders** | Find files in a *target* folder that are exact duplicates of files in a *master* folder |
| **Clean Single Folder** | Find and remove duplicates within one directory |
| **Clean Empty Folders** | Recursively sweep abandoned, empty directories |
| **Perceptual Hashing** | 4 algorithms — aHash (fast), dHash (accurate), pHash (high accuracy), Strict-pHash (screenshots) |
| **Smart Bulk Cleanup** | Keep Newest / Oldest / Largest / Shortest-named — one-click rules |
| **Safe Deletion** | Recycle Bin or Move to Quarantine — nothing is permanently deleted by default |
| **Hash Cache** | SQLite-backed cache avoids re-hashing unchanged files — huge speed-up on rescan |
| **Scan Cancellation** | Cancel any running scan at any time |
| **Export to CSV** | Export any result set for audit trails |

### 🗂️ File Organizer *(New)*

| Feature | Details |
|---|---|
| **Organize by Year** | Moves files into `dest/2024/filename` subfolders based on last-modified date |
| **Organize by Month & Year** | Moves files into `dest/2024/November/filename` hierarchies |
| **Organize by Extension** | Moves files into `dest/jpg/`, `dest/mp4/`, `dest/pdf/` type folders |
| **Live Feed** | Scrollable per-file message log shows each move/skip/error in real time |
| **Live Feed Themes** | Toggle between Mono (gray) and Green terminal themes |
| **Run History** | Every organize operation is logged to `run_log.json` and displayed in a table |
| **Skip-if-Exists** | Never overwrites files already present at the destination |
| **Atomic Moves** | Uses `os.rename()` first (atomic, same-filesystem) with `shutil.move()` fallback |
| **Safety Prompt** | Confirmation dialog before any destructive move operation |
| **Cancel Support** | Cancel mid-operation — files processed so far remain intact |

### ⚙️ General

| Feature | Details |
|---|---|
| **Persistent Config** | Folder paths, scan mode, cleanup action, and organizer settings remembered across sessions |
| **System File Skip** | `.nomedia`, `thumbs.db`, `desktop.ini`, and hidden dotfiles are always ignored |
| **Dark UI** | Modern dark theme throughout with consistent styling |

---

## Requirements

- **Python** 3.10+
- **Windows** (uses `shell:RecycleBinFolder`; macOS/Linux support is partial)

### Python Dependencies

```
PySide6       — GUI framework
send2trash    — Cross-platform Recycle Bin support
qtawesome     — Font Awesome icons for Qt
Pillow        — Image loading and manipulation
ImageHash     — Perceptual hashing algorithms (aHash, dHash, pHash)
```

No additional dependencies are needed for the Organizer — it uses Python stdlib only (`os`, `shutil`, `calendar`, `json`, `threading`).

---

## Installation

### 1. Clone the repository

```bash
git clone https://github.com/your-username/file-organizer.git
cd file-organizer
```

### 2. Create & activate a virtual environment

```bash
# Windows
python -m venv .venv
.venv\Scripts\activate

# macOS / Linux
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

---

## Usage

```bash
python main.py
```

---

### Mode: Compare Two Folders

1. Click **Select Master Folder** — your *safe* reference folder (e.g., a backup drive).
2. Click **Select Folder to Clean** — files here that match the master will be flagged.
3. Choose a **Scan Mode** and **File Type** filter.
4. Click **Start Scan**.
5. Review results; delete individually or use **Bulk Action** rules.

### Mode: Clean Single Folder

1. Select the folder to scan.
2. Choose scan mode and file type filter.
3. Click **Start Deep Scan**.
4. Review duplicate groups; keep the file you want and delete the rest.

### Mode: Clean Empty Folders

1. Select a root directory.
2. Click **Sweep Empty Folders** — all recursively empty sub-directories are removed.

### Mode: Organize Files *(New)*

1. Click **Organize Files** in the sidebar.
2. Click **Select Source Folder** — the folder whose files you want to sort.
3. Click **Select Destination Folder** — where the organized subfolders will be created.
4. Choose an **Organize by** mode:

   | Mode | Result |
   |---|---|
   | By Year | `dest/2024/photo.jpg` |
   | By Month & Year | `dest/2024/November/photo.jpg` |
   | By Extension | `dest/jpg/photo.jpg`, `dest/mp4/video.mp4` |

5. Click **Start Organizing**. Confirm the safety prompt.
6. Watch the **Live Feed** for per-file status messages. Use the **Theme** button to switch between Mono and Green log colours.
7. After completion, a summary dialog shows files moved, skipped, and any errors.
8. The **Run History** table on the right records every operation (destination, file count, size, duration, date).

> **Note:** Files that already exist at the target path are **skipped** — running Organize twice on the same folder is safe.

---

### Cleanup Actions (Sidebar — Cleaner modes)

| Action | Behaviour |
|---|---|
| **Recycle Bin** | Files are sent to the OS Recycle Bin (recoverable) |
| **Move to Quarantine** | Files are moved to a folder you designate (no permanent deletion) |

### Scan Modes (Cleaner modes)

| Mode | Best For | Speed |
|---|---|---|
| Exact Match | All file types — byte-for-byte identical | ⚡⚡⚡ Fastest |
| Filename Match | Renamed copies, `(1)`, `- Copy` variants | ⚡⚡⚡ Fastest |
| Visual — aHash | Similar images, quick pass | ⚡⚡ Fast |
| Visual — dHash | Similar images, more accurate | ⚡ Medium |
| Visual — pHash | Near-duplicate images | 🐢 Slower |
| Visual — Strict-pHash | Screenshots and high-precision matches | 🐢 Slowest |

---

## Project Structure

```
file-organizer/
├── main.py              # UI layer — PySide6 window, all pages, and worker threads
├── engine.py            # Duplicate engine — scanning, hashing, duplicate detection
├── organizer_engine.py  # Organizer engine — file-move logic by date / extension
├── run_log.py           # Run history log — thread-safe JSON append + read
├── utils.py             # Helpers — safe_delete, format_size, format_duration, logging
├── requirements.txt     # Python dependencies
├── README.md            # This file
├── CHANGELOG.md         # Version history
│
│   ── Generated at runtime (git-ignored) ──
├── config.json          # User preferences (all folder paths + settings)
├── cache.sqlite         # SHA-256 / perceptual hash cache (duplicate engine)
├── run_log.json         # Organize run history (one JSON entry per operation)
└── app.log              # Application debug log
```

---

## Configuration

`config.json` is created automatically on first run and updated on exit. It stores all user preferences:

```json
{
  "source_path": "",
  "dest_paths": [],
  "deep_clean_paths": [],
  "empty_clean_path": "",
  "last_dir": "",
  "quarantine_dir": "",
  "scan_mode_index": 0,
  "file_type_index": 0,
  "cleanup_action_index": 0,
  "org_source_path": "",
  "org_dest_path": "",
  "org_mode_index": 0
}
```

> **Note:** `config.json` is listed in `.gitignore` because it contains machine-specific folder paths. Do not commit it.

`run_log.json` stores one JSON object per line for every organize operation:

```json
{
  "source": "D:/Photos/Backup",
  "dest": "D:/Photos/Organized",
  "mode": "By Month & Year  (dest/2024/November/file)",
  "action": "Move",
  "files_moved": 206,
  "files_skipped": 12,
  "files_error": 0,
  "size_mb": 731.7,
  "duration_ms": 4820,
  "datetime": "2026-05-17 12:04:27"
}
```

---

## How It Works

### Hash Cache (`cache.sqlite`)

The duplicate engine stores computed hashes in a local SQLite database keyed by `(filepath, mtime, size)`. On subsequent scans, unchanged files are served from the cache instantly — avoiding expensive re-computation.

| Column | Algorithm |
|---|---|
| `exact_hash` | SHA-256 |
| `ahash` | Average Hash |
| `dhash` | Difference Hash |
| `phash` | Perceptual Hash (8-bit) |
| `strict_phash` | Perceptual Hash (16-bit) |

### Source-Sync Algorithm (Compare Two Folders)

1. Build a `hash → path` map for every file in the **master** folder.
2. Hash every file in the **target** folder(s).
3. Any target file whose hash appears in the master map is a duplicate and can be safely removed.

### Organizer Engine (`organizer_engine.py`)

1. **Pre-scan**: counts all files in the source tree once to set an accurate 0–100% progress bar.
2. **Walk**: `os.walk()` traverses the source directory recursively, skipping hidden directories.
3. **Route**: each file's target subdirectory is resolved based on the chosen mode:
   - Date modes read `os.path.getmtime()` → `datetime` → year / month name.
   - Extension mode reads `os.path.splitext()` → lowercased extension (no dot).
4. **Move**: `os.rename()` is attempted first (atomic, same-filesystem). Falls back to `shutil.move()` for cross-device moves.
5. **Skip**: if a file with the same name already exists at the target, it is logged as "Skipped (exists)" and left untouched.
6. **Log**: on completion, a structured entry is appended to `run_log.json` by `RunLog.append()` (thread-safe).

---

## Contributing

Contributions are welcome! Please:

1. Fork the repo and create a feature branch: `git checkout -b feature/my-feature`
2. Commit with clear messages following [Conventional Commits](https://www.conventionalcommits.org/).
3. Open a Pull Request against `main`.

See [CONTRIBUTING.md](CONTRIBUTING.md) for detailed guidelines.

---

## License

This project is licensed under the **MIT License** — see the [LICENSE](LICENSE) file for details.
