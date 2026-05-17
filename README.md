# 🧹 Smart File & Photo Cleaner

> A fast, privacy-first desktop utility for finding and removing duplicate files — with perceptual image hashing, smart bulk-cleanup rules, and a modern dark UI.

---

## Table of Contents

- [Features](#features)
- [Screenshots](#screenshots)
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
| **Persistent Config** | Folder paths, scan mode, and cleanup action are remembered across sessions |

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

---

## Installation

### 1. Clone the repository

```bash
git clone https://github.com/your-username/DuplicateManagerApp.git
cd DuplicateManagerApp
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

### Mode: Compare Two Folders

1. Click **Select Master Folder** — this is your *safe* reference folder (e.g., a backup drive).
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

### Cleanup Actions (Sidebar)

| Action | Behaviour |
|---|---|
| **Recycle Bin** | Files are sent to the OS Recycle Bin (recoverable) |
| **Move to Quarantine** | Files are moved to a folder you designate (no permanent deletion) |

### Scan Modes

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
DuplicateManagerApp/
├── main.py          # UI layer — PySide6 window, pages, and worker threads
├── engine.py        # Core logic — scanning, hashing, duplicate detection
├── utils.py         # Helpers — safe_delete, format_size, logging setup
├── requirements.txt # Python dependencies
├── README.md        # This file
├── CHANGELOG.md     # Version history
│
│   ── Generated at runtime (git-ignored) ──
├── config.json      # User preferences (folder paths, scan settings)
├── cache.sqlite     # SHA-256 / perceptual hash cache
└── app.log          # Application log
```

---

## Configuration

`config.json` is created automatically on first run and updated on exit. It stores:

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
  "cleanup_action_index": 0
}
```

> **Note:** `config.json` is listed in `.gitignore` because it contains machine-specific folder paths. Do not commit it.

---

## How It Works

### Hash Cache (`cache.sqlite`)

The engine stores computed hashes in a local SQLite database keyed by `(filepath, mtime, size)`. On subsequent scans, unchanged files are served from the cache instantly — avoiding expensive re-computation.

The cache stores five hash columns per file:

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
