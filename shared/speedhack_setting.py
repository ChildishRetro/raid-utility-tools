"""Speedhack multiplier shared by every raid tool. Stored in speedhack.json."""
import json
import os

SETTINGS_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "speedhack.json")

PRESETS = [
    ("2x", 100),
    ("3x", 200),
    ("4x", 300),
    ("5x", 400),
    ("6x", 500),
    ("8x", 700),
]

DEFAULT = 400  # what the tools used before the dropdown existed (5x)

_cache = {"mtime": None, "value": DEFAULT}


def get_multiplier() -> int:
    try:
        mtime = os.path.getmtime(SETTINGS_PATH)
    except OSError:
        return DEFAULT

    if mtime != _cache["mtime"]:
        try:
            with open(SETTINGS_PATH, "r", encoding="utf-8") as f:
                value = int(json.load(f)["multiplier"])
            if value in dict(PRESETS).values():
                _cache["value"] = value
            _cache["mtime"] = mtime
        except (OSError, ValueError, TypeError, KeyError):
            pass  # half-written or bad file: keep the last good value

    return _cache["value"]


def set_multiplier(value: int):
    tmp = SETTINGS_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump({"multiplier": int(value)}, f, indent=4)
    os.replace(tmp, SETTINGS_PATH)
