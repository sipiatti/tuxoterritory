"""JSON zone schema, tile definitions, and map discovery for Tuxo Territory v0.2."""
from __future__ import annotations

from dataclasses import dataclass, field
import json
import os
from typing import Any

BUILTIN_MAPS_DIR = os.path.join(os.path.dirname(__file__), "maps")
USER_MAPS_DIR = os.path.join(os.path.expanduser("~"), ".local", "share", "tuxoterritory", "maps")

TILE_ORDER: list[str] = [
    "snow",
    "ice",
    "water",
    "road",
    "floor",
    "bridge",
    "bridge_broken",
    "wall",
    "bunker_wall",
    "rock",
    "pine",
    "sandbag",
    "crate",
    "barrel",
    "door_closed",
    "door_open",
    "gate_locked",
    "fuel_tank",
    "portal",
    "dungeon_entrance",
    "sand",
    "sandstone_wall",
    "oasis_water",
    "palm",
    "pump_broken",
    "pump_fixed",
    "pak_gun",
    "cobble",
    "bank_floor",
    "tank_broken",
    "tank_fixed",
    "gold_crate",
    "escape_truck",
]

TILE_DEFS: dict[str, dict[str, Any]] = {
    "snow":             {"walkable": True,  "opaque": False, "blocks_shot": False, "cover": 0, "minimap": (222, 236, 248)},
    "ice":              {"walkable": True,  "opaque": False, "blocks_shot": False, "cover": 0, "minimap": (166, 218, 244)},
    "water":            {"walkable": False, "opaque": False, "blocks_shot": False, "cover": 0, "minimap": (64, 134, 198)},
    "road":             {"walkable": True,  "opaque": False, "blocks_shot": False, "cover": 0, "minimap": (196, 204, 218)},
    "floor":            {"walkable": True,  "opaque": False, "blocks_shot": False, "cover": 0, "minimap": (188, 178, 168)},
    "bridge":           {"walkable": True,  "opaque": False, "blocks_shot": False, "cover": 0, "minimap": (182, 138, 94)},
    "bridge_broken":    {"walkable": False, "opaque": False, "blocks_shot": False, "cover": 0, "minimap": (128, 88, 62)},
    "wall":             {"walkable": False, "opaque": True,  "blocks_shot": True,  "cover": 2, "minimap": (102, 114, 136)},
    "bunker_wall":      {"walkable": False, "opaque": True,  "blocks_shot": True,  "cover": 2, "minimap": (78, 90, 108)},
    "rock":             {"walkable": False, "opaque": True,  "blocks_shot": True,  "cover": 2, "minimap": (126, 144, 168)},
    "pine":             {"walkable": False, "opaque": True,  "blocks_shot": False, "cover": 1, "minimap": (64, 142, 104)},
    "sandbag":          {"walkable": False, "opaque": False, "blocks_shot": False, "cover": 1, "minimap": (204, 186, 132)},
    "crate":            {"walkable": False, "opaque": False, "blocks_shot": False, "cover": 1, "minimap": (186, 142, 86)},
    "barrel":           {"walkable": False, "opaque": False, "blocks_shot": False, "cover": 1, "minimap": (214, 92, 96)},
    "door_closed":      {"walkable": False, "opaque": True,  "blocks_shot": True,  "cover": 2, "minimap": (152, 116, 78)},
    "door_open":        {"walkable": True,  "opaque": False, "blocks_shot": False, "cover": 0, "minimap": (196, 164, 122)},
    "gate_locked":      {"walkable": False, "opaque": True,  "blocks_shot": True,  "cover": 2, "minimap": (212, 144, 64)},
    "fuel_tank":        {"walkable": False, "opaque": False, "blocks_shot": True,  "cover": 1, "minimap": (236, 92, 68)},
    "portal":           {"walkable": True,  "opaque": False, "blocks_shot": False, "cover": 0, "minimap": (88, 212, 198)},
    "dungeon_entrance": {"walkable": True,  "opaque": False, "blocks_shot": False, "cover": 0, "minimap": (158, 116, 224)},
    "sand":             {"walkable": True,  "opaque": False, "blocks_shot": False, "cover": 0, "minimap": (240, 218, 168)},
    "sandstone_wall":   {"walkable": False, "opaque": True,  "blocks_shot": True,  "cover": 2, "minimap": (192, 148, 96)},
    "oasis_water":      {"walkable": False, "opaque": False, "blocks_shot": False, "cover": 0, "minimap": (56, 186, 194)},
    "palm":             {"walkable": False, "opaque": True,  "blocks_shot": False, "cover": 1, "minimap": (78, 168, 92)},
    "pump_broken":      {"walkable": False, "opaque": False, "blocks_shot": False, "cover": 1, "minimap": (168, 112, 82)},
    "pump_fixed":       {"walkable": False, "opaque": False, "blocks_shot": False, "cover": 1, "minimap": (72, 196, 178)},
    "pak_gun":          {"walkable": False, "opaque": False, "blocks_shot": True,  "cover": 1, "minimap": (224, 98, 72)},
    "cobble":           {"walkable": True,  "opaque": False, "blocks_shot": False, "cover": 0, "minimap": (184, 192, 204)},
    "bank_floor":       {"walkable": True,  "opaque": False, "blocks_shot": False, "cover": 0, "minimap": (236, 232, 222)},
    "tank_broken":      {"walkable": False, "opaque": False, "blocks_shot": True,  "cover": 2, "minimap": (122, 134, 112)},
    "tank_fixed":       {"walkable": False, "opaque": False, "blocks_shot": True,  "cover": 2, "minimap": (92, 168, 118)},
    "gold_crate":       {"walkable": False, "opaque": False, "blocks_shot": False, "cover": 1, "minimap": (244, 198, 62)},
    "escape_truck":     {"walkable": False, "opaque": False, "blocks_shot": True,  "cover": 2, "minimap": (96, 148, 212)},
}

SPAWN_TYPES: list[str] = [
    "player_start",
    "guard",
    "rifleman",
    "officer",
    "boss",
    "fish_medkit",
    "snow_ammo",
    "ice_ammo",
    "grenade",
    "armor_vest",
    "spreader_pickup",
    "repair_kit",
    "key_item",
    "dynamite",
    "portal",
    "npc",
    "dungeon_entrance",
    "objective_marker",
]


def is_walkable(tile: str) -> bool:
    return bool(TILE_DEFS.get(tile, TILE_DEFS["snow"])["walkable"])


def is_opaque(tile: str) -> bool:
    return bool(TILE_DEFS.get(tile, TILE_DEFS["snow"])["opaque"])


def blocks_shot(tile: str) -> bool:
    return bool(TILE_DEFS.get(tile, TILE_DEFS["snow"])["blocks_shot"])


def tile_cover_level(tile: str) -> int:
    return int(TILE_DEFS.get(tile, TILE_DEFS["snow"])["cover"])


@dataclass
class PortalSpec:
    x: int
    y: int
    target_zone: str
    target_x: int
    target_y: int
    label_hu: str = "Átjáró"
    label_en: str = "Portal"

    def to_dict(self) -> dict[str, Any]:
        return {
            "x": self.x,
            "y": self.y,
            "target_zone": self.target_zone,
            "target_x": self.target_x,
            "target_y": self.target_y,
            "label_hu": self.label_hu,
            "label_en": self.label_en,
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "PortalSpec":
        return cls(
            x=int(d["x"]),
            y=int(d["y"]),
            target_zone=str(d.get("target_zone", "")),
            target_x=int(d.get("target_x", 1)),
            target_y=int(d.get("target_y", 1)),
            label_hu=str(d.get("label_hu", "Átjáró")),
            label_en=str(d.get("label_en", "Portal")),
        )


@dataclass
class SpawnSpec:
    type: str
    x: int
    y: int
    facing: str = "E"
    patrol: list[list[int]] = field(default_factory=list)
    meta: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {
            "type": self.type,
            "x": self.x,
            "y": self.y,
            "facing": self.facing,
        }
        if self.patrol:
            out["patrol"] = self.patrol
        if self.meta:
            out["meta"] = self.meta
        return out

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "SpawnSpec":
        return cls(
            type=str(d["type"]),
            x=int(d["x"]),
            y=int(d["y"]),
            facing=str(d.get("facing", "E")),
            patrol=[[int(p[0]), int(p[1])] for p in d.get("patrol", [])],
            meta=dict(d.get("meta", {})),
        )


@dataclass
class ZoneData:
    id: str
    name_hu: str
    name_en: str
    width: int
    height: int
    theme: str = "snow_camp"
    tiles: list[list[str]] = field(default_factory=list)
    portals: list[PortalSpec] = field(default_factory=list)
    spawns: list[SpawnSpec] = field(default_factory=list)

    def in_bounds(self, x: int, y: int) -> bool:
        return 0 <= x < self.width and 0 <= y < self.height

    def get_tile(self, x: int, y: int) -> str:
        if not self.in_bounds(x, y):
            return "rock"
        return self.tiles[y][x]

    def set_tile(self, x: int, y: int, code: str) -> None:
        if self.in_bounds(x, y) and code in TILE_DEFS:
            self.tiles[y][x] = code

    def get_player_start(self) -> tuple[int, int]:
        for sp in self.spawns:
            if sp.type == "player_start":
                return (sp.x, sp.y)
        for y in range(self.height):
            for x in range(self.width):
                if is_walkable(self.tiles[y][x]):
                    return (x, y)
        return (1, 1)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name_hu": self.name_hu,
            "name_en": self.name_en,
            "width": self.width,
            "height": self.height,
            "theme": self.theme,
            "tiles": [list(row) for row in self.tiles],
            "portals": [p.to_dict() for p in self.portals],
            "spawns": [s.to_dict() for s in self.spawns],
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "ZoneData":
        width = int(d["width"])
        height = int(d["height"])
        raw_tiles = d["tiles"]
        tiles: list[list[str]] = []
        for y in range(height):
            row = list(raw_tiles[y]) if y < len(raw_tiles) else ["snow"] * width
            if len(row) < width:
                row.extend(["snow"] * (width - len(row)))
            tiles.append([t if t in TILE_DEFS else "snow" for t in row[:width]])
        return cls(
            id=str(d["id"]),
            name_hu=str(d.get("name_hu", d["id"])),
            name_en=str(d.get("name_en", d["id"])),
            width=width,
            height=height,
            theme=str(d.get("theme", "snow_camp")),
            tiles=tiles,
            portals=[PortalSpec.from_dict(p) for p in d.get("portals", [])],
            spawns=[SpawnSpec.from_dict(s) for s in d.get("spawns", [])],
        )

    def clone(self) -> "ZoneData":
        return ZoneData.from_dict(self.to_dict())

    def validate(self) -> list[str]:
        errors: list[str] = []
        if self.width < 8 or self.height < 8:
            errors.append("Map dimensions must be at least 8x8.")
        if len(self.tiles) != self.height:
            errors.append("Tile rows do not match height.")
        for y, row in enumerate(self.tiles):
            if len(row) != self.width:
                errors.append(f"Row {y} width mismatch.")
                break
            for x, t in enumerate(row):
                if t not in TILE_DEFS:
                    errors.append(f"Unknown tile '{t}' at ({x},{y}).")
        for p in self.portals:
            if not self.in_bounds(p.x, p.y):
                errors.append(f"Portal out of bounds at ({p.x},{p.y}).")
            elif not is_walkable(self.get_tile(p.x, p.y)):
                errors.append(f"Portal at ({p.x},{p.y}) is on non-walkable tile.")
        for s in self.spawns:
            if not self.in_bounds(s.x, s.y):
                errors.append(f"Spawn {s.type} out of bounds at ({s.x},{s.y}).")
        return errors

    def save_json(self, path: str) -> None:
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self.to_dict(), f, ensure_ascii=False, indent=2)

    @classmethod
    def load_json(cls, path: str) -> "ZoneData":
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return cls.from_dict(data)


def make_blank_zone(
    zone_id: str = "custom_zone",
    width: int = 32,
    height: int = 22,
    name_hu: str = "Új antarktiszi zóna",
    name_en: str = "New Antarctic Zone",
) -> ZoneData:
    tiles = [["snow" for _ in range(width)] for _ in range(height)]
    for x in range(width):
        tiles[0][x] = "rock"
        tiles[height - 1][x] = "rock"
    for y in range(height):
        tiles[y][0] = "rock"
        tiles[y][width - 1] = "rock"
    return ZoneData(
        id=zone_id,
        name_hu=name_hu,
        name_en=name_en,
        width=width,
        height=height,
        theme="snow_camp",
        tiles=tiles,
        portals=[],
        spawns=[SpawnSpec(type="player_start", x=3, y=height // 2, facing="E")],
    )


def list_all_maps() -> list[tuple[str, str, bool]]:
    results: list[tuple[str, str, bool]] = []
    for directory, is_builtin in ((BUILTIN_MAPS_DIR, True), (USER_MAPS_DIR, False)):
        if not os.path.isdir(directory):
            continue
        for fname in sorted(os.listdir(directory)):
            if fname.endswith(".json"):
                zid = fname[:-5]
                results.append((zid, os.path.join(directory, fname), is_builtin))
    return results


def find_zone_path(zone_id: str) -> str | None:
    for directory in (BUILTIN_MAPS_DIR, USER_MAPS_DIR):
        candidate = os.path.join(directory, f"{zone_id}.json")
        if os.path.isfile(candidate):
            return candidate
    return None
