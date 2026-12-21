"""On-the-fly procedural mini-dungeon generator for all 3 episodes (v0.4.0)."""
from __future__ import annotations

from collections import deque
import random

from .map_data import PortalSpec, SpawnSpec, ZoneData, is_walkable


DUNGEON_SPECS: dict[str, dict] = {
    "ice_cellar": {
        "name_hu": "Jégpince (Ellátmány raktár)",
        "name_en": "Ice Supply Cellar",
        "boss_kind": "cellar_warden",
        "quest_items": ["repair_kit"],
        "bonus": "armor_vest",
        "wall": "bunker_wall",
        "floor": "floor",
        "theme": "bunker",
    },
    "munitions_bunker": {
        "name_hu": "Bunker Raktár (Lőszerraktár)",
        "name_en": "Underground Munitions Bunker",
        "boss_kind": "bunker_captain",
        "quest_items": ["key_item", "dynamite"],
        "bonus": "spreader_pickup",
        "wall": "bunker_wall",
        "floor": "floor",
        "theme": "bunker",
    },
    "ancient_cistern": {
        "name_hu": "Ősi Ciszterna (Oázis)",
        "name_en": "Ancient Cistern",
        "boss_kind": "cistern_warden",
        "quest_items": ["repair_kit"],
        "bonus": "armor_vest",
        "wall": "sandstone_wall",
        "floor": "sand",
        "theme": "oasis",
    },
    "desert_catacombs": {
        "name_hu": "Sivatagi Katakombák",
        "name_en": "Desert Catacombs",
        "boss_kind": "catacomb_captain",
        "quest_items": ["key_item", "dynamite"],
        "bonus": "spreader_pickup",
        "wall": "sandstone_wall",
        "floor": "sand",
        "theme": "oasis",
    },
    "repair_garage": {
        "name_hu": "Földalatti Szerelőműhely",
        "name_en": "Underground Repair Garage",
        "boss_kind": "garage_foreman",
        "quest_items": ["repair_kit"],
        "bonus": "armor_vest",
        "wall": "bunker_wall",
        "floor": "cobble",
        "theme": "goldrush",
    },
    "bank_sewers": {
        "name_hu": "Bankcsatorna (Alagút)",
        "name_en": "Bank Sewers",
        "boss_kind": "sewer_captain",
        "quest_items": ["key_item", "dynamite"],
        "bonus": "spreader_pickup",
        "wall": "bunker_wall",
        "floor": "floor",
        "theme": "goldrush",
    },
}


def _carve_h(tiles: list[list[str]], x1: int, x2: int, y: int, floor_tile: str) -> None:
    for x in range(min(x1, x2), max(x1, x2) + 1):
        tiles[y][x] = floor_tile


def _carve_v(tiles: list[list[str]], y1: int, y2: int, x: int, floor_tile: str) -> None:
    for y in range(min(y1, y2), max(y1, y2) + 1):
        tiles[y][x] = floor_tile


def _bfs_reachable(zone: ZoneData, sx: int, sy: int) -> set[tuple[int, int]]:
    seen: set[tuple[int, int]] = {(sx, sy)}
    q: deque[tuple[int, int]] = deque([(sx, sy)])
    while q:
        x, y = q.popleft()
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = x + dx, y + dy
            if not zone.in_bounds(nx, ny) or (nx, ny) in seen:
                continue
            t = zone.get_tile(nx, ny)
            if is_walkable(t) or t == "door_closed":
                seen.add((nx, ny))
                q.append((nx, ny))
    return seen


def generate_mini_dungeon(
    dungeon_id: str,
    return_zone_id: str,
    return_x: int,
    return_y: int,
    *,
    seed: int | None = None,
) -> ZoneData:
    """Generate a connected 30x22 themed mini-dungeon on the fly."""
    spec = DUNGEON_SPECS.get(dungeon_id, DUNGEON_SPECS["munitions_bunker"])
    wall_tile = spec["wall"]
    floor_tile = spec["floor"]

    rng = random.Random(seed)
    w, h = 30, 22
    tiles = [[wall_tile for _ in range(w)] for _ in range(h)]

    rooms: list[tuple[int, int, int, int]] = []
    for _ in range(60):
        rw = rng.randint(5, 8)
        rh = rng.randint(4, 6)
        rx = rng.randint(2, w - rw - 3)
        ry = rng.randint(2, h - rh - 3)
        overlap = False
        for ox, oy, orw, orh in rooms:
            if rx <= ox + orw + 1 and rx + rw + 1 >= ox and ry <= oy + orh + 1 and ry + rh + 1 >= oy:
                overlap = True
                break
        if not overlap:
            rooms.append((rx, ry, rw, rh))
            for y in range(ry, ry + rh):
                for x in range(rx, rx + rw):
                    tiles[y][x] = floor_tile
        if len(rooms) >= 6:
            break

    if len(rooms) < 3:
        rooms = [(2, 2, 6, 5), (12, 8, 6, 5), (21, 13, 6, 5)]
        for rx, ry, rw, rh in rooms:
            for y in range(ry, ry + rh):
                for x in range(rx, rx + rw):
                    tiles[y][x] = floor_tile

    rooms.sort(key=lambda r: r[0] + r[1] * 0.3)

    centers = [(rx + rw // 2, ry + rh // 2) for (rx, ry, rw, rh) in rooms]
    for i in range(1, len(centers)):
        x0, y0 = centers[i - 1]
        x1, y1 = centers[i]
        if rng.random() < 0.5:
            _carve_h(tiles, x0, x1, y0, floor_tile)
            _carve_v(tiles, y0, y1, x1, floor_tile)
        else:
            _carve_v(tiles, y0, y1, x0, floor_tile)
            _carve_h(tiles, x0, x1, y1, floor_tile)

    ex, ey = centers[0]
    px = max(rooms[0][0], ex - 1)
    py = ey
    tiles[py][px] = "portal"
    start_x = min(rooms[0][0] + rooms[0][2] - 1, px + 1)
    start_y = py

    spawns: list[SpawnSpec] = [SpawnSpec(type="player_start", x=start_x, y=start_y, facing="E")]

    for idx in range(1, len(rooms) - 1):
        rx, ry, rw, rh = rooms[idx]
        cx, cy = centers[idx]
        cover_x = rx + 1
        cover_y = ry + 1
        if (cover_x, cover_y) != (cx, cy):
            tiles[cover_y][cover_x] = rng.choice(["crate", "sandbag", "barrel"])
        ekind = "rifleman" if (idx % 2 == 0) else "guard"
        spawns.append(
            SpawnSpec(
                type=ekind,
                x=cx,
                y=cy,
                facing="W",
                patrol=[[cx, cy], [min(rx + rw - 1, cx + 1), cy]],
            )
        )
        pkind = ["snow_ammo", "fish_medkit", "ice_ammo"][idx % 3]
        pick_x = rx + rw - 1
        pick_y = ry + rh - 1
        if is_walkable(tiles[pick_y][pick_x]) and (pick_x, pick_y) != (cx, cy):
            spawns.append(SpawnSpec(type=pkind, x=pick_x, y=pick_y))

    brx, bry, brw, brh = rooms[-1]
    bcx, bcy = centers[-1]
    spawns.append(SpawnSpec(type="boss", x=bcx, y=bcy, facing="W", meta={"boss_kind": spec["boss_kind"]}))

    item_spots = [
        (brx + brw - 1, bry),
        (brx + brw - 1, bry + brh - 1),
        (brx, bry + brh - 1),
    ]
    quest_items = list(spec["quest_items"])
    for q_idx, q_item in enumerate(quest_items):
        ix, iy = item_spots[q_idx % len(item_spots)]
        tiles[iy][ix] = floor_tile
        spawns.append(SpawnSpec(type=q_item, x=ix, y=iy))
    bx, by = item_spots[len(quest_items) % len(item_spots)]
    tiles[by][bx] = floor_tile
    spawns.append(SpawnSpec(type=spec["bonus"], x=bx, y=by))

    portals = [
        PortalSpec(
            x=px,
            y=py,
            target_zone=return_zone_id,
            target_x=return_x,
            target_y=return_y,
            label_hu="Vissza a felszínre",
            label_en="Return to Surface",
        )
    ]

    zdata = ZoneData(
        id=f"dungeon_{dungeon_id}",
        name_hu=spec["name_hu"],
        name_en=spec["name_en"],
        width=w,
        height=h,
        theme=spec["theme"],
        tiles=tiles,
        portals=portals,
        spawns=spawns,
    )

    reach = _bfs_reachable(zdata, start_x, start_y)
    if (bcx, bcy) not in reach:
        _carve_h(zdata.tiles, start_x, bcx, start_y, floor_tile)
        _carve_v(zdata.tiles, start_y, bcy, bcx, floor_tile)

    return zdata
