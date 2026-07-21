import os
import hashlib
import sqlite3
from typing import Dict, List, Set, Tuple

# System / hidden files that should never be processed
_SKIP_FILES = {".nomedia", ".ds_store", "thumbs.db", "desktop.ini"}


class DuplicateEngine:
    def __init__(self, callback=None, progress_callback=None):
        self.callback = callback
        self.progress_callback = progress_callback
        self.db_path = "cache.sqlite"
        self._cancel_flag = False
        self._init_db()

    def cancel(self):
        self._cancel_flag = True

    def reset_cancel(self):
        """Call this before starting a new scan to clear any previous cancel state."""
        self._cancel_flag = False

    def clear_cache(self):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute('DELETE FROM file_cache')
            conn.commit()

    def _init_db(self):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute('''
                CREATE TABLE IF NOT EXISTS file_cache (
                    filepath TEXT PRIMARY KEY,
                    mtime REAL,
                    size INTEGER,
                    exact_hash TEXT,
                    visual_hash TEXT
                )
            ''')
            cursor = conn.cursor()
            cursor.execute("PRAGMA table_info(file_cache)")
            columns = [col[1] for col in cursor.fetchall()]
            
            if 'ahash' not in columns:
                conn.execute('ALTER TABLE file_cache ADD COLUMN ahash TEXT')
                conn.execute('UPDATE file_cache SET ahash = visual_hash WHERE visual_hash IS NOT NULL')
            if 'dhash' not in columns:
                conn.execute('ALTER TABLE file_cache ADD COLUMN dhash TEXT')
            if 'phash' not in columns:
                conn.execute('ALTER TABLE file_cache ADD COLUMN phash TEXT')
            if 'strict_phash' not in columns:
                conn.execute('ALTER TABLE file_cache ADD COLUMN strict_phash TEXT')
            conn.commit()

    def _log(self, message: str):
        if self.callback:
            self.callback(message)

    def get_file_hash(self, filepath: str, block_size: int = 65536, conn: sqlite3.Connection = None) -> str:
        """Compute SHA-256 hash of a file."""
        try:
            stat = os.stat(filepath)
            mtime = stat.st_mtime
            size = stat.st_size
        except OSError:
            return ""

        if conn:
            cursor = conn.cursor()
            cursor.execute("SELECT mtime, size, exact_hash, visual_hash FROM file_cache WHERE filepath = ?", (filepath,))
            row = cursor.fetchone()
            if row and row[0] == mtime and row[1] == size and row[2]:
                return row[2]

        sha256 = hashlib.sha256()
        try:
            with open(filepath, 'rb') as f:
                for block in iter(lambda: f.read(block_size), b''):
                    sha256.update(block)
            computed_hash = sha256.hexdigest()
            
            if conn:
                visual_hash = row[3] if (row and row[0] == mtime and row[1] == size) else None
                conn.execute("INSERT OR REPLACE INTO file_cache (filepath, mtime, size, exact_hash, visual_hash) VALUES (?, ?, ?, ?, ?)",
                             (filepath, mtime, size, computed_hash, visual_hash))
                conn.commit()
                
            return computed_hash
        except (PermissionError, OSError):
            return ""

    def get_visual_hash(self, filepath: str, algo: str = "ahash", conn: sqlite3.Connection = None) -> str:
        """Compute perceptual hash for images using Pillow and imagehash."""
        try:
            stat = os.stat(filepath)
            mtime = stat.st_mtime
            size = stat.st_size
        except OSError:
            return ""

        if conn:
            cursor = conn.cursor()
            cursor.execute(f"SELECT mtime, size, {algo} FROM file_cache WHERE filepath = ?", (filepath,))
            row = cursor.fetchone()
            if row and row[0] == mtime and row[1] == size and row[2]:
                return row[2]

        try:
            from PIL import Image
            import imagehash
            with Image.open(filepath) as img:
                if algo == "phash":
                    computed_hash = str(imagehash.phash(img))
                elif algo == "strict_phash":
                    computed_hash = str(imagehash.phash(img, hash_size=16))
                elif algo == "dhash":
                    computed_hash = str(imagehash.dhash(img))
                else:
                    computed_hash = str(imagehash.average_hash(img))
                
            if conn:
                cursor = conn.cursor()
                cursor.execute(f"UPDATE file_cache SET mtime = ?, size = ?, {algo} = ? WHERE filepath = ?", (mtime, size, computed_hash, filepath))
                if cursor.rowcount == 0:
                    cursor.execute(f"INSERT INTO file_cache (filepath, mtime, size, {algo}) VALUES (?, ?, ?, ?)", (filepath, mtime, size, computed_hash))
                conn.commit()
                
            return computed_hash
        except Exception:
            return ""

    def scan_folders(self, paths: List[str], ignore_list: List[str] = None, scan_mode: str = "exact", allowed_extensions: List[str] = None) -> Dict[str, List[str]]:
        """Scan folders and group files by initial heuristic based on scan_mode."""
        group_map = {}
        if not ignore_list:
            ignore_list = []
        ignore_list = [i.lower() for i in ignore_list]
        if allowed_extensions:
            allowed_extensions = [e.lower() for e in allowed_extensions]


        for path in paths:
            if not os.path.exists(path):
                continue
            
            for root, dirs, files in os.walk(path):
                if self._cancel_flag: return {}
                # Filter ignored directories
                dirs[:] = [d for d in dirs if d.lower() not in ignore_list]
                
                for file in files:
                    # Skip system / hidden files
                    if file.lower() in _SKIP_FILES or file.startswith('.'):
                        continue

                    if allowed_extensions:
                        ext = os.path.splitext(file)[1].lower()
                        if ext not in allowed_extensions:
                            continue
                            
                    full_path = os.path.join(root, file)
                    try:
                        if scan_mode == "exact":
                            key = str(os.path.getsize(full_path))
                        elif scan_mode == "filename":
                            name, ext = os.path.splitext(file)
                            name = name.lower()
                            import re
                            name = re.sub(r'(\s*-\s*copy|\s*\(\d+\)|_copy|\s+copy)+\s*$', '', name)
                            key = name + ext.lower()
                        elif scan_mode.startswith("visual_"):
                            ext = os.path.splitext(file)[1].lower()
                            if ext in ['.png', '.jpg', '.jpeg', '.bmp', '.gif', '.webp']:
                                key = "images"
                            else:
                                continue
                                
                        if key not in group_map:
                            group_map[key] = []
                        group_map[key].append(full_path)
                    except (PermissionError, OSError):
                        continue
        return group_map

    def clean_empty_folders(self, path: str) -> List[str]:
        """Recursively scan bottom-up and remove empty directories."""
        removed_folders = []
        if not os.path.exists(path):
            return removed_folders
            
        for root, dirs, files in os.walk(path, topdown=False):
            if self._cancel_flag: return removed_folders
            for d in dirs:
                dir_path = os.path.join(root, d)
                try:
                    if not os.listdir(dir_path):
                        os.rmdir(dir_path)
                        removed_folders.append(dir_path)
                        self._log(f"Removed empty folder: {dir_path}")
                except (PermissionError, OSError):
                    pass
        return removed_folders

    def find_duplicates(self, group_map: Dict[str, List[str]], scan_mode: str = "exact") -> List[List[str]]:
        """Find actual duplicates based on the scan mode."""
        duplicates = []
        total_files = sum(len(paths) for paths in group_map.values() if len(paths) >= 2)
        processed = 0

        conn = sqlite3.connect(self.db_path)
        try:
            for key, paths in group_map.items():
                if self._cancel_flag: return []
                if len(paths) < 2:
                    continue
                    
                if scan_mode == "filename":
                    # Already grouped by filename
                    processed += len(paths)
                    if self.progress_callback:
                        self.progress_callback(processed, total_files, "Grouping by filename...")
                    duplicates.append(paths)
                    continue
                
                # Group by hash
                hash_map = {}
                for path in paths:
                    if scan_mode.startswith("visual_"):
                        algo = scan_mode.split("_", 1)[1]
                        file_hash = self.get_visual_hash(path, algo, conn)
                    else:
                        file_hash = self.get_file_hash(path, conn=conn)
                        
                    processed += 1
                    if self.progress_callback:
                        self.progress_callback(processed, total_files, "Hashing files...")
                    if not file_hash:
                        continue
                    if file_hash not in hash_map:
                        hash_map[file_hash] = []
                    hash_map[file_hash].append(path)
                
                for file_hash, path_list in hash_map.items():
                    if len(path_list) > 1:
                        duplicates.append(path_list)
        finally:
            conn.close()
            
        return duplicates

    def source_sync_scan(self, source_path: str, dest_paths: List[str], ignore_list: List[str] = None, scan_mode: str = "exact", allowed_extensions: List[str] = None) -> List[Tuple[str, str]]:
        """Find duplicates of source files in destination folders."""
        source_map = {}
        duplicates_in_dest = []
        
        conn = sqlite3.connect(self.db_path)
        try:
            # ── Phase 1: collect + hash source files ──────────────────────
            source_group_map = self.scan_folders([source_path], ignore_list, scan_mode, allowed_extensions)
            if self._cancel_flag: return []

            total_source = sum(len(paths) for paths in source_group_map.values())

            # ── Phase 2: collect dest files (pre-scan for total count) ─────
            dest_group_map = self.scan_folders(dest_paths, ignore_list, scan_mode, allowed_extensions)
            if self._cancel_flag: return []

            total_dest = 0
            for key, paths in dest_group_map.items():
                if scan_mode == "exact" and key not in source_group_map:
                    continue
                total_dest += len(paths)

            # Grand total used for the unified progress bar
            grand_total = max(total_source + total_dest, 1)
            processed = 0

            # ── Hash source files ─────────────────────────────────────────
            for key, paths in source_group_map.items():
                if self._cancel_flag: return []
                for path in paths:
                    if scan_mode == "filename":
                        name, ext = os.path.splitext(os.path.basename(path))
                        name = name.lower()
                        import re
                        name = re.sub(r'(\s*-\s*copy|\s*\(\d+\)|_copy|\s+copy)+\s*$', '', name)
                        file_hash = name + ext.lower()
                    elif scan_mode.startswith("visual_"):
                        algo = scan_mode.split("_", 1)[1]
                        file_hash = self.get_visual_hash(path, algo, conn)
                    else:
                        file_hash = self.get_file_hash(path, conn=conn)

                    processed += 1
                    if self.progress_callback:
                        self.progress_callback(processed, grand_total, "Hashing Source...")
                    if file_hash:
                        source_map[file_hash] = path

            # ── Compare destination files against source map ───────────────
            for key, paths in dest_group_map.items():
                if self._cancel_flag: return []
                if scan_mode == "exact" and key not in source_group_map:
                    continue

                for path in paths:
                    # Skip if path is inside the source folder itself
                    if path.startswith(os.path.abspath(source_path)):
                        continue

                    if scan_mode == "filename":
                        name, ext = os.path.splitext(os.path.basename(path))
                        name = name.lower()
                        import re
                        name = re.sub(r'(\s*-\s*copy|\s*\(\d+\)|_copy|\s+copy)+\s*$', '', name)
                        file_hash = name + ext.lower()
                    elif scan_mode.startswith("visual_"):
                        algo = scan_mode.split("_", 1)[1]
                        file_hash = self.get_visual_hash(path, algo, conn)
                    else:
                        file_hash = self.get_file_hash(path, conn=conn)

                    processed += 1
                    if self.progress_callback:
                        self.progress_callback(processed, grand_total, "Checking Destinations...")
                    if file_hash and file_hash in source_map:
                        duplicates_in_dest.append((source_map[file_hash], path))
        finally:
            conn.close()

        return duplicates_in_dest
