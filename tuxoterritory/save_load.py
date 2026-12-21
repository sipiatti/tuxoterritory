"""Full persistent JSON campaign Save / Load system for Tuxo Territory v0.3.0."""
from __future__ import annotations

from datetime import datetime
import json
import os
from typing import TYPE_CHECKING, Any

from .entities import Enemy, NPC, Pickup, Player
from .map_data import PortalSpec, SpawnSpec, ZoneData
from .quests import QuestState

if TYPE_CHECKING:
    from .world import WorldState, ZoneRuntime

SAVES_DIR = os.path.join(os.path.expanduser("~"), ".local", "share", "tuxoterritory", "saves")
SLOT_NAMES = ["slot_1", "slot_2", "slot_3", "quicksave"]


def _slot_path(slot_name: str, saves_dir: str = SAVES_DIR) -> str:
    return os.path.join(saves_dir, f"{slot_name}.json")


def _serialize_enemy(e: Enemy) -> dict[str, Any]:
    return {
        "eid": e.eid,
        "kind": e.kind,
        "x": e.x,
        "y": e.y,
        "hp": e.hp,
        "max_hp": e.max_hp,
        "attack_range": e.attack_range,
        "dmg_min": e.dmg_min,
        "dmg_max": e.dmg_max,
        "accuracy": e.accuracy,
        "vision": e.vision,
        "burst": e.burst,
        "is_boss": e.is_boss,
        "xp_reward": e.xp_reward,
        "facing": e.facing,
        "state": e.state,
        "patrol": [[p[0], p[1]] for p in e.patrol],
        "patrol_idx": e.patrol_idx,
        "last_seen": list(e.last_seen) if e.last_seen else None,
    }


def _deserialize_enemy(d: dict[str, Any]) -> Enemy:
    ls = d.get("last_seen")
    return Enemy(
        eid=int(d["eid"]),
        kind=str(d["kind"]),
        x=int(d["x"]),
        y=int(d["y"]),
        hp=int(d["hp"]),
        max_hp=int(d["max_hp"]),
        attack_range=int(d["attack_range"]),
        dmg_min=int(d["dmg_min"]),
        dmg_max=int(d["dmg_max"]),
        accuracy=int(d["accuracy"]),
        vision=int(d["vision"]),
        burst=int(d.get("burst", 1)),
        is_boss=bool(d.get("is_boss", False)),
        xp_reward=int(d.get("xp_reward", 20)),
        facing=str(d.get("facing", "W")),
        state=str(d.get("state", "idle")),
        patrol=[(int(p[0]), int(p[1])) for p in d.get("patrol", [])],
        patrol_idx=int(d.get("patrol_idx", 0)),
        last_seen=(int(ls[0]), int(ls[1])) if ls else None,
    )


def _serialize_npc(n: NPC) -> dict[str, Any]:
    return {
        "npc_id": n.npc_id,
        "role": n.role,
        "x": n.x,
        "y": n.y,
        "facing": n.facing,
        "recruited": n.recruited,
        "hp": n.hp,
        "max_hp": n.max_hp,
        "attack_range": n.attack_range,
        "dmg_min": n.dmg_min,
        "dmg_max": n.dmg_max,
        "accuracy": n.accuracy,
        "heal_cooldown": n.heal_cooldown,
    }


def _deserialize_npc(d: dict[str, Any]) -> NPC:
    return NPC(
        npc_id=str(d["npc_id"]),
        role=str(d["role"]),
        x=int(d["x"]),
        y=int(d["y"]),
        facing=str(d.get("facing", "E")),
        recruited=bool(d.get("recruited", False)),
        hp=int(d.get("hp", 75)),
        max_hp=int(d.get("max_hp", 75)),
        attack_range=int(d.get("attack_range", 7)),
        dmg_min=int(d.get("dmg_min", 6)),
        dmg_max=int(d.get("dmg_max", 10)),
        accuracy=int(d.get("accuracy", 76)),
        heal_cooldown=int(d.get("heal_cooldown", 0)),
    )


def serialize_world(world: "WorldState") -> dict[str, Any]:
    p = world.player
    q = world.quests
    cur = world.zone.data
    zones_out: dict[str, Any] = {}
    for zid, zrt in world.zones.items():
        zones_out[zid] = {
            "data": zrt.data.to_dict(),
            "explored": [[x, y] for (x, y) in sorted(zrt.explored)],
            "enemies": [_serialize_enemy(e) for e in zrt.enemies],
            "npcs": [_serialize_npc(n) for n in zrt.npcs],
            "pickups": [{"x": pk.x, "y": pk.y, "kind": pk.kind} for pk in zrt.pickups],
            "portals": [pt.to_dict() for pt in zrt.portals],
            "dungeon_entries": [[x, y, did] for (x, y), did in zrt.dungeon_entries.items()],
            "fuel_tanks": [[x, y, hp] for (x, y), hp in zrt.fuel_tanks.items()],
            "markers": [m.to_dict() for m in zrt.markers],
        }

    return {
        "version": "0.3.0",
        "meta": {
            "saved_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
            "zone_id": world.current_zone_id,
            "zone_name_hu": cur.name_hu,
            "zone_name_en": cur.name_en,
            "level": p.level,
            "turns": p.turns,
            "kills": p.kills,
        },
        "current_zone_id": world.current_zone_id,
        "companions_follow": world.companions_follow,
        "game_over": world.game_over,
        "victory": world.victory,
        "player": {
            "x": p.x,
            "y": p.y,
            "hp": p.hp,
            "max_hp": p.max_hp,
            "armor": p.armor,
            "max_armor": p.max_armor,
            "xp": p.xp,
            "level": p.level,
            "xp_next": p.xp_next,
            "perks": list(p.perks),
            "owned_weapons": list(p.owned_weapons),
            "weapon_key": p.weapon_key,
            "mag": dict(p.mag),
            "reserve": dict(p.reserve),
            "grenades": p.grenades,
            "max_grenades": p.max_grenades,
            "items": sorted(p.items),
            "dungeons_cleared": sorted(p.dungeons_cleared),
            "kills": p.kills,
            "turns": p.turns,
            "facing": p.facing,
        },
        "quests": {
            "campaign_id": q.campaign_id,
            "talked_commander": q.talked_commander,
            "bridge_repaired": q.bridge_repaired,
            "has_breach_item": q.has_breach_item,
            "gate_breached": q.gate_breached,
            "tanks_destroyed": q.tanks_destroyed,
            "tanks_total": q.tanks_total,
            "gold_collected": q.gold_collected,
            "gold_loaded": q.gold_loaded,
            "boss_defeated": q.boss_defeated,
        },
        "companions": [_serialize_npc(c) for c in world.companions],
        "zones": zones_out,
        "log": [[msg, list(col)] for msg, col in world.log[-30:]],
    }


def restore_world(world: "WorldState", payload: dict[str, Any]) -> None:
    from .world import ZoneRuntime

    pd = payload["player"]
    world.player = Player(
        x=int(pd["x"]),
        y=int(pd["y"]),
        hp=int(pd["hp"]),
        max_hp=int(pd["max_hp"]),
        armor=int(pd.get("armor", 0)),
        max_armor=int(pd.get("max_armor", 50)),
        xp=int(pd.get("xp", 0)),
        level=int(pd.get("level", 1)),
        xp_next=int(pd.get("xp_next", 60)),
        perks=list(pd.get("perks", [])),
        owned_weapons=list(pd.get("owned_weapons", ["icicle", "pistol", "rifle"])),
        weapon_key=str(pd.get("weapon_key", "pistol")),
        mag={k: int(v) for k, v in pd.get("mag", {}).items()},
        reserve={k: int(v) for k, v in pd.get("reserve", {}).items()},
        grenades=int(pd.get("grenades", 2)),
        max_grenades=int(pd.get("max_grenades", 3)),
        items=set(pd.get("items", [])),
        dungeons_cleared=set(pd.get("dungeons_cleared", [])),
        kills=int(pd.get("kills", 0)),
        turns=int(pd.get("turns", 0)),
        facing=str(pd.get("facing", "E")),
    )

    qd = payload.get("quests", {})
    world.quests = QuestState(
        campaign_id=str(qd.get("campaign_id", payload.get("campaign_id", "fueldump"))),
        talked_commander=bool(qd.get("talked_commander", False)),
        bridge_repaired=bool(qd.get("bridge_repaired", False)),
        has_breach_item=bool(qd.get("has_breach_item", False)),
        gate_breached=bool(qd.get("gate_breached", False)),
        tanks_destroyed=int(qd.get("tanks_destroyed", 0)),
        tanks_total=int(qd.get("tanks_total", 3)),
        gold_collected=int(qd.get("gold_collected", 0)),
        gold_loaded=bool(qd.get("gold_loaded", False)),
        boss_defeated=bool(qd.get("boss_defeated", False)),
    )

    world.companions = [_deserialize_npc(c) for c in payload.get("companions", [])]
    world.companions_follow = bool(payload.get("companions_follow", True))
    world.game_over = bool(payload.get("game_over", False))
    world.victory = bool(payload.get("victory", False))
    world.playtest_mode = False
    world.active_dialogue = None
    world.pending_perk_choices = []
    world.tracers.clear()
    world.floats.clear()
    world.blasts.clear()

    world.zones.clear()
    for zid, zd in payload["zones"].items():
        zdata = ZoneData.from_dict(zd["data"])
        zrt = ZoneRuntime(
            data=zdata,
            explored={(int(x), int(y)) for x, y in zd.get("explored", [])},
            enemies=[_deserialize_enemy(e) for e in zd.get("enemies", [])],
            npcs=[_deserialize_npc(n) for n in zd.get("npcs", [])],
            pickups=[Pickup(x=int(pk["x"]), y=int(pk["y"]), kind=str(pk["kind"])) for pk in zd.get("pickups", [])],
            portals=[PortalSpec.from_dict(pt) for pt in zd.get("portals", [])],
            dungeon_entries={(int(x), int(y)): str(did) for x, y, did in zd.get("dungeon_entries", [])},
            fuel_tanks={(int(x), int(y)): int(hp) for x, y, hp in zd.get("fuel_tanks", [])},
            markers=[SpawnSpec.from_dict(m) for m in zd.get("markers", [])],
        )
        world.zones[zid] = zrt

    world.current_zone_id = str(payload["current_zone_id"])
    world.log = [(str(m), (int(c[0]), int(c[1]), int(c[2]))) for m, c in payload.get("log", [])]
    world.recompute_fov()


def save_world(world: "WorldState", slot_name: str, saves_dir: str = SAVES_DIR) -> str:
    os.makedirs(saves_dir, exist_ok=True)
    path = _slot_path(slot_name, saves_dir)
    payload = serialize_world(world)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    return path


def load_world(world: "WorldState", slot_name: str, saves_dir: str = SAVES_DIR) -> bool:
    path = _slot_path(slot_name, saves_dir)
    if not os.path.isfile(path):
        return False
    with open(path, "r", encoding="utf-8") as f:
        payload = json.load(f)
    restore_world(world, payload)
    return True


def list_save_slots(saves_dir: str = SAVES_DIR) -> list[dict[str, Any]]:
    """Return metadata dicts for slot_1, slot_2, slot_3, quicksave."""
    out: list[dict[str, Any]] = []
    for slot in SLOT_NAMES:
        path = _slot_path(slot, saves_dir)
        if os.path.isfile(path):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    d = json.load(f)
                meta = dict(d.get("meta", {}))
                meta["slot"] = slot
                meta["exists"] = True
                meta.setdefault("campaign_id", d.get("campaign_id", d.get("quests", {}).get("campaign_id", "fueldump")))
                meta["mtime"] = os.path.getmtime(path)
                out.append(meta)
                continue
            except Exception:
                pass
        out.append({"slot": slot, "exists": False, "mtime": 0.0})
    return out


def find_latest_save(saves_dir: str = SAVES_DIR) -> str | None:
    slots = [s for s in list_save_slots(saves_dir) if s.get("exists")]
    if not slots:
        return None
    slots.sort(key=lambda s: float(s.get("mtime", 0.0)), reverse=True)
    return str(slots[0]["slot"])
