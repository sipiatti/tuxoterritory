"""Main pygame application: Menu, Fueldump Campaign, Perks, Grenades, Save/Load & Editor (v0.3.0)."""
from __future__ import annotations

import argparse
import sys
import pygame

from .audio import AudioManager
from .editor import MapEditor
from .i18n import I18n
from .quests import CAMPAIGN_START_ZONE
from .map_data import ZoneData
from .renderer import (
    draw_dialogue_overlay,
    draw_game_screen,
    draw_help_overlay,
    draw_inventory_overlay,
    draw_levelup_overlay,
    draw_quest_overlay,
    draw_save_load_overlay,
    draw_audio_toggle_pill,
    draw_victory_overlay,
    draw_confirm_overlay,
)
from .save_load import find_latest_save, list_save_slots, load_world, save_world
from .sprites import SpriteBank
from . import theme
from .world import WorldState

MOVE_KEYS: dict[int, tuple[int, int]] = {
    pygame.K_w: (0, -1),
    pygame.K_s: (0, 1),
    pygame.K_a: (-1, 0),
    pygame.K_d: (1, 0),
    pygame.K_UP: (0, -1),
    pygame.K_DOWN: (0, 1),
    pygame.K_LEFT: (-1, 0),
    pygame.K_RIGHT: (1, 0),
    pygame.K_k: (0, -1),
    pygame.K_h: (-1, 0),
    pygame.K_l: (1, 0),
    pygame.K_y: (-1, -1),
    pygame.K_u: (1, -1),
    pygame.K_b: (-1, 1),
    pygame.K_n: (1, 1),
    pygame.K_KP8: (0, -1),
    pygame.K_KP2: (0, 1),
    pygame.K_KP4: (-1, 0),
    pygame.K_KP6: (1, 0),
    pygame.K_KP7: (-1, -1),
    pygame.K_KP9: (1, -1),
    pygame.K_KP1: (-1, 1),
    pygame.K_KP3: (1, 1),
}


class TuxoTerritoryApp:
    def __init__(self, *, start_editor: bool = False, muted: bool = False, lang: str = "hu") -> None:
        pygame.init()
        self.screen = pygame.display.set_mode((theme.WIDTH, theme.HEIGHT), pygame.RESIZABLE)
        pygame.display.set_caption("Tuxo Territory v0.4.1")
        self.clock = pygame.time.Clock()

        self.i18n = I18n(lang=lang)
        self.audio = AudioManager(muted=muted)
        self.sprites = SpriteBank(theme.TILE_SIZE)
        self.world = WorldState(self.i18n, sfx_callback=self.audio.play)
        self.editor = MapEditor(self.i18n, self.sprites, sfx_cb=self.audio.play)
        self.editor.on_playtest = self.start_playtest
        self.editor.on_menu = self.open_menu

        self.mode: str = "editor" if start_editor else "menu"
        self.has_active_game: bool = False
        self.show_help: bool = False
        self.show_quests: bool = False
        self.show_inventory: bool = False
        self.show_save_load: bool = False
        self.save_load_allow_save: bool = True

        self.cam_x: float = 0.0
        self.cam_y: float = 0.0
        self.aim_mode: bool = False
        self.grenade_mode: bool = False
        self.aim_tile: tuple[int, int] | None = None
        self.aim_enemy_idx: int = 0
        self._game_ui_rects: dict[str, pygame.Rect] = {}
        self._dlg_rects: dict[str, pygame.Rect] = {}
        self._perk_rects: dict[str, pygame.Rect] = {}
        self._sl_rects: dict[str, pygame.Rect] = {}
        self._menu_rects: dict[str, pygame.Rect] = {}
        self._running: bool = True
        self.confirm: str | None = None
        self._confirm_rects: dict[str, pygame.Rect] = {}

    def start_new_campaign(self, start_zone: str = "fueldump_01_camp") -> None:
        self.world.load_campaign(start_zone)
        self.has_active_game = True
        self.mode = "game"
        self.aim_mode = False
        self.grenade_mode = False
        self.aim_tile = None
        self.show_quests = False
        self.show_inventory = False
        self.show_save_load = False
        self.snap_camera()

    def start_playtest(self, zdata: ZoneData) -> None:
        self.world.load_playtest(zdata)
        self.mode = "game"
        self.aim_mode = False
        self.grenade_mode = False
        self.aim_tile = None
        self.show_quests = False
        self.show_inventory = False
        self.show_save_load = False
        self.snap_camera()

    def open_menu(self) -> None:
        self.mode = "menu"
        self.aim_mode = False
        self.grenade_mode = False
        self.show_quests = False
        self.show_inventory = False
        self.show_save_load = False

    def open_editor(self) -> None:
        self.mode = "editor"
        self.aim_mode = False
        self.grenade_mode = False
        self.show_quests = False
        self.show_inventory = False
        self.show_save_load = False

    def quick_save(self, slot: str = "quicksave") -> bool:
        if self.world.playtest_mode or not self.world.current_zone_id:
            return False
        save_world(self.world, slot)
        self.audio.play("save")
        self.world.add_log(self.i18n.t("log_saved", slot=slot), theme.ACCENT_TEAL)
        return True

    def quick_load(self, slot: str = "quicksave") -> bool:
        if load_world(self.world, slot):
            self.has_active_game = True
            self.mode = "game"
            self.aim_mode = False
            self.grenade_mode = False
            self.show_save_load = False
            self.snap_camera()
            self.audio.play("save")
            self.world.add_log(self.i18n.t("log_loaded", slot=slot), theme.GOOD)
            return True
        if self.mode == "game":
            self.audio.play("click")
            self.world.add_log(self.i18n.t("log_load_missing", slot=slot), theme.WARN)
        return False

    def snap_camera(self) -> None:
        w, h = self.screen.get_size()
        vw = w - theme.SIDEBAR_WIDTH
        vh = h - theme.HOTBAR_HEIGHT
        ts = self.sprites.ts
        z = self.world.zone.data
        target_x = self.world.player.x * ts + ts / 2 - vw / 2
        target_y = self.world.player.y * ts + ts / 2 - vh / 2
        map_w = z.width * ts
        map_h = z.height * ts
        self.cam_x = -(vw - map_w) / 2 if map_w <= vw else max(0.0, min(float(map_w - vw), target_x))
        self.cam_y = -(vh - map_h) / 2 if map_h <= vh else max(0.0, min(float(map_h - vh), target_y))

    def _update_camera(self, dt: float) -> None:
        w, h = self.screen.get_size()
        vw = w - theme.SIDEBAR_WIDTH
        vh = h - theme.HOTBAR_HEIGHT
        ts = self.sprites.ts
        z = self.world.zone.data
        target_x = self.world.player.x * ts + ts / 2 - vw / 2
        target_y = self.world.player.y * ts + ts / 2 - vh / 2
        map_w = z.width * ts
        map_h = z.height * ts
        tx = -(vw - map_w) / 2 if map_w <= vw else max(0.0, min(float(map_w - vw), target_x))
        ty = -(vh - map_h) / 2 if map_h <= vh else max(0.0, min(float(map_h - vh), target_y))
        alpha = min(1.0, dt * 10.0)
        self.cam_x += (tx - self.cam_x) * alpha
        self.cam_y += (ty - self.cam_y) * alpha

    def enter_aim_mode(self, target_tile: tuple[int, int] | None = None, *, grenade: bool = False) -> None:
        if grenade and self.world.player.grenades <= 0:
            self.audio.play("click")
            self.world.add_log(self.i18n.t("log_no_grenade"), theme.WARN)
            return
        vis = self.world.visible_enemies()
        if target_tile is not None:
            self.aim_tile = target_tile
        elif vis:
            self.aim_enemy_idx = 0
            self.aim_tile = (vis[0].x, vis[0].y)
        else:
            dx = 1 if self.world.player.facing == "E" else -1
            self.aim_tile = (
                max(0, min(self.world.zone.data.width - 1, self.world.player.x + dx * 3)),
                self.world.player.y,
            )
        self.grenade_mode = grenade
        self.aim_mode = not grenade

    def _cycle_aim_target(self) -> None:
        vis = self.world.visible_enemies()
        if not vis:
            return
        self.aim_enemy_idx = (self.aim_enemy_idx + 1) % len(vis)
        self.aim_tile = (vis[self.aim_enemy_idx].x, vis[self.aim_enemy_idx].y)

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.QUIT:
            self._running = False
            return

        if event.type == pygame.VIDEORESIZE:
            nw = max(theme.MIN_WIDTH, event.w)
            nh = max(theme.MIN_HEIGHT, event.h)
            self.screen = pygame.display.set_mode((nw, nh), pygame.RESIZABLE)
            return

        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_F1:
                self.show_help = not self.show_help
                return
            if self.show_help:
                if event.key == pygame.K_ESCAPE:
                    self.show_help = False
                return
            if event.key == pygame.K_F2 and self.mode != "editor":
                self.open_editor()
                return
            if self.mode != "editor":
                if event.key == pygame.K_m:
                    self.audio.toggle_music()
                    return
                if event.key == pygame.K_s and (pygame.key.get_mods() & pygame.KMOD_CTRL):
                    self.audio.toggle_sfx()
                    return

        if self.show_help:
            if event.type == pygame.MOUSEBUTTONDOWN:
                self.show_help = False
            return

        if self.confirm is not None:
            self._handle_confirm_event(event)
            return

        if self.show_save_load:
            self._handle_save_load_event(event)
            return

        if self.mode == "menu":
            self._handle_menu_event(event)
        elif self.mode == "editor":
            self.editor.handle_event(event, self.screen.get_size())
        elif self.mode == "game":
            self._handle_game_event(event)

    def open_confirm(self, kind: str) -> None:
        self.confirm = kind
        self.aim_mode = False
        self.grenade_mode = False
        self.audio.play("click")

    def _confirm_action(self, action: str) -> None:
        self.confirm = None
        if action in ("resume", "cancel"):
            self.audio.play("click")
        elif action == "save_menu":
            self.quick_save("quicksave")
            self.open_menu()
        elif action == "menu_nosave":
            self.audio.play("click")
            self.open_menu()
        elif action == "quit_yes":
            self._running = False

    def _handle_confirm_event(self, event: pygame.event.Event) -> None:
        kind = self.confirm
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self._confirm_action("resume" if kind == "confirm_menu" else "cancel")
            elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                self._confirm_action("resume" if kind == "confirm_menu" else "quit_yes")
            elif kind == "confirm_menu" and event.key == pygame.K_1:
                self._confirm_action("resume")
            elif kind == "confirm_menu" and event.key == pygame.K_2:
                self._confirm_action("save_menu")
            elif kind == "confirm_menu" and event.key == pygame.K_3:
                self._confirm_action("menu_nosave")
            return
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for key, r in self._confirm_rects.items():
                if r.collidepoint(event.pos):
                    self._confirm_action(key)
                    return

    def _handle_save_load_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_ESCAPE, pygame.K_F6):
                self.show_save_load = False
            elif event.key == pygame.K_1:
                self.quick_save("slot_1") if self.save_load_allow_save else self.quick_load("slot_1")
                self.show_save_load = False
            elif event.key == pygame.K_2:
                self.quick_save("slot_2") if self.save_load_allow_save else self.quick_load("slot_2")
                self.show_save_load = False
            elif event.key == pygame.K_3:
                self.quick_save("slot_3") if self.save_load_allow_save else self.quick_load("slot_3")
                self.show_save_load = False
            return
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for key, r in self._sl_rects.items():
                if not r.collidepoint(event.pos):
                    continue
                if key.startswith("save_"):
                    self.quick_save(key[5:])
                    self.show_save_load = False
                    return
                if key.startswith("load_"):
                    self.quick_load(key[5:])
                    return

    def _handle_menu_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_RETURN, pygame.K_SPACE):
                self.start_new_campaign()
            elif event.key == pygame.K_l:
                self.i18n.toggle()
            elif event.key == pygame.K_s:
                self.audio.toggle_sfx()
            elif event.key == pygame.K_ESCAPE:
                self.open_confirm("confirm_quit")
            return

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for key, rect in self._menu_rects.items():
                if rect.collidepoint(event.pos):
                    self.audio.play("click")
                    if key == "play_fueldump":
                        self.start_new_campaign("fueldump_01_camp")
                    elif key == "play_oasis":
                        self.start_new_campaign("oasis_01_camp")
                    elif key == "play_goldrush":
                        self.start_new_campaign("goldrush_01_depot")
                    elif key == "continue":
                        if self.has_active_game:
                            self.mode = "game"
                        else:
                            latest = find_latest_save()
                            if latest:
                                self.quick_load(latest)
                    elif key == "load":
                        self.save_load_allow_save = False
                        self.show_save_load = True
                    elif key == "editor":
                        self.open_editor()
                    elif key == "help":
                        self.show_help = True
                    elif key == "music_btn":
                        self.audio.toggle_music()
                    elif key == "sfx_btn":
                        if self.audio.toggle_sfx():
                            self.audio.play("click")
                    elif key == "lang":
                        self.i18n.toggle()
                    elif key == "quit":
                        self.open_confirm("confirm_quit")
                    return

    def _handle_game_event(self, event: pygame.event.Event) -> None:
        if self.world.pending_perk_choices:
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_1:
                    self.world.choose_perk_index(0)
                elif event.key == pygame.K_2:
                    self.world.choose_perk_index(1)
                elif event.key == pygame.K_3:
                    self.world.choose_perk_index(2)
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                for key, r in self._perk_rects.items():
                    if key.startswith("perk_") and r.collidepoint(event.pos):
                        self.world.choose_perk_index(int(key[5:]))
                        return
            return

        if self.world.active_dialogue is not None:
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    self.world.active_dialogue = None
                elif event.key in (pygame.K_1, pygame.K_RETURN, pygame.K_SPACE):
                    self.world.choose_dialogue(0)
                elif event.key == pygame.K_2:
                    self.world.choose_dialogue(1)
                elif event.key == pygame.K_3:
                    self.world.choose_dialogue(2)
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                for key, r in self._dlg_rects.items():
                    if key.startswith("dlg_") and r.collidepoint(event.pos):
                        self.world.choose_dialogue(int(key[4:]))
                        return
            return

        if self.show_quests:
            if event.type == pygame.KEYDOWN and event.key in (pygame.K_j, pygame.K_ESCAPE):
                self.show_quests = False
            elif event.type == pygame.MOUSEBUTTONDOWN:
                self.show_quests = False
            return

        if self.show_inventory:
            if event.type == pygame.KEYDOWN and event.key in (pygame.K_i, pygame.K_ESCAPE):
                self.show_inventory = False
            elif event.type == pygame.MOUSEBUTTONDOWN:
                self.show_inventory = False
            return

        if self.world.victory or self.world.game_over:
            if event.type == pygame.KEYDOWN:
                if event.key in (pygame.K_r, pygame.K_RETURN):
                    self.open_editor() if self.world.playtest_mode else self.start_new_campaign(CAMPAIGN_START_ZONE.get(self.world.quests.campaign_id, "fueldump_01_camp"))
                elif event.key == pygame.K_ESCAPE:
                    self.open_editor() if self.world.playtest_mode else self.open_menu()
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                for k_restart in ("gameover_restart", "victory_restart"):
                    r = self._game_ui_rects.get(k_restart)
                    if r and r.collidepoint(event.pos):
                        self.open_editor() if self.world.playtest_mode else self.start_new_campaign(CAMPAIGN_START_ZONE.get(self.world.quests.campaign_id, "fueldump_01_camp"))
                        return
                for k_menu in ("gameover_menu", "victory_menu"):
                    r = self._game_ui_rects.get(k_menu)
                    if r and r.collidepoint(event.pos):
                        self.open_menu()
                        return
            return

        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                if self.aim_mode or self.grenade_mode:
                    self.aim_mode = False
                    self.grenade_mode = False
                    return
                if self.world.playtest_mode:
                    self.open_editor()
                else:
                    self.open_confirm("confirm_menu")
                return

            if event.key == pygame.K_F5:
                self.quick_save("quicksave")
                return
            if event.key == pygame.K_F9:
                self.quick_load("quicksave")
                return
            if event.key == pygame.K_F6 and not self.world.playtest_mode:
                self.save_load_allow_save = True
                self.show_save_load = True
                return

            if self.aim_mode or self.grenade_mode:
                if event.key == pygame.K_TAB:
                    self._cycle_aim_target()
                    return
                if event.key in (pygame.K_f, pygame.K_t, pygame.K_RETURN, pygame.K_KP_ENTER):
                    if self.aim_tile is not None:
                        if self.grenade_mode:
                            self.world.throw_grenade(*self.aim_tile)
                        else:
                            self.world.fire_at(*self.aim_tile)
                    self.aim_mode = False
                    self.grenade_mode = False
                    return
                if event.key in MOVE_KEYS and self.aim_tile is not None:
                    dx, dy = MOVE_KEYS[event.key]
                    z = self.world.zone.data
                    nx = max(0, min(z.width - 1, self.aim_tile[0] + dx))
                    ny = max(0, min(z.height - 1, self.aim_tile[1] + dy))
                    self.aim_tile = (nx, ny)
                    return
                return

            if event.key == pygame.K_1:
                self.world.equip_slot(0)
            elif event.key == pygame.K_2:
                self.world.equip_slot(1)
            elif event.key == pygame.K_3:
                self.world.equip_slot(2)
            elif event.key == pygame.K_4:
                self.world.equip_slot(3)
            elif event.key == pygame.K_f:
                self.enter_aim_mode(grenade=False)
            elif event.key == pygame.K_t:
                self.enter_aim_mode(grenade=True)
            elif event.key == pygame.K_r:
                self.world.reload()
            elif event.key == pygame.K_e:
                self.world.interact()
            elif event.key == pygame.K_g:
                self.world.pickup_here(auto=False)
            elif event.key == pygame.K_j:
                self.show_quests = True
            elif event.key == pygame.K_i:
                self.show_inventory = True
            elif event.key == pygame.K_c:
                self.world.toggle_companions_follow()
            elif event.key in (pygame.K_SPACE, pygame.K_PERIOD, pygame.K_KP5):
                self.world.wait_turn()
            elif event.key == pygame.K_s and (pygame.key.get_mods() & pygame.KMOD_SHIFT):
                self.audio.toggle_sfx()
            elif event.key == pygame.K_l and (pygame.key.get_mods() & pygame.KMOD_SHIFT):
                self.i18n.toggle()
            elif event.key in MOVE_KEYS:
                dx, dy = MOVE_KEYS[event.key]
                self.world.move_or_bump(dx, dy)
            return

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self._game_ui_rects.get("lang_btn") and self._game_ui_rects["lang_btn"].collidepoint(event.pos):
                self.i18n.toggle()
                return
            if self._game_ui_rects.get("music_btn") and self._game_ui_rects["music_btn"].collidepoint(event.pos):
                self.audio.toggle_music()
                return
            if self._game_ui_rects.get("sfx_btn") and self._game_ui_rects["sfx_btn"].collidepoint(event.pos):
                if self.audio.toggle_sfx():
                    self.audio.play("click")
                return
            if self._game_ui_rects.get("squad_toggle") and self._game_ui_rects["squad_toggle"].collidepoint(event.pos):
                self.world.toggle_companions_follow()
                return
            if self._game_ui_rects.get("grenade_btn") and self._game_ui_rects["grenade_btn"].collidepoint(event.pos):
                self.enter_aim_mode(grenade=True)
                return
            for i in range(4):
                r = self._game_ui_rects.get(f"weapon_{i}")
                if r and r.collidepoint(event.pos):
                    self.world.equip_slot(i)
                    return

            vp = self._game_ui_rects.get("viewport")
            if vp and vp.collidepoint(event.pos):
                ts = self.sprites.ts
                tx = int((event.pos[0] - vp.x + self.cam_x) // ts)
                ty = int((event.pos[1] - vp.y + self.cam_y) // ts)
                if not self.world.zone.data.in_bounds(tx, ty):
                    return
                if self.grenade_mode and self.aim_tile == (tx, ty):
                    self.world.throw_grenade(tx, ty)
                    self.grenade_mode = False
                elif self.aim_mode and self.aim_tile == (tx, ty):
                    self.world.fire_at(tx, ty)
                    self.aim_mode = False
                else:
                    self.enter_aim_mode((tx, ty), grenade=self.grenade_mode)

    def _draw_menu(self) -> None:
        w, h = self.screen.get_size()
        self._menu_rects.clear()
        for y in range(0, h, 4):
            t = y / max(1, h)
            col = (
                int(theme.BG_TOP[0] + (theme.BG_BOTTOM[0] - theme.BG_TOP[0]) * t),
                int(theme.BG_TOP[1] + (theme.BG_BOTTOM[1] - theme.BG_TOP[1]) * t),
                int(theme.BG_TOP[2] + (theme.BG_BOTTOM[2] - theme.BG_TOP[2]) * t),
            )
            pygame.draw.rect(self.screen, col, (0, y, w, 4))

        pygame.draw.ellipse(self.screen, (242, 249, 255), (-120, h - 180, w // 2 + 260, 260))
        pygame.draw.ellipse(self.screen, (230, 243, 254), (w // 2 - 140, h - 150, w // 2 + 260, 250))

        has_save = self.has_active_game or (find_latest_save() is not None)
        card_h = 620 if has_save else 574
        card = pygame.Rect(0, 0, 620, card_h)
        card.center = (w // 2, h // 2 - 6)
        pygame.draw.rect(self.screen, theme.PANEL_SHADOW, card.move(0, 6), border_radius=22)
        pygame.draw.rect(self.screen, theme.PANEL_CARD, card, border_radius=22)
        pygame.draw.rect(self.screen, theme.PANEL_BORDER, card, 3, border_radius=22)

        tux_big = pygame.transform.smoothscale(self.sprites.entities["tuxo_E"], (64, 64))
        self.screen.blit(tux_big, (card.centerx - 32, card.y + 14))

        f_title = theme.get_font(36, "extrabold")
        f_sub = theme.get_font(15, "medium")
        f_ep = theme.get_font(16, "extrabold")
        f_ep_sub = theme.get_font(12, "medium")
        f_btn = theme.get_font(16, "bold")
        f_tip = theme.get_font(13, "medium")

        t_surf = f_title.render(self.i18n.t("title"), True, theme.TEXT)
        self.screen.blit(t_surf, t_surf.get_rect(midtop=(card.centerx, card.y + 78)))
        s_surf = f_sub.render(self.i18n.t("subtitle_v04"), True, theme.TEXT_SOFT)
        self.screen.blit(s_surf, s_surf.get_rect(midtop=(card.centerx, card.y + 122)))

        mouse = pygame.mouse.get_pos()
        by = card.y + 156

        ep_specs = [
            ("play_fueldump", self.i18n.t("ep_fueldump"), self.i18n.t("ep_fueldump_sub"), theme.BTN_MINT, (230, 250, 242)),
            ("play_oasis", self.i18n.t("ep_oasis"), self.i18n.t("ep_oasis_sub"), theme.BTN_ORANGE, (255, 246, 228)),
            ("play_goldrush", self.i18n.t("ep_goldrush"), self.i18n.t("ep_goldrush_sub"), theme.BTN_BLUE, (234, 244, 255)),
        ]
        for key, title_txt, sub_txt, accent_col, bg_col in ep_specs:
            r = pygame.Rect(card.centerx - 255, by, 510, 58)
            hov = r.collidepoint(mouse)
            pygame.draw.rect(self.screen, (255, 255, 255) if hov else bg_col, r, border_radius=12)
            pygame.draw.rect(self.screen, accent_col[0], r, 3 if hov else 2, border_radius=12)
            badge = pygame.Rect(r.x + 12, r.y + 12, 10, 34)
            pygame.draw.rect(self.screen, accent_col[0], badge, border_radius=5)
            self.screen.blit(f_ep.render(title_txt, True, theme.TEXT), (r.x + 32, r.y + 9))
            self.screen.blit(f_ep_sub.render(sub_txt, True, theme.TEXT_SOFT), (r.x + 32, r.y + 33))
            play_pill = pygame.Rect(r.right - 92, r.y + 13, 78, 32)
            theme.draw_rounded_button(self.screen, play_pill, "▶", accent_col, f_btn, hovered=hov, radius=8)
            self._menu_rects[key] = r
            by += 66

        by += 6
        if has_save:
            r_cont = pygame.Rect(card.centerx - 255, by, 248, 40)
            r_load = pygame.Rect(card.centerx + 7, by, 248, 40)
            theme.draw_rounded_button(self.screen, r_cont, self.i18n.t("btn_continue"), theme.BTN_TEAL, f_btn, hovered=r_cont.collidepoint(mouse), radius=10)
            theme.draw_rounded_button(self.screen, r_load, self.i18n.t("btn_load"), theme.BTN_BLUE, f_btn, hovered=r_load.collidepoint(mouse), radius=10)
            self._menu_rects["continue"] = r_cont
            self._menu_rects["load"] = r_load
            by += 48

        r_ed = pygame.Rect(card.centerx - 255, by, 248, 40)
        r_hlp = pygame.Rect(card.centerx + 7, by, 248, 40)
        theme.draw_rounded_button(self.screen, r_ed, self.i18n.t("btn_editor"), theme.BTN_BLUE, f_btn, hovered=r_ed.collidepoint(mouse), radius=10)
        theme.draw_rounded_button(self.screen, r_hlp, self.i18n.t("btn_help"), theme.BTN_PURPLE, f_btn, hovered=r_hlp.collidepoint(mouse), radius=10)
        self._menu_rects["editor"] = r_ed
        self._menu_rects["help"] = r_hlp
        by += 48

        r_lang = pygame.Rect(card.centerx - 255, by, 248, 40)
        r_quit = pygame.Rect(card.centerx + 7, by, 248, 40)
        theme.draw_rounded_button(self.screen, r_lang, self.i18n.t("btn_lang"), theme.BTN_ORANGE, f_btn, hovered=r_lang.collidepoint(mouse), radius=10)
        theme.draw_rounded_button(self.screen, r_quit, self.i18n.t("btn_quit"), theme.BTN_PINK, f_btn, hovered=r_quit.collidepoint(mouse), radius=10)
        self._menu_rects["lang"] = r_lang
        self._menu_rects["quit"] = r_quit

        # Top-right Music & SFX indicator pills on the Main Menu card
        r_mus = pygame.Rect(card.right - 98, card.y + 14, 40, 26)
        r_sfx = pygame.Rect(card.right - 52, card.y + 14, 40, 26)
        draw_audio_toggle_pill(self.screen, r_mus, "music", self.audio.music_on, hovered=r_mus.collidepoint(mouse))
        draw_audio_toggle_pill(self.screen, r_sfx, "sfx", self.audio.sfx_on, hovered=r_sfx.collidepoint(mouse))
        self._menu_rects["music_btn"] = r_mus
        self._menu_rects["sfx_btn"] = r_sfx

        tip = f_tip.render(self.i18n.t("menu_tip"), True, theme.TEXT_SOFT)
        self.screen.blit(tip, tip.get_rect(midbottom=(w // 2, h - 14)))

    def _draw_gameover_overlay(self) -> None:
        w, h = self.screen.get_size()
        dim = pygame.Surface((w, h), pygame.SRCALPHA)
        dim.fill((18, 24, 40, 175))
        self.screen.blit(dim, (0, 0))
        box = pygame.Rect(0, 0, 440, 220)
        box.center = (w // 2, h // 2)
        pygame.draw.rect(self.screen, theme.PANEL_CARD, box, border_radius=16)
        pygame.draw.rect(self.screen, theme.BAD, box, 3, border_radius=16)
        f_t = theme.get_font(28, "extrabold")
        f_s = theme.get_font(15, "medium")
        f_b = theme.get_font(16, "bold")
        t = f_t.render(self.i18n.t("gameover_title"), True, theme.BAD)
        self.screen.blit(t, t.get_rect(midtop=(box.centerx, box.y + 24)))
        s = f_s.render(self.i18n.t("gameover_sub"), True, theme.TEXT_SOFT)
        self.screen.blit(s, s.get_rect(midtop=(box.centerx, box.y + 72)))
        r1 = pygame.Rect(box.centerx - 155, box.bottom - 68, 145, 42)
        r2 = pygame.Rect(box.centerx + 10, box.bottom - 68, 145, 42)
        theme.draw_rounded_button(self.screen, r1, self.i18n.t("btn_restart"), theme.BTN_MINT, f_b)
        theme.draw_rounded_button(self.screen, r2, self.i18n.t("btn_menu"), theme.BTN_BLUE, f_b)
        self._game_ui_rects["gameover_restart"] = r1
        self._game_ui_rects["gameover_menu"] = r2

    def render_frame(self, dt: float = 0.016) -> None:
        if self.mode == "menu":
            self._draw_menu()
        elif self.mode == "editor":
            self.editor.draw(self.screen)
        elif self.mode == "game":
            self._update_camera(dt)
            self.world.update_effects(dt)
            self._game_ui_rects = draw_game_screen(
                self.screen,
                self.world,
                self.sprites,
                self.i18n,
                self.cam_x,
                self.cam_y,
                aim_mode=self.aim_mode,
                grenade_mode=self.grenade_mode,
                aim_tile=self.aim_tile,
                music_on=self.audio.music_on,
                sfx_on=self.audio.sfx_on,
            )
            if self.world.pending_perk_choices:
                self._perk_rects = draw_levelup_overlay(self.screen, self.world, self.i18n)
            elif self.world.active_dialogue is not None:
                self._dlg_rects = draw_dialogue_overlay(self.screen, self.world.active_dialogue, self.sprites, self.i18n)
            elif self.show_inventory:
                draw_inventory_overlay(self.screen, self.world, self.sprites, self.i18n)
            elif self.show_quests:
                draw_quest_overlay(self.screen, self.world, self.i18n)
            elif self.world.victory:
                self._game_ui_rects.update(draw_victory_overlay(self.screen, self.world, self.i18n))
            elif self.world.game_over:
                self._draw_gameover_overlay()

        if self.show_save_load:
            self._sl_rects = draw_save_load_overlay(
                self.screen, list_save_slots(), self.i18n, allow_save=self.save_load_allow_save
            )

        if self.confirm is not None:
            self._confirm_rects = draw_confirm_overlay(self.screen, self.confirm, self.i18n)

        if self.show_help:
            draw_help_overlay(self.screen, self.i18n)

    def run(self) -> None:
        while self._running:
            dt = self.clock.tick(theme.FPS) / 1000.0
            for event in pygame.event.get():
                self.handle_event(event)
            self.render_frame(dt)
            pygame.display.flip()
        pygame.quit()


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Tuxo Territory v0.4.1")
    parser.add_argument("--editor", action="store_true", help="Launch directly into the Map Editor")
    parser.add_argument("--mute", action="store_true", help="Disable music and sound effects")
    parser.add_argument("--lang", choices=["hu", "en"], default="hu", help="Initial UI language")
    args = parser.parse_args(argv)

    app = TuxoTerritoryApp(start_editor=args.editor, muted=args.mute, lang=args.lang)
    app.run()


if __name__ == "__main__":
    main(sys.argv[1:])
