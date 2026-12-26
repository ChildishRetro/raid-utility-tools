import json
import os
import sys
import subprocess
from importlib.metadata import distribution

repo_path = os.path.dirname(os.path.abspath(__file__))

WIZWALKER_URL = "https://github.com/ChildishRetro/WizWalker"

def wizwalker_outdated():
    try:
        info = json.loads(distribution("wizwalker").read_text("direct_url.json"))
        remote = subprocess.run(
            ["git", "ls-remote", WIZWALKER_URL, "refs/heads/main"],
            check=True, capture_output=True, text=True, timeout=10
        ).stdout.split()[0]
        return remote != info["vcs_info"]["commit_id"]
    except Exception as e:
        print(f"Wizwalker check skipped: {e}")
        return False

def check_for_update():
    """
    Compares local HEAD against the remote's latest commit on the current branch.
    Returns (outdated: list of names, local_hash: str, remote_hash: str).
    Returns ([], "", "") if the check fails for any reason (offline, git
    missing, not a repo, etc.) so callers can just skip updating silently.
    """
    print("Checking for update...")
    try:
        try:
        # make sure we know what the remote actually has, without touching local files
            subprocess.run(
                ["git", "fetch"],
                cwd=repo_path, check=True, capture_output=True, text=True, timeout=10
            )
        except (subprocess.CalledProcessError, FileNotFoundError):
            print("Update check skipped: Did you install via git?")
            return ([], "", "")

        local = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=repo_path, check=True, capture_output=True, text=True
        ).stdout.strip()

        remote = subprocess.run(
            ["git", "rev-parse", "@{u}"],
            cwd=repo_path, check=True, capture_output=True, text=True
        ).stdout.strip()

        outdated = []
        if local != remote:
            outdated.append("Raid Tools")
        if wizwalker_outdated():
            outdated.append("WizWalker")
        return (outdated, local[:7], remote[:7])

    except Exception as e:
        print(f"Update check skipped: {e}")
        return ([], "", "")

def trigger_update(tool_dir, main_script="main.py"):
    """
    Spawns update.bat (same folder as this file) in a detached process,
    passing this process's PID plus where to relaunch from, then exits
    this app so the batch script can safely prompt and git pull without
    file locks in the way.

    tool_dir: absolute path to the calling tool's folder (e.g. .../az-tool)
    main_script: filename of that tool's entry point, relative to tool_dir
    """
    repo_root = os.path.dirname(os.path.abspath(__file__))
    updater_bat = os.path.join(repo_root, "update.bat")
    main_script_path = os.path.join(tool_dir, main_script)

    if not os.path.exists(updater_bat):
        print(f"update.bat not found at repo root ({updater_bat}), exiting...")
        return

    subprocess.Popen(
        [updater_bat, str(os.getpid()), tool_dir, main_script_path],
        creationflags=subprocess.CREATE_NEW_CONSOLE  # change to CREATE_NO_WINDOW to hide
    )

    sys.exit(0)
