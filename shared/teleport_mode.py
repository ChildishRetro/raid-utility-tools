"""Runtime-switchable teleport mode, shared by the raid tools.

Wraps wizwalker's Client.teleport using the settings in teleport_mode.json, so a
change applies to every running tool on its next teleport.
"""
import asyncio
import json
import os

from wizwalker import Client

SETTINGS_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "teleport_mode.json")

PRESETS = {
    "Direct": 0,
    "Long steps": 6000,
    "Normal steps": 4000,
    "Short steps": 2000,
}

DEFAULTS = {
    "mode": "Normal steps",
    "distance": 4000,
    "timeout_seconds": 20,
    "retry": False,
    "cycle_hotkey": "ctrl+alt+t",
}

_cache = {"mtime": None, "data": dict(DEFAULTS)}


def load_settings() -> dict:
    try:
        mtime = os.path.getmtime(SETTINGS_PATH)
    except OSError:
        return dict(DEFAULTS)

    if mtime != _cache["mtime"]:
        try:
            with open(SETTINGS_PATH, "r", encoding="utf-8") as f:
                data = dict(DEFAULTS)
                data.update(json.load(f))
            data["distance"] = max(0, int(data["distance"]))
            data["timeout_seconds"] = max(1, float(data["timeout_seconds"]))
            data["retry"] = bool(data["retry"])
            _cache["data"] = data
            _cache["mtime"] = mtime
        except (OSError, ValueError, TypeError):
            pass  # bad or half-written file: keep the last good settings

    return dict(_cache["data"])


def save_settings(data: dict):
    merged = dict(DEFAULTS)
    merged.update(data)
    tmp = SETTINGS_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(merged, f, indent=4)
    os.replace(tmp, SETTINGS_PATH)


async def _cleanup_interrupted_teleport(client: Client):
    try:
        from wizwalker.memory.hooks import MovementTeleportHook

        hook = client.hook_handler._get_hook_by_type(MovementTeleportHook)
        jes = await client._get_je_instruction_forward_backwards()
        for je, old_bytes in zip(jes, hook._old_jes_bytes):
            await client.hook_handler.write_bytes(je, old_bytes)
        await client._teleport_helper.write_should_update(False)
    except Exception:
        pass


def _report_mode(client: Client, distance: int):
    try:
        from wizwalker.memory.hooks import ServerMoveSnapbackHook
        snapback_active = client.hook_handler._check_if_hook_active(ServerMoveSnapbackHook)
    except Exception:
        snapback_active = None

    state = (distance, snapback_active)
    if getattr(client, "_teleport_mode_reported", None) == state:
        return
    client._teleport_mode_reported = state

    hook = {True: "active", False: "NOT active", None: "unknown"}[snapback_active]
    if distance == 0:
        how = "single hop (Direct)"
    elif snapback_active is False:
        how = "single hop (stepped mode needs the snapback hook)"
    else:
        how = f"stepped hops of up to {distance}"
    print(f"[Teleport Mode] {client.title}: snapback hook {hook} -> {how}.")


async def _snapbacked(client: Client) -> bool:
    try:
        return bool(await client.is_server_move_snapbacked())
    except Exception:
        return False


class SnapbackAbort(Exception):
    pass


async def _run_once(client: Client, original_teleport, xyz, args, kwargs, timeout: float):
    try:
        await client.reset_server_move_snapback()
    except Exception:
        pass

    task = asyncio.ensure_future(original_teleport(client, xyz, *args, **kwargs))
    deadline = asyncio.get_running_loop().time() + timeout
    try:
        while not task.done():
            if await _snapbacked(client):
                raise SnapbackAbort()
            if asyncio.get_running_loop().time() > deadline:
                raise asyncio.TimeoutError()
            await asyncio.sleep(0.02)
        return task.result()
    except BaseException:
        if not task.done():
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
        raise


def _install():
    if getattr(Client.teleport, "_teleport_mode_patched", False):
        return

    original_teleport = Client.teleport

    async def teleport(self, xyz, *args, **kwargs):
        # Busy flag set before any await so overlapping calls can't both start.
        if getattr(self, "_teleport_mode_busy", False):
            return  # another teleport on this client is still running
        self._teleport_mode_busy = True
        self._currently_teleporting = False

        settings = load_settings()
        distance = settings["distance"]
        self._teleport_distance = distance
        _report_mode(self, distance)

        retry = settings["retry"]

        try:
            if retry or distance == 0:
                await asyncio.wait_for(
                    original_teleport(self, xyz, *args, **kwargs),
                    timeout=settings["timeout_seconds"],
                )
            else:
                await _run_once(self, original_teleport, xyz, args, kwargs,
                                settings["timeout_seconds"])

        except SnapbackAbort:
            await _cleanup_interrupted_teleport(self)
            print(f"[Teleport Mode] {self.title}: teleport was snapped back. Retry is off, "
                  f"so it was not retried. Press the teleport again to try once more.")

        except asyncio.TimeoutError:
            await _cleanup_interrupted_teleport(self)
            print(f"[Teleport Mode] {self.title}: teleport gave up after "
                  f"{settings['timeout_seconds']:g}s of snapbacks. Try another mode.")

        except RuntimeError as e:
            if distance and "snapback" in str(e).lower() and not retry:
                print(f"[Teleport Mode] {self.title}: snapback hook not active. Retry is off, "
                      f"so no direct hop was tried.")
            elif distance and "snapback" in str(e).lower():
                print(f"[Teleport Mode] {self.title}: snapback hook not active, using a direct hop.")
                self._currently_teleporting = False
                self._teleport_distance = 0
                await original_teleport(self, xyz, *args, **kwargs)
            else:
                raise

        finally:
            self._currently_teleporting = False
            self._teleport_mode_busy = False

    teleport._teleport_mode_patched = True
    teleport.__doc__ = original_teleport.__doc__
    Client.teleport = teleport

    s = load_settings()
    print(f"[Teleport Mode] active: {s['mode']} (step {s['distance']}).")


_install()
