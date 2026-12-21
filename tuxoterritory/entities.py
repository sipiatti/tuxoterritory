"""Weapons, perks, player, enemies/bosses, NPCs/companions, pickups, and visual effects (v0.3.0)."""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class WeaponSpec:
    key: str
    slot: int
    name_key: str
    melee: bool
    range: int
    dmg_min: int
    dmg_max: int
    base_accuracy: int
    mag_size: int
    ammo_type: str | None
    noise_radius: int
    sfx: str


WEAPONS: dict[str, WeaponSpec] = {
    "icicle": WeaponSpec(
        key="icicle",
        slot=1,
        name_key="wpn_icicle",
        melee=True,
        range=1,
        dmg_min=9,
        dmg_max=13,
        base_accuracy=95,
        mag_size=0,
        ammo_type=None,
        noise_radius=2,
        sfx="melee",
    ),
    "pistol": WeaponSpec(
        key="pistol",
        slot=2,
        name_key="wpn_pistol",
        melee=False,
        range=8,
        dmg_min=7,
        dmg_max=11,
        base_accuracy=84,
        mag_size=8,
        ammo_type="snow_ammo",
        noise_radius=9,
        sfx="pistol",
    ),
    "rifle": WeaponSpec(
        key="rifle",
        slot=3,
        name_key="wpn_rifle",
        melee=False,
        range=13,
        dmg_min=14,
        dmg_max=20,
        base_accuracy=90,
        mag_size=5,
        ammo_type="ice_ammo",
        noise_radius=12,
        sfx="rifle",
    ),
    "spreader": WeaponSpec(
        key="spreader",
        slot=4,
        name_key="wpn_spreader",
        melee=False,
        range=6,
        dmg_min=19,
        dmg_max=27,
        base_accuracy=86,
        mag_size=4,
        ammo_type="ice_ammo",
        noise_radius=13,
        sfx="spreader",
    ),
}

WEAPON_SLOTS = ["icicle", "pistol", "rifle", "spreader"]

PERK_IDS: list[str] = [
    "iron_feathers",
    "sharpshooter",
    "tactical_cover",
    "quick_hands",
    "grenadier",
    "armored_penguin",
]


@dataclass
class Player:
    x: int
    y: int
    hp: int = 100
    max_hp: int = 100
    armor: int = 0
    max_armor: int = 50
    xp: int = 0
    level: int = 1
    xp_next: int = 60
    perks: list[str] = field(default_factory=list)
    owned_weapons: list[str] = field(default_factory=lambda: ["icicle", "pistol", "rifle"])
    weapon_key: str = "pistol"
    mag: dict[str, int] = field(default_factory=lambda: {"pistol": 8, "rifle": 5, "spreader": 4})
    reserve: dict[str, int] = field(default_factory=lambda: {"snow_ammo": 24, "ice_ammo": 10})
    grenades: int = 2
    max_grenades: int = 3
    items: set[str] = field(default_factory=set)
    dungeons_cleared: set[str] = field(default_factory=set)
    kills: int = 0
    turns: int = 0
    facing: str = "E"

    @property
    def weapon(self) -> WeaponSpec:
        return WEAPONS[self.weapon_key]

    @property
    def alive(self) -> bool:
        return self.hp > 0

    def effective_mag_size(self, wpn_key: str) -> int:
        base = WEAPONS[wpn_key].mag_size
        if base <= 0:
            return 0
        return base + (2 if "quick_hands" in self.perks else 0)


ENEMY_TEMPLATES: dict[str, dict[str, object]] = {
    "guard": {
        "name_key": "enemy_guard",
        "hp": 22,
        "range": 7,
        "dmg_min": 5,
        "dmg_max": 9,
        "accuracy": 68,
        "vision": 8,
        "burst": 1,
        "is_boss": False,
        "xp": 20,
    },
    "rifleman": {
        "name_key": "enemy_rifleman",
        "hp": 26,
        "range": 10,
        "dmg_min": 8,
        "dmg_max": 13,
        "accuracy": 74,
        "vision": 10,
        "burst": 1,
        "is_boss": False,
        "xp": 30,
    },
    "officer": {
        "name_key": "enemy_officer",
        "hp": 38,
        "range": 9,
        "dmg_min": 9,
        "dmg_max": 15,
        "accuracy": 78,
        "vision": 10,
        "burst": 1,
        "is_boss": False,
        "xp": 45,
    },
    "cellar_warden": {
        "name_key": "enemy_cellar_warden",
        "hp": 52,
        "range": 8,
        "dmg_min": 9,
        "dmg_max": 14,
        "accuracy": 76,
        "vision": 9,
        "burst": 1,
        "is_boss": True,
        "xp": 75,
    },
    "bunker_captain": {
        "name_key": "enemy_bunker_captain",
        "hp": 64,
        "range": 10,
        "dmg_min": 10,
        "dmg_max": 15,
        "accuracy": 78,
        "vision": 10,
        "burst": 1,
        "is_boss": True,
        "xp": 90,
    },
    "dr_frost": {
        "name_key": "enemy_dr_frost",
        "hp": 90,
        "range": 11,
        "dmg_min": 9,
        "dmg_max": 14,
        "accuracy": 78,
        "vision": 11,
        "burst": 2,
        "is_boss": True,
        "xp": 150,
    },
    "cistern_warden": {
        "name_key": "enemy_cistern_warden",
        "hp": 54,
        "range": 8,
        "dmg_min": 9,
        "dmg_max": 14,
        "accuracy": 76,
        "vision": 9,
        "burst": 1,
        "is_boss": True,
        "xp": 80,
    },
    "catacomb_captain": {
        "name_key": "enemy_catacomb_captain",
        "hp": 66,
        "range": 10,
        "dmg_min": 10,
        "dmg_max": 15,
        "accuracy": 78,
        "vision": 10,
        "burst": 1,
        "is_boss": True,
        "xp": 95,
    },
    "colonel_mirage": {
        "name_key": "enemy_colonel_mirage",
        "hp": 95,
        "range": 11,
        "dmg_min": 10,
        "dmg_max": 15,
        "accuracy": 80,
        "vision": 11,
        "burst": 2,
        "is_boss": True,
        "xp": 170,
    },
    "garage_foreman": {
        "name_key": "enemy_garage_foreman",
        "hp": 56,
        "range": 8,
        "dmg_min": 9,
        "dmg_max": 15,
        "accuracy": 76,
        "vision": 9,
        "burst": 1,
        "is_boss": True,
        "xp": 85,
    },
    "sewer_captain": {
        "name_key": "enemy_sewer_captain",
        "hp": 68,
        "range": 10,
        "dmg_min": 10,
        "dmg_max": 16,
        "accuracy": 79,
        "vision": 10,
        "burst": 1,
        "is_boss": True,
        "xp": 100,
    },
    "gen_goldtooth": {
        "name_key": "enemy_gen_goldtooth",
        "hp": 105,
        "range": 11,
        "dmg_min": 10,
        "dmg_max": 16,
        "accuracy": 81,
        "vision": 11,
        "burst": 2,
        "is_boss": True,
        "xp": 190,
    },
}


@dataclass
class Enemy:
    eid: int
    kind: str
    x: int
    y: int
    hp: int
    max_hp: int
    attack_range: int
    dmg_min: int
    dmg_max: int
    accuracy: int
    vision: int
    burst: int = 1
    is_boss: bool = False
    xp_reward: int = 20
    facing: str = "W"
    state: str = "idle"
    patrol: list[tuple[int, int]] = field(default_factory=list)
    patrol_idx: int = 0
    last_seen: tuple[int, int] | None = None

    @property
    def alive(self) -> bool:
        return self.hp > 0

    @property
    def name_key(self) -> str:
        return str(ENEMY_TEMPLATES.get(self.kind, ENEMY_TEMPLATES["guard"])["name_key"])

    @classmethod
    def from_kind(
        cls,
        eid: int,
        kind: str,
        x: int,
        y: int,
        facing: str = "W",
        patrol: list[list[int]] | None = None,
    ) -> "Enemy":
        tpl = ENEMY_TEMPLATES.get(kind, ENEMY_TEMPLATES["guard"])
        pts = [(int(p[0]), int(p[1])) for p in (patrol or [])]
        return cls(
            eid=eid,
            kind=kind if kind in ENEMY_TEMPLATES else "guard",
            x=x,
            y=y,
            hp=int(tpl["hp"]),
            max_hp=int(tpl["hp"]),
            attack_range=int(tpl["range"]),
            dmg_min=int(tpl["dmg_min"]),
            dmg_max=int(tpl["dmg_max"]),
            accuracy=int(tpl["accuracy"]),
            vision=int(tpl["vision"]),
            burst=int(tpl.get("burst", 1)),
            is_boss=bool(tpl.get("is_boss", False)),
            xp_reward=int(tpl.get("xp", 20)),
            facing=facing,
            state="patrol" if pts else "idle",
            patrol=pts,
        )


@dataclass
class NPC:
    npc_id: str
    role: str
    x: int
    y: int
    facing: str = "E"
    recruited: bool = False
    hp: int = 75
    max_hp: int = 75
    attack_range: int = 7
    dmg_min: int = 6
    dmg_max: int = 10
    accuracy: int = 76
    heal_cooldown: int = 0

    @property
    def alive(self) -> bool:
        return self.hp > 0

    @property
    def name_key(self) -> str:
        return f"npc_{self.npc_id}"

    @classmethod
    def from_npc_id(cls, npc_id: str, x: int, y: int, facing: str = "E") -> "NPC":
        if npc_id == "medic_pingu":
            return cls(npc_id=npc_id, role="medic", x=x, y=y, facing=facing, hp=75, max_hp=75, attack_range=7, dmg_min=5, dmg_max=9, accuracy=75)
        if npc_id == "engineer_tux":
            return cls(npc_id=npc_id, role="engineer", x=x, y=y, facing=facing, hp=85, max_hp=85, attack_range=8, dmg_min=7, dmg_max=11, accuracy=78)
        if npc_id == "cmdr_sandtux":
            return cls(npc_id="cmdr_sandtux", role="commander", x=x, y=y, facing=facing, hp=100, max_hp=100)
        if npc_id == "cmdr_tank":
            return cls(npc_id="cmdr_tank", role="commander", x=x, y=y, facing=facing, hp=100, max_hp=100)
        return cls(npc_id="commander_pengu", role="commander", x=x, y=y, facing=facing, hp=100, max_hp=100)


@dataclass
class Pickup:
    x: int
    y: int
    kind: str  # fish_medkit, snow_ammo, ice_ammo, grenade, repair_kit, key_item, dynamite, armor_vest, spreader_pickup


@dataclass
class TracerEffect:
    x0: int
    y0: int
    x1: int
    y1: int
    color: tuple[int, int, int]
    ttl: float = 0.16


@dataclass
class FloatingText:
    x: float
    y: float
    text: str
    color: tuple[int, int, int]
    ttl: float = 0.85


@dataclass
class BlastRing:
    x: int
    y: int
    max_radius: float
    color: tuple[int, int, int]
    ttl: float = 0.35
    max_ttl: float = 0.35
