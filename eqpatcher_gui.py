# ============================================================
# EQPatcher GUI Launcher (v1.5.1)
# Date: 2025-10-17
# Author: [Redacted]
# Description:
#   Fixes PyInstaller pathing bug — ensures all operations
#   occur in the EXE’s directory (not _MEI temp folder).
#   Supports always-enabled "Patch Me" and "Play" buttons,
#   progress tracking, and cache creation.
# ============================================================

import os
import sys
import json
import requests
import yaml
import threading
import subprocess
from datetime import datetime
from pathlib import Path
import tkinter as tk
from tkinter import scrolledtext, messagebox, ttk

# --- VERSION ---
VERSION = "v1.5.1"

# --- DETERMINE TRUE CLIENT DIRECTORY ---
if getattr(sys, 'frozen', False):
    # Running as compiled EXE
    CLIENT_DIR = Path(sys.executable).parent.resolve()
else:
    # Running as Python script
    CLIENT_DIR = Path(__file__).parent.resolve()

os.chdir(CLIENT_DIR)  # ✅ ensures patcher runs in its own directory

# --- SETTINGS ---
CACHE_FILE = CLIENT_DIR / "_cache.json"
BASE_URL = "https://raw.githubusercontent.com/aonpatchstuff/EQPatcher/main/ROF/"
MANIFEST_URL = "https://raw.githubusercontent.com/aonpatchstuff/EQPatcher/main/eqpatcher.yml"
DELETE_URL = "https://raw.githubusercontent.com/aonpatchstuff/EQPatcher/main/delete.txt"

# --- LOGGING TO GUI ---
def log_to_gui(textbox, msg):
    timestamp = datetime.now().strftime("%H:%M:%S")
    textbox.insert(tk.END, f"[{timestamp}] {msg}\n")
    textbox.see(tk.END)
    textbox.update()

# --- FETCH HELPERS ---
def fetch_text(url, textbox):
    try:
        r = requests.get(url, timeout=15)
        r.raise_for_status()
        return r.text.strip()
    except Exception as e:
        log_to_gui(textbox, f"Error fetching {url}: {e}")
        return ""

def fetch_yaml(url, textbox):
    try:
        r = requests.get(url, timeout=15)
        r.raise_for_status()
        return yaml.safe_load(r.text)
    except Exception as e:
        log_to_gui(textbox, f"Error loading manifest {url}: {e}")
        return None

# --- CACHE HANDLING ---
def load_cache():
    if CACHE_FILE.exists():
        try:
            with open(CACHE_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}
    return {}

def save_cache(cache, textbox=None):
    try:
        with open(CACHE_FILE, "w", encoding="utf-8") as f:
            json.dump(cache, f, indent=2)
        if textbox:
            log_to_gui(textbox, f"Cache updated: {CACHE_FILE}")
    except Exception as e:
        if textbox:
            log_to_gui(textbox, f"Failed to save cache: {e}")

# --- DELETE PHASE ---
def delete_files(delete_list, textbox):
    if not delete_list:
        log_to_gui(textbox, "No files to delete.")
        return
    log_to_gui(textbox, f"=== DELETE PHASE (in {CLIENT_DIR}) ===")
    deleted_count = 0
    skipped_count = 0

    for f in delete_list:
        f = f.strip().replace("\ufeff", "")
        path = CLIENT_DIR / f
        if path.exists():
            try:
                os.remove(path)
                deleted_count += 1
                log_to_gui(textbox, f"Deleted: {f}")
            except Exception as e:
                skipped_count += 1
                log_to_gui(textbox, f"Failed to delete {f}: {e}")
        else:
            skipped_count += 1
            log_to_gui(textbox, f"Not found: {f}")

    log_to_gui(textbox, f"=== Delete Summary: {deleted_count} deleted, {skipped_count} skipped ===")

# --- DOWNLOAD PHASE ---
def download_files(file_list, base_url, textbox, progress, label):
    if not file_list:
        log_to_gui(textbox, "No files to download.")
        return

    log_to_gui(textbox, f"=== DOWNLOAD PHASE (saving to {CLIENT_DIR}) ===")
    cache = load_cache()
    session = requests.Session()
    updated_count = 0
    skipped_count = 0
    total_files = len(file_list)

    progress["maximum"] = total_files
    progress["value"] = 0
    progress.update()

    for idx, f in enumerate(file_list, start=1):
        f = f.strip().replace("\ufeff", "")
        url = base_url + f.replace("\\", "/")
        dest = CLIENT_DIR / f
        dest.parent.mkdir(parents=True, exist_ok=True)
        local_time = cache.get(f)

        # Skip cached
        if dest.exists():
            try:
                current_mtime = int(dest.stat().st_mtime)
                if local_time == current_mtime:
                    log_to_gui(textbox, f"OK (cached): {f}")
                    skipped_count += 1
                    progress["value"] = idx
                    label.config(text=f"Progress: {idx}/{total_files} files")
                    progress.update()
                    continue
            except Exception:
                pass

        try:
            r = session.get(url, timeout=30)
            r.raise_for_status()
            with open(dest, "wb") as out:
                out.write(r.content)
            mtime = int(datetime.now().timestamp())
            os.utime(dest, (mtime, mtime))
            cache[f] = mtime
            updated_count += 1
            log_to_gui(textbox, f"Downloaded: {f}")
        except Exception as e:
            log_to_gui(textbox, f"Failed to download {f}: {e}")

        progress["value"] = idx
        label.config(text=f"Progress: {idx}/{total_files} files")
        progress.update()

    save_cache(cache, textbox)
    log_to_gui(textbox, f"=== Download Summary: {updated_count} updated, {skipped_count} skipped ===")
    progress["value"] = total_files
    label.config(text=f"Progress: {total_files}/{total_files} files")

# --- PATCH WORKER ---
def run_patcher(textbox, progress, label):
    log_to_gui(textbox, f"Working directory: {CLIENT_DIR}")
    try:
        log_to_gui(textbox, "Starting patch process...")

        delete_txt = fetch_text(DELETE_URL, textbox)
        delete_list = delete_txt.splitlines() if delete_txt else []
        delete_files(delete_list, textbox)

        manifest = fetch_yaml(MANIFEST_URL, textbox)
        if manifest and "files" in manifest:
            download_files(manifest["files"], manifest.get("base_url", BASE_URL), textbox, progress, label)
        else:
            log_to_gui(textbox, "No manifest or file list found.")

        log_to_gui(textbox, "Patch complete!")
        messagebox.showinfo("Patch Complete", "Patching finished successfully!")

    except Exception as e:
        log_to_gui(textbox, f"Error during patching: {e}")
        messagebox.showerror("Error", f"Error during patching:\n{e}")

# --- PLAY HANDLER ---
def launch_game(textbox):
    try:
        subprocess.Popen(["eqgame.exe", "patchme"], cwd=str(CLIENT_DIR), close_fds=True)
        log_to_gui(textbox, "Launched EverQuest (eqgame.exe patchme)")
        textbox.master.destroy()
    except Exception as e:
        messagebox.showerror("Error", f"Could not start EverQuest:\n{e}")
        log_to_gui(textbox, f"Play failed: {e}")

# --- GUI SETUP ---
def start_gui():
    window = tk.Tk()
    window.title(f"EQPatcher Launcher {VERSION}")
    window.geometry("740x570")
    window.resizable(False, False)
    window.configure(bg="#1c1c1c")

    tk.Label(window, text=f"Aegis of Norrath Patcher {VERSION}", font=("Segoe UI", 16, "bold"),
             bg="#1c1c1c", fg="#00ccff").pack(pady=10)

    log_box = scrolledtext.ScrolledText(window, wrap=tk.WORD, width=90, height=25, font=("Consolas", 9))
    log_box.pack(padx=10, pady=(5, 10))

    # --- Progress Bar ---
    progress_frame = tk.Frame(window, bg="#1c1c1c")
    progress_frame.pack(pady=(0, 10))
    progress_label = tk.Label(progress_frame, text="Progress: 0 files", bg="#1c1c1c", fg="#00ccff", font=("Segoe UI", 10))
    progress_label.pack(pady=(0, 2))
    progress = ttk.Progressbar(progress_frame, orient="horizontal", mode="determinate", length=600)
    progress.pack()

    # --- Buttons ---
    button_frame = tk.Frame(window, bg="#1c1c1c")
    button_frame.pack(pady=8)

    patch_button = tk.Button(button_frame, text="Patch Me", width=16, height=2, bg="#00ccff",
                             fg="black", font=("Segoe UI", 10, "bold"))
    play_button = tk.Button(button_frame, text="Play", width=16, height=2, bg="#4CAF50",
                            fg="white", font=("Segoe UI", 10, "bold"))

    patch_button.grid(row=0, column=0, padx=10)
    play_button.grid(row=0, column=1, padx=10)

    def on_patch():
        threading.Thread(target=run_patcher, args=(log_box, progress, progress_label), daemon=True).start()

    def on_play():
        launch_game(log_box)

    patch_button.config(command=on_patch)
    play_button.config(command=on_play)

    window.mainloop()

if __name__ == "__main__":
    start_gui()
