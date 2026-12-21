import os
import time
import asyncio
import threading
import pyperclip
import configparser
from wizwalker.memory import Window
from wizwalker.errors import HookNotActive
from wizwalker import ClientHandler, Client, XYZ
from wizwalker.constants import Keycode, Primitive
from wizwalker.memory.memory_objects.client_object import DynamicClientObject
from wizwalker.memory.memory_objects.enums import WindowFlags

from worlds_collide import WorldsCollideTP

WISP_STAGING_POINTS = [
    XYZ(0.0, 200.0, 204.203),          # north forge
    XYZ(2300.0, -2300.0, 213.011),     # east forge
    XYZ(-1350.0, -5000.0, 207.070),    # south forge
    XYZ(-3600.0, -2300.0, 211.996),    # west forge
    XYZ(1870.0, 140.0, 204.0),         # north east
    XYZ(1870.0, -4690.0, 204.0),       # south east
    XYZ(-2960.0, -4690.0, 204.0),      # south west
    XYZ(-2960.0, 140.0, 204.0),        # north west
]
KEY_ENTITY = "Raid_MS_Door_Key_01"
FLOOR_SPLIT_Z = -8000.0

KEY_WAYPOINTS = {
    "First Floor": [
        XYZ(51464.586, -5504.654, -10625.969),
        XYZ(54486.883, -5387.927, -10522.309),
        XYZ(55895.727, -2538.308, -10625.969),
        XYZ(54387.496, 140.945, -10625.969),
        XYZ(51018.805, 236.766, -10625.969),
        XYZ(49379.582, -2370.190, -10625.969),
    ],
    "Second Floor": [
        XYZ(-53695.250, -5473.267, -5123.632),
        XYZ(-52045.777, -2389.843, -5123.632),
        XYZ(-53927.691, 214.713, -5026.084),
        XYZ(-57293.914, 331.481, -5028.820),
        XYZ(-58722.125, -2847.003, -5055.612),
        XYZ(-57332.273, -5637.677, -5123.632),
    ],
}
KEY_DOORS = {
    "First Floor": [
        XYZ(55456.324, -4381.823, -10625.969),  # infernal, fire
        XYZ(49720.215, -4351.686, -10625.969),  # everwinter, ice
        XYZ(52712.641, 774.032, -10625.969),  # turmoil, storm
    ],
    "Second Floor": [
        XYZ(49704.023, -818.801, -10625.969),  # doom, death
        XYZ(52633.063, -5940.127, -10625.969),  # trickster, myth
        XYZ(55497.906, -772.282, -10625.969),  # primal, life
    ],
}

WISP_DIRECT_RANGE = 2500
WISP_RECTS = [
    (-3110.0, 2018.0, -4837.0, 291.0),   # box + margin
    (-3480.0, 2340.0, -3278.6, -1267.4), # horizontal arm
    (-1551.6, 459.6, -5150.0, 500.0),    # vertical arm
]


def wisp_in_box(pos: XYZ) -> bool:
    return any(x0 <= pos.x <= x1 and y0 <= pos.y <= y1 for x0, x1, y0, y1 in WISP_RECTS)


excluded_drums = [
    XYZ(-3.070, -900.000, 680.000),
    XYZ(-126.960, -900.000, 680.000),
    XYZ(117.797, -900.000, 680.000),
    XYZ(-249.350, -900.000, 680.000),
    XYZ(-993.921, -900.000, 680.000),
    XYZ(-1113.587, -900.000, 680.000),
    XYZ(-1232.520, -900.000, 680.000),
    XYZ(-1351.739, -900.000, 679.999),
]

class Utils():
    def __init__(self):
        self.handler = ClientHandler()
        self.config_parser = configparser.ConfigParser()
        self.foreground_client = None
        self.show_hooked_text = self.read_config()["show_hooked_text"]

        threading.Thread(target=self.update_foreground_client, daemon=True).start()
        threading.Thread(target=lambda: asyncio.run(self.update_hooked_text()), daemon=True).start()

    def update_foreground_client(self):
        while True:
            if (client := self.handler.get_foreground_client()):
                self.foreground_client = client
            time.sleep(0.1)

    def set_show_hooked_text(self, enabled: bool):
        self.show_hooked_text = enabled

        parser = configparser.ConfigParser()
        parser.read("config.ini")

        if "General" not in parser:
            parser["General"] = {}

        parser["General"]["show_hooked_text"] = str(enabled)

        try:
            with open("config.ini", "w") as file:
                parser.write(file)
        except OSError:
            pass

    async def update_hooked_text(self):
        async def write_window_rectangle(window: Window, x1: int, y1: int, x2: int, y2: int):
            await window.write_value_to_offset(160, x1, Primitive.int32)
            await window.write_value_to_offset(164, y1, Primitive.int32)
            await window.write_value_to_offset(168, x2, Primitive.int32)
            await window.write_value_to_offset(172, y2, Primitive.int32)

        shown = set()

        while True:
            for client in self.get_open_clients():
                try:
                    window = (await client.root_window.get_windows_with_name('txtTestRealmText'))[0]

                    if self.show_hooked_text:
                        await write_window_rectangle(window, 10, 146, 153, 165)

                        await window.write_maybe_text('HOOKED')
                        await window.write_flags(WindowFlags.visible)

                        shown.add(client.process_id)

                    elif client.process_id in shown:
                        await window.write_flags(WindowFlags.disabled)

                        shown.discard(client.process_id)

                except (IndexError, HookNotActive):
                    pass

            await asyncio.sleep(1)

    def read_config(self) -> dict[str, bool]:
        settings = {}
        self.config_parser.read("config.ini")

        # [General]
        settings["always_on_top"] = self.config_parser.getboolean("General", "always_on_top", fallback=True)
        settings["enable_clients_tab"] = self.config_parser.getboolean("General", "enable_clients_tab", fallback=True)
        settings["use_raid_theme"] = self.config_parser.getboolean("General", "use_raid_theme", fallback=True)
        settings["wisp_hold_seconds"] = self.config_parser.getfloat("General", "wisp_hold_seconds", fallback=1.5)
        settings["wisp_min_z"] = self.config_parser.getfloat("General", "wisp_min_z", fallback=200)
        settings["resync_hold_seconds"] = self.config_parser.getfloat("General", "resync_hold_seconds", fallback=1.0)
        settings["key_prompt_timeout"] = self.config_parser.getfloat("General", "key_prompt_timeout", fallback=4.0)
        settings["key_prompt_wait"] = self.config_parser.getfloat("General", "key_prompt_wait", fallback=2.0)
        settings["key_search_rounds"] = self.config_parser.getint("General", "key_search_rounds", fallback=1)
        settings["key_settle_seconds"] = self.config_parser.getfloat("General", "key_settle_seconds", fallback=0.25)
        settings["show_hooked_text"] = self.config_parser.getboolean("General", "show_hooked_text", fallback=False)

        # [Keybinds]
        settings["handle_xyz_sync"] = self.config_parser.get("Keybinds", "handle_xyz_sync", fallback="F3")
        settings["toggle_speedhack"] = self.config_parser.get("Keybinds", "toggle_speedhack", fallback="F4")
        settings["toggle_freecam"] = self.config_parser.get("Keybinds", "toggle_freecam", fallback="F5")
        settings["handle_freecam_teleport"] = self.config_parser.get("Keybinds", "handle_freecam_teleport", fallback="F6")
        settings["toggle_auto_dialogue"] = self.config_parser.get("Keybinds", "toggle_auto_dialogue", fallback="F7")
        settings["dump_entities"] = self.config_parser.get("Keybinds", "dump_entities", fallback="F8")

        return settings

    async def is_visible_by_path(self, base_window: Window, path: list[str]):
        if window := await self.window_from_path(base_window, path):
            return await window.is_visible()
        return False

    async def window_from_path(self, base_window: Window, path: list[str]) -> Window:
        if not path:
            return base_window
        for child in await base_window.children():
            if await child.name() == path[0]:
                if found_window := await self.window_from_path(child, path[1:]):
                    return found_window
        return False

    def are_xyzs_within_threshold(self, xyz_1 : XYZ, xyz_2 : XYZ, threshold : int = 200):
        # checks if 2 xyz's are within a rough distance threshold of each other. Not actual distance checking, but precision isn't needed for this, this exists to eliminate tiny variations in XYZ when being sent back from a failed port.
        threshold_check = [abs(abs(xyz_1.x) - abs(xyz_2.x)) < threshold, abs(abs(xyz_1.y) - abs(xyz_2.y)) < threshold, abs(abs(xyz_1.z) - abs(xyz_2.z)) < threshold]
        return all(threshold_check)

    def get_open_clients(self) -> list[Client]:
        self.handler.remove_dead_clients()

        clients = self.handler.get_new_clients()
        if not clients:
            clients = self.handler.get_ordered_clients()
        return clients

    def rename_clients(self):
        clients = self.handler.get_new_clients()
        if not clients:
            clients = self.handler.get_ordered_clients()

        for i, client in enumerate(clients, 1):
            client.title = "Client: " + str(i)

    async def activate_hooks(self, client: Client): # TODO: rework logic and make this stop getting clients from get_open_clients
        await client.activate_hooks()
        print(f"{client.title} hooks activated.")

    async def deactivate_hooks(self, client: Client): # TODO: rework logic and make this stop getting clients from get_open_clients
        hooked_window = (await client.root_window.get_windows_with_name('txtTestRealmText'))[0]
        await hooked_window.write_flags(WindowFlags.disabled)

        await client.close()
        print(f"{client.title} hooks deactivated.")

    async def handle_auto_dialogue(self, client: Client):
        try:
            print(f"{client.title} auto dialogue activated.")

            while True:
                if await self.is_visible_by_path(client.root_window, ['WorldView', 'wndDialogMain', 'btnRight']):
                    await client.send_key(Keycode.SPACEBAR)
                await asyncio.sleep(0.5)

        except asyncio.CancelledError:
                print(f"{client.title} auto dialogue deactivated.")

    async def handle_speedhack(self, client: Client):
        from speedhack_setting import get_multiplier  # local addition: multiplier from the dropdown
        try:
            print(f"{client.title} speedhack activated.")

            while True:
                await client.client_object.write_speed_multiplier(get_multiplier())
                await asyncio.sleep(1)

        except asyncio.CancelledError:
            await client.client_object.write_speed_multiplier(1)
            print(f"{client.title} speedhack deactivated.")

    async def handle_freecam(self):
        client = self.foreground_client
        if client:
            try:
                while True:
                    if not await client.game_client.is_freecam():
                        await client.camera_freecam()
                        print(f"[TOGGLE] Freecam started.")

                    await asyncio.sleep(0)

            except asyncio.CancelledError:
                camera = await client.game_client.free_camera_controller()
                camera_pos = await camera.position()

                await client.camera_elastic()
                # print(f"[TOGGLE] Freecam cancelled.")

                return camera_pos

    async def freecam_teleport(self, camera_pos: XYZ):
        client = self.foreground_client
        if client:
            await client.teleport(camera_pos, wait_on_inuse=True, purge_on_after_unuser_fixer=True)
            print(f"{client.title} teleported to freecam position.")

    async def xyz_sync(self):
        client = self.foreground_client
        if client:
            client_position = await client.body.position()

            for teleporting_client in self.handler.get_ordered_clients():
                if not teleporting_client is client:
                    await teleporting_client.teleport(client_position)

    async def copy_position(self):
        client = self.foreground_client
        if client:
            current_pos = await client.body.position()

            print(f"{client.title} copied current position at {current_pos}.")
            pyperclip.copy(f'XYZ({current_pos.x}, {current_pos.y}, {current_pos.z})')

    async def dump_entities(self):
        client = self.foreground_client
        if not client:
            print("[ENTITIES] No client found.")
            return

        try:
            entities = await client.get_base_entity_list()
            my_pos = await client.body.position()
        except Exception as error:
            print(f"[ENTITIES] Could not read entities: {type(error).__name__}: {error}")
            return

        try:
            zone = await client.zone_name()
        except Exception:
            zone = "?"

        rows = []

        for entity in entities or []:
            try:
                name = await entity.object_name()
                if not name:
                    continue

                try:
                    display = await entity.display_name() or ""
                except Exception:
                    display = ""

                pos = await entity.location()
                if pos is None:
                    continue

                distance = ((pos.x - my_pos.x) ** 2 + (pos.y - my_pos.y) ** 2 + (pos.z - my_pos.z) ** 2) ** 0.5
                rows.append((distance, name, display, pos))

            except Exception:
                continue

        rows.sort(key=lambda row: row[0])

        lines = [
            f"Zone: {zone}",
            f"Dumped at: {time.strftime('%Y-%m-%d %H:%M:%S')}",
            f"Your position: {my_pos.x:.1f}, {my_pos.y:.1f}, {my_pos.z:.1f}",
            f"Entities: {len(rows)}",
            "",
            "distance | object name | display name | x, y, z",
            "",
        ]

        for distance, name, display, pos in rows:
            marker = "  <<" if any(word in f"{name} {display}".lower() for word in ("wisp", "binding")) else ""
            lines.append(f"{distance:8.0f} | {name} | {display} | {pos.x:.1f}, {pos.y:.1f}, {pos.z:.1f}{marker}")

        folder = os.path.join(os.path.dirname(os.path.abspath(__file__)), "entity dump")
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, f"entities {time.strftime('%Y-%m-%d %H-%M-%S')}.txt")

        with open(path, "w", encoding="utf-8") as file:
            file.write("\n".join(lines) + "\n")

        print(f"[ENTITIES] {len(rows)} entities written to {path}")

    async def handle_basic_teleport(self, location_x: float, location_y: float, location_z: float, yaw: float = None):
        client = self.foreground_client
        if client:
            await client.teleport(XYZ(location_x, location_y, location_z), yaw)

    async def entity_teleport(self, entity_name: str):
        client = self.foreground_client
        if client:
            entity = await client.get_base_entities_with_name(entity_name)
            if not entity:
                print(f"{client.title} did not find {entity_name}")
                return

            await WorldsCollideTP(client, await entity[0].location())
            print(f"{client.title} teleported to {entity_name}.")

    async def wait_for_range(self, client: Client):
        while True:
            if await self.is_visible_by_path(client.root_window, ['WorldView', 'NPCRangeWin']):
                return
            await asyncio.sleep(0.1)

    async def binding_buttons(self, layout: str = "straight"):
        button_sets = {
            "straight": (
                ((935.2365112304688, -997.5791625976562, 327.5176086425781), 4.160),
                ((1369.3870849609375, -3018.9912109375, 327.517578125), 5.194),
                ((-245.64674377441406, -4401.7724609375, 327.517578125), 6.179),
            ),
            "alt_one": (
                ((943.3026123046875, -988.5377197265625, 327.5176086425781), 4.160),
                ((-200.7386474609375, -4449.11767578125, 327.517578125), 6.259),
                ((-2562.184814453125, -1634.2911376953125, 327.517578125), 2.210),
            ),
            "alt_two": (
                ((-1005.826, -242.829, 327.517), 3.131),
                ((1422.570, -3035.672, 327.517), 4.774),
                ((-2239.302, -3732.226, 327.517), 1.021),
            ),
        }

        buttons = button_sets[layout]

        client = self.foreground_client
        if client:
            for position, yaw in buttons:
                await client.teleport(XYZ(*position), yaw)
                await self.wait_for_range(client)
                await asyncio.sleep(0.8)
                await client.send_key(Keycode.X)

    async def grab_item(self, entity_name: str):
        client = self.foreground_client
        if client:
            original_location = await client.body.position()

            item = await client.get_base_entities_with_name(entity_name)

            if not item:
                print(f"{client.title} did not find {entity_name}.")
                return

            item_position = await item[0].location()

            await WorldsCollideTP(client, item_position)
            await asyncio.sleep(0.1)

            if await client.body.position() == original_location:
                return

            while not await self.is_visible_by_path(client.root_window, ['WorldView', 'NPCRangeWin', 'wndTitleBackground']):
                if await client.body.position() == original_location:
                    break
                await asyncio.sleep(0.1)

            while True:
                if not await self.is_visible_by_path(client.root_window, ['WorldView', 'NPCRangeWin', 'wndTitleBackground']):
                    break
                await client.send_key(Keycode.X, 0.1)
                await asyncio.sleep(0.1)

            if await client.body.position() != original_location:
                await client.teleport(original_location)

            print(f"{client.title} grabbed {entity_name}.")



    def floor_of(self, z: float) -> int:
        return 2 if z > FLOOR_SPLIT_Z else 1

    async def floor_teleport(self, client: Client, destination: XYZ, resync_hold: float):
        current = await client.body.position()
        old_floor = self.floor_of(current.z)
        new_floor = self.floor_of(destination.z)
        await client.teleport(destination)
        if old_floor != new_floor:
            await client.send_key(Keycode.A, resync_hold)

    async def key_prompt_visible(self, client: Client) -> bool:
        return await self.is_visible_by_path(client.root_window, ['WorldView', 'NPCRangeWin', 'imgBackground'])

    async def wait_prompt_closed(self, client: Client, timeout: float) -> bool:
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            if not await self.key_prompt_visible(client):
                return True
            await asyncio.sleep(0.1)
        return False

    async def interact_until_closed(self, client: Client, prompt_timeout: float, attempts: int = 3) -> bool:
        for _ in range(attempts):
            for _ in range(3):
                await client.send_key(Keycode.X, 0.1)
                await asyncio.sleep(0.1)
            if await self.wait_prompt_closed(client, prompt_timeout):
                return True
        return False

    async def nearest_key(self, client: Client):
        entities = await client.get_base_entities_with_name(KEY_ENTITY)
        if not entities:
            return None
        player = await client.body.position()
        best = None
        for entity in entities:
            location = await entity.location()
            distance = player.distance(location)
            if best is None or distance < best[0]:
                best = (distance, location)
        return best

    async def search_for_key(self, client: Client, waypoints: list[XYZ], config: dict) -> bool:
        for _ in range(config["key_search_rounds"]):
            for waypoint in waypoints:
                await self.floor_teleport(client, waypoint, config["resync_hold_seconds"])
                await asyncio.sleep(config["key_settle_seconds"])
                if await self.nearest_key(client):
                    return True
        return False

    async def key_loaded_near(self, client: Client, target: XYZ, radius: float = 300.0) -> bool:
        for entity in await client.get_base_entities_with_name(KEY_ENTITY):
            if target.distance(await entity.location()) <= radius:
                return True
        return False

    async def poll_prompt(self, client: Client, window: float, watch_key: XYZ = None) -> str:
        started = time.monotonic()
        missing_since = None
        while time.monotonic() - started < window:
            if await self.key_prompt_visible(client):
                return "prompt"
            if watch_key is not None:
                if await self.key_loaded_near(client, watch_key):
                    missing_since = None
                elif missing_since is None:
                    missing_since = time.monotonic()
                elif time.monotonic() - missing_since >= 1.0:
                    return "vanished"
            await asyncio.sleep(0.1)
        return "timeout"

    async def reach_key_prompt(self, client: Client, config: dict, attempts: int = 3):
        found = await self.nearest_key(client)
        if not found:
            return None

        target = found[1]
        for _ in range(attempts):
            await WorldsCollideTP(client, target)
            outcome = await self.poll_prompt(client, config["key_prompt_wait"], watch_key=target)
            if outcome == "prompt":
                return "prompt"
            if outcome == "vanished":
                return "assumed_held"
            refreshed = await self.nearest_key(client)
            if refreshed:
                target = refreshed[1]

        return "assumed_held"

    async def reach_door_prompt(self, client: Client, door: XYZ, config: dict, attempts: int = 6) -> bool:
        for _ in range(attempts):
            await self.floor_teleport(client, door, config["resync_hold_seconds"])
            if await self.poll_prompt(client, config["key_prompt_wait"]) == "prompt":
                return True
        return False

    async def auto_keys(self, floor_name: str, client: Client = None):
        client = client or self.foreground_client
        if not client:
            print("[KEY] Auto keys: no foreground client.")
            return False

        config = self.read_config()
        waypoints = KEY_WAYPOINTS[floor_name]
        door_pool = list(KEY_DOORS[floor_name])
        skipped = []
        outcome = "stopped"
        number = 0

        try:
            while door_pool:
                number += 1
                label = f"{floor_name} key {number}"

                if not await self.search_for_key(client, waypoints, config):
                    outcome = f"{label}: FAILED search found no key"
                    return False

                grab = await self.reach_key_prompt(client, config)
                if grab is None:
                    outcome = f"{label}: FAILED no key entity to reach"
                    return False

                if grab == "prompt":
                    if not await self.interact_until_closed(client, config["key_prompt_timeout"]):
                        outcome = f"{label}: FAILED key prompt did not close"
                        return False

                unlocked = False
                for door in list(door_pool):
                    if not await self.reach_door_prompt(client, door, config):
                        door_pool.remove(door)
                        skipped.append(door)
                        continue

                    if not await self.interact_until_closed(client, config["key_prompt_timeout"]):
                        outcome = f"{label}: FAILED door ({door.x:.0f}, {door.y:.0f}) prompt did not close"
                        return False

                    door_pool.remove(door)
                    unlocked = True
                    break

                if not unlocked:
                    outcome = f"{label}: FAILED holding a key but no door was reachable"
                    return False

            outcome = "complete"
            if skipped:
                outcome += f", skipped {len(skipped)} door(s): " + ", ".join(f"({d.x:.0f}, {d.y:.0f})" for d in skipped)
            return True
        except asyncio.CancelledError:
            outcome = "cancelled"
            raise
        except Exception as error:
            outcome = f"crashed: {error!r}"
            raise
        finally:
            print(f"[KEY] Auto keys {floor_name}: {outcome}.")

    async def auto_all_keys(self):
        client = self.foreground_client
        if not client:
            print("[KEY] All Keys: no foreground client.")
            return

        print("[KEY] All Keys: second floor first.")

        if not await self.auto_keys("Second Floor", client):
            print("[KEY] All Keys stopped after the Second Floor phase.")
            return

        if not await self.auto_keys("First Floor", client):
            print("[KEY] All Keys stopped after the First Floor phase.")
            return

        print("[KEY] All Keys complete.")

    async def get_wisps(self, entity_name: str = "Raid_MS_Shadow_Wisp_01", min_z: float = None, client=None) -> list[list[str, XYZ, DynamicClientObject]]:
        client = client or self.foreground_client
        if client:
            entity_list = await client.get_base_entities_with_name(entity_name)
            if not entity_list:
                return

            wisp_data = []
            for i, wisp in enumerate(entity_list):
                try:
                    wisp_pos = await wisp.location()
                except Exception:
                    continue  # wisp despawned between listing and reading, skip it
                if not wisp_pos:
                    continue

                if min_z is not None and (wisp_pos.z < min_z or not wisp_in_box(wisp_pos)):
                    continue

                label_pos = XYZ(round(wisp_pos.x), round(wisp_pos.y), round(wisp_pos.z))

                wisp_data.append([f"Wisp {i+1}", label_pos, wisp])

            return wisp_data or None

    async def find_wisps_from_staging(self, entity_name: str, min_z: float = None, client=None):
        client = client or self.foreground_client
        if not client:
            return None
        for staging in WISP_STAGING_POINTS:
            await client.teleport(staging)
            await asyncio.sleep(0.5)
            wisps = await self.get_wisps(entity_name, min_z, client)
            if wisps:
                return wisps
        return None

    async def wisp_teleport(self, object: DynamicClientObject, use_staging: bool = False, return_to: XYZ = None, client=None):
        client = client or self.foreground_client
        if not client:
            return

        original_location = return_to or await client.body.position()
        min_z = self.read_config()["wisp_min_z"]

        try:
            try:
                wisp_pos = await object.location()
            except Exception:
                wisp_pos = None

            if not wisp_pos:
                print(f"{client.title} wisp is gone, returning to start")
                return

            if use_staging and (await client.body.position()).distance(wisp_pos) > WISP_DIRECT_RANGE:
                staging = min(WISP_STAGING_POINTS, key=lambda p: p.distance(wisp_pos))
                await client.teleport(staging)
                await asyncio.sleep(0.5)
                try:
                    wisp_pos = await object.location() or wisp_pos
                except Exception:
                    print(f"{client.title} wisp despawned during staging, returning to start")
                    return

            if use_staging and (wisp_pos.z < min_z or not wisp_in_box(wisp_pos)):
                print(f"{client.title} wisp left the box or went under the map, returning to start")
                return

            await WorldsCollideTP(client, wisp_pos)

            hold = self.read_config()["wisp_hold_seconds"]
            if use_staging:
                end = time.monotonic() + hold
                while time.monotonic() < end:
                    try:
                        current = await object.location()
                    except Exception:
                        break
                    if not current:
                        break
                    if current.z < min_z or not wisp_in_box(current):
                        break
                    if (await client.body.position()).distance(current) > 40:
                        await client.teleport(current)
                    await asyncio.sleep(0.15)
            else:
                await asyncio.sleep(hold)
        finally:
            # always head back to where the button was pressed, even on an error, abort or vanished wisp
            await client.teleport(original_location)

    async def raid_drum_teleport(self):
        client = self.foreground_client
        if client:
            drum_list = await client.get_base_entities_with_name("Raid_LightPad")

            if not drum_list:
                print(f"{client.title} did not find Raid_LightPad.")
                return

            filtered_drums = []
            for drum in drum_list:
                drum_pos = await drum.location()
                if not any(self.are_xyzs_within_threshold(drum_pos, excluded) for excluded in excluded_drums):
                    filtered_drums.append(drum)

            if len(filtered_drums) > 0:
                drum = filtered_drums[0]

                await client.teleport(await drum.location())

    async def auto_raid_drums(self):
        client = self.foreground_client
        if client:
            try:
                for i in range(8):
                    filtered_drums = []
                    while filtered_drums == []:
                        drum_list = await client.get_base_entities_with_name("Raid_LightPad")
                        for drum in drum_list:
                            drum_pos = await drum.location()
                            if not any(self.are_xyzs_within_threshold(drum_pos, excluded) for excluded in excluded_drums):
                                filtered_drums.append(drum)
                        await asyncio.sleep(0.1)

                    if filtered_drums != []:
                        target_drum = filtered_drums[0]

                        target_drum_gid = await target_drum.global_id_full()

                        await client.teleport(await drum.location())

                        while True:
                            current_drums = await client.get_base_entities_with_name("Raid_LightPad")
                            current_drum_gids = [await drum.global_id_full() for drum in current_drums]

                            if target_drum_gid not in current_drum_gids:
                                break
                            await asyncio.sleep(0.1)

                        print(f"{client.title} activated drum {i + 1}.")

                print(f"[AUTO DRUMS] completed drums.")

            except asyncio.CancelledError:
                print(f"[AUTO DRUMS] cancelled at drum #{i + 1}.")
