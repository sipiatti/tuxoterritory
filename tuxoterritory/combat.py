"""Directional cover, hit chance, perks, armor absorption, and reload (v0.3.0)."""
from __future__ import annotations

import random

from .entities import Enemy, Player, WeaponSpec
from .fov import has_line_of_sight, tile_distance
from .map_data import ZoneData, blocks_shot, tile_cover_level


def _sign(v: int) -> int:
    return 1 if v > 0 else (-1 if v < 0 else 0)


def compute_directional_cover(
    zone: ZoneData,
    defender_x: int,
    defender_y: int,
    attacker_x: int,
    attacker_y: int,
) -> tuple[int, str]:
    dist = tile_distance(attacker_x, attacker_y, defender_x, defender_y)
    if dist <= 1.5:
        return (0, "none")

    dx = attacker_x - defender_x
    dy = attacker_y - defender_y
    sx = _sign(dx)
    sy = _sign(dy)

    candidates: list[tuple[int, int]] = []
    if sx != 0 and sy != 0:
        candidates.append((defender_x + sx, defender_y + sy))
        if abs(dx) >= abs(dy):
            candidates.append((defender_x + sx, defender_y))
        else:
            candidates.append((defender_x, defender_y + sy))
    else:
        candidates.append((defender_x + sx, defender_y + sy))

    best_level = 0
    for cx, cy in candidates:
        if zone.in_bounds(cx, cy):
            lvl = tile_cover_level(zone.get_tile(cx, cy))
            if lvl > best_level:
                best_level = lvl

    if best_level >= 2:
        return (50, "full")
    if best_level == 1:
        return (30, "half")
    return (0, "none")


def compute_ambient_cover(zone: ZoneData, x: int, y: int) -> tuple[int, str]:
    best = 0
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        nx, ny = x + dx, y + dy
        if zone.in_bounds(nx, ny):
            lvl = tile_cover_level(zone.get_tile(nx, ny))
            if lvl > best:
                best = lvl
    if best >= 2:
        return (50, "full")
    if best == 1:
        return (30, "half")
    return (0, "none")


def compute_hit_chance(
    weapon: WeaponSpec,
    dist: float,
    cover_pct: int,
    los_clear: bool,
    *,
    accuracy_bonus: int = 0,
) -> int:
    if not los_clear or dist > weapon.range + 0.4:
        return 0
    if weapon.melee:
        return min(98, weapon.base_accuracy)
    falloff = max(0, int((dist - 2.0) * 3.0))
    chance = weapon.base_accuracy + accuracy_bonus - falloff - cover_pct
    return max(10, min(97, chance))


def compute_enemy_hit_chance(
    enemy: Enemy,
    dist: float,
    cover_pct: int,
    los_clear: bool,
) -> int:
    if not los_clear or dist > enemy.attack_range + 0.4:
        return 0
    falloff = max(0, int((dist - 2.0) * 3.5))
    chance = enemy.accuracy - falloff - cover_pct
    return max(8, min(88, chance))


def evaluate_player_shot(
    zone: ZoneData,
    player: Player,
    tx: int,
    ty: int,
) -> dict[str, object]:
    wpn = player.weapon
    dist = tile_distance(player.x, player.y, tx, ty)
    los_clear = has_line_of_sight(
        player.x,
        player.y,
        tx,
        ty,
        lambda x, y: blocks_shot(zone.get_tile(x, y)),
    )
    cover_pct, cover_kind = compute_directional_cover(zone, tx, ty, player.x, player.y)
    in_range = dist <= wpn.range + 0.4
    acc_bonus = 12 if ("sharpshooter" in player.perks and not wpn.melee) else 0
    chance = compute_hit_chance(wpn, dist, cover_pct, los_clear, accuracy_bonus=acc_bonus)
    return {
        "dist": dist,
        "in_range": in_range,
        "los_clear": los_clear,
        "cover_pct": cover_pct,
        "cover_kind": cover_kind,
        "hit_chance": chance,
    }


def resolve_damage(
    rng: random.Random,
    dmg_min: int,
    dmg_max: int,
    cover_pct: int,
    *,
    crit_chance: int = 0,
) -> tuple[int, bool]:
    raw = rng.randint(dmg_min, dmg_max)
    is_crit = crit_chance > 0 and rng.randint(1, 100) <= crit_chance
    if is_crit:
        raw = int(round(raw * 1.45))
    if cover_pct >= 50:
        raw = max(2, int(round(raw * 0.72)))
    elif cover_pct >= 30:
        raw = max(2, int(round(raw * 0.85)))
    return (raw, is_crit)


def apply_player_damage(player: Player, raw_dmg: int, *, in_cover: bool = False) -> tuple[int, int]:
    """Apply incoming damage to player with tactical_cover perk and 50% armor absorption.

    Returns (hp_lost, armor_lost).
    """
    dmg = raw_dmg
    if in_cover and "tactical_cover" in player.perks:
        dmg = max(1, dmg - 2)
    armor_lost = 0
    if player.armor > 0 and dmg > 0:
        absorb = min(player.armor, (dmg + 1) // 2)
        player.armor -= absorb
        armor_lost = absorb
        dmg -= absorb
    hp_lost = min(player.hp, max(0, dmg))
    player.hp = max(0, player.hp - hp_lost)
    return (hp_lost, armor_lost)


def reload_player_weapon(player: Player) -> tuple[bool, str]:
    wpn = player.weapon
    if wpn.melee or wpn.ammo_type is None:
        return (False, "log_mag_full")
    max_mag = player.effective_mag_size(wpn.key)
    cur_mag = player.mag.get(wpn.key, 0)
    if cur_mag >= max_mag:
        return (False, "log_mag_full")
    reserve = player.reserve.get(wpn.ammo_type, 0)
    if reserve <= 0:
        return (False, "log_no_ammo")
    need = max_mag - cur_mag
    taken = min(need, reserve)
    player.mag[wpn.key] = cur_mag + taken
    player.reserve[wpn.ammo_type] = reserve - taken
    return (True, "log_reload")
