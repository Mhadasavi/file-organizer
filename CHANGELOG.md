# Changelog

All notable changes to **Smart File & Photo Cleaner** are documented here.

This project adheres to [Semantic Versioning](https://semver.org/) and the
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) format.

---

## [Unreleased]

> Changes staged for the next release.

---

## [1.3.0] — 2026-05-17

### Added
- Four perceptual hashing algorithms: **aHash**, **dHash**, **pHash**, **Strict-pHash (16-bit)**
- Per-algorithm SQLite cache columns (`ahash`, `dhash`, `phash`, `strict_phash`) with automatic schema migration
- Scan **cancellation** — stop any running scan at any time via the Cancel button
- **Clear Cache** button to wipe stale hash data from the database
- **Quarantine mode** — move duplicates to a user-defined folder instead of the Recycle Bin
- **Bulk Smart Cleanup** for both Compare and Single-Folder modes:
  - Keep Newest / Keep Oldest / Keep Largest / Keep Shortest-Named
- **Empty Folder Sweep** — recursively delete empty directories
- File-type filter: All Files / Images Only / Videos Only / Documents Only
- Persistent user configuration via `config.json` (remembered on restart)
- Export scan results to **CSV**
- Hover-to-zoom image thumbnail preview in results cards

### Changed
- Migrated GUI from Tkinter → **PySide6** for a modern, dark-mode interface
- `DuplicateEngine` now uses a shared SQLite connection per scan to reduce overhead
- Progress bar footer shows real-time file counts and current operation label

### Fixed
- Filename-match mode now correctly strips `(1)`, `- Copy`, `_copy`, ` copy` suffixes
- Engine correctly skips source-folder files when scanning destination in Compare mode

---

## [1.0.0] — 2026-05-10

### Added
- Initial release with Tkinter UI
- Exact-match (SHA-256) duplicate detection
- Source-Sync (Compare Two Folders) mode
- Basic Recycle Bin deletion via `send2trash`
