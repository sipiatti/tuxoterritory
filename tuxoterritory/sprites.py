"""Procedural 32x32 pastel Tuxo tile, character, NPC, boss, and item sprite cache."""
from __future__ import annotations

import pygame
from .theme import TILE_SIZE


class SpriteBank:
    def __init__(self, tile_size: int = TILE_SIZE) -> None:
        self.ts = tile_size
        self.tiles: dict[str, pygame.Surface] = {}
        self.entities: dict[str, pygame.Surface] = {}
        self._build_tiles()
        self._build_entities()

    def _new_surf(self, alpha: bool = False) -> pygame.Surface:
        flags = pygame.SRCALPHA if alpha else 0
        s = pygame.Surface((self.ts, self.ts), flags)
        if alpha:
            s.fill((0, 0, 0, 0))
        return s

    def _build_tiles(self) -> None:
        s = self.ts

        # Snow
        snow = self._new_surf()
        snow.fill((232, 243, 253))
        for px, py in ((5, 6), (19, 10), (11, 22), (25, 24), (27, 7)):
            pygame.draw.circle(snow, (248, 253, 255), (px, py), 2)
        for px, py in ((8, 16), (22, 18), (15, 5)):
            pygame.draw.circle(snow, (206, 226, 244), (px, py), 1)
        self.tiles["snow"] = snow

        # Cracked blue ice
        ice = self._new_surf()
        ice.fill((174, 224, 248))
        pygame.draw.line(ice, (218, 244, 255), (3, 7), (14, 15), 2)
        pygame.draw.line(ice, (218, 244, 255), (14, 15), (27, 11), 1)
        pygame.draw.line(ice, (132, 196, 232), (8, 25), (22, 19), 1)
        pygame.draw.rect(ice, (152, 208, 238), (0, 0, s, s), 1)
        self.tiles["ice"] = ice

        # Polar water
        water = self._new_surf()
        water.fill((58, 126, 188))
        for y in (7, 16, 25):
            pygame.draw.arc(water, (108, 178, 232), (3, y - 3, 12, 6), 0.2, 2.9, 2)
            pygame.draw.arc(water, (96, 164, 220), (16, y - 2, 12, 6), 0.2, 2.9, 2)
        self.tiles["water"] = water

        # Snow road
        road = self._new_surf()
        road.fill((204, 212, 226))
        pygame.draw.line(road, (186, 196, 214), (0, 8), (s, 8), 2)
        pygame.draw.line(road, (186, 196, 214), (0, 23), (s, 23), 2)
        for px, py in ((6, 15), (18, 13), (26, 18)):
            pygame.draw.circle(road, (226, 234, 246), (px, py), 1)
        self.tiles["road"] = road

        # Floor
        floor = self._new_surf()
        floor.fill((194, 186, 176))
        pygame.draw.rect(floor, (176, 168, 158), (0, 0, s, s), 1)
        pygame.draw.line(floor, (182, 174, 164), (0, 16), (s, 16), 1)
        pygame.draw.line(floor, (182, 174, 164), (16, 0), (16, 16), 1)
        self.tiles["floor"] = floor

        # Wooden bridge
        bridge = self._new_surf()
        bridge.fill((174, 132, 88))
        for x in range(0, s, 8):
            pygame.draw.rect(bridge, (192, 148, 102), (x + 1, 2, 6, s - 4))
            pygame.draw.line(bridge, (132, 96, 62), (x, 0), (x, s), 1)
            pygame.draw.circle(bridge, (110, 82, 56), (x + 4, 5), 1)
            pygame.draw.circle(bridge, (110, 82, 56), (x + 4, s - 6), 1)
        pygame.draw.line(bridge, (124, 88, 54), (0, 1), (s, 1), 2)
        pygame.draw.line(bridge, (124, 88, 54), (0, s - 2), (s, s - 2), 2)
        self.tiles["bridge"] = bridge

        # Broken bridge (splintered beams over polar water)
        bb = water.copy()
        pygame.draw.polygon(bb, (142, 102, 68), [(0, 2), (10, 4), (7, 14), (0, 13)])
        pygame.draw.polygon(bb, (142, 102, 68), [(22, 18), (32, 16), (32, 29), (19, 27)])
        pygame.draw.line(bb, (96, 66, 42), (0, 2), (10, 4), 2)
        pygame.draw.line(bb, (238, 196, 78), (11, 11), (21, 21), 2)
        pygame.draw.line(bb, (238, 196, 78), (21, 11), (11, 21), 2)
        self.tiles["bridge_broken"] = bb

        # Wall
        wall = self._new_surf()
        wall.fill((118, 132, 158))
        pygame.draw.rect(wall, (150, 166, 192), (2, 2, s - 4, 10))
        pygame.draw.rect(wall, (236, 246, 255), (2, 1, s - 4, 5), border_radius=2)
        pygame.draw.line(wall, (86, 98, 122), (0, 16), (s, 16), 2)
        pygame.draw.line(wall, (86, 98, 122), (16, 16), (16, s), 2)
        pygame.draw.rect(wall, (78, 88, 112), (0, 0, s, s), 2)
        self.tiles["wall"] = wall

        # Concrete bunker wall
        bwall = self._new_surf()
        bwall.fill((88, 100, 118))
        pygame.draw.rect(bwall, (118, 132, 152), (3, 3, s - 6, 9))
        pygame.draw.rect(bwall, (220, 236, 250), (3, 2, s - 6, 4))
        pygame.draw.rect(bwall, (64, 74, 92), (0, 0, s, s), 2)
        for rx in (6, 25):
            pygame.draw.circle(bwall, (64, 74, 92), (rx, 22), 2)
        self.tiles["bunker_wall"] = bwall

        # Ice rock
        rock = snow.copy()
        pygame.draw.polygon(rock, (124, 144, 174), [(4, 27), (9, 8), (21, 5), (28, 15), (26, 28)])
        pygame.draw.polygon(rock, (164, 186, 214), [(9, 8), (21, 5), (24, 14), (12, 16)])
        pygame.draw.polygon(rock, (234, 245, 255), [(10, 8), (20, 6), (22, 10), (12, 11)])
        pygame.draw.polygon(rock, (88, 106, 134), [(4, 27), (9, 8), (21, 5), (28, 15), (26, 28)], 2)
        self.tiles["rock"] = rock

        # Snowy pine
        pine = snow.copy()
        pygame.draw.rect(pine, (118, 86, 62), (13, 23, 6, 7))
        for y_top, half_w in ((3, 8), (10, 11), (17, 13)):
            pts = [(16, y_top), (16 - half_w, y_top + 9), (16 + half_w, y_top + 9)]
            pygame.draw.polygon(pine, (58, 142, 104), pts)
            pygame.draw.polygon(pine, (40, 106, 78), pts, 1)
            snow_pts = [(16, y_top), (16 - half_w // 2, y_top + 4), (16 + half_w // 2, y_top + 4)]
            pygame.draw.polygon(pine, (238, 248, 255), snow_pts)
        self.tiles["pine"] = pine

        # Sandbag
        sandbag = snow.copy()
        for bx, by in ((4, 17), (15, 17), (9, 10)):
            pygame.draw.ellipse(sandbag, (210, 190, 140), (bx, by, 13, 9))
            pygame.draw.ellipse(sandbag, (158, 136, 92), (bx, by, 13, 9), 2)
        self.tiles["sandbag"] = sandbag

        # Crate
        crate = snow.copy()
        pygame.draw.rect(crate, (196, 148, 92), (5, 5, 22, 22), border_radius=3)
        pygame.draw.rect(crate, (136, 96, 54), (5, 5, 22, 22), 2, border_radius=3)
        pygame.draw.line(crate, (148, 106, 62), (6, 6), (26, 26), 2)
        pygame.draw.line(crate, (148, 106, 62), (26, 6), (6, 26), 2)
        pygame.draw.rect(crate, (236, 246, 255), (6, 5, 20, 3))
        self.tiles["crate"] = crate

        # Barrel
        barrel = snow.copy()
        pygame.draw.rect(barrel, (220, 86, 94), (8, 5, 16, 22), border_radius=4)
        pygame.draw.ellipse(barrel, (242, 128, 134), (8, 4, 16, 6))
        pygame.draw.line(barrel, (164, 52, 62), (8, 13), (24, 13), 2)
        pygame.draw.line(barrel, (164, 52, 62), (8, 20), (24, 20), 2)
        pygame.draw.rect(barrel, (138, 44, 52), (8, 5, 16, 22), 2, border_radius=4)
        self.tiles["barrel"] = barrel

        # Closed door
        dclosed = floor.copy()
        pygame.draw.rect(dclosed, (156, 118, 76), (3, 4, 26, 24), border_radius=3)
        pygame.draw.rect(dclosed, (108, 78, 48), (3, 4, 26, 24), 2, border_radius=3)
        pygame.draw.line(dclosed, (124, 92, 58), (16, 5), (16, 27), 2)
        pygame.draw.circle(dclosed, (242, 206, 92), (22, 16), 3)
        self.tiles["door_closed"] = dclosed

        # Open door
        dopen = floor.copy()
        pygame.draw.rect(dopen, (156, 118, 76), (3, 2, 7, 28), border_radius=2)
        pygame.draw.rect(dopen, (108, 78, 48), (3, 2, 7, 28), 2, border_radius=2)
        self.tiles["door_open"] = dopen

        # Reinforced Locked Gate
        gate = floor.copy()
        pygame.draw.rect(gate, (86, 96, 114), (2, 2, 28, 28), border_radius=3)
        for gx in range(5, 28, 6):
            pygame.draw.rect(gate, (134, 146, 168), (gx, 4, 3, 24))
        pygame.draw.rect(gate, (238, 192, 62), (3, 12, 26, 8))
        pygame.draw.line(gate, (42, 46, 56), (6, 12), (10, 20), 3)
        pygame.draw.line(gate, (42, 46, 56), (14, 12), (18, 20), 3)
        pygame.draw.line(gate, (42, 46, 56), (22, 12), (26, 20), 3)
        pygame.draw.rect(gate, (52, 60, 76), (2, 2, 28, 28), 2, border_radius=3)
        self.tiles["gate_locked"] = gate

        # Iconic Fuel Tank
        tank = floor.copy()
        pygame.draw.rect(tank, (218, 84, 68), (3, 4, 26, 24), border_radius=6)
        pygame.draw.rect(tank, (242, 126, 102), (5, 6, 22, 8), border_radius=4)
        pygame.draw.line(tank, (152, 46, 38), (3, 16), (29, 16), 2)
        pygame.draw.polygon(tank, (250, 214, 82), [(16, 10), (21, 16), (16, 22), (11, 16)])
        pygame.draw.rect(tank, (124, 36, 30), (3, 4, 26, 24), 2, border_radius=6)
        self.tiles["fuel_tank"] = tank

        # Zone Portal
        portal = road.copy()
        pygame.draw.rect(portal, (74, 206, 198), (3, 3, 26, 26), border_radius=6)
        pygame.draw.rect(portal, (36, 146, 142), (3, 3, 26, 26), 2, border_radius=6)
        pygame.draw.polygon(portal, (242, 255, 255), [(11, 9), (22, 16), (11, 23)])
        self.tiles["portal"] = portal

        # Dungeon Entrance
        dng = floor.copy()
        pygame.draw.rect(dng, (118, 92, 174), (4, 4, 24, 24), border_radius=4)
        pygame.draw.rect(dng, (56, 42, 92), (7, 7, 18, 18), border_radius=2)
        for ry in (10, 15, 20):
            pygame.draw.line(dng, (206, 194, 242), (10, ry), (22, ry), 2)
        pygame.draw.rect(dng, (218, 198, 255), (4, 4, 24, 24), 2, border_radius=4)
        self.tiles["dungeon_entrance"] = dng

        # --- Episode 2: Oasis tiles ---
        sand = self._new_surf()
        sand.fill((244, 224, 174))
        for rx, ry in ((4, 7), (15, 4), (24, 11), (9, 21), (20, 25), (27, 22)):
            pygame.draw.circle(sand, (232, 206, 148), (rx, ry), 2)
        pygame.draw.arc(sand, (226, 198, 138), (2, 12, 18, 8), 0.2, 2.8, 1)
        pygame.draw.arc(sand, (226, 198, 138), (12, 22, 18, 8), 0.2, 2.8, 1)
        self.tiles["sand"] = sand

        swall = self._new_surf()
        swall.fill((194, 152, 98))
        for row in range(0, 32, 8):
            pygame.draw.line(swall, (162, 122, 74), (0, row), (32, row), 1)
            off = 0 if (row // 8) % 2 == 0 else 8
            for x in range(off, 32, 16):
                pygame.draw.line(swall, (162, 122, 74), (x, row), (x, row + 8), 1)
        pygame.draw.rect(swall, (218, 182, 128), (0, 0, 32, 3))
        self.tiles["sandstone_wall"] = swall

        owater = self._new_surf()
        owater.fill((58, 188, 198))
        pygame.draw.arc(owater, (132, 232, 236), (3, 6, 14, 6), 0.2, 2.9, 2)
        pygame.draw.arc(owater, (132, 232, 236), (14, 17, 14, 6), 0.2, 2.9, 2)
        pygame.draw.arc(owater, (42, 152, 166), (6, 24, 16, 6), 0.2, 2.9, 1)
        self.tiles["oasis_water"] = owater

        palm = sand.copy()
        pygame.draw.line(palm, (148, 102, 58), (16, 29), (15, 13), 4)
        for ang_pts in (
            [(15, 12), (4, 8), (8, 15)],
            [(15, 12), (27, 8), (23, 15)],
            [(15, 12), (6, 4), (13, 9)],
            [(15, 12), (25, 4), (18, 9)],
            [(15, 12), (10, 19), (15, 16)],
            [(15, 12), (21, 19), (16, 16)],
        ):
            pygame.draw.polygon(palm, (74, 168, 92), ang_pts)
            pygame.draw.polygon(palm, (52, 132, 68), ang_pts, 1)
        pygame.draw.circle(palm, (124, 82, 44), (14, 14), 2)
        pygame.draw.circle(palm, (124, 82, 44), (17, 14), 2)
        self.tiles["palm"] = palm

        pbrk = sand.copy()
        pygame.draw.rect(pbrk, (122, 128, 140), (6, 9, 20, 15), border_radius=3)
        pygame.draw.rect(pbrk, (74, 82, 96), (6, 9, 20, 15), 2, border_radius=3)
        pygame.draw.line(pbrk, (232, 92, 72), (10, 12), (22, 21), 2)
        pygame.draw.line(pbrk, (232, 92, 72), (22, 12), (10, 21), 2)
        pygame.draw.circle(pbrk, (248, 186, 68), (23, 8), 3)
        self.tiles["pump_broken"] = pbrk

        pfix = sand.copy()
        pygame.draw.rect(pfix, (72, 188, 174), (6, 9, 20, 15), border_radius=3)
        pygame.draw.rect(pfix, (38, 128, 122), (6, 9, 20, 15), 2, border_radius=3)
        pygame.draw.circle(pfix, (220, 250, 248), (16, 16), 5)
        pygame.draw.circle(pfix, (54, 168, 198), (16, 16), 2)
        self.tiles["pump_fixed"] = pfix

        pak = sand.copy()
        pygame.draw.circle(pak, (96, 102, 114), (16, 18), 8)
        pygame.draw.rect(pak, (72, 78, 92), (12, 6, 8, 14), border_radius=2)
        pygame.draw.rect(pak, (228, 86, 72), (14, 4, 4, 4))
        pygame.draw.line(pak, (56, 62, 74), (8, 25), (24, 25), 3)
        self.tiles["pak_gun"] = pak

        # --- Episode 3: Goldrush tiles ---
        cobble = self._new_surf()
        cobble.fill((188, 196, 208))
        for ry in range(0, 32, 8):
            off = 0 if (ry // 8) % 2 == 0 else 5
            for rx in range(off, 32, 10):
                pygame.draw.rect(cobble, (206, 212, 222), (rx + 1, ry + 1, 8, 6), border_radius=2)
                pygame.draw.rect(cobble, (158, 166, 180), (rx + 1, ry + 1, 8, 6), 1, border_radius=2)
        self.tiles["cobble"] = cobble

        bfloor = self._new_surf()
        bfloor.fill((236, 232, 222))
        pygame.draw.rect(bfloor, (222, 216, 204), (0, 0, 16, 16))
        pygame.draw.rect(bfloor, (222, 216, 204), (16, 16, 16, 16))
        pygame.draw.rect(bfloor, (206, 198, 184), (0, 0, 32, 32), 1)
        self.tiles["bank_floor"] = bfloor

        tbrk = cobble.copy()
        pygame.draw.rect(tbrk, (108, 122, 98), (4, 8, 24, 16), border_radius=3)
        pygame.draw.rect(tbrk, (66, 76, 62), (4, 8, 24, 16), 2, border_radius=3)
        pygame.draw.circle(tbrk, (86, 98, 80), (16, 16), 5)
        pygame.draw.line(tbrk, (232, 92, 72), (10, 10), (22, 22), 2)
        pygame.draw.line(tbrk, (232, 92, 72), (22, 10), (10, 22), 2)
        self.tiles["tank_broken"] = tbrk

        tfix = cobble.copy()
        pygame.draw.rect(tfix, (86, 164, 114), (4, 8, 24, 16), border_radius=3)
        pygame.draw.rect(tfix, (48, 104, 68), (4, 8, 24, 16), 2, border_radius=3)
        pygame.draw.circle(tfix, (68, 138, 94), (14, 16), 5)
        pygame.draw.rect(tfix, (52, 96, 68), (18, 14, 11, 4), border_radius=1)
        self.tiles["tank_fixed"] = tfix

        gcrate = bfloor.copy()
        pygame.draw.rect(gcrate, (244, 198, 58), (5, 7, 22, 18), border_radius=3)
        pygame.draw.rect(gcrate, (176, 132, 28), (5, 7, 22, 18), 2, border_radius=3)
        pygame.draw.rect(gcrate, (255, 232, 132), (8, 10, 16, 4), border_radius=1)
        pygame.draw.line(gcrate, (176, 132, 28), (5, 16), (27, 16), 2)
        self.tiles["gold_crate"] = gcrate

        truck = cobble.copy()
        pygame.draw.rect(truck, (82, 138, 206), (3, 7, 18, 18), border_radius=3)
        pygame.draw.rect(truck, (62, 108, 168), (20, 9, 9, 14), border_radius=2)
        pygame.draw.rect(truck, (186, 228, 252), (22, 11, 5, 10), border_radius=1)
        pygame.draw.rect(truck, (42, 68, 112), (3, 7, 26, 18), 2, border_radius=3)
        pygame.draw.circle(truck, (244, 198, 58), (12, 16), 3)
        self.tiles["escape_truck"] = truck

    def _draw_penguin(
        self,
        facing: str,
        helmet_col: tuple[int, int, int],
        scarf_col: tuple[int, int, int],
        *,
        cross_badge: bool = False,
        star_badge: bool = False,
        wrench: bool = False,
    ) -> pygame.Surface:
        surf = self._new_surf(alpha=True)
        pygame.draw.ellipse(surf, (30, 42, 68, 90), (6, 24, 20, 6))
        pygame.draw.ellipse(surf, (244, 156, 54), (9, 24, 6, 4))
        pygame.draw.ellipse(surf, (244, 156, 54), (17, 24, 6, 4))
        pygame.draw.ellipse(surf, (42, 54, 86), (7, 8, 18, 19))
        pygame.draw.ellipse(surf, (244, 249, 255), (10, 13, 12, 13))
        pygame.draw.rect(surf, scarf_col, (9, 13, 14, 4), border_radius=2)
        pygame.draw.ellipse(surf, helmet_col, (8, 3, 16, 8))
        pygame.draw.rect(surf, tuple(max(0, c - 36) for c in helmet_col), (8, 8, 16, 2))
        if cross_badge:
            pygame.draw.rect(surf, (226, 62, 82), (15, 4, 2, 6))
            pygame.draw.rect(surf, (226, 62, 82), (13, 6, 6, 2))
        if star_badge:
            pygame.draw.circle(surf, (248, 212, 74), (16, 6), 2)
        dx = 2 if facing == "E" else -2
        pygame.draw.circle(surf, (255, 255, 255), (14 + dx, 11), 2)
        pygame.draw.circle(surf, (255, 255, 255), (18 + dx, 11), 2)
        pygame.draw.circle(surf, (22, 26, 40), (14 + dx, 11), 1)
        pygame.draw.circle(surf, (22, 26, 40), (18 + dx, 11), 1)
        beak_x = 19 if facing == "E" else 9
        pygame.draw.polygon(surf, (250, 166, 52), [(beak_x, 12), (beak_x + (5 if facing == "E" else -5), 14), (beak_x, 15)])
        if wrench:
            pygame.draw.rect(surf, (186, 196, 212), (22, 14, 4, 9), border_radius=1)
            pygame.draw.circle(surf, (186, 196, 212), (24, 14), 3)
        else:
            gx = 20 if facing == "E" else 4
            pygame.draw.rect(surf, (68, 82, 108), (gx, 16, 8, 3), border_radius=1)
        return surf

    def _draw_enemy(
        self,
        parka: tuple[int, int, int],
        trim: tuple[int, int, int],
        *,
        officer: bool = False,
        boss_crown: bool = False,
    ) -> pygame.Surface:
        surf = self._new_surf(alpha=True)
        pygame.draw.ellipse(surf, (30, 42, 68, 90), (5, 24, 22, 6))
        pygame.draw.rect(surf, (46, 52, 68), (10, 23, 4, 5), border_radius=1)
        pygame.draw.rect(surf, (46, 52, 68), (18, 23, 4, 5), border_radius=1)
        pygame.draw.rect(surf, parka, (7, 12, 18, 13), border_radius=4)
        pygame.draw.rect(surf, trim, (7, 22, 18, 3), border_radius=1)
        pygame.draw.circle(surf, (246, 214, 192), (16, 9), 5)
        pygame.draw.rect(surf, (52, 64, 88), (11, 7, 10, 4), border_radius=2)
        goggle_col = (102, 242, 255) if boss_crown else (132, 214, 250)
        pygame.draw.rect(surf, goggle_col, (12, 8, 3, 2))
        pygame.draw.rect(surf, goggle_col, (17, 8, 3, 2))
        if boss_crown:
            pygame.draw.polygon(surf, (108, 218, 252), [(9, 5), (12, 1), (16, 4), (20, 1), (23, 5)])
        else:
            hat_col = (146, 44, 62) if officer else parka
            pygame.draw.ellipse(surf, hat_col, (9, 2, 14, 6))
            if officer:
                pygame.draw.rect(surf, (244, 206, 84), (10, 6, 12, 2))
        pygame.draw.rect(surf, (44, 54, 72), (3, 16, 11, 3), border_radius=1)
        return surf


    def _build_entities(self) -> None:
        self.entities["tuxo_E"] = self._draw_penguin("E", (86, 142, 108), (88, 198, 246))
        self.entities["tuxo_W"] = self._draw_penguin("W", (86, 142, 108), (88, 198, 246))

        # NPCs & Companions
        self.entities["npc_commander_pengu"] = self._draw_penguin("W", (62, 88, 148), (242, 196, 72), star_badge=True)
        self.entities["npc_medic_pingu"] = self._draw_penguin("E", (246, 250, 255), (102, 218, 174), cross_badge=True)
        self.entities["npc_engineer_tux"] = self._draw_penguin("E", (246, 202, 68), (242, 138, 74), wrench=True)
        self.entities["npc"] = self.entities["npc_commander_pengu"]

        # Enemies & Bosses
        self.entities["guard"] = self._draw_enemy((224, 108, 72), (246, 236, 224))
        self.entities["rifleman"] = self._draw_enemy((78, 118, 168), (222, 238, 252))
        self.entities["officer"] = self._draw_enemy((168, 56, 82), (244, 204, 86), officer=True)
        self.entities["cellar_warden"] = self._draw_enemy((122, 76, 164), (224, 202, 252), officer=True)
        self.entities["bunker_captain"] = self._draw_enemy((148, 44, 66), (250, 206, 78), officer=True)
        self.entities["dr_frost"] = self._draw_enemy((236, 246, 255), (84, 196, 246), boss_crown=True)
        self.entities["boss"] = self.entities["dr_frost"]
        self.entities["npc_cmdr_sandtux"] = self._draw_penguin("W", (206, 152, 72), (244, 212, 118), star_badge=True)
        self.entities["npc_cmdr_tank"] = self._draw_penguin("W", (74, 136, 98), (168, 224, 162), star_badge=True)
        self.entities["cistern_warden"] = self._draw_enemy((92, 154, 162), (226, 184, 92), boss_crown=True)
        self.entities["catacomb_captain"] = self._draw_enemy((162, 112, 72), (242, 196, 86), boss_crown=True)
        self.entities["colonel_mirage"] = self._draw_enemy((224, 178, 92), (218, 86, 62), boss_crown=True)
        self.entities["garage_foreman"] = self._draw_enemy((92, 116, 152), (242, 168, 68), boss_crown=True)
        self.entities["sewer_captain"] = self._draw_enemy((76, 132, 108), (146, 228, 172), boss_crown=True)
        self.entities["gen_goldtooth"] = self._draw_enemy((118, 66, 146), (248, 204, 62), boss_crown=True)

        # Standard Pickups
        fish = self._new_surf(alpha=True)
        pygame.draw.ellipse(fish, (108, 186, 236), (6, 11, 16, 10))
        pygame.draw.polygon(fish, (86, 162, 214), [(21, 16), (27, 11), (27, 21)])
        pygame.draw.circle(fish, (34, 46, 72), (10, 15), 1)
        pygame.draw.rect(fish, (255, 255, 255), (18, 5, 10, 10), border_radius=2)
        pygame.draw.rect(fish, (226, 72, 92), (22, 6, 2, 8))
        pygame.draw.rect(fish, (226, 72, 92), (19, 9, 8, 2))
        self.entities["fish_medkit"] = fish

        sammo = self._new_surf(alpha=True)
        pygame.draw.rect(sammo, (94, 148, 212), (7, 11, 18, 13), border_radius=3)
        pygame.draw.rect(sammo, (58, 102, 162), (7, 11, 18, 13), 2, border_radius=3)
        pygame.draw.circle(sammo, (244, 250, 255), (13, 17), 3)
        pygame.draw.circle(sammo, (244, 250, 255), (19, 17), 3)
        self.entities["snow_ammo"] = sammo

        iammo = self._new_surf(alpha=True)
        pygame.draw.rect(iammo, (68, 178, 198), (7, 10, 18, 14), border_radius=3)
        pygame.draw.rect(iammo, (42, 124, 146), (7, 10, 18, 14), 2, border_radius=3)
        for rx in (11, 15, 19):
            pygame.draw.rect(iammo, (214, 248, 255), (rx, 13, 2, 8))
        self.entities["ice_ammo"] = iammo

        gren = self._new_surf(alpha=True)
        pygame.draw.circle(gren, (86, 154, 118), (16, 18), 7)
        pygame.draw.circle(gren, (48, 102, 74), (16, 18), 7, 2)
        pygame.draw.rect(gren, (236, 196, 86), (14, 8, 4, 4))
        self.entities["grenade"] = gren

        # Quest Items
        rkit = self._new_surf(alpha=True)
        pygame.draw.rect(rkit, (226, 98, 72), (6, 11, 20, 14), border_radius=3)
        pygame.draw.rect(rkit, (148, 54, 38), (6, 11, 20, 14), 2, border_radius=3)
        pygame.draw.rect(rkit, (196, 206, 220), (11, 7, 10, 4), 2, border_radius=2)
        pygame.draw.rect(rkit, (248, 214, 88), (14, 15, 4, 5))
        self.entities["repair_kit"] = rkit

        key = self._new_surf(alpha=True)
        pygame.draw.circle(key, (248, 204, 68), (11, 16), 5)
        pygame.draw.circle(key, (164, 122, 32), (11, 16), 5, 2)
        pygame.draw.rect(key, (248, 204, 68), (15, 14, 12, 4))
        pygame.draw.rect(key, (248, 204, 68), (21, 18, 2, 4))
        pygame.draw.rect(key, (248, 204, 68), (25, 18, 2, 4))
        self.entities["key_item"] = key

        tnt = self._new_surf(alpha=True)
        for rx in (8, 13, 18):
            pygame.draw.rect(tnt, (228, 66, 72), (rx, 10, 4, 16), border_radius=1)
        pygame.draw.rect(tnt, (54, 60, 74), (7, 14, 16, 3))
        pygame.draw.rect(tnt, (54, 60, 74), (7, 20, 16, 3))
        pygame.draw.circle(tnt, (255, 224, 92), (16, 7), 3)
        self.entities["dynamite"] = tnt

        # Phase 3: Frost Armor Vest & Ice-Cube Spreader pickup
        vest = self._new_surf(alpha=True)
        pygame.draw.polygon(vest, (86, 152, 224), [(8, 8), (13, 8), (16, 11), (19, 8), (24, 8), (25, 25), (7, 25)])
        pygame.draw.polygon(vest, (48, 96, 158), [(8, 8), (13, 8), (16, 11), (19, 8), (24, 8), (25, 25), (7, 25)], 2)
        pygame.draw.polygon(vest, (218, 242, 255), [(16, 13), (20, 16), (16, 22), (12, 16)])
        self.entities["armor_vest"] = vest

        spr_gun = self._new_surf(alpha=True)
        pygame.draw.rect(spr_gun, (64, 92, 136), (4, 13, 18, 9), border_radius=3)
        pygame.draw.rect(spr_gun, (118, 218, 248), (20, 12, 8, 4), border_radius=1)
        pygame.draw.rect(spr_gun, (118, 218, 248), (20, 17, 8, 4), border_radius=1)
        pygame.draw.rect(spr_gun, (238, 198, 78), (9, 15, 7, 4), border_radius=1)
        pygame.draw.rect(spr_gun, (42, 56, 84), (7, 21, 5, 5), border_radius=1)
        self.entities["spreader_pickup"] = spr_gun

        # Editor markers
        for mkey, col in (
            ("player_start", (64, 186, 132)),
            ("npc", (92, 164, 242)),
            ("dungeon_entrance", (158, 114, 224)),
            ("objective_marker", (240, 184, 62)),
            ("portal", (62, 198, 192)),
            ("boss", (224, 72, 102)),
        ):
            m = self._new_surf(alpha=True)
            pygame.draw.circle(m, col, (16, 16), 11)
            pygame.draw.circle(m, (255, 255, 255), (16, 16), 11, 2)
            self.entities[f"marker_{mkey}"] = m
