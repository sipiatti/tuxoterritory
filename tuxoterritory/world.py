"""Live zone runtime, persistent world, quests, companions, dungeons, XP/perks & AoE combat (v0.3.0)."""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
import random
from typing import Callable

from .combat import (
    apply_player_damage,
    compute_ambient_cover,
    compute_directional_cover,
    compute_enemy_hit_chance,
    evaluate_player_shot,
    reload_player_weapon,
    resolve_damage,
)
from .dungeon_gen import generate_mini_dungeon
from .entities import (
    BlastRing,
    Enemy,
    FloatingText,
    NPC,
    PERK_IDS,
    Pickup,
    Player,
    TracerEffect,
    WEAPON_SLOTS,
    WEAPONS,
)
from .fov import compute_fov, has_line_of_sight, tile_distance
from .i18n import I18n
from .map_data import (
    PortalSpec,
    SpawnSpec,
    ZoneData,
    blocks_shot,
    find_zone_path,
    is_opaque,
    is_walkable,
)
from .quests import DialogueNode, QuestState, build_dialogue
from . import theme

PLAYER_FOV_RADIUS = 11
FUEL_TANK_HP = 30
GRENADE_RANGE = 7.5


@dataclass
class ZoneRuntime:
    data: ZoneData
    explored: set[tuple[int, int]] = field(default_factory=set)
    visible: set[tuple[int, int]] = field(default_factory=set)
    enemies: list[Enemy] = field(default_factory=list)
    npcs: list[NPC] = field(default_factory=list)
    pickups: list[Pickup] = field(default_factory=list)
    portals: list[PortalSpec] = field(default_factory=list)
    dungeon_entries: dict[tuple[int, int], str] = field(default_factory=dict)
    fuel_tanks: dict[tuple[int, int], int] = field(default_factory=dict)
    markers: list[SpawnSpec] = field(default_factory=list)

    @classmethod
    def from_zone_data(cls, zdata: ZoneData) -> "ZoneRuntime":
        z = zdata.clone()
        enemies: list[Enemy] = []
        npcs: list[NPC] = []
        pickups: list[Pickup] = []
        dungeon_entries: dict[tuple[int, int], str] = {}
        fuel_tanks: dict[tuple[int, int], int] = {}
        markers: list[SpawnSpec] = []
        eid = 1

        for y in range(z.height):
            for x in range(z.width):
                if z.tiles[y][x] in ("fuel_tank", "pak_gun"):
                    fuel_tanks[(x, y)] = FUEL_TANK_HP

        pickup_types = (
            "fish_medkit", "snow_ammo", "ice_ammo", "grenade",
            "repair_kit", "key_item", "dynamite", "armor_vest", "spreader_pickup",
        )
        for sp in z.spawns:
            if sp.type in ("guard", "rifleman", "officer"):
                enemies.append(Enemy.from_kind(eid, sp.type, sp.x, sp.y, sp.facing, sp.patrol))
                eid += 1
            elif sp.type == "boss":
                bkind = str(sp.meta.get("boss_kind", "dr_frost"))
                enemies.append(Enemy.from_kind(eid, bkind, sp.x, sp.y, sp.facing, sp.patrol))
                eid += 1
            elif sp.type == "npc":
                nid = str(sp.meta.get("npc_id", "commander_pengu"))
                npcs.append(NPC.from_npc_id(nid, sp.x, sp.y, sp.facing))
            elif sp.type in pickup_types:
                pickups.append(Pickup(x=sp.x, y=sp.y, kind=sp.type))
            elif sp.type == "dungeon_entrance":
                did = str(sp.meta.get("dungeon") or sp.meta.get("dungeon_id") or "ice_cellar")
                dungeon_entries[(sp.x, sp.y)] = did
                markers.append(sp)
            elif sp.type == "objective_marker":
                markers.append(sp)

        return cls(
            data=z,
            enemies=enemies,
            npcs=npcs,
            pickups=pickups,
            portals=list(z.portals),
            dungeon_entries=dungeon_entries,
            fuel_tanks=fuel_tanks,
            markers=markers,
        )

    def enemy_at(self, x: int, y: int) -> Enemy | None:
        for e in self.enemies:
            if e.alive and e.x == x and e.y == y:
                return e
        return None

    def npc_at(self, x: int, y: int) -> NPC | None:
        for n in self.npcs:
            if n.alive and n.x == x and n.y == y:
                return n
        return None

    def pickup_at(self, x: int, y: int) -> Pickup | None:
        for p in self.pickups:
            if p.x == x and p.y == y:
                return p
        return None

    def portal_at(self, x: int, y: int) -> PortalSpec | None:
        for p in self.portals:
            if p.x == x and p.y == y:
                return p
        return None


class WorldState:
    def __init__(
        self,
        i18n: I18n,
        sfx_callback: Callable[[str], None] | None = None,
        seed: int | None = None,
    ) -> None:
        self.i18n = i18n
        self.sfx = sfx_callback or (lambda _name: None)
        self.rng = random.Random(seed)
        self.zones: dict[str, ZoneRuntime] = {}
        self.current_zone_id: str = ""
        self.player: Player = Player(x=1, y=1)
        self.quests: QuestState = QuestState()
        self.companions: list[NPC] = []
        self.companions_follow: bool = True
        self.active_dialogue: DialogueNode | None = None
        self.pending_perk_choices: list[str] = []
        self.log: list[tuple[str, tuple[int, int, int]]] = []
        self.tracers: list[TracerEffect] = []
        self.floats: list[FloatingText] = []
        self.blasts: list[BlastRing] = []
        self.game_over: bool = False
        self.victory: bool = False
        self.playtest_mode: bool = False

    @property
    def zone(self) -> ZoneRuntime:
        return self.zones[self.current_zone_id]

    def has_companion_role(self, role: str) -> bool:
        return any(c.alive and c.role == role for c in self.companions)

    def companion_at(self, x: int, y: int) -> NPC | None:
        for c in self.companions:
            if c.alive and c.x == x and c.y == y:
                return c
        return None

    def add_log(self, msg: str, color: tuple[int, int, int] = theme.TEXT) -> None:
        self.log.append((msg, color))
        if len(self.log) > 80:
            self.log = self.log[-80:]

    def load_campaign(self, start_zone_id: str = "fueldump_01_camp", campaign_id: str | None = None) -> None:
        if campaign_id is None:
            if start_zone_id.startswith("oasis_"):
                campaign_id = "oasis"
            elif start_zone_id.startswith("goldrush_"):
                campaign_id = "goldrush"
            else:
                campaign_id = "fueldump"
        self.zones.clear()
        self.log.clear()
        self.tracers.clear()
        self.floats.clear()
        self.blasts.clear()
        self.companions.clear()
        self.companions_follow = True
        self.active_dialogue = None
        self.pending_perk_choices = []
        tanks_total = 2 if campaign_id in ("oasis", "goldrush") else 3
        self.quests = QuestState(campaign_id=campaign_id, tanks_total=tanks_total)
        self.game_over = False
        self.victory = False
        self.playtest_mode = False

        zrt = self._get_or_load_zone(start_zone_id)
        self.current_zone_id = zrt.data.id
        sx, sy = zrt.data.get_player_start()
        self.player = Player(x=sx, y=sy)
        self.recompute_fov()
        wkey = {
            "oasis": "log_welcome_oasis",
            "goldrush": "log_welcome_goldrush",
        }.get(campaign_id, "log_welcome")
        self.add_log(self.i18n.t(wkey), theme.INFO)

    def load_playtest(self, zdata: ZoneData) -> None:
        self.zones.clear()
        self.log.clear()
        self.tracers.clear()
        self.floats.clear()
        self.blasts.clear()
        self.companions.clear()
        self.companions_follow = True
        self.active_dialogue = None
        self.pending_perk_choices = []
        self.quests = QuestState()
        self.game_over = False
        self.victory = False
        self.playtest_mode = True

        zrt = ZoneRuntime.from_zone_data(zdata)
        self.zones[zrt.data.id] = zrt
        self.current_zone_id = zrt.data.id
        sx, sy = zrt.data.get_player_start()
        self.player = Player(x=sx, y=sy)
        self.recompute_fov()
        self.add_log(self.i18n.t("playtest_banner"), theme.ACCENT_PURPLE)

    def _get_or_load_zone(self, zone_id: str) -> ZoneRuntime:
        if zone_id in self.zones:
            return self.zones[zone_id]
        path = find_zone_path(zone_id)
        if path is None:
            raise FileNotFoundError(f"Zone not found: {zone_id}")
        zdata = ZoneData.load_json(path)
        zrt = ZoneRuntime.from_zone_data(zdata)
        self.zones[zone_id] = zrt
        return zrt

    def recompute_fov(self) -> None:
        zrt = self.zone
        vis = compute_fov(
            zrt.data.width,
            zrt.data.height,
            self.player.x,
            self.player.y,
            PLAYER_FOV_RADIUS,
            lambda x, y: is_opaque(zrt.data.get_tile(x, y)),
        )
        zrt.visible = vis
        zrt.explored.update(vis)

    def visible_enemies(self) -> list[Enemy]:
        zrt = self.zone
        vis = [e for e in zrt.enemies if e.alive and (e.x, e.y) in zrt.visible]
        vis.sort(key=lambda e: tile_distance(self.player.x, self.player.y, e.x, e.y))
        return vis

    def player_cover_info(self) -> tuple[int, str]:
        vis = self.visible_enemies()
        if vis:
            nearest = vis[0]
            pct, kind = compute_directional_cover(
                self.zone.data, self.player.x, self.player.y, nearest.x, nearest.y
            )
        else:
            pct, kind = compute_ambient_cover(self.zone.data, self.player.x, self.player.y)
        if pct > 0 and "tactical_cover" in self.player.perks:
            pct = min(75, pct + 15)
        return (pct, kind)

    # --- XP, Leveling & Perks ---

    def gain_xp(self, amount: int) -> bool:
        if amount <= 0 or self.game_over:
            return False
        self.player.xp += amount
        leveled = False
        while self.player.xp >= self.player.xp_next:
            self.player.xp -= self.player.xp_next
            self.player.level += 1
            self.player.xp_next = int(self.player.xp_next * 1.45) + 20
            leveled = True
            self.sfx("levelup")
            self.blasts.append(BlastRing(self.player.x, self.player.y, 2.2, theme.ACCENT_GOLD, 0.55, 0.55))
            self.floats.append(FloatingText(self.player.x, self.player.y, f"LV {self.player.level}!", theme.ACCENT_GOLD))
            self.add_log(self.i18n.t("log_levelup", level=self.player.level), theme.ACCENT_GOLD)
            available = [pid for pid in PERK_IDS if pid not in self.player.perks]
            if len(available) >= 3:
                self.pending_perk_choices = self.rng.sample(available, 3)
            elif available:
                self.pending_perk_choices = list(available)
            else:
                # All perks owned: grant automatic +10 max HP & heal
                self.player.max_hp += 10
                self.player.hp = min(self.player.max_hp, self.player.hp + 15)
        return leveled

    def apply_perk(self, perk_id: str) -> bool:
        if perk_id not in PERK_IDS:
            return False
        if perk_id not in self.player.perks:
            self.player.perks.append(perk_id)
        if perk_id == "iron_feathers":
            self.player.max_hp += 20
            self.player.hp = min(self.player.max_hp, self.player.hp + 20)
            self.sfx("heal")
        elif perk_id == "grenadier":
            self.player.max_grenades += 2
            self.player.grenades = min(self.player.max_grenades, self.player.grenades + 1)
            self.sfx("pickup")
        elif perk_id == "armored_penguin":
            self.player.max_armor += 15
            self.player.armor = min(self.player.max_armor, self.player.armor + 25)
            self.sfx("armor")
        elif perk_id == "quick_hands":
            for k in ("pistol", "rifle", "spreader"):
                self.player.mag[k] = self.player.effective_mag_size(k)
            self.sfx("reload")
        else:
            self.sfx("pickup")
        self.pending_perk_choices = []
        self.add_log(self.i18n.t("log_perk_picked", perk=self.i18n.t(f"perk_{perk_id}")), theme.ACCENT_GOLD)
        return True

    def choose_perk_index(self, idx: int) -> bool:
        if 0 <= idx < len(self.pending_perk_choices):
            return self.apply_perk(self.pending_perk_choices[idx])
        return False

    def toggle_companions_follow(self) -> bool:
        self.companions_follow = not self.companions_follow
        self.sfx("click")
        key = "log_comp_follow" if self.companions_follow else "log_comp_stay"
        self.add_log(self.i18n.t(key), theme.ACCENT_TEAL)
        return self.companions_follow

    def equip_slot(self, slot_index: int) -> None:
        if 0 <= slot_index < len(WEAPON_SLOTS):
            key = WEAPON_SLOTS[slot_index]
            if key not in self.player.owned_weapons:
                self.sfx("click")
                self.add_log(self.i18n.t("log_weapon_locked"), theme.WARN)
                return
            if self.player.weapon_key != key:
                self.player.weapon_key = key
                self.sfx("click")
                self.add_log(
                    self.i18n.t("log_equip", weapon=self.i18n.t(WEAPONS[key].name_key)),
                    theme.INFO,
                )

    def reload(self) -> bool:
        if self.game_over or self.victory:
            return False
        did, reason = reload_player_weapon(self.player)
        wpn = self.player.weapon
        wname = self.i18n.t(wpn.name_key)
        if did:
            self.sfx("reload")
            mag = self.player.mag.get(wpn.key, 0)
            res = self.player.reserve.get(wpn.ammo_type or "", 0)
            if "quick_hands" in self.player.perks:
                self.add_log(self.i18n.t("log_reload_free", weapon=wname, mag=mag, reserve=res), theme.GOOD)
            else:
                self.add_log(self.i18n.t("log_reload", weapon=wname, mag=mag, reserve=res), theme.INFO)
                self._end_player_turn()
            return True
        self.add_log(self.i18n.t(reason, weapon=wname), theme.WARN)
        return False

    def wait_turn(self) -> None:
        if self.game_over or self.victory:
            return
        self.add_log(self.i18n.t("log_wait"), theme.TEXT_SOFT)
        self._end_player_turn()

    def move_or_bump(self, dx: int, dy: int) -> bool:
        if self.game_over or self.victory or (dx == 0 and dy == 0):
            return False
        zrt = self.zone
        nx = self.player.x + dx
        ny = self.player.y + dy
        if dx > 0:
            self.player.facing = "E"
        elif dx < 0:
            self.player.facing = "W"

        if not zrt.data.in_bounds(nx, ny):
            return False

        target = zrt.enemy_at(nx, ny)
        if target is not None:
            self._melee_enemy(target)
            self._end_player_turn()
            return True

        npc = zrt.npc_at(nx, ny)
        if npc is not None:
            self.open_dialogue(npc.npc_id)
            return True

        comp = self.companion_at(nx, ny)
        if comp is not None:
            comp.x, comp.y = self.player.x, self.player.y
            self.player.x, self.player.y = nx, ny
            self.sfx("step")
            self.recompute_fov()
            self._end_player_turn()
            return True

        tile = zrt.data.get_tile(nx, ny)
        if tile == "door_closed":
            zrt.data.set_tile(nx, ny, "door_open")
            self.sfx("door")
            self.add_log(self.i18n.t("log_door_open"), theme.INFO)
            self.recompute_fov()
            self._end_player_turn()
            return True

        if tile == "bridge_broken":
            return self._try_repair_bridge(nx, ny)

        if tile == "gate_locked":
            return self._try_breach_gate(nx, ny)

        if not is_walkable(tile):
            return False

        self.player.x = nx
        self.player.y = ny
        self.sfx("step")
        self._auto_pickup_here()

        portal = zrt.portal_at(nx, ny)
        if portal is not None:
            self.transition_portal(portal)
            return True

        if tile == "dungeon_entrance" or (nx, ny) in zrt.dungeon_entries:
            did = zrt.dungeon_entries.get((nx, ny), "ice_cellar")
            self.enter_dungeon(did, nx, ny)
            return True

        self.recompute_fov()
        self._end_player_turn()
        return True

    def open_dialogue(self, npc_id: str) -> DialogueNode:
        self.active_dialogue = build_dialogue(npc_id, self, self.i18n)
        self.sfx("click")
        return self.active_dialogue

    def choose_dialogue(self, choice_idx: int) -> bool:
        dlg = self.active_dialogue
        if dlg is None or not (0 <= choice_idx < len(dlg.choices)):
            return False
        action = dlg.choices[choice_idx].action
        self.active_dialogue = None
        self.sfx("click")

        if action == "accept_mission":
            if not self.quests.talked_commander:
                self.quests.talked_commander = True
                self.add_log(
                    self.i18n.t("log_quest_update", text=self.quests.active_objective_text(self.i18n)),
                    theme.ACCENT_GOLD,
                )
                self.gain_xp(25)
        elif action == "recruit_medic":
            self.recruit_companion("medic_pingu")
        elif action == "recruit_engineer":
            self.recruit_companion("engineer_tux")
        return True

    def recruit_companion(self, npc_id: str) -> bool:
        if any(c.npc_id == npc_id for c in self.companions):
            return False
        if len(self.companions) >= 2:
            return False
        zrt = self.zone
        found = next((n for n in zrt.npcs if n.npc_id == npc_id), None)
        if found is not None:
            zrt.npcs.remove(found)
            found.recruited = True
            comp = found
        else:
            comp = NPC.from_npc_id(npc_id, self.player.x, self.player.y)
            comp.recruited = True
        self.companions.append(comp)
        self._place_companions_near_player()
        self.sfx("pickup")
        self.add_log(self.i18n.t("log_comp_recruit", name=self.i18n.t(comp.name_key)), theme.GOOD)
        return True

    def _place_companions_near_player(self) -> None:
        zrt = self.zone
        used = {(self.player.x, self.player.y)}
        offsets = [(-1, 0), (0, -1), (0, 1), (1, 0), (-1, -1), (-1, 1), (1, -1), (1, 1), (-2, 0), (2, 0)]
        for comp in self.companions:
            if not comp.alive:
                continue
            placed = False
            for dx, dy in offsets:
                nx, ny = self.player.x + dx, self.player.y + dy
                if (
                    zrt.data.in_bounds(nx, ny)
                    and (nx, ny) not in used
                    and is_walkable(zrt.data.get_tile(nx, ny))
                    and zrt.enemy_at(nx, ny) is None
                    and zrt.portal_at(nx, ny) is None
                    and (nx, ny) not in zrt.dungeon_entries
                ):
                    comp.x, comp.y = nx, ny
                    used.add((nx, ny))
                    placed = True
                    break
            if not placed:
                comp.x, comp.y = self.player.x, self.player.y

    def _flood_replace_tiles(self, sx: int, sy: int, old_code: str, new_code: str) -> int:
        z = self.zone.data
        if not z.in_bounds(sx, sy) or z.get_tile(sx, sy) != old_code:
            return 0
        q: deque[tuple[int, int]] = deque([(sx, sy)])
        seen = {(sx, sy)}
        count = 0
        while q:
            x, y = q.popleft()
            z.set_tile(x, y, new_code)
            count += 1
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = x + dx, y + dy
                if z.in_bounds(nx, ny) and (nx, ny) not in seen and z.get_tile(nx, ny) == old_code:
                    seen.add((nx, ny))
                    q.append((nx, ny))
        return count

    def _try_repair_bridge(self, tx: int, ty: int) -> bool:
        if "repair_kit" in self.player.items or self.has_companion_role("engineer"):
            self._flood_replace_tiles(tx, ty, "bridge_broken", "bridge")
            self.quests.bridge_repaired = True
            self.quests.talked_commander = True
            self.sfx("repair")
            self.floats.append(FloatingText(tx, ty, "REPAIRED!", theme.GOOD))
            self.add_log(self.i18n.t("log_bridge_repaired"), theme.GOOD)
            self.add_log(
                self.i18n.t("log_quest_update", text=self.quests.active_objective_text(self.i18n)),
                theme.ACCENT_GOLD,
            )
            self.gain_xp(40)
            self.recompute_fov()
            self._end_player_turn()
            return True
        self.sfx("click")
        self.add_log(self.i18n.t("log_bridge_need_kit"), theme.WARN)
        return False

    def _try_breach_gate(self, tx: int, ty: int) -> bool:
        if "bunker_key" in self.player.items or "dynamite" in self.player.items:
            self._flood_replace_tiles(tx, ty, "gate_locked", "floor")
            self.quests.gate_breached = True
            self.quests.has_breach_item = True
            self.sfx("grenade")
            self.blasts.append(BlastRing(tx, ty, 2.5, theme.ACCENT_ORANGE, 0.4, 0.4))
            self.floats.append(FloatingText(tx, ty, "BREACHED!", theme.ACCENT_ORANGE))
            self.add_log(self.i18n.t("log_gate_breached"), theme.GOOD)
            self.add_log(
                self.i18n.t("log_quest_update", text=self.quests.active_objective_text(self.i18n)),
                theme.ACCENT_GOLD,
            )
            self.gain_xp(40)
            self.recompute_fov()
            self._end_player_turn()
            return True
        self.sfx("click")
        self.add_log(self.i18n.t("log_gate_need_item"), theme.WARN)
        return False

    def _destroy_fuel_tank(self, tx: int, ty: int) -> None:
        zrt = self.zone
        was_pak = zrt.data.get_tile(tx, ty) == "pak_gun"
        zrt.fuel_tanks.pop((tx, ty), None)
        zrt.data.set_tile(tx, ty, "sand" if was_pak else "floor")
        self.quests.tanks_destroyed += 1
        self.sfx("grenade")
        self.blasts.append(BlastRing(tx, ty, 2.6, theme.ACCENT_ORANGE, 0.45, 0.45))
        self.floats.append(FloatingText(tx, ty, "BOOM!", theme.ACCENT_ORANGE))
        lkey = "log_pak_destroyed" if was_pak else "log_tank_destroyed"
        self.add_log(self.i18n.t(lkey, done=self.quests.tanks_destroyed), theme.ACCENT_GOLD)
        self.gain_xp(35)
        self._check_victory()

    def _check_victory(self) -> None:
        if self.quests.is_victory and not self.victory:
            self.victory = True
            self.sfx("victory")
            self.add_log(self.quests.victory_title(self.i18n), theme.GOOD)

    def interact(self) -> bool:
        if self.game_over or self.victory:
            return False
        zrt = self.zone
        px, py = self.player.x, self.player.y

        portal = zrt.portal_at(px, py)
        if portal is not None:
            return self.transition_portal(portal)

        if zrt.data.get_tile(px, py) == "dungeon_entrance" or (px, py) in zrt.dungeon_entries:
            did = zrt.dungeon_entries.get((px, py), "ice_cellar")
            return self.enter_dungeon(did, px, py)

        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, 1), (1, -1), (-1, -1)):
            nx, ny = px + dx, py + dy
            if not zrt.data.in_bounds(nx, ny):
                continue
            npc = zrt.npc_at(nx, ny)
            if npc is not None:
                self.open_dialogue(npc.npc_id)
                return True
            comp = self.companion_at(nx, ny)
            if comp is not None:
                self.open_dialogue(comp.npc_id)
                return True

        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = px + dx, py + dy
            if not zrt.data.in_bounds(nx, ny):
                continue
            t = zrt.data.get_tile(nx, ny)
            if t == "bridge_broken":
                return self._try_repair_bridge(nx, ny)
            if t == "gate_locked":
                return self._try_breach_gate(nx, ny)
            if t == "pump_broken":
                if "repair_kit" in self.player.items or self.has_companion_role("engineer"):
                    zrt.data.set_tile(nx, ny, "bridge")
                    if ny > 1:
                        zrt.data.set_tile(nx, ny - 1, "pump_fixed")
                    self.quests.bridge_repaired = True
                    self.sfx("repair")
                    self.add_log(self.i18n.t("log_pump_repaired"), theme.GOOD)
                    self.gain_xp(40)
                    self._end_player_turn()
                    return True
                self.add_log(self.i18n.t("log_pump_need_kit"), theme.WARN)
                return False
            if t == "tank_broken":
                if "repair_kit" in self.player.items or self.has_companion_role("engineer"):
                    zrt.data.set_tile(nx, ny, "road")
                    if ny > 1:
                        zrt.data.set_tile(nx, ny - 1, "tank_fixed")
                    self.quests.bridge_repaired = True
                    self.sfx("repair")
                    self.add_log(self.i18n.t("log_tank_repaired"), theme.GOOD)
                    self.gain_xp(40)
                    self._end_player_turn()
                    return True
                self.add_log(self.i18n.t("log_tank_need_kit"), theme.WARN)
                return False
            if t in ("fuel_tank", "pak_gun"):
                if "dynamite" in self.player.items or self.has_companion_role("engineer"):
                    self._destroy_fuel_tank(nx, ny)
                    self._end_player_turn()
                    return True
            if t == "gold_crate":
                zrt.data.set_tile(nx, ny, "bank_floor")
                self.quests.gold_collected += 1
                self.sfx("pickup")
                self.floats.append(FloatingText(nx, ny, "+GOLD", theme.ACCENT_GOLD))
                self.add_log(self.i18n.t("log_gold_taken", done=self.quests.gold_collected), theme.ACCENT_GOLD)
                self.gain_xp(30)
                self._end_player_turn()
                return True
            if t == "escape_truck":
                if self.quests.gold_collected >= 2:
                    if not self.quests.gold_loaded:
                        self.quests.gold_loaded = True
                        self.quests.tanks_destroyed = 2
                        self.sfx("save")
                        self.floats.append(FloatingText(nx, ny, "GOLD OK!", theme.GOOD))
                        self.add_log(self.i18n.t("log_truck_loaded"), theme.GOOD)
                        self.gain_xp(45)
                        self._check_victory()
                    return True
                self.add_log(self.i18n.t("log_truck_need_gold", done=self.quests.gold_collected), theme.WARN)
                return False
            if t == "door_closed":
                zrt.data.set_tile(nx, ny, "door_open")
                self.sfx("door")
                self.add_log(self.i18n.t("log_door_open"), theme.INFO)
                self.recompute_fov()
                self._end_player_turn()
                return True
            if t == "door_open" and zrt.enemy_at(nx, ny) is None:
                zrt.data.set_tile(nx, ny, "door_closed")
                self.sfx("door")
                self.add_log(self.i18n.t("log_door_close"), theme.INFO)
                self.recompute_fov()
                self._end_player_turn()
                return True
            if t == "dungeon_entrance" or (nx, ny) in zrt.dungeon_entries:
                did = zrt.dungeon_entries.get((nx, ny), "ice_cellar")
                return self.enter_dungeon(did, nx, ny)
        return False

    def pickup_here(self, auto: bool = False) -> bool:
        if self.game_over or self.victory:
            return False
        zrt = self.zone
        p = zrt.pickup_at(self.player.x, self.player.y)
        if p is None:
            if not auto:
                self.add_log(self.i18n.t("log_nothing_pickup"), theme.TEXT_SOFT)
            return False

        item_name = self.i18n.t(f"pick_{p.kind}")
        sfx_name = "pickup"
        if p.kind == "fish_medkit":
            if self.player.hp >= self.player.max_hp:
                if not auto:
                    self.add_log(self.i18n.t("log_hp_full", item=item_name), theme.WARN)
                return False
            self.player.hp = min(self.player.max_hp, self.player.hp + 25)
            self.floats.append(FloatingText(self.player.x, self.player.y, "+25 HP", theme.GOOD))
            sfx_name = "heal"
        elif p.kind == "armor_vest":
            if self.player.armor >= self.player.max_armor:
                if not auto:
                    self.add_log(self.i18n.t("log_armor_full", item=item_name), theme.WARN)
                return False
            self.player.armor = min(self.player.max_armor, self.player.armor + 25)
            self.floats.append(FloatingText(self.player.x, self.player.y, "+25 ARM", theme.ACCENT_BLUE))
            sfx_name = "armor"
        elif p.kind == "spreader_pickup":
            if "spreader" not in self.player.owned_weapons:
                self.player.owned_weapons.append("spreader")
            self.player.mag["spreader"] = self.player.effective_mag_size("spreader")
            self.player.reserve["ice_ammo"] = self.player.reserve.get("ice_ammo", 0) + 4
            self.player.weapon_key = "spreader"
            self.floats.append(FloatingText(self.player.x, self.player.y, "+SPREADER!", theme.ACCENT_TEAL))
        elif p.kind == "snow_ammo":
            self.player.reserve["snow_ammo"] = self.player.reserve.get("snow_ammo", 0) + 12
            self.floats.append(FloatingText(self.player.x, self.player.y, "+12", theme.INFO))
        elif p.kind == "ice_ammo":
            self.player.reserve["ice_ammo"] = self.player.reserve.get("ice_ammo", 0) + 6
            self.floats.append(FloatingText(self.player.x, self.player.y, "+6", theme.INFO))
        elif p.kind == "grenade":
            if self.player.grenades >= self.player.max_grenades:
                if not auto:
                    self.add_log(self.i18n.t("log_grenade_full"), theme.WARN)
                return False
            self.player.grenades += 1
            self.floats.append(FloatingText(self.player.x, self.player.y, "+1 CRYO", theme.ACCENT_TEAL))
        elif p.kind == "repair_kit":
            self.player.items.add("repair_kit")
            self.floats.append(FloatingText(self.player.x, self.player.y, "+KIT", theme.ACCENT_GOLD))
        elif p.kind == "key_item":
            self.player.items.add("bunker_key")
            self.quests.has_breach_item = True
            self.floats.append(FloatingText(self.player.x, self.player.y, "+KEY", theme.ACCENT_GOLD))
        elif p.kind == "dynamite":
            self.player.items.add("dynamite")
            self.quests.has_breach_item = True
            self.floats.append(FloatingText(self.player.x, self.player.y, "+TNT", theme.ACCENT_ORANGE))

        zrt.pickups.remove(p)
        self.sfx(sfx_name)
        self.add_log(self.i18n.t("log_pickup", item=item_name), theme.GOOD)
        return True

    def _auto_pickup_here(self) -> None:
        self.pickup_here(auto=True)

    def enter_dungeon(self, dungeon_id: str, ent_x: int, ent_y: int) -> bool:
        full_id = f"dungeon_{dungeon_id}"
        if full_id not in self.zones:
            ret_x, ret_y = ent_x, ent_y
            for dx, dy in ((0, -1), (1, 0), (-1, 0), (0, 1)):
                nx, ny = ent_x + dx, ent_y + dy
                if self.zone.data.in_bounds(nx, ny) and is_walkable(self.zone.data.get_tile(nx, ny)):
                    if self.zone.data.get_tile(nx, ny) != "dungeon_entrance":
                        ret_x, ret_y = nx, ny
                        break
            zdata = generate_mini_dungeon(
                dungeon_id,
                self.current_zone_id,
                ret_x,
                ret_y,
                seed=self.rng.randint(1, 999999),
            )
            self.zones[full_id] = ZoneRuntime.from_zone_data(zdata)

        target_zrt = self.zones[full_id]
        self.current_zone_id = full_id
        sx, sy = target_zrt.data.get_player_start()
        self.player.x, self.player.y = sx, sy
        self._place_companions_near_player()
        self.sfx("portal")
        zname = target_zrt.data.name_hu if self.i18n.lang == "hu" else target_zrt.data.name_en
        self.add_log(self.i18n.t("log_dungeon_enter", zone=zname), theme.ACCENT_PURPLE)
        self.recompute_fov()
        return True

    def transition_portal(self, portal: PortalSpec) -> bool:
        try:
            target_zrt = self._get_or_load_zone(portal.target_zone)
        except FileNotFoundError:
            self.add_log(self.i18n.t("log_portal_missing", zone=portal.target_zone), theme.WARN)
            return False

        self.current_zone_id = target_zrt.data.id
        tx = max(0, min(target_zrt.data.width - 1, portal.target_x))
        ty = max(0, min(target_zrt.data.height - 1, portal.target_y))
        if not is_walkable(target_zrt.data.get_tile(tx, ty)):
            tx, ty = target_zrt.data.get_player_start()
        self.player.x = tx
        self.player.y = ty
        self._place_companions_near_player()
        self.sfx("portal")
        zname = target_zrt.data.name_hu if self.i18n.lang == "hu" else target_zrt.data.name_en
        self.add_log(self.i18n.t("log_portal_move", zone=zname), theme.ACCENT_TEAL)
        self.recompute_fov()
        return True

    def _handle_enemy_defeated(self, enemy: Enemy) -> None:
        self.player.kills += 1
        ename = self.i18n.t(enemy.name_key)
        self.add_log(self.i18n.t("log_enemy_down", target=ename, xp=enemy.xp_reward), theme.ACCENT_GOLD)
        if enemy.kind in ("cellar_warden", "bunker_captain", "cistern_warden", "catacomb_captain", "garage_foreman", "sewer_captain"):
            self.player.dungeons_cleared.add(self.current_zone_id)
        if enemy.kind in ("dr_frost", "colonel_mirage", "gen_goldtooth"):
            self.quests.boss_defeated = True
            self._check_victory()
        self.gain_xp(enemy.xp_reward)

    def _melee_enemy(self, enemy: Enemy) -> None:
        wpn = WEAPONS["icicle"]
        wname = self.i18n.t(wpn.name_key)
        ename = self.i18n.t(enemy.name_key)
        self.sfx("melee")
        if self.rng.randint(1, 100) <= wpn.base_accuracy:
            dmg = self.rng.randint(wpn.dmg_min, wpn.dmg_max)
            enemy.hp -= dmg
            self.sfx("hit")
            self.floats.append(FloatingText(enemy.x, enemy.y, f"-{dmg}", theme.BAD))
            self.add_log(self.i18n.t("log_player_hit", weapon=wname, target=ename, dmg=dmg), theme.GOOD)
            if not enemy.alive:
                self._handle_enemy_defeated(enemy)
        else:
            self.sfx("miss")
            self.floats.append(FloatingText(enemy.x, enemy.y, "MISS", theme.TEXT_SOFT))
            self.add_log(self.i18n.t("log_player_miss", weapon=wname, target=ename), theme.WARN)
        self._alert_nearby(self.player.x, self.player.y, wpn.noise_radius)

    def throw_grenade(self, tx: int, ty: int) -> bool:
        """Throw a Cryo Grenade at (tx, ty) for 3x3 AoE splash damage to enemies & fuel tanks."""
        if self.game_over or self.victory:
            return False
        if self.player.grenades <= 0:
            self.sfx("click")
            self.add_log(self.i18n.t("log_no_grenade"), theme.WARN)
            return False
        zrt = self.zone
        if not zrt.data.in_bounds(tx, ty):
            return False
        if tile_distance(self.player.x, self.player.y, tx, ty) > GRENADE_RANGE:
            self.add_log(self.i18n.t("out_of_range"), theme.WARN)
            return False

        self.player.grenades -= 1
        self.sfx("grenade")
        self.tracers.append(TracerEffect(self.player.x, self.player.y, tx, ty, (118, 226, 255), 0.22))
        self.blasts.append(BlastRing(tx, ty, 2.1, (118, 226, 255), 0.42, 0.42))
        self._alert_nearby(tx, ty, 12)

        bonus = 8 if "grenadier" in self.player.perks else 0
        hits = 0

        # Damage all enemies in 3x3 area
        for e in list(zrt.enemies):
            if e.alive and abs(e.x - tx) <= 1 and abs(e.y - ty) <= 1:
                dmg = self.rng.randint(22, 30) + bonus
                e.hp -= dmg
                e.state = "alert"
                e.last_seen = (self.player.x, self.player.y)
                hits += 1
                self.floats.append(FloatingText(e.x, e.y, f"-{dmg}", (118, 226, 255)))
                if not e.alive:
                    self._handle_enemy_defeated(e)

        # Damage fuel tanks in 3x3 area
        for (fx, fy) in list(zrt.fuel_tanks.keys()):
            if abs(fx - tx) <= 1 and abs(fy - ty) <= 1:
                dmg = 24 + bonus
                rem = zrt.fuel_tanks[(fx, fy)] - dmg
                hits += 1
                if rem <= 0:
                    self._destroy_fuel_tank(fx, fy)
                else:
                    zrt.fuel_tanks[(fx, fy)] = rem
                    self.floats.append(FloatingText(fx, fy, f"-{dmg}", theme.ACCENT_ORANGE))

        self.add_log(self.i18n.t("log_grenade_boom", hits=hits), theme.ACCENT_TEAL)
        self._end_player_turn()
        return True

    def fire_at(self, tx: int, ty: int) -> bool:
        if self.game_over or self.victory:
            return False
        wpn = self.player.weapon
        zrt = self.zone

        if wpn.melee:
            enemy = zrt.enemy_at(tx, ty)
            if enemy and tile_distance(self.player.x, self.player.y, tx, ty) <= 1.5:
                self._melee_enemy(enemy)
                self._end_player_turn()
                return True
            self.add_log(self.i18n.t("out_of_range"), theme.WARN)
            return False

        cur_mag = self.player.mag.get(wpn.key, 0)
        if cur_mag <= 0:
            self.sfx("click")
            self.add_log(self.i18n.t("log_mag_empty"), theme.WARN)
            return False

        info = evaluate_player_shot(zrt.data, self.player, tx, ty)
        if not info["in_range"]:
            self.add_log(self.i18n.t("out_of_range"), theme.WARN)
            return False
        if not info["los_clear"]:
            self.add_log(self.i18n.t("blocked"), theme.WARN)
            return False

        self.player.mag[wpn.key] = cur_mag - 1
        self.sfx(wpn.sfx)
        tracer_col = (116, 232, 255) if wpn.key in ("rifle", "spreader") else (255, 244, 210)
        self.tracers.append(TracerEffect(self.player.x, self.player.y, tx, ty, tracer_col))
        if wpn.key == "spreader":
            self.blasts.append(BlastRing(tx, ty, 1.0, (148, 232, 255), 0.25, 0.25))
        self._alert_nearby(self.player.x, self.player.y, wpn.noise_radius)

        if zrt.data.get_tile(tx, ty) in ("fuel_tank", "pak_gun"):
            dmg = self.rng.randint(wpn.dmg_min, wpn.dmg_max)
            rem = zrt.fuel_tanks.get((tx, ty), FUEL_TANK_HP) - dmg
            if rem <= 0:
                self._destroy_fuel_tank(tx, ty)
            else:
                zrt.fuel_tanks[(tx, ty)] = rem
                self.sfx("hit")
                self.floats.append(FloatingText(tx, ty, f"-{dmg}", theme.ACCENT_ORANGE))
                self.add_log(self.i18n.t("log_tank_hit", dmg=dmg, hp=rem), theme.ACCENT_ORANGE)
            self._end_player_turn()
            return True

        enemy = zrt.enemy_at(tx, ty)
        wname = self.i18n.t(wpn.name_key)
        if enemy is not None:
            ename = self.i18n.t(enemy.name_key)
            chance = int(info["hit_chance"])
            cover_pct = int(info["cover_pct"])
            crit_ch = 20 if "sharpshooter" in self.player.perks else 5
            if self.rng.randint(1, 100) <= chance:
                dmg, is_crit = resolve_damage(self.rng, wpn.dmg_min, wpn.dmg_max, cover_pct, crit_chance=crit_ch)
                enemy.hp -= dmg
                enemy.state = "alert"
                enemy.last_seen = (self.player.x, self.player.y)
                self.sfx("hit")
                lbl = f"CRIT -{dmg}!" if is_crit else f"-{dmg}"
                self.floats.append(FloatingText(enemy.x, enemy.y, lbl, theme.ACCENT_GOLD if is_crit else theme.BAD))
                key = "log_player_crit" if is_crit else "log_player_hit"
                self.add_log(self.i18n.t(key, weapon=wname, target=ename, dmg=dmg), theme.ACCENT_GOLD if is_crit else theme.GOOD)
                if not enemy.alive:
                    self._handle_enemy_defeated(enemy)
            else:
                enemy.state = "alert"
                enemy.last_seen = (self.player.x, self.player.y)
                self.sfx("miss")
                self.floats.append(FloatingText(enemy.x, enemy.y, "MISS", theme.TEXT_SOFT))
                self.add_log(self.i18n.t("log_player_miss", weapon=wname, target=ename), theme.WARN)

        self._end_player_turn()
        return True

    def _alert_nearby(self, ox: int, oy: int, radius: int) -> None:
        for e in self.zone.enemies:
            if e.alive and tile_distance(ox, oy, e.x, e.y) <= radius:
                e.state = "alert"
                e.last_seen = (ox, oy)

    def _end_player_turn(self) -> None:
        self.player.turns += 1
        self.step_companions()
        self.step_enemies()
        self.recompute_fov()

    def step_companions(self) -> None:
        zrt = self.zone
        for comp in self.companions:
            if not comp.alive:
                continue
            if comp.heal_cooldown > 0:
                comp.heal_cooldown -= 1

            if (
                comp.role == "medic"
                and comp.heal_cooldown == 0
                and self.player.hp < int(self.player.max_hp * 0.75)
                and tile_distance(comp.x, comp.y, self.player.x, self.player.y) <= 4.5
            ):
                heal_amt = min(22, self.player.max_hp - self.player.hp)
                self.player.hp += heal_amt
                comp.heal_cooldown = 4
                self.sfx("heal")
                self.floats.append(FloatingText(self.player.x, self.player.y, f"+{heal_amt} HP", theme.GOOD))
                self.add_log(
                    self.i18n.t("log_comp_heal", name=self.i18n.t(comp.name_key), amt=heal_amt),
                    theme.GOOD,
                )
                continue

            target = None
            best_d = 999.0
            for e in zrt.enemies:
                if not e.alive or (e.x, e.y) not in zrt.visible:
                    continue
                d = tile_distance(comp.x, comp.y, e.x, e.y)
                if d <= comp.attack_range and d < best_d:
                    if has_line_of_sight(comp.x, comp.y, e.x, e.y, lambda x, y: blocks_shot(zrt.data.get_tile(x, y))):
                        best_d = d
                        target = e
            if target is not None:
                self.tracers.append(TracerEffect(comp.x, comp.y, target.x, target.y, (130, 244, 198)))
                if self.rng.randint(1, 100) <= comp.accuracy:
                    dmg = self.rng.randint(comp.dmg_min, comp.dmg_max)
                    target.hp -= dmg
                    target.state = "alert"
                    target.last_seen = (self.player.x, self.player.y)
                    self.floats.append(FloatingText(target.x, target.y, f"-{dmg}", theme.ACCENT_TEAL))
                    self.add_log(
                        self.i18n.t("log_comp_hit", name=self.i18n.t(comp.name_key), target=self.i18n.t(target.name_key), dmg=dmg),
                        theme.ACCENT_TEAL,
                    )
                    if not target.alive:
                        self._handle_enemy_defeated(target)
                continue

            if self.companions_follow and tile_distance(comp.x, comp.y, self.player.x, self.player.y) > 2.1:
                self._move_companion_toward(comp, self.player.x, self.player.y)

    def _move_companion_toward(self, comp: NPC, tx: int, ty: int) -> None:
        zrt = self.zone
        dx = 1 if tx > comp.x else (-1 if tx < comp.x else 0)
        dy = 1 if ty > comp.y else (-1 if ty < comp.y else 0)
        candidates = [(dx, dy), (dx, 0), (0, dy), (1, 0), (-1, 0), (0, 1), (0, -1)]
        for sx, sy in candidates:
            if sx == 0 and sy == 0:
                continue
            nx, ny = comp.x + sx, comp.y + sy
            if not zrt.data.in_bounds(nx, ny):
                continue
            if (nx, ny) == (self.player.x, self.player.y):
                continue
            if not is_walkable(zrt.data.get_tile(nx, ny)):
                continue
            if zrt.enemy_at(nx, ny) is not None or self.companion_at(nx, ny) is not None:
                continue
            if zrt.portal_at(nx, ny) is not None or (nx, ny) in zrt.dungeon_entries:
                continue
            comp.x, comp.y = nx, ny
            if sx > 0:
                comp.facing = "E"
            elif sx < 0:
                comp.facing = "W"
            return

    def step_enemies(self) -> None:
        zrt = self.zone
        px, py = self.player.x, self.player.y
        for e in zrt.enemies:
            if not e.alive or self.game_over or self.victory:
                continue
            dist = tile_distance(e.x, e.y, px, py)
            can_see = (
                dist <= e.vision
                and has_line_of_sight(e.x, e.y, px, py, lambda x, y: is_opaque(zrt.data.get_tile(x, y)))
            )
            if can_see:
                if e.state != "alert":
                    e.state = "alert"
                    self.sfx("spot")
                    self.add_log(self.i18n.t("log_enemy_spot", attacker=self.i18n.t(e.name_key)), theme.WARN)
                e.last_seen = (px, py)
                if px > e.x:
                    e.facing = "E"
                elif px < e.x:
                    e.facing = "W"

                los_shot = has_line_of_sight(e.x, e.y, px, py, lambda x, y: blocks_shot(zrt.data.get_tile(x, y)))
                if dist <= e.attack_range and los_shot:
                    for _ in range(max(1, e.burst)):
                        if not self.game_over:
                            self._enemy_shoot_player(e, dist)
                    continue
                self._move_enemy_toward(e, px, py)
            elif e.state == "alert" and e.last_seen is not None:
                lx, ly = e.last_seen
                if (e.x, e.y) == (lx, ly):
                    e.last_seen = None
                    e.state = "patrol" if e.patrol else "idle"
                else:
                    self._move_enemy_toward(e, lx, ly)
            elif e.state == "patrol" and e.patrol:
                tx, ty = e.patrol[e.patrol_idx % len(e.patrol)]
                if (e.x, e.y) == (tx, ty):
                    e.patrol_idx = (e.patrol_idx + 1) % len(e.patrol)
                    tx, ty = e.patrol[e.patrol_idx]
                self._move_enemy_toward(e, tx, ty)

    def _enemy_shoot_player(self, enemy: Enemy, dist: float) -> None:
        zrt = self.zone
        cover_pct, _ = compute_directional_cover(zrt.data, self.player.x, self.player.y, enemy.x, enemy.y)
        in_cover = cover_pct > 0
        if in_cover and "tactical_cover" in self.player.perks:
            cover_pct = min(75, cover_pct + 15)
        chance = compute_enemy_hit_chance(enemy, dist, cover_pct, True)
        tcol = (140, 210, 255) if enemy.kind in ("dr_frost", "colonel_mirage", "gen_goldtooth") else (255, 130, 120)
        self.tracers.append(TracerEffect(enemy.x, enemy.y, self.player.x, self.player.y, tcol))
        self.sfx("rifle" if enemy.is_boss else "pistol")
        ename = self.i18n.t(enemy.name_key)
        if self.rng.randint(1, 100) <= chance:
            raw_dmg, _ = resolve_damage(self.rng, enemy.dmg_min, enemy.dmg_max, cover_pct)
            hp_lost, arm_lost = apply_player_damage(self.player, raw_dmg, in_cover=in_cover)
            self.sfx("hit")
            if arm_lost > 0:
                self.floats.append(FloatingText(self.player.x, self.player.y, f"-{hp_lost}/-{arm_lost}A", theme.BAD))
                self.add_log(self.i18n.t("log_enemy_hit_armor", attacker=ename, hp=hp_lost, arm=arm_lost), theme.BAD)
            else:
                self.floats.append(FloatingText(self.player.x, self.player.y, f"-{hp_lost}", theme.BAD))
                self.add_log(self.i18n.t("log_enemy_hit", attacker=ename, dmg=hp_lost), theme.BAD)
            if self.player.hp <= 0:
                self.game_over = True
                self.sfx("gameover")
        else:
            self.sfx("miss")
            self.floats.append(FloatingText(self.player.x, self.player.y, "MISS", theme.TEXT_SOFT))
            self.add_log(self.i18n.t("log_enemy_miss", attacker=ename), theme.TEXT_SOFT)

    def _move_enemy_toward(self, enemy: Enemy, tx: int, ty: int) -> None:
        zrt = self.zone
        dx = 1 if tx > enemy.x else (-1 if tx < enemy.x else 0)
        dy = 1 if ty > enemy.y else (-1 if ty < enemy.y else 0)
        candidates = [(dx, dy), (dx, 0), (0, dy)]
        if dx != 0 and dy == 0:
            candidates.extend([(dx, 1), (dx, -1)])
        elif dy != 0 and dx == 0:
            candidates.extend([(1, dy), (-1, dy)])

        for sx, sy in candidates:
            if sx == 0 and sy == 0:
                continue
            nx, ny = enemy.x + sx, enemy.y + sy
            if not zrt.data.in_bounds(nx, ny):
                continue
            if (nx, ny) == (self.player.x, self.player.y):
                continue
            if not is_walkable(zrt.data.get_tile(nx, ny)):
                continue
            if zrt.enemy_at(nx, ny) is not None or self.companion_at(nx, ny) is not None:
                continue
            enemy.x = nx
            enemy.y = ny
            if sx > 0:
                enemy.facing = "E"
            elif sx < 0:
                enemy.facing = "W"
            return

    def update_effects(self, dt: float) -> None:
        for tr in self.tracers:
            tr.ttl -= dt
        self.tracers = [tr for tr in self.tracers if tr.ttl > 0]
        for fl in self.floats:
            fl.ttl -= dt
            fl.y -= dt * 0.7
        self.floats = [fl for fl in self.floats if fl.ttl > 0]
        for bl in self.blasts:
            bl.ttl -= dt
        self.blasts = [bl for bl in self.blasts if bl.ttl > 0]
