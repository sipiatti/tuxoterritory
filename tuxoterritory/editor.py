"""Built-in JSON Map Editor sharing Tuxo Territory's tile renderer & schema."""
from __future__ import annotations

from collections import deque
import os
import pygame

from .i18n import I18n
from .map_data import (
    BUILTIN_MAPS_DIR,
    PortalSpec,
    SPAWN_TYPES,
    SpawnSpec,
    TILE_ORDER,
    USER_MAPS_DIR,
    ZoneData,
    find_zone_path,
    list_all_maps,
    make_blank_zone,
)
from .renderer import draw_zone_tiles
from .sprites import SpriteBank
from . import theme

TOOLBAR_H = 52
PALETTE_W = 264
STATUS_H = 32


class MapEditor:
    def __init__(self, i18n: I18n, sprites: SpriteBank, sfx_cb=None) -> None:
        self.i18n = i18n
        self.sprites = sprites
        self.sfx = sfx_cb or (lambda _n: None)

        self.zone: ZoneData = self._load_initial_zone()
        self.tool: str = "brush"  # brush, fill, spawn, erase
        self.selected_tile: str = "wall"
        self.selected_spawn: str = "guard"
        self.show_grid: bool = True

        self.cam_x: float = 0.0
        self.cam_y: float = 0.0
        self._panning: bool = False
        self._pan_start: tuple[int, int] = (0, 0)
        self._pan_cam_start: tuple[float, float] = (0.0, 0.0)
        self._painting: bool = False
        self._stroke_pushed: bool = False

        self.undo_stack: list[dict] = []
        self.redo_stack: list[dict] = []
        self.status_msg: str = ""
        self.hover_tile: tuple[int, int] = (0, 0)

        # Modal state: None, "open", "save", "portal", "meta"
        self.modal: str | None = None
        self.modal_fields: dict[str, str] = {}
        self.modal_active_field: str = ""
        self.modal_portal_pos: tuple[int, int] = (0, 0)
        self._open_list: list[tuple[str, str, bool]] = []
        self._open_scroll: int = 0
        self._open_visible: int = 10
        self._btn_rects: dict[str, pygame.Rect] = {}
        self._palette_rects: list[tuple[str, pygame.Rect]] = []
        self._modal_rects: dict[str, pygame.Rect] = {}

        # Callbacks set by App
        self.on_playtest = None
        self.on_menu = None

    def _load_initial_zone(self) -> ZoneData:
        p = find_zone_path("fueldump_01_camp")
        if p:
            return ZoneData.load_json(p)
        return make_blank_zone()

    # --- Core programmatic editing operations (also unit-tested) ---

    def _push_undo(self) -> None:
        self.undo_stack.append(self.zone.to_dict())
        if len(self.undo_stack) > 50:
            self.undo_stack.pop(0)
        self.redo_stack.clear()

    def undo(self) -> bool:
        if not self.undo_stack:
            return False
        self.redo_stack.append(self.zone.to_dict())
        self.zone = ZoneData.from_dict(self.undo_stack.pop())
        return True

    def redo(self) -> bool:
        if not self.redo_stack:
            return False
        self.undo_stack.append(self.zone.to_dict())
        self.zone = ZoneData.from_dict(self.redo_stack.pop())
        return True

    def paint_tile(self, tx: int, ty: int, code: str | None = None, *, push_undo: bool = True) -> bool:
        if not self.zone.in_bounds(tx, ty):
            return False
        c = code or self.selected_tile
        if self.zone.get_tile(tx, ty) == c:
            return False
        if push_undo:
            self._push_undo()
        self.zone.set_tile(tx, ty, c)
        return True

    def bucket_fill(self, sx: int, sy: int, code: str | None = None) -> int:
        if not self.zone.in_bounds(sx, sy):
            return 0
        new_code = code or self.selected_tile
        target = self.zone.get_tile(sx, sy)
        if target == new_code:
            return 0
        self._push_undo()
        q: deque[tuple[int, int]] = deque([(sx, sy)])
        seen: set[tuple[int, int]] = {(sx, sy)}
        changed = 0
        while q:
            x, y = q.popleft()
            self.zone.set_tile(x, y, new_code)
            changed += 1
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = x + dx, y + dy
                if self.zone.in_bounds(nx, ny) and (nx, ny) not in seen and self.zone.get_tile(nx, ny) == target:
                    seen.add((nx, ny))
                    q.append((nx, ny))
        return changed

    def place_spawn(self, tx: int, ty: int, kind: str | None = None) -> None:
        if not self.zone.in_bounds(tx, ty):
            return
        sp_kind = kind or self.selected_spawn
        self._push_undo()
        if sp_kind == "portal":
            self.zone.set_tile(tx, ty, "portal")
            existing = next((p for p in self.zone.portals if p.x == tx and p.y == ty), None)
            if existing is None:
                self.zone.portals.append(
                    PortalSpec(x=tx, y=ty, target_zone="fueldump_02_bridge", target_x=2, target_y=12)
                )
            return
        if sp_kind == "player_start":
            self.zone.spawns = [s for s in self.zone.spawns if s.type != "player_start"]
        else:
            self.zone.spawns = [s for s in self.zone.spawns if not (s.x == tx and s.y == ty)]
        self.zone.spawns.append(SpawnSpec(type=sp_kind, x=tx, y=ty, facing="W"))

    def erase_at(self, tx: int, ty: int) -> None:
        if not self.zone.in_bounds(tx, ty):
            return
        self._push_undo()
        before_s = len(self.zone.spawns)
        before_p = len(self.zone.portals)
        self.zone.spawns = [s for s in self.zone.spawns if not (s.x == tx and s.y == ty)]
        self.zone.portals = [p for p in self.zone.portals if not (p.x == tx and p.y == ty)]
        if len(self.zone.spawns) == before_s and len(self.zone.portals) == before_p:
            self.zone.set_tile(tx, ty, "snow")

    def save_to_path(self, path: str) -> str:
        self.zone.save_json(path)
        self.status_msg = self.i18n.t("ed_saved", path=os.path.basename(path))
        return path

    def load_from_path(self, path: str) -> ZoneData:
        self.zone = ZoneData.load_json(path)
        self.undo_stack.clear()
        self.redo_stack.clear()
        self.cam_x = 0.0
        self.cam_y = 0.0
        name = self.zone.name_hu if self.i18n.lang == "hu" else self.zone.name_en
        self.status_msg = self.i18n.t("ed_loaded", name=name)
        return self.zone

    def resize_zone(self, new_w: int, new_h: int) -> None:
        new_w = max(10, min(80, new_w))
        new_h = max(10, min(60, new_h))
        if new_w == self.zone.width and new_h == self.zone.height:
            return
        self._push_undo()
        new_tiles = [["snow" for _ in range(new_w)] for _ in range(new_h)]
        for y in range(min(new_h, self.zone.height)):
            for x in range(min(new_w, self.zone.width)):
                new_tiles[y][x] = self.zone.tiles[y][x]
        self.zone.width = new_w
        self.zone.height = new_h
        self.zone.tiles = new_tiles
        self.zone.portals = [p for p in self.zone.portals if p.x < new_w and p.y < new_h]
        self.zone.spawns = [s for s in self.zone.spawns if s.x < new_w and s.y < new_h]

    # --- Helpers ---

    def _viewport_rect(self, size: tuple[int, int]) -> pygame.Rect:
        w, h = size
        return pygame.Rect(PALETTE_W, TOOLBAR_H, w - PALETTE_W, h - TOOLBAR_H - STATUS_H)

    def _screen_to_tile(self, pos: tuple[int, int], viewport: pygame.Rect) -> tuple[int, int]:
        ts = self.sprites.ts
        tx = int((pos[0] - viewport.x + self.cam_x) // ts)
        ty = int((pos[1] - viewport.y + self.cam_y) // ts)
        return (tx, ty)

    def _open_portal_modal(self, tx: int, ty: int) -> None:
        p = next((pt for pt in self.zone.portals if pt.x == tx and pt.y == ty), None)
        if p is None:
            p = PortalSpec(x=tx, y=ty, target_zone="fueldump_02_bridge", target_x=2, target_y=12)
        self.modal = "portal"
        self.modal_portal_pos = (tx, ty)
        self.modal_fields = {
            "target_zone": p.target_zone,
            "target_x": str(p.target_x),
            "target_y": str(p.target_y),
            "label_hu": p.label_hu,
            "label_en": p.label_en,
        }
        self.modal_active_field = "target_zone"

    def _open_meta_modal(self) -> None:
        self.modal = "meta"
        self.modal_fields = {
            "id": self.zone.id,
            "name_hu": self.zone.name_hu,
            "name_en": self.zone.name_en,
            "width": str(self.zone.width),
            "height": str(self.zone.height),
        }
        self.modal_active_field = "id"

    def _open_save_modal(self) -> None:
        self.modal = "save"
        self.modal_fields = {"filename": f"{self.zone.id}.json"}
        self.modal_active_field = "filename"

    def _open_load_modal(self) -> None:
        self.modal = "open"
        self._open_list = list_all_maps()
        self._open_scroll = 0

    def _scroll_open_list(self, delta: int) -> None:
        max_scroll = max(0, len(self._open_list) - self._open_visible)
        self._open_scroll = max(0, min(max_scroll, self._open_scroll + delta))

    # --- Event Handling ---

    def handle_event(self, event: pygame.event.Event, surface_size: tuple[int, int]) -> None:
        if self.modal is not None:
            self._handle_modal_event(event)
            return

        vp = self._viewport_rect(surface_size)

        if event.type == pygame.KEYDOWN:
            mods = pygame.key.get_mods()
            if event.key == pygame.K_z and (mods & pygame.KMOD_CTRL):
                if self.undo():
                    self.sfx("click")
            elif event.key == pygame.K_y and (mods & pygame.KMOD_CTRL):
                if self.redo():
                    self.sfx("click")
            elif event.key == pygame.K_g:
                self.show_grid = not self.show_grid
            elif event.key == pygame.K_LEFT:
                self.cam_x = max(-64, self.cam_x - 64)
            elif event.key == pygame.K_RIGHT:
                self.cam_x += 64
            elif event.key == pygame.K_UP:
                self.cam_y = max(-64, self.cam_y - 64)
            elif event.key == pygame.K_DOWN:
                self.cam_y += 64
            elif event.key == pygame.K_ESCAPE:
                if self.on_menu:
                    self.on_menu()
            return

        if event.type == pygame.MOUSEMOTION:
            if self._panning:
                dx = event.pos[0] - self._pan_start[0]
                dy = event.pos[1] - self._pan_start[1]
                self.cam_x = self._pan_cam_start[0] - dx
                self.cam_y = self._pan_cam_start[1] - dy
                return
            if vp.collidepoint(event.pos):
                tx, ty = self._screen_to_tile(event.pos, vp)
                self.hover_tile = (tx, ty)
                if self._painting and self.tool == "brush":
                    if not self._stroke_pushed:
                        self._push_undo()
                        self._stroke_pushed = True
                    self.paint_tile(tx, ty, push_undo=False)
            return

        if event.type == pygame.MOUSEBUTTONUP:
            if event.button in (2, 3):
                self._panning = False
            if event.button == 1:
                self._painting = False
                self._stroke_pushed = False
            return

        if event.type == pygame.MOUSEBUTTONDOWN:
            if event.button in (2, 3) and vp.collidepoint(event.pos):
                self._panning = True
                self._pan_start = event.pos
                self._pan_cam_start = (self.cam_x, self.cam_y)
                return

            if event.button != 1:
                return

            # Check toolbar & tool buttons
            for name, rect in self._btn_rects.items():
                if rect.collidepoint(event.pos):
                    self.sfx("click")
                    self._handle_toolbar_click(name)
                    return

            # Check palette items
            for code, rect in self._palette_rects:
                if rect.collidepoint(event.pos):
                    self.sfx("click")
                    if self.tool in ("brush", "fill"):
                        self.selected_tile = code
                    else:
                        self.selected_spawn = code
                    return

            # Viewport click
            if vp.collidepoint(event.pos):
                tx, ty = self._screen_to_tile(event.pos, vp)
                if not self.zone.in_bounds(tx, ty):
                    return
                if self.tool == "brush":
                    self._painting = True
                    self._stroke_pushed = True
                    self.paint_tile(tx, ty, push_undo=True)
                elif self.tool == "fill":
                    self.bucket_fill(tx, ty)
                elif self.tool == "spawn":
                    self.place_spawn(tx, ty)
                    if self.selected_spawn == "portal":
                        self._open_portal_modal(tx, ty)
                elif self.tool == "erase":
                    self.erase_at(tx, ty)

    def _handle_toolbar_click(self, name: str) -> None:
        if name == "open":
            self._open_load_modal()
        elif name == "save":
            self._open_save_modal()
        elif name == "new":
            self._push_undo()
            self.zone = make_blank_zone()
            self.cam_x = 0.0
            self.cam_y = 0.0
        elif name == "undo":
            self.undo()
        elif name == "redo":
            self.redo()
        elif name == "grid":
            self.show_grid = not self.show_grid
        elif name == "meta":
            self._open_meta_modal()
        elif name == "portal":
            tx, ty = self.hover_tile
            if not self.zone.in_bounds(tx, ty):
                tx, ty = (1, 1)
            self._open_portal_modal(tx, ty)
        elif name == "playtest":
            if self.on_playtest:
                self.on_playtest(self.zone.clone())
        elif name == "menu":
            if self.on_menu:
                self.on_menu()
        elif name == "lang":
            self.i18n.toggle()
        elif name.startswith("tool_"):
            self.tool = name[5:]

    def _handle_modal_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.MOUSEWHEEL and self.modal == "open":
            if event.y != 0:
                self._scroll_open_list(-event.y * 2)
            return

        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self.modal = None
                return
            if self.modal == "open":
                if event.key == pygame.K_UP:
                    self._scroll_open_list(-1)
                elif event.key == pygame.K_DOWN:
                    self._scroll_open_list(1)
                elif event.key == pygame.K_PAGEUP:
                    self._scroll_open_list(-self._open_visible)
                elif event.key == pygame.K_PAGEDOWN:
                    self._scroll_open_list(self._open_visible)
                elif event.key == pygame.K_HOME:
                    self._scroll_open_list(-len(self._open_list))
                elif event.key == pygame.K_END:
                    self._scroll_open_list(len(self._open_list))
                return
            if event.key == pygame.K_RETURN and self.modal in ("save", "portal", "meta"):
                self._commit_modal()
                return
            if event.key == pygame.K_TAB and self.modal_fields:
                keys = list(self.modal_fields.keys())
                if self.modal_active_field in keys:
                    idx = (keys.index(self.modal_active_field) + 1) % len(keys)
                    self.modal_active_field = keys[idx]
                return
            if self.modal_active_field and self.modal_active_field in self.modal_fields:
                if event.key == pygame.K_BACKSPACE:
                    self.modal_fields[self.modal_active_field] = self.modal_fields[self.modal_active_field][:-1]
                elif event.unicode and event.unicode.isprintable():
                    self.modal_fields[self.modal_active_field] += event.unicode
            return

        if event.type == pygame.MOUSEBUTTONDOWN and self.modal == "open" and event.button in (4, 5):
            self._scroll_open_list(-2 if event.button == 4 else 2)
            return

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for key, rect in self._modal_rects.items():
                if not rect.collidepoint(event.pos):
                    continue
                if key == "cancel":
                    self.modal = None
                    return
                if key == "ok":
                    self._commit_modal()
                    return
                if key == "scroll_up":
                    self._scroll_open_list(-3)
                    return
                if key == "scroll_down":
                    self._scroll_open_list(3)
                    return
                if key.startswith("field_"):
                    self.modal_active_field = key[6:]
                    return
                if key.startswith("open_"):
                    idx = int(key[5:])
                    if 0 <= idx < len(self._open_list):
                        _, path, _ = self._open_list[idx]
                        self.load_from_path(path)
                        self.modal = None
                    return

    def _commit_modal(self) -> None:
        if self.modal == "save":
            fname = self.modal_fields.get("filename", f"{self.zone.id}.json").strip()
            if not fname:
                fname = f"{self.zone.id}.json"
            if not fname.endswith(".json"):
                fname += ".json"
            os.makedirs(USER_MAPS_DIR, exist_ok=True)
            self.save_to_path(os.path.join(USER_MAPS_DIR, fname))
        elif self.modal == "portal":
            tx, ty = self.modal_portal_pos
            self._push_undo()
            self.zone.set_tile(tx, ty, "portal")
            self.zone.portals = [p for p in self.zone.portals if not (p.x == tx and p.y == ty)]
            try:
                dest_x = int(self.modal_fields.get("target_x", "2"))
                dest_y = int(self.modal_fields.get("target_y", "12"))
            except ValueError:
                dest_x, dest_y = 2, 12
            self.zone.portals.append(
                PortalSpec(
                    x=tx,
                    y=ty,
                    target_zone=self.modal_fields.get("target_zone", "fueldump_02_bridge").strip(),
                    target_x=dest_x,
                    target_y=dest_y,
                    label_hu=self.modal_fields.get("label_hu", "Átjáró").strip(),
                    label_en=self.modal_fields.get("label_en", "Portal").strip(),
                )
            )
        elif self.modal == "meta":
            self._push_undo()
            self.zone.id = self.modal_fields.get("id", self.zone.id).strip() or self.zone.id
            self.zone.name_hu = self.modal_fields.get("name_hu", self.zone.name_hu).strip() or self.zone.name_hu
            self.zone.name_en = self.modal_fields.get("name_en", self.zone.name_en).strip() or self.zone.name_en
            try:
                nw = int(self.modal_fields.get("width", str(self.zone.width)))
                nh = int(self.modal_fields.get("height", str(self.zone.height)))
                self.resize_zone(nw, nh)
            except ValueError:
                pass
        self.modal = None

    # --- Drawing ---

    def draw(self, surface: pygame.Surface) -> None:
        w, h = surface.get_size()
        self._btn_rects.clear()
        self._palette_rects.clear()

        vp = self._viewport_rect((w, h))
        draw_zone_tiles(surface, vp, self.zone, self.sprites, self.cam_x, self.cam_y, show_grid=self.show_grid)

        # Draw spawns and portal markers on viewport
        clip_prev = surface.get_clip()
        surface.set_clip(vp)
        ts = self.sprites.ts
        for sp in self.zone.spawns:
            sx = vp.x + int(sp.x * ts - self.cam_x)
            sy = vp.y + int(sp.y * ts - self.cam_y)
            skey = sp.type
            if sp.type == "npc" and "npc_id" in sp.meta:
                skey = f"npc_{sp.meta['npc_id']}"
            elif sp.type == "boss" and "boss_kind" in sp.meta:
                skey = str(sp.meta["boss_kind"])
            spr = self.sprites.entities.get(skey) or self.sprites.entities.get(sp.type) or self.sprites.entities.get(f"marker_{sp.type}")
            if spr:
                surface.blit(spr, (sx, sy))
        f_sm = theme.get_font(11, "bold")
        for p in self.zone.portals:
            sx = vp.x + int(p.x * ts - self.cam_x)
            sy = vp.y + int(p.y * ts - self.cam_y)
            pygame.draw.rect(surface, theme.ACCENT_TEAL, (sx + 1, sy + 1, ts - 2, ts - 2), 2, border_radius=4)
            lbl = f_sm.render(f"->{p.target_zone[:10]}", True, theme.WHITE)
            bg = lbl.get_rect(topleft=(sx, sy - 14)).inflate(6, 2)
            pygame.draw.rect(surface, (28, 44, 68), bg, border_radius=4)
            surface.blit(lbl, (sx + 3, sy - 13))

        # Hover highlight
        hx, hy = self.hover_tile
        if self.zone.in_bounds(hx, hy):
            rx = vp.x + int(hx * ts - self.cam_x)
            ry = vp.y + int(hy * ts - self.cam_y)
            pygame.draw.rect(surface, theme.ACCENT_GOLD, (rx, ry, ts, ts), 2)
        surface.set_clip(clip_prev)

        # Top toolbar
        pygame.draw.rect(surface, theme.PANEL_BG, (0, 0, w, TOOLBAR_H))
        pygame.draw.line(surface, theme.PANEL_BORDER, (0, TOOLBAR_H - 1), (w, TOOLBAR_H - 1), 2)
        f_btn = theme.get_font(13, "bold")
        buttons = [
            ("open", self.i18n.t("ed_open"), theme.BTN_BLUE, 86),
            ("save", self.i18n.t("ed_save"), theme.BTN_BLUE, 76),
            ("new", self.i18n.t("ed_new"), theme.BTN_GREY, 78),
            ("undo", self.i18n.t("ed_undo"), theme.BTN_GREY, 66),
            ("redo", self.i18n.t("ed_redo"), theme.BTN_GREY, 62),
            ("grid", self.i18n.t("ed_grid"), theme.BTN_TEAL if self.show_grid else theme.BTN_GREY, 60),
            ("meta", "ID/Size", theme.BTN_PURPLE, 72),
            ("portal", self.i18n.t("ed_portal"), theme.BTN_TEAL, 72),
            ("playtest", self.i18n.t("ed_playtest"), theme.BTN_MINT, 98),
            ("lang", self.i18n.lang.upper(), theme.BTN_ORANGE, 46),
            ("menu", self.i18n.t("ed_menu"), theme.BTN_PINK, 68),
        ]
        bx = 10
        for key, lbl, col, bw in buttons:
            r = pygame.Rect(bx, 9, bw, 34)
            tcol = theme.TEXT if col == theme.BTN_GREY else theme.WHITE
            theme.draw_rounded_button(surface, r, lbl, col, f_btn, text_color=tcol, radius=8)
            self._btn_rects[key] = r
            bx += bw + 7

        # Left Palette Panel
        pal_rect = pygame.Rect(0, TOOLBAR_H, PALETTE_W, h - TOOLBAR_H - STATUS_H)
        pygame.draw.rect(surface, theme.PANEL_BG, pal_rect)
        pygame.draw.line(surface, theme.PANEL_BORDER, (PALETTE_W - 1, TOOLBAR_H), (PALETTE_W - 1, h - STATUS_H), 2)

        # 4 Tool mode buttons (2x2)
        tools = [
            ("brush", self.i18n.t("ed_tool_brush")),
            ("fill", self.i18n.t("ed_tool_fill")),
            ("spawn", self.i18n.t("ed_tool_spawn")),
            ("erase", self.i18n.t("ed_tool_erase")),
        ]
        for idx, (tk, tlbl) in enumerate(tools):
            col_i = idx % 2
            row_i = idx // 2
            r = pygame.Rect(10 + col_i * 124, TOOLBAR_H + 10 + row_i * 38, 118, 32)
            active = self.tool == tk
            c = theme.BTN_BLUE if active else theme.BTN_GREY
            theme.draw_rounded_button(surface, r, tlbl, c, f_btn, active=active, text_color=theme.WHITE if active else theme.TEXT, radius=7)
            self._btn_rects[f"tool_{tk}"] = r

        py = TOOLBAR_H + 90
        f_item = theme.get_font(11, "medium")
        if self.tool in ("brush", "fill"):
            for idx, code in enumerate(TILE_ORDER):
                col_i = idx % 2
                row_i = idx // 2
                item_r = pygame.Rect(8 + col_i * 126, py + row_i * 29, 120, 26)
                sel = self.selected_tile == code
                pygame.draw.rect(surface, (226, 240, 255) if sel else theme.PANEL_CARD, item_r, border_radius=6)
                pygame.draw.rect(surface, theme.ACCENT_BLUE if sel else theme.PANEL_BORDER, item_r, 2 if sel else 1, border_radius=6)
                spr = pygame.transform.smoothscale(self.sprites.tiles[code], (24, 24))
                surface.blit(spr, (item_r.x + 4, item_r.y + 4))
                lbl = self.i18n.t(f"tile_{code}")
                if len(lbl) > 12:
                    lbl = lbl[:11] + "."
                surface.blit(f_item.render(lbl, True, theme.TEXT), (item_r.x + 32, item_r.y + 9))
                self._palette_rects.append((code, item_r))
        else:
            for idx, sp_type in enumerate(SPAWN_TYPES):
                col_i = idx % 2
                row_i = idx // 2
                item_r = pygame.Rect(8 + col_i * 126, py + row_i * 38, 120, 34)
                sel = self.selected_spawn == sp_type
                pygame.draw.rect(surface, (226, 240, 255) if sel else theme.PANEL_CARD, item_r, border_radius=6)
                pygame.draw.rect(surface, theme.ACCENT_BLUE if sel else theme.PANEL_BORDER, item_r, 2 if sel else 1, border_radius=6)
                spr = self.sprites.entities.get(sp_type) or self.sprites.entities.get(f"marker_{sp_type}")
                if spr:
                    surface.blit(pygame.transform.smoothscale(spr, (24, 24)), (item_r.x + 4, item_r.y + 5))
                lbl = self.i18n.t(f"spawn_{sp_type}")
                if len(lbl) > 12:
                    lbl = lbl[:11] + "."
                surface.blit(f_item.render(lbl, True, theme.TEXT), (item_r.x + 32, item_r.y + 10))
                self._palette_rects.append((sp_type, item_r))

        # Bottom status bar
        st_rect = pygame.Rect(0, h - STATUS_H, w, STATUS_H)
        pygame.draw.rect(surface, (32, 42, 66), st_rect)
        f_st = theme.get_font(13, "medium")
        st_txt = self.i18n.t("ed_status", id=self.zone.id, w=self.zone.width, h=self.zone.height, x=hx, y=hy)
        if self.status_msg:
            st_txt = f"{self.status_msg}   |   {st_txt}"
        surface.blit(f_st.render(st_txt, True, theme.TEXT_LIGHT), (12, st_rect.y + 7))

        if self.modal is not None:
            self._draw_modal(surface)

    def _draw_modal(self, surface: pygame.Surface) -> None:
        w, h = surface.get_size()
        self._modal_rects.clear()
        dim = pygame.Surface((w, h), pygame.SRCALPHA)
        dim.fill((18, 26, 44, 170))
        surface.blit(dim, (0, 0))

        if self.modal == "open":
            box_h = min(540, max(380, h - 80))
            box = pygame.Rect(0, 0, 540, box_h)
        else:
            box = pygame.Rect(0, 0, 500, 380)
        box.center = (w // 2, h // 2)
        pygame.draw.rect(surface, theme.PANEL_CARD, box, border_radius=14)
        pygame.draw.rect(surface, theme.ACCENT_BLUE, box, 3, border_radius=14)

        f_t = theme.get_font(20, "extrabold")
        f_b = theme.get_font(14, "bold")
        f_m = theme.get_font(14, "medium")

        if self.modal == "open":
            total = len(self._open_list)
            list_top = box.y + 58
            list_bottom = box.bottom - 62
            row_h = 34
            row_step = 39
            self._open_visible = max(1, (list_bottom - list_top) // row_step)
            max_scroll = max(0, total - self._open_visible)
            self._open_scroll = max(0, min(max_scroll, self._open_scroll))

            surface.blit(f_t.render(self.i18n.t("ed_open_title"), True, theme.TEXT), (box.x + 20, box.y + 16))
            if total > 0:
                first_n = self._open_scroll + 1
                last_n = min(total, self._open_scroll + self._open_visible)
                cnt = f_m.render(f"{first_n}-{last_n} / {total}", True, theme.TEXT_SOFT)
                surface.blit(cnt, (box.right - cnt.get_width() - 20, box.y + 22))

            need_scroll = total > self._open_visible
            item_w = box.width - (72 if need_scroll else 40)
            mx, my = pygame.mouse.get_pos()

            y = list_top
            for idx in range(self._open_scroll, min(total, self._open_scroll + self._open_visible)):
                zid, _path, is_builtin = self._open_list[idx]
                r = pygame.Rect(box.x + 20, y, item_w, row_h)
                hovered = r.collidepoint((mx, my))
                pygame.draw.rect(surface, (232, 244, 255) if hovered else theme.PANEL_BG, r, border_radius=8)
                pygame.draw.rect(surface, theme.ACCENT_BLUE if hovered else theme.PANEL_BORDER, r, 2 if hovered else 1, border_radius=8)
                tag = self.i18n.t("ed_builtin") if is_builtin else self.i18n.t("ed_custom")
                surface.blit(f_b.render(f"{zid}.json", True, theme.TEXT), (r.x + 12, r.y + 7))
                tag_s = f_m.render(f"[{tag}]", True, theme.INFO if is_builtin else theme.ACCENT_PURPLE)
                surface.blit(tag_s, (r.right - tag_s.get_width() - 10, r.y + 7))
                self._modal_rects[f"open_{idx}"] = r
                y += row_step

            if need_scroll:
                sb_x = box.right - 40
                up_r = pygame.Rect(sb_x, list_top, 26, 26)
                dn_r = pygame.Rect(sb_x, list_bottom - 30, 26, 26)
                theme.draw_rounded_button(surface, up_r, "^", theme.BTN_GREY, f_b, text_color=theme.TEXT)
                theme.draw_rounded_button(surface, dn_r, "v", theme.BTN_GREY, f_b, text_color=theme.TEXT)
                self._modal_rects["scroll_up"] = up_r
                self._modal_rects["scroll_down"] = dn_r

                track_top = up_r.bottom + 6
                track_h = max(24, dn_r.top - 6 - track_top)
                track_r = pygame.Rect(sb_x + 7, track_top, 12, track_h)
                pygame.draw.rect(surface, theme.PANEL_BG, track_r, border_radius=6)
                pygame.draw.rect(surface, theme.PANEL_BORDER, track_r, 1, border_radius=6)
                thumb_h = max(22, int(track_h * (self._open_visible / total)))
                thumb_y = track_top + int((track_h - thumb_h) * (self._open_scroll / max(1, max_scroll)))
                thumb_r = pygame.Rect(sb_x + 8, thumb_y, 10, thumb_h)
                pygame.draw.rect(surface, theme.ACCENT_BLUE, thumb_r, border_radius=5)

            cancel_r = pygame.Rect(box.centerx - 60, box.bottom - 48, 120, 36)
            theme.draw_rounded_button(surface, cancel_r, self.i18n.t("ed_cancel"), theme.BTN_GREY, f_b, text_color=theme.TEXT)
            self._modal_rects["cancel"] = cancel_r
            return

        titles = {
            "save": self.i18n.t("ed_save_title"),
            "portal": self.i18n.t("ed_portal_title", x=self.modal_portal_pos[0], y=self.modal_portal_pos[1]),
            "meta": self.i18n.t("ed_meta_title"),
        }
        surface.blit(f_t.render(titles.get(self.modal, ""), True, theme.TEXT), (box.x + 20, box.y + 16))

        y = box.y + 64
        for key, val in self.modal_fields.items():
            surface.blit(f_b.render(f"{key}:", True, theme.TEXT_SOFT), (box.x + 22, y + 6))
            fr = pygame.Rect(box.x + 150, y, box.width - 172, 34)
            active = self.modal_active_field == key
            pygame.draw.rect(surface, (240, 248, 255) if active else theme.PANEL_BG, fr, border_radius=7)
            pygame.draw.rect(surface, theme.ACCENT_BLUE if active else theme.PANEL_BORDER, fr, 2 if active else 1, border_radius=7)
            disp = val + ("|" if active else "")
            surface.blit(f_m.render(disp, True, theme.TEXT), (fr.x + 10, fr.y + 6))
            self._modal_rects[f"field_{key}"] = fr
            y += 46

        ok_r = pygame.Rect(box.centerx - 128, box.bottom - 54, 120, 38)
        cancel_r = pygame.Rect(box.centerx + 8, box.bottom - 54, 120, 38)
        theme.draw_rounded_button(surface, ok_r, self.i18n.t("ed_ok"), theme.BTN_MINT, f_b)
        theme.draw_rounded_button(surface, cancel_r, self.i18n.t("ed_cancel"), theme.BTN_GREY, f_b, text_color=theme.TEXT)
        self._modal_rects["ok"] = ok_r
        self._modal_rects["cancel"] = cancel_r
