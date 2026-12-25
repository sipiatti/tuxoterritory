"""Shared tile renderer (Game + Editor), tactical sidebar, minimap, AoE & Phase 3 overlays."""
from __future__ import annotations

from typing import Any
import pygame

from .combat import evaluate_player_shot
from .entities import WEAPON_SLOTS, WEAPONS
from .fov import bresenham_line, tile_distance
from .i18n import I18n
from .map_data import TILE_DEFS, ZoneData
from .quests import DialogueNode
from .sprites import SpriteBank
from . import theme
from .world import FUEL_TANK_HP, GRENADE_RANGE, WorldState


def draw_zone_tiles(
    surface: pygame.Surface,
    viewport: pygame.Rect,
    zone_data: ZoneData,
    sprites: SpriteBank,
    cam_x: float,
    cam_y: float,
    *,
    visible: set[tuple[int, int]] | None = None,
    explored: set[tuple[int, int]] | None = None,
    show_grid: bool = False,
) -> None:
    ts = sprites.ts
    surface.fill(theme.VIEWPORT_BG, viewport)
    clip_prev = surface.get_clip()
    surface.set_clip(viewport)

    start_x = max(0, int(cam_x // ts))
    start_y = max(0, int(cam_y // ts))
    end_x = min(zone_data.width, int((cam_x + viewport.width) // ts) + 2)
    end_y = min(zone_data.height, int((cam_y + viewport.height) // ts) + 2)

    fog_tile = pygame.Surface((ts, ts), pygame.SRCALPHA)
    fog_tile.fill((18, 28, 46, theme.FOG_EXPLORED_ALPHA))

    for ty in range(start_y, end_y):
        row = zone_data.tiles[ty]
        sy = viewport.y + int(ty * ts - cam_y)
        for tx in range(start_x, end_x):
            sx = viewport.x + int(tx * ts - cam_x)
            if explored is not None and (tx, ty) not in explored:
                pygame.draw.rect(surface, theme.FOG_UNEXPLORED, (sx, sy, ts, ts))
                continue
            code = row[tx]
            spr = sprites.tiles.get(code, sprites.tiles["snow"])
            surface.blit(spr, (sx, sy))
            if visible is not None and (tx, ty) not in visible:
                surface.blit(fog_tile, (sx, sy))
            if show_grid:
                pygame.draw.rect(surface, (110, 134, 168, 80), (sx, sy, ts, ts), 1)

    surface.set_clip(clip_prev)



def draw_audio_toggle_pill(
    surface: pygame.Surface,
    rect: pygame.Rect,
    kind: str,
    enabled: bool,
    hovered: bool = False,
) -> None:
    """Draw a crisp clickable Music (note) or SFX (speaker) indicator pill."""
    if enabled:
        bg = (74, 198, 152) if kind == "music" else (84, 168, 242)
        if hovered:
            bg = tuple(min(255, c + 16) for c in bg)
        border = (42, 138, 102) if kind == "music" else (48, 118, 196)
        fg = theme.WHITE
    else:
        bg = (224, 230, 240) if not hovered else (212, 220, 234)
        border = (168, 178, 196)
        fg = (112, 122, 142)

    pygame.draw.rect(surface, bg, rect, border_radius=6)
    pygame.draw.rect(surface, border, rect, 1, border_radius=6)

    cx, cy = rect.centerx, rect.centery
    if kind == "music":
        # Double eighth-note vector icon
        x1, x2 = cx - 4, cx + 3
        y_head = cy + 3
        y_top = cy - 4
        pygame.draw.circle(surface, fg, (x1, y_head), 2)
        pygame.draw.circle(surface, fg, (x2, y_head - 1), 2)
        pygame.draw.line(surface, fg, (x1 + 1, y_head), (x1 + 1, y_top), 2)
        pygame.draw.line(surface, fg, (x2 + 1, y_head - 1), (x2 + 1, y_top - 1), 2)
        pygame.draw.line(surface, fg, (x1 + 1, y_top), (x2 + 1, y_top - 1), 2)
    else:
        # Speaker cone vector icon
        pts = [
            (cx - 7, cy - 2),
            (cx - 4, cy - 2),
            (cx - 1, cy - 5),
            (cx - 1, cy + 5),
            (cx - 4, cy + 2),
            (cx - 7, cy + 2),
        ]
        pygame.draw.polygon(surface, fg, pts)
        if enabled:
            pygame.draw.arc(surface, fg, pygame.Rect(cx - 1, cy - 4, 6, 8), -0.9, 0.9, 2)
            pygame.draw.arc(surface, fg, pygame.Rect(cx + 1, cy - 6, 7, 12), -0.9, 0.9, 2)
        else:
            pygame.draw.line(surface, theme.BAD, (cx + 2, cy - 3), (cx + 7, cy + 3), 2)
            pygame.draw.line(surface, theme.BAD, (cx + 7, cy - 3), (cx + 2, cy + 3), 2)

    if not enabled and kind == "music":
        pygame.draw.line(surface, theme.BAD, (cx - 7, cy + 5), (cx + 7, cy - 5), 2)


def draw_game_screen(
    surface: pygame.Surface,
    world: WorldState,
    sprites: SpriteBank,
    i18n: I18n,
    cam_x: float,
    cam_y: float,
    *,
    aim_mode: bool = False,
    grenade_mode: bool = False,
    aim_tile: tuple[int, int] | None = None,
    music_on: bool = True,
    sfx_on: bool = True,
) -> dict[str, pygame.Rect]:
    w, h = surface.get_size()
    ts = sprites.ts
    viewport = pygame.Rect(0, 0, w - theme.SIDEBAR_WIDTH, h - theme.HOTBAR_HEIGHT)
    sidebar = pygame.Rect(viewport.right, 0, theme.SIDEBAR_WIDTH, h - theme.HOTBAR_HEIGHT)
    hotbar = pygame.Rect(0, viewport.bottom, w, theme.HOTBAR_HEIGHT)

    zrt = world.zone
    draw_zone_tiles(
        surface, viewport, zrt.data, sprites, cam_x, cam_y, visible=zrt.visible, explored=zrt.explored
    )

    clip_prev = surface.get_clip()
    surface.set_clip(viewport)

    # Fuel tank HP bars
    for (fx, fy), fhp in zrt.fuel_tanks.items():
        if (fx, fy) in zrt.visible:
            sx = viewport.x + int(fx * ts - cam_x)
            sy = viewport.y + int(fy * ts - cam_y)
            ratio = max(0.0, fhp / max(1, FUEL_TANK_HP))
            pygame.draw.rect(surface, (30, 36, 52), (sx + 2, sy - 5, ts - 4, 4))
            pygame.draw.rect(surface, theme.ACCENT_ORANGE, (sx + 2, sy - 5, int((ts - 4) * ratio), 4))

    # Pickups
    for p in zrt.pickups:
        if (p.x, p.y) in zrt.visible:
            sx = viewport.x + int(p.x * ts - cam_x)
            sy = viewport.y + int(p.y * ts - cam_y)
            spr = sprites.entities.get(p.kind)
            if spr:
                surface.blit(spr, (sx, sy))

    # Non-recruited NPCs
    f_badge = theme.get_font(12, "extrabold")
    for npc in zrt.npcs:
        if not npc.alive or (npc.x, npc.y) not in zrt.visible:
            continue
        sx = viewport.x + int(npc.x * ts - cam_x)
        sy = viewport.y + int(npc.y * ts - cam_y)
        spr = sprites.entities.get(f"npc_{npc.npc_id}", sprites.entities["npc"])
        surface.blit(spr, (sx, sy))
        badge = "!" if (npc.npc_id == "commander_pengu" and not world.quests.talked_commander) else "?"
        bcol = theme.ACCENT_GOLD if badge == "!" else theme.ACCENT_TEAL
        pygame.draw.circle(surface, bcol, (sx + ts - 6, sy + 2), 7)
        bt = f_badge.render(badge, True, theme.WHITE)
        surface.blit(bt, bt.get_rect(center=(sx + ts - 6, sy + 2)))

    # Recruited Companions
    for comp in world.companions:
        if not comp.alive:
            continue
        sx = viewport.x + int(comp.x * ts - cam_x)
        sy = viewport.y + int(comp.y * ts - cam_y)
        spr = sprites.entities.get(f"npc_{comp.npc_id}", sprites.entities["npc"])
        surface.blit(spr, (sx, sy))
        ratio = max(0.0, comp.hp / max(1, comp.max_hp))
        pygame.draw.rect(surface, (26, 36, 52), (sx + 3, sy - 4, ts - 6, 4))
        pygame.draw.rect(surface, theme.ACCENT_TEAL, (sx + 3, sy - 4, int((ts - 6) * ratio), 4))

    # Visible enemies & bosses
    for e in zrt.enemies:
        if not e.alive or (e.x, e.y) not in zrt.visible:
            continue
        sx = viewport.x + int(e.x * ts - cam_x)
        sy = viewport.y + int(e.y * ts - cam_y)
        spr = sprites.entities.get(e.kind, sprites.entities["guard"])
        surface.blit(spr, (sx, sy))
        ratio = max(0.0, e.hp / max(1, e.max_hp))
        bar_h = 5 if e.is_boss else 4
        pygame.draw.rect(surface, (30, 36, 52), (sx + 2, sy - 6, ts - 4, bar_h))
        hp_col = theme.ACCENT_PURPLE if e.is_boss else (theme.GOOD if ratio > 0.5 else (theme.WARN if ratio > 0.25 else theme.BAD))
        pygame.draw.rect(surface, hp_col, (sx + 2, sy - 6, int((ts - 4) * ratio), bar_h))

    # Player (Tuxo)
    px = viewport.x + int(world.player.x * ts - cam_x)
    py = viewport.y + int(world.player.y * ts - cam_y)
    tux_spr = sprites.entities.get(f"tuxo_{world.player.facing}", sprites.entities["tuxo_E"])
    surface.blit(tux_spr, (px, py))

    # Cryo Grenade 3x3 AoE Preview OR Weapon Aiming Line
    aim_eval: dict[str, object] | None = None
    if grenade_mode and aim_tile is not None:
        tx, ty = aim_tile
        in_rng = tile_distance(world.player.x, world.player.y, tx, ty) <= GRENADE_RANGE
        aoe_col = (102, 226, 255) if in_rng else (246, 98, 114)
        aoe_surf = pygame.Surface((ts, ts), pygame.SRCALPHA)
        aoe_surf.fill((*aoe_col, 95))
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                gx, gy = tx + dx, ty + dy
                if zrt.data.in_bounds(gx, gy):
                    rx = viewport.x + int(gx * ts - cam_x)
                    ry = viewport.y + int(gy * ts - cam_y)
                    surface.blit(aoe_surf, (rx, ry))
                    pygame.draw.rect(surface, aoe_col, (rx, ry, ts, ts), 2)
        line = bresenham_line(world.player.x, world.player.y, tx, ty)
        for lx, ly in line[1:]:
            cx = viewport.x + int(lx * ts - cam_x) + ts // 2
            cy = viewport.y + int(ly * ts - cam_y) + ts // 2
            pygame.draw.circle(surface, aoe_col, (cx, cy), 4)
        # Badge
        f_small = theme.get_font(13, "bold")
        b_txt = "3x3 CRYO AoE" if in_rng else i18n.t("out_of_range")
        bs = f_small.render(b_txt, True, theme.WHITE)
        rx = viewport.x + int((tx + 2) * ts - cam_x)
        ry = viewport.y + int(ty * ts - cam_y) + 4
        bg = bs.get_rect(topleft=(rx, ry)).inflate(10, 4)
        pygame.draw.rect(surface, (24, 42, 68), bg, border_radius=6)
        pygame.draw.rect(surface, aoe_col, bg, 1, border_radius=6)
        surface.blit(bs, (rx, ry))
    elif aim_mode and aim_tile is not None:
        tx, ty = aim_tile
        aim_eval = evaluate_player_shot(zrt.data, world.player, tx, ty)
        line = bresenham_line(world.player.x, world.player.y, tx, ty)
        ok = bool(aim_eval["in_range"] and aim_eval["los_clear"])
        dot_col = (102, 236, 168) if ok else (246, 98, 114)
        for lx, ly in line[1:]:
            cx = viewport.x + int(lx * ts - cam_x) + ts // 2
            cy = viewport.y + int(ly * ts - cam_y) + ts // 2
            pygame.draw.circle(surface, dot_col, (cx, cy), 4)
        rx = viewport.x + int(tx * ts - cam_x)
        ry = viewport.y + int(ty * ts - cam_y)
        pygame.draw.rect(surface, dot_col, (rx + 1, ry + 1, ts - 2, ts - 2), 2, border_radius=4)
        f_small = theme.get_font(13, "bold")
        if ok:
            badge_txt = f"{aim_eval['hit_chance']}%"
            if int(aim_eval["cover_pct"]) > 0:
                badge_txt += f" (-{aim_eval['cover_pct']}%)"
        elif not aim_eval["in_range"]:
            badge_txt = i18n.t("out_of_range")
        else:
            badge_txt = i18n.t("blocked")
        b_surf = f_small.render(badge_txt, True, theme.WHITE)
        b_rect = b_surf.get_rect(topleft=(rx + ts + 4, ry + 4))
        bg_r = b_rect.inflate(10, 4)
        pygame.draw.rect(surface, (28, 36, 56), bg_r, border_radius=6)
        pygame.draw.rect(surface, dot_col, bg_r, 1, border_radius=6)
        surface.blit(b_surf, b_rect)

    # Expanding AoE / Level-Up Blast Rings
    for bl in world.blasts:
        prog = 1.0 - max(0.0, bl.ttl / max(0.01, bl.max_ttl))
        rad = max(6, int(prog * bl.max_radius * ts))
        cx = viewport.x + int(bl.x * ts - cam_x) + ts // 2
        cy = viewport.y + int(bl.y * ts - cam_y) + ts // 2
        pygame.draw.circle(surface, bl.color, (cx, cy), rad, 3)

    # Tracers
    for tr in world.tracers:
        p0 = (viewport.x + int(tr.x0 * ts - cam_x) + ts // 2, viewport.y + int(tr.y0 * ts - cam_y) + ts // 2)
        p1 = (viewport.x + int(tr.x1 * ts - cam_x) + ts // 2, viewport.y + int(tr.y1 * ts - cam_y) + ts // 2)
        pygame.draw.line(surface, tr.color, p0, p1, 3)

    # Floating numbers
    f_float = theme.get_font(15, "extrabold")
    for fl in world.floats:
        fx = viewport.x + int(fl.x * ts - cam_x) + ts // 2
        fy = viewport.y + int(fl.y * ts - cam_y)
        txt = f_float.render(fl.text, True, fl.color)
        surface.blit(txt, txt.get_rect(center=(fx, fy)))

    # Top banner
    f_ban = theme.get_font(13, "bold")
    if world.playtest_mode:
        bt = f_ban.render(i18n.t("playtest_banner"), True, theme.WHITE)
        br = bt.get_rect(topleft=(12, 10)).inflate(16, 8)
        pygame.draw.rect(surface, theme.ACCENT_PURPLE, br, border_radius=8)
        surface.blit(bt, bt.get_rect(center=br.center))
    elif grenade_mode:
        gt = f_ban.render(i18n.t("grenade_hint"), True, theme.WHITE)
        gr = gt.get_rect(midtop=(viewport.centerx, 10)).inflate(18, 8)
        pygame.draw.rect(surface, (24, 52, 82), gr, border_radius=8)
        pygame.draw.rect(surface, (102, 226, 255), gr, 2, border_radius=8)
        surface.blit(gt, gt.get_rect(center=gr.center))
    elif aim_mode:
        at = f_ban.render(i18n.t("aim_hint"), True, theme.WHITE)
        ar = at.get_rect(midtop=(viewport.centerx, 10)).inflate(18, 8)
        pygame.draw.rect(surface, (36, 52, 82), ar, border_radius=8)
        pygame.draw.rect(surface, theme.ACCENT_GOLD, ar, 2, border_radius=8)
        surface.blit(at, at.get_rect(center=ar.center))
    else:
        obj_txt = f"{i18n.t('quest_active_prefix')}: {world.quests.active_objective_text(i18n)}"
        if len(obj_txt) > 76:
            obj_txt = obj_txt[:73] + "..."
        bt = f_ban.render(obj_txt, True, theme.WHITE)
        br = bt.get_rect(topleft=(12, 10)).inflate(18, 8)
        pygame.draw.rect(surface, (28, 42, 68), br, border_radius=8)
        pygame.draw.rect(surface, theme.ACCENT_GOLD, br, 2, border_radius=8)
        surface.blit(bt, bt.get_rect(center=br.center))

    surface.set_clip(clip_prev)

    ui_rects = _draw_sidebar(surface, sidebar, world, i18n, aim_mode, aim_tile, music_on=music_on, sfx_on=sfx_on)

    # Bottom hotbar
    pygame.draw.rect(surface, (32, 42, 66), hotbar)
    pygame.draw.line(surface, theme.ACCENT_BLUE, (0, hotbar.y), (w, hotbar.y), 2)
    f_hot = theme.get_font(12, "medium")
    htxt = f_hot.render(i18n.t("hotbar"), True, theme.TEXT_LIGHT)
    surface.blit(htxt, htxt.get_rect(midleft=(12, hotbar.centery)))

    ui_rects["viewport"] = viewport
    return ui_rects


def _draw_sidebar(
    surface: pygame.Surface,
    rect: pygame.Rect,
    world: WorldState,
    i18n: I18n,
    aim_mode: bool,
    aim_tile: tuple[int, int] | None,
    music_on: bool = True,
    sfx_on: bool = True,
) -> dict[str, pygame.Rect]:
    rects: dict[str, pygame.Rect] = {}
    pygame.draw.rect(surface, theme.PANEL_BG, rect)
    pygame.draw.line(surface, theme.PANEL_BORDER, (rect.x, 0), (rect.x, rect.bottom), 2)

    pad = 10
    x = rect.x + pad
    cw = rect.width - pad * 2
    y = 7

    f_title = theme.get_font(16, "extrabold")
    f_bold = theme.get_font(12, "bold")
    f_sm = theme.get_font(11, "medium")

    # 1. Zone Header + Level Badge
    zname = world.zone.data.name_hu if i18n.lang == "hu" else world.zone.data.name_en
    card = pygame.Rect(x, y, cw, 48)
    pygame.draw.rect(surface, theme.PANEL_CARD, card, border_radius=10)
    pygame.draw.rect(surface, theme.PANEL_BORDER, card, 2, border_radius=10)
    surface.blit(f_title.render((zname[:19] + "..." if len(zname) > 20 else zname), True, theme.TEXT), (card.x + 10, card.y + 4))
    meta = f"{i18n.t('turn')}: {world.player.turns} · {i18n.t('kills')}: {world.player.kills}"
    surface.blit(f_sm.render(meta, True, theme.TEXT_SOFT), (card.x + 10, card.y + 27))
    # Level badge
    lv_r = pygame.Rect(card.right - 96, card.y + 5, 48, 20)
    pygame.draw.rect(surface, theme.ACCENT_GOLD, lv_r, border_radius=6)
    lvt = f_sm.render(f"{i18n.t('level_short')} {world.player.level}", True, theme.WHITE)
    surface.blit(lvt, lvt.get_rect(center=lv_r.center))
    # Lang pill
    lang_btn = pygame.Rect(card.right - 44, card.y + 5, 36, 20)
    pygame.draw.rect(surface, theme.BTN_BLUE[0], lang_btn, border_radius=6)
    lt = f_sm.render(i18n.lang.upper(), True, theme.WHITE)
    surface.blit(lt, lt.get_rect(center=lang_btn.center))
    rects["lang_btn"] = lang_btn

    # Clickable Music & SFX indicator pills
    mx, my = pygame.mouse.get_pos()
    music_btn = pygame.Rect(card.right - 96, card.y + 27, 46, 17)
    sfx_btn = pygame.Rect(card.right - 44, card.y + 27, 36, 17)
    draw_audio_toggle_pill(surface, music_btn, "music", music_on, hovered=music_btn.collidepoint((mx, my)))
    draw_audio_toggle_pill(surface, sfx_btn, "sfx", sfx_on, hovered=sfx_btn.collidepoint((mx, my)))
    rects["music_btn"] = music_btn
    rects["sfx_btn"] = sfx_btn
    y = card.bottom + 5

    # 2. HP, Armor, XP & Cover Card
    card = pygame.Rect(x, y, cw, 88)
    pygame.draw.rect(surface, theme.PANEL_CARD, card, border_radius=10)
    pygame.draw.rect(surface, theme.PANEL_BORDER, card, 2, border_radius=10)
    p = world.player

    # HP + Armor side by side
    half_w = (cw - 26) // 2
    surface.blit(f_bold.render(f"{i18n.t('hp')}: {p.hp}/{p.max_hp}", True, theme.TEXT), (card.x + 10, card.y + 4))
    hp_bg = pygame.Rect(card.x + 10, card.y + 21, half_w, 10)
    pygame.draw.rect(surface, (226, 232, 244), hp_bg, border_radius=5)
    hr = max(0.0, p.hp / max(1, p.max_hp))
    hcol = theme.GOOD if hr > 0.5 else (theme.WARN if hr > 0.25 else theme.BAD)
    if hr > 0:
        pygame.draw.rect(surface, hcol, (hp_bg.x, hp_bg.y, int(hp_bg.width * hr), hp_bg.height), border_radius=5)

    ax = card.x + 16 + half_w
    surface.blit(f_bold.render(f"{i18n.t('armor')}: {p.armor}/{p.max_armor}", True, theme.INFO), (ax, card.y + 4))
    ar_bg = pygame.Rect(ax, card.y + 21, half_w, 10)
    pygame.draw.rect(surface, (226, 232, 244), ar_bg, border_radius=5)
    ar_r = max(0.0, p.armor / max(1, p.max_armor))
    if ar_r > 0:
        pygame.draw.rect(surface, theme.ACCENT_BLUE, (ar_bg.x, ar_bg.y, int(ar_bg.width * ar_r), ar_bg.height), border_radius=5)

    # XP bar
    surface.blit(f_sm.render(f"{i18n.t('xp')}: {p.xp}/{p.xp_next}", True, theme.TEXT_SOFT), (card.x + 10, card.y + 35))
    xp_bg = pygame.Rect(card.x + 10, card.y + 50, cw - 20, 8)
    pygame.draw.rect(surface, (232, 236, 244), xp_bg, border_radius=4)
    xr = max(0.0, min(1.0, p.xp / max(1, p.xp_next)))
    if xr > 0:
        pygame.draw.rect(surface, theme.ACCENT_GOLD, (xp_bg.x, xp_bg.y, int(xp_bg.width * xr), xp_bg.height), border_radius=4)

    # Cover
    cov_pct, cov_kind = world.player_cover_info()
    cov_col = theme.GOOD if cov_pct >= 50 else (theme.WARN if cov_pct >= 30 else theme.TEXT_SOFT)
    cov_lbl = i18n.t(f"cover_{cov_kind}", pct=cov_pct)
    sh_x, sh_y = card.x + 12, card.y + 65
    pygame.draw.polygon(surface, cov_col, [(sh_x, sh_y), (sh_x + 11, sh_y), (sh_x + 11, sh_y + 8), (sh_x + 5, sh_y + 13), (sh_x, sh_y + 8)])
    surface.blit(f_bold.render(f"{i18n.t('cover')}: {cov_lbl}", True, cov_col), (sh_x + 17, sh_y - 1))
    y = card.bottom + 5

    # 3. Weapons (1-4) & Cryo Grenade [T]
    card = pygame.Rect(x, y, cw, 92)
    pygame.draw.rect(surface, theme.PANEL_CARD, card, border_radius=10)
    pygame.draw.rect(surface, theme.PANEL_BORDER, card, 2, border_radius=10)
    wpn = p.weapon
    wname = i18n.t(wpn.name_key)
    max_mag = p.effective_mag_size(wpn.key)
    ammo_txt = i18n.t("melee_ammo") if wpn.melee else f"{p.mag.get(wpn.key, 0)}/{max_mag} (+{p.reserve.get(wpn.ammo_type or '', 0)})"
    surface.blit(f_bold.render(wname, True, theme.TEXT), (card.x + 10, card.y + 5))
    surface.blit(f_sm.render(f"{i18n.t('ammo')}: {ammo_txt}", True, theme.INFO), (card.x + 10, card.y + 22))

    # Grenade button top-right
    g_btn = pygame.Rect(card.right - 108, card.y + 6, 98, 24)
    g_col = theme.BTN_TEAL if p.grenades > 0 else theme.BTN_GREY
    theme.draw_rounded_button(surface, g_btn, i18n.t("grenade_btn", n=p.grenades), g_col, f_sm, text_color=theme.WHITE if p.grenades > 0 else theme.TEXT_SOFT, radius=6)
    rects["grenade_btn"] = g_btn

    # 4 Weapon slots (2x2)
    sw = (cw - 24) // 2
    for idx, skey in enumerate(WEAPON_SLOTS):
        ci, ri = idx % 2, idx // 2
        srect = pygame.Rect(card.x + 10 + ci * (sw + 4), card.y + 40 + ri * 24, sw, 21)
        owned = skey in p.owned_weapons
        active = p.weapon_key == skey
        col = theme.BTN_BLUE if active else (theme.BTN_GREY if owned else ((236, 238, 244), (210, 214, 224)))
        tcol = theme.WHITE if active else (theme.TEXT if owned else theme.TEXT_SOFT)
        lbl = f"[{idx + 1}] " + i18n.t(WEAPONS[skey].name_key).split()[0]
        if not owned:
            lbl += " (locked)"
        theme.draw_rounded_button(surface, srect, lbl[:18], col, f_sm, active=active, text_color=tcol, radius=5)
        rects[f"weapon_{idx}"] = srect
    y = card.bottom + 5

    # 4. Squad & Key Items
    card = pygame.Rect(x, y, cw, 76)
    pygame.draw.rect(surface, theme.PANEL_CARD, card, border_radius=10)
    pygame.draw.rect(surface, theme.PANEL_BORDER, card, 2, border_radius=10)
    mode_lbl = i18n.t("squad_follow") if world.companions_follow else i18n.t("squad_stay")
    surface.blit(f_bold.render(f"{i18n.t('squad')} ({len(world.companions)}/2)", True, theme.TEXT), (card.x + 10, card.y + 4))
    pill = pygame.Rect(card.right - 96, card.y + 3, 86, 19)
    pygame.draw.rect(surface, theme.ACCENT_TEAL if world.companions_follow else theme.WARN, pill, border_radius=6)
    pt = f_sm.render(mode_lbl, True, theme.WHITE)
    surface.blit(pt, pt.get_rect(center=pill.center))
    rects["squad_toggle"] = pill

    cy = card.y + 24
    if not world.companions:
        surface.blit(f_sm.render(i18n.t("squad_empty"), True, theme.TEXT_SOFT), (card.x + 10, cy))
    else:
        for comp in world.companions[:2]:
            cname = i18n.t(comp.name_key)
            surface.blit(f_sm.render(f"{cname}: {comp.hp}/{comp.max_hp}", True, theme.GOOD), (card.x + 10, cy))
            cy += 14
    ix, iy = card.x + 10, card.bottom - 20
    for item_code in ("repair_kit", "bunker_key", "dynamite"):
        has_it = item_code in p.items
        tag = i18n.t(f"item_short_{item_code}")
        ir = pygame.Rect(ix, iy, 88, 16)
        pygame.draw.rect(surface, theme.ACCENT_GOLD if has_it else (232, 236, 246), ir, border_radius=5)
        it = f_sm.render(tag, True, theme.WHITE if has_it else theme.TEXT_SOFT)
        surface.blit(it, it.get_rect(center=ir.center))
        ix += 94
    y = card.bottom + 5

    # 5. Target Info
    card = pygame.Rect(x, y, cw, 48)
    pygame.draw.rect(surface, theme.PANEL_CARD, card, border_radius=10)
    pygame.draw.rect(surface, theme.PANEL_BORDER, card, 2, border_radius=10)
    target_enemy = world.zone.enemy_at(*aim_tile) if (aim_mode and aim_tile) else None
    if target_enemy is None:
        vis = world.visible_enemies()
        if vis:
            target_enemy = vis[0]
    if target_enemy is not None:
        ev = evaluate_player_shot(world.zone.data, p, target_enemy.x, target_enemy.y)
        ename = i18n.t(target_enemy.name_key)
        surface.blit(f_bold.render(f"{ename} ({target_enemy.hp}/{target_enemy.max_hp})", True, theme.BAD), (card.x + 10, card.y + 4))
        info_line = f"{i18n.t('hit_chance')}: {ev['hit_chance']}% · {i18n.t('range')}: {ev['dist']:.1f}"
        surface.blit(f_sm.render(info_line, True, theme.TEXT_SOFT), (card.x + 10, card.y + 24))
    else:
        surface.blit(f_bold.render(i18n.t("target"), True, theme.TEXT), (card.x + 10, card.y + 5))
        surface.blit(f_sm.render(i18n.t("no_target"), True, theme.TEXT_SOFT), (card.x + 10, card.y + 24))
    y = card.bottom + 5

    # 6. Mini-map
    mm_h = 104
    card = pygame.Rect(x, y, cw, mm_h)
    pygame.draw.rect(surface, theme.PANEL_CARD, card, border_radius=10)
    pygame.draw.rect(surface, theme.PANEL_BORDER, card, 2, border_radius=10)
    surface.blit(f_sm.render(i18n.t("minimap"), True, theme.TEXT_SOFT), (card.x + 10, card.y + 3))
    z = world.zone.data
    inner = pygame.Rect(card.x + 10, card.y + 18, cw - 20, mm_h - 24)
    pygame.draw.rect(surface, (20, 28, 44), inner, border_radius=6)
    cell = max(2, min(inner.width // max(1, z.width), inner.height // max(1, z.height)))
    ox = inner.x + (inner.width - cell * z.width) // 2
    oy = inner.y + (inner.height - cell * z.height) // 2
    for ty in range(z.height):
        for tx in range(z.width):
            if (tx, ty) not in world.zone.explored:
                continue
            col = TILE_DEFS.get(z.tiles[ty][tx], TILE_DEFS["snow"])["minimap"]
            if (tx, ty) not in world.zone.visible:
                col = (col[0] // 2, col[1] // 2, col[2] // 2)
            pygame.draw.rect(surface, col, (ox + tx * cell, oy + ty * cell, cell, cell))
    for e in world.zone.enemies:
        if e.alive and (e.x, e.y) in world.zone.visible:
            pygame.draw.rect(surface, theme.BAD, (ox + e.x * cell, oy + e.y * cell, max(3, cell), max(3, cell)))
    for c in world.companions:
        if c.alive:
            pygame.draw.rect(surface, theme.ACCENT_TEAL, (ox + c.x * cell, oy + c.y * cell, max(3, cell), max(3, cell)))
    pygame.draw.rect(surface, (46, 224, 146), (ox + p.x * cell, oy + p.y * cell, max(3, cell), max(3, cell)))
    y = card.bottom + 5

    # 7. Combat Log
    log_h = max(84, rect.bottom - y - 6)
    card = pygame.Rect(x, y, cw, log_h)
    pygame.draw.rect(surface, theme.PANEL_CARD, card, border_radius=10)
    pygame.draw.rect(surface, theme.PANEL_BORDER, card, 2, border_radius=10)
    surface.blit(f_sm.render(i18n.t("combat_log"), True, theme.TEXT_SOFT), (card.x + 10, card.y + 3))
    max_lines = max(3, (log_h - 22) // 16)
    ly = card.y + 19
    for msg, col in world.log[-max_lines:]:
        txt = msg if len(msg) <= 46 else msg[:43] + "..."
        surface.blit(f_sm.render(txt, True, col), (card.x + 10, ly))
        ly += 16

    return rects


def draw_levelup_overlay(surface: pygame.Surface, world: WorldState, i18n: I18n) -> dict[str, pygame.Rect]:
    w, h = surface.get_size()
    dim = pygame.Surface((w, h), pygame.SRCALPHA)
    dim.fill((16, 24, 42, 185))
    surface.blit(dim, (0, 0))

    box = pygame.Rect(0, 0, min(720, w - 80), 390)
    box.center = (w // 2, h // 2)
    pygame.draw.rect(surface, theme.PANEL_CARD, box, border_radius=18)
    pygame.draw.rect(surface, theme.ACCENT_GOLD, box, 4, border_radius=18)

    f_t = theme.get_font(26, "extrabold")
    f_sub = theme.get_font(15, "medium")
    f_pt = theme.get_font(17, "extrabold")
    f_pd = theme.get_font(14, "medium")

    t = f_t.render(i18n.t("lvlup_title", level=world.player.level), True, theme.ACCENT_GOLD)
    surface.blit(t, t.get_rect(midtop=(box.centerx, box.y + 18)))
    sub = f_sub.render(i18n.t("lvlup_sub"), True, theme.TEXT_SOFT)
    surface.blit(sub, sub.get_rect(midtop=(box.centerx, box.y + 56)))

    rects: dict[str, pygame.Rect] = {}
    py = box.y + 96
    colors = [theme.BTN_BLUE, theme.BTN_MINT, theme.BTN_PURPLE]
    for idx, pid in enumerate(world.pending_perk_choices[:3]):
        r = pygame.Rect(box.x + 26, py, box.width - 52, 80)
        face, edge = colors[idx % len(colors)]
        pygame.draw.rect(surface, theme.PANEL_BG, r, border_radius=12)
        pygame.draw.rect(surface, edge, r, 2, border_radius=12)
        badge = pygame.Rect(r.x + 12, r.y + 18, 42, 42)
        pygame.draw.rect(surface, face, badge, border_radius=10)
        bt = f_pt.render(f"[{idx + 1}]", True, theme.WHITE)
        surface.blit(bt, bt.get_rect(center=badge.center))

        ptitle = i18n.t(f"perk_{pid}")
        pdesc = i18n.t(f"perk_{pid}_desc")
        surface.blit(f_pt.render(ptitle, True, theme.TEXT), (badge.right + 16, r.y + 14))
        surface.blit(f_pd.render(pdesc, True, theme.TEXT_SOFT), (badge.right + 16, r.y + 44))
        rects[f"perk_{idx}"] = r
        py += 92
    return rects


def draw_inventory_overlay(surface: pygame.Surface, world: WorldState, sprites: SpriteBank, i18n: I18n) -> None:
    w, h = surface.get_size()
    dim = pygame.Surface((w, h), pygame.SRCALPHA)
    dim.fill((18, 26, 44, 180))
    surface.blit(dim, (0, 0))

    box = pygame.Rect(0, 0, min(800, w - 80), min(510, h - 70))
    box.center = (w // 2, h // 2)
    pygame.draw.rect(surface, theme.PANEL_CARD, box, border_radius=16)
    pygame.draw.rect(surface, theme.ACCENT_BLUE, box, 3, border_radius=16)

    f_t = theme.get_font(23, "extrabold")
    f_h = theme.get_font(16, "extrabold")
    f_m = theme.get_font(14, "medium")
    f_b = theme.get_font(14, "bold")

    p = world.player
    surface.blit(f_t.render(i18n.t("inv_title"), True, theme.TEXT), (box.x + 24, box.y + 16))

    # Left column: Portrait, Stats, Active Perks
    lx = box.x + 24
    port = pygame.Rect(lx, box.y + 62, 68, 68)
    pygame.draw.rect(surface, theme.BG_TOP, port, border_radius=12)
    pygame.draw.rect(surface, theme.PANEL_BORDER, port, 2, border_radius=12)
    surface.blit(pygame.transform.smoothscale(sprites.entities["tuxo_E"], (58, 58)), (port.x + 5, port.y + 5))

    sx = port.right + 14
    surface.blit(f_h.render(f"Tuxo  ·  {i18n.t('level_short')} {p.level}", True, theme.TEXT), (sx, box.y + 62))
    surface.blit(f_m.render(f"{i18n.t('xp')}: {p.xp}/{p.xp_next}  ·  {i18n.t('kills')}: {p.kills}", True, theme.TEXT_SOFT), (sx, box.y + 88))
    surface.blit(f_m.render(f"{i18n.t('hp')}: {p.hp}/{p.max_hp}  ·  {i18n.t('armor')}: {p.armor}/{p.max_armor}", True, theme.INFO), (sx, box.y + 110))

    py = box.y + 150
    surface.blit(f_h.render(i18n.t("inv_perks"), True, theme.ACCENT_PURPLE), (lx, py))
    py += 26
    if not p.perks:
        surface.blit(f_m.render(i18n.t("inv_no_perks"), True, theme.TEXT_SOFT), (lx, py))
    else:
        for pid in p.perks:
            surface.blit(f_b.render(f"• {i18n.t(f'perk_{pid}')}", True, theme.TEXT), (lx, py))
            py += 20
            surface.blit(f_m.render(f"  {i18n.t(f'perk_{pid}_desc')[:62]}", True, theme.TEXT_SOFT), (lx, py))
            py += 24

    # Right column: Weapons, Gear, Squad
    rx = box.centerx + 20
    ry = box.y + 62
    surface.blit(f_h.render(i18n.t("inv_weapons"), True, theme.ACCENT_BLUE), (rx, ry))
    ry += 26
    for idx, skey in enumerate(WEAPON_SLOTS):
        wspec = WEAPONS[skey]
        owned = skey in p.owned_weapons
        wname = i18n.t(wspec.name_key)
        if not owned:
            line = f"[{idx + 1}] {wname} (---)"
            col = theme.TEXT_SOFT
        elif wspec.melee:
            line = f"[{idx + 1}] {wname} ({wspec.dmg_min}-{wspec.dmg_max})"
            col = theme.TEXT
        else:
            mag = p.mag.get(skey, 0)
            mmag = p.effective_mag_size(skey)
            res = p.reserve.get(wspec.ammo_type or "", 0)
            line = f"[{idx + 1}] {wname}  {mag}/{mmag} (+{res})"
            col = theme.GOOD if p.weapon_key == skey else theme.TEXT
        surface.blit(f_m.render(line, True, col), (rx, ry))
        ry += 24

    ry += 14
    surface.blit(f_h.render(i18n.t("inv_gear"), True, theme.ACCENT_TEAL), (rx, ry))
    ry += 26
    surface.blit(f_m.render(f"• {i18n.t('grenade_btn', n=p.grenades)} / {p.max_grenades}", True, theme.TEXT), (rx, ry))
    ry += 24
    items_txt = ", ".join(i18n.t(f"item_short_{k}") for k in sorted(p.items)) if p.items else "-"
    surface.blit(f_m.render(f"• {i18n.t('items_label')}: {items_txt}", True, theme.TEXT), (rx, ry))

    ry += 38
    surface.blit(f_h.render(i18n.t("inv_squad"), True, theme.GOOD), (rx, ry))
    ry += 26
    if not world.companions:
        surface.blit(f_m.render(i18n.t("squad_empty"), True, theme.TEXT_SOFT), (rx, ry))
    else:
        for comp in world.companions:
            surface.blit(f_m.render(f"• {i18n.t(comp.name_key)}  ({comp.hp}/{comp.max_hp} HP)", True, theme.TEXT), (rx, ry))
            ry += 24

    close_t = f_b.render(i18n.t("inv_close"), True, theme.INFO)
    surface.blit(close_t, close_t.get_rect(midbottom=(box.centerx, box.bottom - 14)))


def draw_save_load_overlay(
    surface: pygame.Surface,
    slots: list[dict[str, Any]],
    i18n: I18n,
    *,
    allow_save: bool = True,
) -> dict[str, pygame.Rect]:
    w, h = surface.get_size()
    dim = pygame.Surface((w, h), pygame.SRCALPHA)
    dim.fill((18, 26, 44, 180))
    surface.blit(dim, (0, 0))

    box = pygame.Rect(0, 0, min(680, w - 80), 420)
    box.center = (w // 2, h // 2)
    pygame.draw.rect(surface, theme.PANEL_CARD, box, border_radius=16)
    pygame.draw.rect(surface, theme.ACCENT_BLUE, box, 3, border_radius=16)

    f_t = theme.get_font(22, "extrabold")
    f_b = theme.get_font(15, "bold")
    f_m = theme.get_font(13, "medium")

    title = i18n.t("sl_title") if allow_save else i18n.t("sl_title_load")
    surface.blit(f_t.render(title, True, theme.TEXT), (box.x + 24, box.y + 18))

    rects: dict[str, pygame.Rect] = {}
    y = box.y + 68
    for idx, info in enumerate(slots):
        slot = str(info["slot"])
        exists = bool(info.get("exists"))
        row = pygame.Rect(box.x + 24, y, box.width - 48, 66)
        pygame.draw.rect(surface, theme.PANEL_BG, row, border_radius=10)
        pygame.draw.rect(surface, theme.PANEL_BORDER, row, 2, border_radius=10)

        label = i18n.t("sl_quicksave") if slot == "quicksave" else i18n.t("sl_slot", n=idx + 1)
        surface.blit(f_b.render(label, True, theme.TEXT), (row.x + 14, row.y + 8))

        if exists:
            zname = info.get("zone_name_hu" if i18n.lang == "hu" else "zone_name_en", info.get("zone_id", ""))
            ep_lbl = i18n.t(f"ep_name_{info.get('campaign_id', 'fueldump')}")
            zshort = (zname[:18] + "...") if len(zname) > 19 else zname
            sub = f"[{ep_lbl}] {zshort} · {i18n.t('level_short')} {info.get('level', 1)} · {i18n.t('turn')}: {info.get('turns', 0)} · {info.get('saved_at', '')}"
            surface.blit(f_m.render(sub[:62], True, theme.INFO), (row.x + 14, row.y + 36))
        else:
            surface.blit(f_m.render(i18n.t("sl_empty"), True, theme.TEXT_SOFT), (row.x + 14, row.y + 36))

        btn_x = row.right - 92
        if exists:
            lr = pygame.Rect(btn_x, row.y + 15, 80, 34)
            theme.draw_rounded_button(surface, lr, i18n.t("sl_load_btn"), theme.BTN_BLUE, f_m, radius=8)
            rects[f"load_{slot}"] = lr
            btn_x -= 88
        if allow_save:
            sr = pygame.Rect(btn_x, row.y + 15, 80, 34)
            theme.draw_rounded_button(surface, sr, i18n.t("sl_save_btn"), theme.BTN_MINT, f_m, radius=8)
            rects[f"save_{slot}"] = sr

        y += 76

    close_t = f_b.render(i18n.t("sl_close"), True, theme.INFO)
    surface.blit(close_t, close_t.get_rect(midbottom=(box.centerx, box.bottom - 14)))
    return rects


def draw_dialogue_overlay(
    surface: pygame.Surface,
    dlg: DialogueNode,
    sprites: SpriteBank,
    i18n: I18n,
) -> dict[str, pygame.Rect]:
    w, h = surface.get_size()
    dim = pygame.Surface((w, h), pygame.SRCALPHA)
    dim.fill((18, 26, 44, 165))
    surface.blit(dim, (0, 0))

    box = pygame.Rect(0, 0, min(760, w - 80), 370)
    box.center = (w // 2, h // 2)
    pygame.draw.rect(surface, theme.PANEL_CARD, box, border_radius=16)
    pygame.draw.rect(surface, theme.ACCENT_TEAL, box, 3, border_radius=16)

    port_r = pygame.Rect(box.x + 20, box.y + 20, 74, 74)
    pygame.draw.rect(surface, theme.BG_TOP, port_r, border_radius=12)
    pygame.draw.rect(surface, theme.PANEL_BORDER, port_r, 2, border_radius=12)
    spr = sprites.entities.get(dlg.sprite_key, sprites.entities["npc"])
    surface.blit(pygame.transform.smoothscale(spr, (64, 64)), (port_r.x + 5, port_r.y + 5))

    f_t = theme.get_font(22, "extrabold")
    f_b = theme.get_font(15, "medium")
    f_btn = theme.get_font(15, "bold")
    f_sm = theme.get_font(12, "medium")

    surface.blit(f_t.render(dlg.speaker_name, True, theme.TEXT), (port_r.right + 16, box.y + 22))
    max_w = box.right - (port_r.right + 16) - 22
    wrapped: list[str] = []
    for raw_line in dlg.lines:
        words = raw_line.split()
        cur = ""
        for wd in words:
            cand = f"{cur} {wd}".strip()
            if f_b.size(cand)[0] <= max_w:
                cur = cand
            else:
                if cur:
                    wrapped.append(cur)
                cur = wd
        if cur:
            wrapped.append(cur)
    ly = box.y + 58
    for line in wrapped[:7]:
        surface.blit(f_b.render(line, True, theme.TEXT), (port_r.right + 16, ly))
        ly += 23

    rects: dict[str, pygame.Rect] = {}
    cy = box.bottom - 38 - len(dlg.choices) * 44
    for idx, ch in enumerate(dlg.choices):
        r = pygame.Rect(box.x + 24, cy, box.width - 48, 36)
        col = theme.BTN_MINT if idx == 0 else theme.BTN_GREY
        tcol = theme.WHITE if idx == 0 else theme.TEXT
        theme.draw_rounded_button(surface, r, f"[{idx + 1}] {ch.label}", col, f_btn, text_color=tcol, radius=8)
        rects[f"dlg_{idx}"] = r
        cy += 44

    hint = f_sm.render(i18n.t("dlg_hint"), True, theme.TEXT_SOFT)
    surface.blit(hint, hint.get_rect(midbottom=(box.centerx, box.bottom - 10)))
    return rects


def draw_quest_overlay(surface: pygame.Surface, world: WorldState, i18n: I18n) -> None:
    w, h = surface.get_size()
    dim = pygame.Surface((w, h), pygame.SRCALPHA)
    dim.fill((18, 26, 44, 175))
    surface.blit(dim, (0, 0))

    box = pygame.Rect(0, 0, min(720, w - 80), 360)
    box.center = (w // 2, h // 2)
    pygame.draw.rect(surface, theme.PANEL_CARD, box, border_radius=16)
    pygame.draw.rect(surface, theme.ACCENT_GOLD, box, 3, border_radius=16)

    f_t = theme.get_font(23, "extrabold")
    f_b = theme.get_font(15, "bold")
    f_m = theme.get_font(14, "medium")

    surface.blit(f_t.render(world.quests.quest_title(i18n), True, theme.TEXT), (box.x + 24, box.y + 18))
    y = box.y + 68
    for _sid, status, text in world.quests.steps(i18n):
        if status == "done":
            tag, col = i18n.t("q_done_tag"), theme.GOOD
        elif status == "active":
            tag, col = i18n.t("q_active_tag"), theme.ACCENT_BLUE
        else:
            tag, col = i18n.t("q_pending_tag"), theme.TEXT_SOFT
        surface.blit(f_b.render(tag, True, col), (box.x + 24, y))
        surface.blit(f_m.render(text, True, theme.TEXT if status != "pending" else theme.TEXT_SOFT), (box.x + 110, y + 1))
        y += 44

    close_t = f_b.render(i18n.t("quest_close"), True, theme.INFO)
    surface.blit(close_t, close_t.get_rect(midbottom=(box.centerx, box.bottom - 16)))


def draw_victory_overlay(surface: pygame.Surface, world: WorldState, i18n: I18n) -> dict[str, pygame.Rect]:
    w, h = surface.get_size()
    dim = pygame.Surface((w, h), pygame.SRCALPHA)
    dim.fill((16, 28, 48, 185))
    surface.blit(dim, (0, 0))

    box = pygame.Rect(0, 0, 580, 260)
    box.center = (w // 2, h // 2)
    pygame.draw.rect(surface, theme.PANEL_CARD, box, border_radius=18)
    pygame.draw.rect(surface, theme.GOOD, box, 4, border_radius=18)

    f_t = theme.get_font(27, "extrabold")
    f_s = theme.get_font(15, "medium")
    f_st = theme.get_font(14, "bold")
    f_b = theme.get_font(16, "bold")

    t = f_t.render(world.quests.victory_title(i18n), True, theme.GOOD)
    surface.blit(t, t.get_rect(midtop=(box.centerx, box.y + 24)))
    s = f_s.render(world.quests.victory_sub(i18n), True, theme.TEXT)
    surface.blit(s, s.get_rect(midtop=(box.centerx, box.y + 70)))
    st_txt = i18n.t(
        "victory_stats",
        level=world.player.level,
        turns=world.player.turns,
        kills=world.player.kills,
        companions=len(world.companions),
        dungeons=len(world.player.dungeons_cleared),
    )
    st = f_st.render(st_txt, True, theme.INFO)
    surface.blit(st, st.get_rect(midtop=(box.centerx, box.y + 112)))

    r1 = pygame.Rect(box.centerx - 160, box.bottom - 68, 150, 44)
    r2 = pygame.Rect(box.centerx + 10, box.bottom - 68, 150, 44)
    theme.draw_rounded_button(surface, r1, i18n.t("btn_restart"), theme.BTN_MINT, f_b)
    theme.draw_rounded_button(surface, r2, i18n.t("btn_menu"), theme.BTN_BLUE, f_b)
    return {"victory_restart": r1, "victory_menu": r2}


def draw_help_overlay(surface: pygame.Surface, i18n: I18n) -> None:
    w, h = surface.get_size()
    dim = pygame.Surface((w, h), pygame.SRCALPHA)
    dim.fill((18, 26, 44, 180))
    surface.blit(dim, (0, 0))

    box = pygame.Rect(0, 0, min(820, w - 80), min(520, h - 70))
    box.center = (w // 2, h // 2)
    pygame.draw.rect(surface, theme.PANEL_CARD, box, border_radius=16)
    pygame.draw.rect(surface, theme.ACCENT_BLUE, box, 3, border_radius=16)

    f_t = theme.get_font(22, "extrabold")
    f_b = theme.get_font(14, "medium")
    f_s = theme.get_font(14, "bold")
    surface.blit(f_t.render(i18n.t("help_title"), True, theme.TEXT), (box.x + 24, box.y + 18))
    y = box.y + 60
    for line in i18n.t("help_lines").split("|"):
        surface.blit(f_b.render(line, True, theme.TEXT), (box.x + 24, y))
        y += 32

    close_txt = f_s.render(i18n.t("help_close"), True, theme.INFO)
    surface.blit(close_txt, close_txt.get_rect(midbottom=(box.centerx, box.bottom - 14)))


def draw_confirm_overlay(surface: pygame.Surface, kind: str, i18n: I18n) -> dict[str, pygame.Rect]:
    """Pastel confirmation modal ("confirm_menu" or "confirm_quit")."""
    w, h = surface.get_size()
    dim = pygame.Surface((w, h), pygame.SRCALPHA)
    dim.fill((18, 26, 44, 180))
    surface.blit(dim, (0, 0))
    if kind == "confirm_menu":
        title, sub, hint = i18n.t("confirm_menu_title"), i18n.t("confirm_menu_sub"), i18n.t("confirm_hint")
        buttons = [("resume", i18n.t("confirm_resume"), theme.BTN_MINT),
                   ("save_menu", i18n.t("confirm_save_menu"), theme.BTN_BLUE),
                   ("menu_nosave", i18n.t("confirm_menu_nosave"), theme.BTN_PINK)]
        edge = theme.ACCENT_BLUE
    else:
        title, sub, hint = i18n.t("confirm_quit_title"), i18n.t("confirm_quit_sub"), i18n.t("confirm_quit_hint")
        buttons = [("cancel", i18n.t("confirm_cancel"), theme.BTN_MINT),
                   ("quit_yes", i18n.t("confirm_quit_yes"), theme.BTN_PINK)]
        edge = theme.ACCENT_CORAL
    box = pygame.Rect(0, 0, min(640, w - 60), 250)
    box.center = (w // 2, h // 2)
    pygame.draw.rect(surface, theme.PANEL_CARD, box, border_radius=16)
    pygame.draw.rect(surface, edge, box, 3, border_radius=16)
    f_t = theme.get_font(24, "extrabold")
    f_s = theme.get_font(15, "medium")
    f_b = theme.get_font(15, "bold")
    f_h = theme.get_font(12, "medium")
    t = f_t.render(title, True, theme.TEXT)
    surface.blit(t, t.get_rect(midtop=(box.centerx, box.y + 22)))
    st = f_s.render(sub, True, theme.TEXT_SOFT)
    surface.blit(st, st.get_rect(midtop=(box.centerx, box.y + 66)))
    n = len(buttons)
    gap = 14
    bw = min(190, (box.width - 40 - gap * (n - 1)) // n)
    total = bw * n + gap * (n - 1)
    x = box.centerx - total // 2
    mouse = pygame.mouse.get_pos()
    rects: dict[str, pygame.Rect] = {}
    for i, (key, label, col) in enumerate(buttons):
        r = pygame.Rect(x, box.y + 128, bw, 46)
        theme.draw_rounded_button(surface, r, label, col, f_b, hovered=r.collidepoint(mouse) or i == 0, radius=10)
        rects[key] = r
        x += bw + gap
    ht = f_h.render(hint, True, theme.INFO)
    surface.blit(ht, ht.get_rect(midbottom=(box.centerx, box.bottom - 16)))
    return rects
