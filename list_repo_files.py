# ============================================================
# EQPatcher Repo File Lister
# Version: 1.1.0
# Date: 2025-10-17
# Author: [Redacted]
# Description:
#   Scans the local EQPatcher/ROF directory, prints a YAML-style
#   file list, writes eqpatcher.yml automatically, and logs results.
# ============================================================

import os
import yaml
from pathlib import Path
from datetime import datetime

REPO_DIR = Path(__file__).parent / "EQPatcher" / "ROF"
OUTPUT_YML = Path(__file__).parent / "eqpatcher.yml"
LOG_FILE = Path(__file__).parent / "list_repo_files.log"

BASE_URL = "https://raw.githubusercontent.com/aonpatchstuff/EQPatcher/main/ROF/"

def log(msg):
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(f"[{timestamp}] {msg}\n")
    print(msg)

def main():
    log("== Starting file scan for EQPatcher/ROF ==")
    if not REPO_DIR.exists():
        log(f"❌ Folder not found: {REPO_DIR}")
        return

    file_list = []

    for root, _, files in os.walk(REPO_DIR):
        for file in files:
            file_path = Path(root) / file
            rel_path = file_path.relative_to(REPO_DIR)
            rel_str = str(rel_path).replace("\\", "/")
            file_list.append(rel_str)

    log(f"Found {len(file_list)} files.")
    if not file_list:
        log("⚠️ No files found to add.")
        return

    # Build YAML structure
    manifest = {
        "version": 4,
        "base_url": BASE_URL,
        "files": file_list
    }

    # Write YAML file
    with open(OUTPUT_YML, "w", encoding="utf-8") as f:
        yaml.dump(manifest, f, sort_keys=False)
    log(f"✅ Manifest written to: {OUTPUT_YML}")

    # Print YAML snippet to console
    print("\nYAML snippet preview:\n")
    for fpath in file_list:
        print(f"  - {fpath}")

    log("== File scan complete ==")

if __name__ == "__main__":
    main()
