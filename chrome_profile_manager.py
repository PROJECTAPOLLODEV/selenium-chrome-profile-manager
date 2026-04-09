"""
chrome_profile_manager.py
-------------------------
Production-ready utility for managing Chrome profiles in Selenium automation
workflows on Windows.

Prevents `WinError 32` file lock errors by detecting and terminating any
running Chrome processes before cloning a source profile to a destination
directory for use with Selenium.

Usage:
    python chrome_profile_manager.py \
        --profile-source "C:\\Users\\your-username\\AppData\\Local\\Google\\Chrome\\User Data\\Default" \
        --profile-dest   "C:\\automation\\chrome-profile\\Default"

Optional flags:
    --fresh-clone   Delete the destination profile before re-cloning.
    --launch-demo   After cloning, launch Chrome via Selenium against the
                    cloned profile to verify the flow end-to-end. Requires
                    `selenium` to be installed and a matching chromedriver
                    to be discoverable on PATH or via webdriver-manager.

License: MIT
"""

from __future__ import annotations

import argparse
import shutil
import sys
import time
from pathlib import Path

import psutil


# Chrome subdirectories that are safe (and usually necessary) to skip when
# cloning a profile — they are volatile caches that bloat the copy and can
# hold transient locks.
EXCLUDE_DIRS = {
    "Cache", "Code Cache", "Service Worker", "GPUCache", "ShaderCache",
    "DawnCache", "Reporting and NEL", "File System", "PNACL",
    "BroadcastUpload", "GrShaderCache", "Crashpad", "Storage\\Code Cache",
    "VideoDecodeStats", "BrowserMetrics",
}

# Files whose presence would cause copytree to inherit a stale lock state.
LOCK_FILE_NAMES = {"lockfile", "lock", "singletonlock"}


# =============================================================================
# Chrome process management
# =============================================================================

def _iter_chrome_processes() -> list[psutil.Process]:
    """Return all currently running chrome.exe processes."""
    procs = []
    for p in psutil.process_iter(["name"]):
        try:
            if (p.info.get("name") or "").lower() == "chrome.exe":
                procs.append(p)
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    return procs


def terminate_chrome(graceful_timeout: float = 5.0,
                     poll_timeout: float = 5.0) -> None:
    """
    Terminate every running chrome.exe process.

    1. Attempts a graceful terminate() on each process.
    2. Waits up to `graceful_timeout` seconds for them to exit.
    3. Force-kills any stragglers.
    4. Polls up to `poll_timeout` seconds to confirm no chrome.exe remains.
    """
    chrome_procs = _iter_chrome_processes()
    if not chrome_procs:
        return

    print("[INFO] Chrome detected — terminating before profile copy")

    for p in chrome_procs:
        try:
            p.terminate()
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass

    _gone, alive = psutil.wait_procs(chrome_procs, timeout=graceful_timeout)

    for p in alive:
        try:
            p.kill()
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass
    psutil.wait_procs(alive, timeout=graceful_timeout)

    # Final guard: some child procs can spawn briefly during shutdown.
    deadline = time.time() + poll_timeout
    while time.time() < deadline:
        if not _iter_chrome_processes():
            break
        time.sleep(0.5)

    print("[INFO] Chrome terminated — proceeding with profile copy")


# =============================================================================
# Profile cloning
# =============================================================================

def _copytree_filtered(src: Path, dst: Path) -> None:
    """shutil.copytree wrapper that ignores Chrome's volatile caches and locks."""
    def _ignore(dirpath, names):
        ignore_set: set[str] = set()
        for name in names:
            rel = Path(dirpath).joinpath(name)
            rel_name = rel.name
            try:
                rel_path = str(rel.relative_to(src)).replace("/", "\\")
            except ValueError:
                rel_path = rel_name
            if rel_name in EXCLUDE_DIRS or rel_path in EXCLUDE_DIRS:
                ignore_set.add(name)
            if rel_name.lower() in LOCK_FILE_NAMES:
                ignore_set.add(name)
        return ignore_set

    shutil.copytree(src, dst, dirs_exist_ok=True, ignore=_ignore)


def clone_chrome_profile(source: Path,
                         destination: Path,
                         fresh_clone: bool = False) -> Path:
    """
    Clone a Chrome profile from `source` into `destination`, terminating any
    running Chrome processes first to avoid WinError 32 file-lock failures.

    Args:
        source:      Path to the original Chrome profile directory (the
                     "Default" folder inside a Chrome User Data dir).
        destination: Path where the cloned profile should live.
        fresh_clone: If True, delete the destination first so the clone is
                     a pristine copy.

    Returns:
        The path to the cloned profile.
    """
    if not source.exists():
        raise RuntimeError(f"Source Chrome profile not found: {source}")

    destination.parent.mkdir(parents=True, exist_ok=True)

    if fresh_clone and destination.exists():
        shutil.rmtree(destination, ignore_errors=True)

    if destination.exists():
        print(f"[INFO] Using existing cloned profile: {destination}")
        return destination

    # Crucial: kill Chrome before the copy to avoid WinError 32.
    terminate_chrome()

    print(f"[INFO] Cloning Chrome profile to {destination} ...")
    _copytree_filtered(source, destination)
    print("[INFO] Clone complete.")
    return destination


# =============================================================================
# Optional Selenium demo
# =============================================================================

def launch_demo_driver(user_data_dir: Path, profile_dir_name: str = "Default"):
    """
    Launch Chrome via Selenium against the cloned profile as a smoke test.
    Only imported on-demand so this module stays usable without selenium
    installed.
    """
    try:
        from selenium import webdriver
        from selenium.webdriver.chrome.service import Service as ChromeService
    except ImportError as e:
        raise RuntimeError(
            "selenium is not installed. Run `pip install selenium` to use "
            "--launch-demo."
        ) from e

    options = webdriver.ChromeOptions()
    options.add_argument(f"--user-data-dir={user_data_dir}")
    options.add_argument(f"--profile-directory={profile_dir_name}")
    options.add_argument("--start-maximized")
    options.add_argument("--disable-gpu")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_experimental_option("excludeSwitches", ["enable-logging"])

    service = ChromeService()
    driver = webdriver.Chrome(service=service, options=options)
    driver.set_page_load_timeout(120)
    print("[INFO] Demo driver launched successfully — closing in 3 seconds.")
    time.sleep(3)
    driver.quit()


# =============================================================================
# CLI
# =============================================================================

def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Clone a Chrome profile for Selenium automation, "
                    "auto-killing Chrome first to avoid WinError 32."
    )
    parser.add_argument(
        "--profile-source",
        required=True,
        help=r'Source Chrome profile directory, e.g. '
             r'"C:\Users\your-username\AppData\Local\Google\Chrome\User Data\Default"',
    )
    parser.add_argument(
        "--profile-dest",
        required=True,
        help=r'Destination profile directory, e.g. '
             r'"C:\automation\chrome-profile\Default"',
    )
    parser.add_argument(
        "--fresh-clone",
        action="store_true",
        help="Delete the destination profile before re-cloning.",
    )
    parser.add_argument(
        "--launch-demo",
        action="store_true",
        help="Launch Selenium Chrome against the cloned profile as a smoke test.",
    )
    return parser.parse_args()


def main() -> int:
    args = _parse_args()

    source = Path(args.profile_source).expanduser().resolve()
    destination = Path(args.profile_dest).expanduser().resolve()

    try:
        cloned = clone_chrome_profile(source, destination,
                                      fresh_clone=args.fresh_clone)
    except Exception as e:
        print(f"[ERROR] {e}", file=sys.stderr)
        return 1

    if args.launch_demo:
        try:
            launch_demo_driver(cloned.parent, cloned.name)
        except Exception as e:
            print(f"[ERROR] Demo launch failed: {e}", file=sys.stderr)
            return 2

    return 0


if __name__ == "__main__":
    sys.exit(main())
