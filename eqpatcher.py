# ============================================================
# EQPatcher (Python-based EverQuest Patcher)
# Version: 0.4.3
# Date: 2025-10-17
# Author: [Redacted]
# Description:
#   Standalone EQ client patcher. Deletes files listed in delete.txt
#   (fetched from GitHub), then downloads files listed in eqpatcher.yml.
#   Uses local _cache.json to skip up-to-date files.
#   Always runs Delete Phase before Download Phase.
# Repository:
#   https://github.com/aonpatchstuff/EQPatcher
# ============================================================

import os
import json
import requests
import yaml
from datetime import datetime
from pathlib import Path

# --- SETTINGS ---
SCRIPT_DIR = Path(__file__).parent
CLIENT_DIR = SCRIPT_DIR
LOG_FILE = SCRIPT_DIR / "patcher.log"
CACHE_FILE = SCRIPT_DIR / "_cache.json"

# Remote file URLs (GitHub)
BASE_URL = "https://raw.githubusercontent.com/aonpatchstuff/EQPatcher/main/ROF/"
MANIFEST_URL = "https://raw.githubusercontent.com/aonpatchstuff/EQPatcher/main/eqpatcher.yml"
DELETE_URL   = "https://raw.githubusercontent.com/aonpatchstuff/EQPatcher/main/delete.txt"

# --- LOGGING ---
def log(msg):
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(f"[{timestamp}] {msg}\n")
    print(msg)

def log_banner(title):
    line = "=" * 60
    log(f"\n{line}\n{title}\n{line}")

# --- CACHE HANDLING ---
def load_cache():
    if CACHE_FILE.exists():
        try:
            with open(CACHE_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}
    return {}

def save_cache(cache):
    with open(CACHE_FILE, "w", encoding="utf-8") as f:
        json.dump(cache, f, indent=2)

# --- FETCH HELPERS ---
def fetch_text(url):
    try:
        response = requests.get(url, timeout=15)
        response.raise_for_status()
        return response.text.strip()
    except Exception as e:
        log(f"Error fetching {url}: {e}")
        return ""

def fetch_yaml(url):
    try:
        response = requests.get(url, timeout=15)
        response.raise_for_status()
        return yaml.safe_load(response.text)
    except Exception as e:
        log(f"Error loading manifest {url}: {e}")
        return None

# --- DELETE PHASE ---
def delete_files(delete_list):
    if not delete_list:
        log("No files to delete.")
        return
    log_banner("DELETE PHASE")
    for f in delete_list:
        path = CLIENT_DIR / f
        if path.exists():
            try:
                os.remove(path)
                log(f"Deleted: {f}")
            except Exception as e:
                log(f"Failed to delete {f}: {e}")
        else:
            log(f"Not found: {f}")

# --- DOWNLOAD PHASE (with cache) ---
def download_files(file_list, base_url):
    if not file_list:
        log("No files to download.")
        return

    log_banner("DOWNLOAD PHASE")
    cache = load_cache()
    session = requests.Session()
    updated_count = 0
    skipped_count = 0

    for f in file_list:
        url = base_url + f.replace("\\", "/")
        dest = CLIENT_DIR / f
        dest.parent.mkdir(parents=True, exist_ok=True)

        local_time = cache.get(f)

        # Skip if up-to-date
        if dest.exists():
            current_mtime = int(dest.stat().st_mtime)
            if local_time == current_mtime:
                log(f"OK (cached): {f}")
                skipped_count += 1
                continue

        # Download if new or changed
        try:
            r = session.get(url, timeout=30)
            r.raise_for_status()
            with open(dest, "wb") as out:
                out.write(r.content)
            mtime = int(datetime.now().timestamp())
            os.utime(dest, (mtime, mtime))
            cache[f] = mtime
            updated_count += 1
            log(f"Downloaded: {f}")
        except Exception as e:
            log(f"Failed to download {f}: {e}")

    save_cache(cache)
    log(f"== Summary: {updated_count} updated, {skipped_count} skipped ==")

# --- MAIN ---
def main():
    log_banner("EQ PATCHER v0.4.3 STARTING")

    # --- PHASE 1: DELETE ---
    log("Fetching delete.txt ...")
    delete_txt = fetch_text(DELETE_URL)
    delete_list = delete_txt.splitlines() if delete_txt else []
    delete_files(delete_list)

    # --- PHASE 2: DOWNLOAD ---
    log("Fetching eqpatcher.yml ...")
    manifest = fetch_yaml(MANIFEST_URL)
    if manifest and "files" in manifest:
        download_files(manifest["files"], manifest.get("base_url", BASE_URL))
    else:
        log("No manifest or file list found.")

    log_banner("PATCH COMPLETE")
    print("Patch complete!")

if __name__ == "__main__":
    main()
