import os
import logging
from send2trash import send2trash

def setup_logging(log_file="app.log"):
    logging.basicConfig(
        filename=log_file,
        level=logging.INFO,
        format='%(asctime)s - %(levelname)s - %(message)s'
    )

import shutil

def safe_delete(filepath: str, action: str = "recycle", quarantine_dir: str = "") -> bool:
    """Move file to recycle bin or a quarantine folder."""
    try:
        filepath = os.path.normpath(filepath)
        if not os.path.exists(filepath):
            return True
            
        if action == "move" and quarantine_dir:
            os.makedirs(quarantine_dir, exist_ok=True)
            basename = os.path.basename(filepath)
            dest = os.path.join(quarantine_dir, basename)
            
            # Handle filename collisions
            if os.path.exists(dest):
                import time
                name, ext = os.path.splitext(basename)
                dest = os.path.join(quarantine_dir, f"{name}_{int(time.time())}{ext}")
                
            shutil.move(filepath, dest)
            logging.info(f"Moved to quarantine: {filepath} -> {dest}")
        else:
            send2trash(filepath)
            logging.info(f"Deleted to recycle bin: {filepath}")
        return True
    except Exception as e:
        logging.error(f"Failed to process {filepath}: {e}")
        return False

def format_size(size_bytes: int) -> str:
    """Convert bytes to human readable format."""
    if size_bytes == 0: return "0B"
    size_name = ("B", "KB", "MB", "GB", "TB")
    import math
    i = int(math.floor(math.log(size_bytes, 1024)))
    p = math.pow(1024, i)
    s = round(size_bytes / p, 2)
    return f"{s} {size_name[i]}"

def format_duration(ms: int) -> str:
    """Convert milliseconds to a readable duration string."""
    if ms < 1000:
        return f"{ms} ms"
    return f"{ms / 1000:.1f} s"
