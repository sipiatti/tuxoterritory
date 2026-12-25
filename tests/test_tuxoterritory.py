"""Comprehensive tests for Tuxo Territory v0.4.0 (3 Episodes: Fueldump, Oasis, Goldrush)."""
from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

from tuxoterritory.app import TuxoTerritoryApp
from tuxoterritory.audio import AudioManager
from tuxoterritory.combat import apply_player_damage
from tuxoterritory.dungeon_gen import generate_mini_dungeon
from tuxoterritory.entities import Enemy, PERK_IDS, Pickup, Player
from tuxoterritory.i18n import I18n
from tuxoterritory.map_data import (
    SPAWN_TYPES,
    TILE_DEFS,
    SpawnSpec,
    ZoneData,
    find_zone_path,
    is_walkable,
    list_all_maps,
    make_blank_zone,
)
from tuxoterritory.save_load import list_save_slots, load_world, save_world
from tuxoterritory.world import WorldState

ALL_CAMPAIGN_ZONES = [
    # Episode 1: Fueldump
    "fueldump_01_camp",
    "fueldump_02_bridge",
    "fueldump_03_tunnel",
    "fueldump_04_gate",
    "fueldump_05_depot",
    # Episode 2: Oasis
    "oasis_01_camp",
    "oasis_02_pump",
    "oasis_03_oldcity",
    "oasis_04_wall",
    "oasis_05_garrison",
    # Episode 3: Goldrush
    "goldrush_01_depot",
    "goldrush_02_square",
    "goldrush_03_plaza",
    "goldrush_04_vault",
    "goldrush_05_truck",
]


class TestMapAndZones(unittest.TestCase):
    def test_all_15_campaign_zones_and_portals_valid(self) -> None:
        ids = {zid for zid, _path, _custom in list_all_maps()}
        loaded: dict[str, ZoneData] = {}
        for zid in ALL_CAMPAIGN_ZONES:
            self.assertIn(zid, ids, f"Missing campaign zone: {zid}")
            p = find_zone_path(zid)
            self.assertIsNotNone(p)
            z = ZoneData.load_json(p)
            self.assertEqual(z.validate(), [], f"Invalid zone {zid}")
            self.assertEqual(len(z.tiles), z.height)
            self.assertEqual(len(z.tiles[0]), z.width)
            for row in z.tiles:
                for t in row:
                    self.assertIn(t, TILE_DEFS)
            for sp in z.spawns:
                self.assertIn(sp.type, SPAWN_TYPES)
            loaded[zid] = z

        # Verify every cross-zone portal points to a valid walkable tile
        for zid, z in loaded.items():
            for portal in z.portals:
                self.assertIn(portal.target_zone, loaded, f"Portal in {zid} points to unknown zone {portal.target_zone}")
                tz = loaded[portal.target_zone]
                self.assertTrue(tz.in_bounds(portal.target_x, portal.target_y))
                self.assertTrue(
                    is_walkable(tz.get_tile(portal.target_x, portal.target_y)),
                    f"Portal in {zid} lands on non-walkable tile in {portal.target_zone}",
                )

    def test_new_phase3_and_v04_tiles_and_spawns_roundtrip(self) -> None:
        for t in ("sand", "sandstone_wall", "oasis_water", "palm", "pump_broken", "pump_fixed",
                  "pak_gun", "cobble", "bank_floor", "tank_broken", "tank_fixed", "gold_crate", "escape_truck"):
            self.assertIn(t, TILE_DEFS)
        z = make_blank_zone("v04_test", 12, 10)
        z.set_tile(4, 4, "pak_gun")
        z.set_tile(5, 4, "gold_crate")
        z.set_tile(6, 4, "escape_truck")
        z.spawns.append(SpawnSpec(type="armor_vest", x=5, y=5))
        z.spawns.append(SpawnSpec(type="spreader_pickup", x=6, y=5))
        with tempfile.TemporaryDirectory() as td:
            p = str(Path(td) / "v04_test.json")
            z.save_json(p)
            z2 = ZoneData.load_json(p)
            self.assertEqual(z2.get_tile(4, 4), "pak_gun")
            self.assertEqual(z2.get_tile(5, 4), "gold_crate")
            self.assertEqual(z2.get_tile(6, 4), "escape_truck")


class TestAllSixProceduralDungeons(unittest.TestCase):
    def test_all_6_episode_dungeons_generate_valid_loot_and_boss(self) -> None:
        specs = [
            ("ice_cellar", "fueldump_01_camp", "repair_kit", "armor_vest"),
            ("munitions_bunker", "fueldump_03_tunnel", "key_item", "spreader_pickup"),
            ("ancient_cistern", "oasis_01_camp", "repair_kit", "armor_vest"),
            ("desert_catacombs", "oasis_03_oldcity", "key_item", "spreader_pickup"),
            ("repair_garage", "goldrush_01_depot", "repair_kit", "armor_vest"),
            ("bank_sewers", "goldrush_03_plaza", "key_item", "spreader_pickup"),
        ]
        for idx, (did, ret_zone, req_quest, req_bonus) in enumerate(specs):
            zd = generate_mini_dungeon(did, ret_zone, 5, 5, seed=300 + idx)
            self.assertEqual(zd.validate(), [])
            kinds = {sp.type for sp in zd.spawns}
            self.assertIn("boss", kinds, f"{did} missing boss")
            self.assertIn(req_quest, kinds, f"{did} missing {req_quest}")
            self.assertIn(req_bonus, kinds, f"{did} missing {req_bonus}")
            self.assertEqual(len(zd.portals), 1)
            self.assertEqual(zd.portals[0].target_zone, ret_zone)


class TestThreeEpisodesEndToEndVictory(unittest.TestCase):
    def test_episode1_fueldump_victory(self) -> None:
        w = WorldState(I18n("hu"))
        w.load_campaign("fueldump_05_depot")
        self.assertEqual(w.quests.campaign_id, "fueldump")
        self.assertEqual(w.quests.tanks_total, 3)
        for tx, ty in list(w.zone.fuel_tanks.keys()):
            w._destroy_fuel_tank(tx, ty)
        boss = [e for e in w.zone.enemies if e.kind == "dr_frost"][0]
        boss.hp = 0
        w._handle_enemy_defeated(boss)
        self.assertTrue(w.victory)

    def test_episode2_oasis_pump_pak_guns_and_colonel_mirage_victory(self) -> None:
        w = WorldState(I18n("hu"))
        w.load_campaign("oasis_02_pump")
        self.assertEqual(w.quests.campaign_id, "oasis")
        self.assertEqual(w.quests.tanks_total, 2)
        # Repair water pump with repair_kit
        w.player.items.add("repair_kit")
        w.player.x, w.player.y = 17, 12
        self.assertTrue(w.interact())
        self.assertTrue(w.quests.bridge_repaired)
        self.assertEqual(w.zone.data.get_tile(18, 12), "bridge")
        self.assertEqual(w.zone.data.get_tile(18, 11), "pump_fixed")

        # Garrison: destroy both Pak Guns and defeat Colonel Mirage
        w.load_campaign("oasis_05_garrison")
        self.assertEqual(len(w.zone.fuel_tanks), 2)
        for tx, ty in list(w.zone.fuel_tanks.keys()):
            w._destroy_fuel_tank(tx, ty)
        self.assertFalse(w.victory)
        boss = [e for e in w.zone.enemies if e.kind == "colonel_mirage"][0]
        boss.hp = 0
        w._handle_enemy_defeated(boss)
        self.assertTrue(w.victory)

    def test_episode3_goldrush_tank_vault_truck_and_gen_goldtooth_victory(self) -> None:
        w = WorldState(I18n("en"))
        w.load_campaign("goldrush_01_depot")
        self.assertEqual(w.quests.campaign_id, "goldrush")
        # Repair damaged tank
        w.player.items.add("repair_kit")
        w.player.x, w.player.y = 19, 12
        self.assertTrue(w.interact())
        self.assertTrue(w.quests.bridge_repaired)
        self.assertEqual(w.zone.data.get_tile(20, 12), "road")
        self.assertEqual(w.zone.data.get_tile(20, 11), "tank_fixed")

        # Collect 2 gold crates in Vault
        w.load_campaign("goldrush_04_vault")
        w.player.x, w.player.y = 26, 8
        self.assertTrue(w.interact())
        w.player.x, w.player.y = 26, 16
        self.assertTrue(w.interact())
        self.assertEqual(w.quests.gold_collected, 2)

        # Load gold onto Escape Truck & defeat General Goldtooth
        w._load_or_enter_zone("goldrush_05_truck") if hasattr(w, "_load_or_enter_zone") else None
        zrt = w._get_or_load_zone("goldrush_05_truck")
        w.current_zone_id = zrt.data.id
        w.player.x, w.player.y = 32, 13
        self.assertTrue(w.interact())
        self.assertTrue(w.quests.gold_loaded)
        self.assertFalse(w.victory)
        boss = [e for e in w.zone.enemies if e.kind == "gen_goldtooth"][0]
        boss.hp = 0
        w._handle_enemy_defeated(boss)
        self.assertTrue(w.victory)


class TestProgressionPerksEquipmentAndAudio(unittest.TestCase):
    def test_audio_manager_initializes_cleanly(self) -> None:
        pygame.init()
        am = AudioManager(muted=False)
        self.assertTrue(am.available, "AudioManager should initialize cleanly without sample-length error")
        self.assertIn("grenade", am.sounds)
        self.assertIn("victory", am.sounds)
        pygame.quit()

    def test_xp_level_up_and_all_six_perks(self) -> None:
        w = WorldState(I18n("hu"))
        w.load_campaign("fueldump_01_camp")
        w.gain_xp(w.player.xp_next)
        self.assertEqual(w.player.level, 2)
        self.assertEqual(len(w.pending_perk_choices), 3)
        expected_perk = w.pending_perk_choices[0]
        self.assertTrue(w.choose_perk_index(0))
        self.assertIn(expected_perk, PERK_IDS)
        self.assertIn(expected_perk, w.player.perks)

        w2 = WorldState(I18n("en"))
        w2.load_campaign("fueldump_01_camp")
        base_hp = w2.player.max_hp
        w2.apply_perk("iron_feathers")
        self.assertEqual(w2.player.max_hp, base_hp + 20)
        w2.apply_perk("sharpshooter")
        w2.apply_perk("tactical_cover")
        base_mag = w2.player.effective_mag_size("pistol")
        w2.apply_perk("quick_hands")
        self.assertEqual(w2.player.effective_mag_size("pistol"), base_mag + 2)
        base_mg = w2.player.max_grenades
        w2.apply_perk("grenadier")
        self.assertEqual(w2.player.max_grenades, base_mg + 2)
        w2.apply_perk("armored_penguin")
        self.assertEqual(w2.player.armor, 25)

    def test_armor_and_cryo_grenade_3x3_aoe(self) -> None:
        p = Player(x=5, y=5, hp=100, max_hp=100, armor=20, max_armor=50)
        hp_loss, arm_loss = apply_player_damage(p, 16, in_cover=False)
        self.assertEqual((hp_loss, arm_loss), (8, 8))

        w = WorldState(I18n("hu"))
        w.load_campaign("oasis_05_garrison")
        w.player.x, w.player.y = 23, 7
        w.player.grenades = 2
        w.zone.fuel_tanks[(26, 7)] = 20
        e1 = Enemy.from_kind(101, "guard", 26, 6)
        e1.hp = 20
        w.zone.enemies = [e1]
        w.recompute_fov()
        self.assertTrue(w.throw_grenade(26, 7))
        self.assertEqual(w.player.grenades, 1)
        self.assertFalse(e1.alive)
        self.assertEqual(w.zone.data.get_tile(26, 7), "sand")


class TestSaveLoadMultiEpisode(unittest.TestCase):
    def test_oasis_and_goldrush_save_load_preserves_campaign_id(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            w_o = WorldState(I18n("hu"))
            w_o.load_campaign("oasis_01_camp")
            w_o.gain_xp(130)
            w_o.choose_perk_index(0)
            save_world(w_o, "slot_1", saves_dir=td)

            w_g = WorldState(I18n("hu"))
            w_g.load_campaign("goldrush_04_vault")
            w_g.quests.gold_collected = 2
            save_world(w_g, "slot_2", saves_dir=td)

            slots = {s["slot"]: s for s in list_save_slots(saves_dir=td)}
            self.assertEqual(slots["slot_1"]["campaign_id"], "oasis")
            self.assertEqual(slots["slot_2"]["campaign_id"], "goldrush")

            w_restored = WorldState(I18n("hu"))
            self.assertTrue(load_world(w_restored, "slot_2", saves_dir=td))
            self.assertEqual(w_restored.quests.campaign_id, "goldrush")
            self.assertEqual(w_restored.quests.gold_collected, 2)


class TestHeadlessSmokeAllEpisodes(unittest.TestCase):
    def test_menu_3_episodes_gameplay_and_editor_new_tiles(self) -> None:
        app = TuxoTerritoryApp(start_editor=False, muted=True, lang="hu")
        app.render_frame(0.016)
        self.assertIn("play_fueldump", app._menu_rects)
        self.assertIn("play_oasis", app._menu_rects)
        self.assertIn("play_goldrush", app._menu_rects)

        app.start_new_campaign("oasis_01_camp")
        self.assertEqual(app.world.quests.campaign_id, "oasis")
        app.render_frame(0.016)

        app.start_new_campaign("goldrush_01_depot")
        self.assertEqual(app.world.quests.campaign_id, "goldrush")
        app.render_frame(0.016)

        app.open_editor()
        app.editor.selected_tile = "pak_gun"
        app.render_frame(0.016)
        pygame.quit()


    def test_all_episode_dungeon_entrances_route_correctly(self) -> None:
        expected = [
            ("fueldump", "fueldump_01_camp", (5, 18), "dungeon_ice_cellar", "repair_kit"),
            ("fueldump", "fueldump_03_tunnel", (19, 5), "dungeon_munitions_bunker", "dynamite"),
            ("oasis", "oasis_01_camp", (6, 18), "dungeon_ancient_cistern", "repair_kit"),
            ("oasis", "oasis_03_oldcity", (25, 6), "dungeon_desert_catacombs", "dynamite"),
            ("goldrush", "goldrush_01_depot", (6, 17), "dungeon_repair_garage", "repair_kit"),
            ("goldrush", "goldrush_03_plaza", (14, 18), "dungeon_bank_sewers", "dynamite"),
        ]
        for cid, zid, (ex, ey), expected_dungeon, expected_pickup in expected:
            w = WorldState(I18n("hu"))
            w.load_campaign(zid, campaign_id=cid)
            w._get_or_load_zone(zid)
            w.current_zone_id = zid
            self.assertIn((ex, ey), w.zone.dungeon_entries)
            did = w.zone.dungeon_entries[(ex, ey)]
            w.enter_dungeon(did, ex, ey)
            self.assertEqual(w.current_zone_id, expected_dungeon, f"{cid}/{zid} routed to {w.current_zone_id}")
            pickup_kinds = {pk.kind for pk in w.zone.pickups}
            self.assertIn(expected_pickup, pickup_kinds, f"{expected_dungeon} missing {expected_pickup}")


    def test_editor_open_modal_scrolls_all_maps(self) -> None:
        from tuxoterritory.editor import MapEditor
        from tuxoterritory.sprites import SpriteBank
        pygame.init()
        surf = pygame.Surface((1280, 760))
        ed = MapEditor(I18n("hu"), SpriteBank())
        ed._open_load_modal()
        self.assertGreaterEqual(len(ed._open_list), 15)
        ed.draw(surf)
        self.assertIn("open_0", ed._modal_rects)
        self.assertIn("scroll_down", ed._modal_rects)
        # Scroll to the bottom with mousewheel and verify last map is rendered & clickable
        for _ in range(10):
            ed._handle_modal_event(pygame.event.Event(pygame.MOUSEWHEEL, {"x": 0, "y": -1}))
        ed.draw(surf)
        last_idx = len(ed._open_list) - 1
        self.assertIn(f"open_{last_idx}", ed._modal_rects)


    def test_episode_specific_victory_and_quest_titles(self) -> None:
        from tuxoterritory.quests import QuestState
        i18n = I18n("hu")
        q_fd = QuestState(campaign_id="fueldump")
        q_oa = QuestState(campaign_id="oasis")
        q_gr = QuestState(campaign_id="goldrush")
        self.assertIn("Fueldump", q_fd.victory_title(i18n))
        self.assertIn("Siwa Oázis", q_oa.victory_title(i18n))
        self.assertIn("Délibáb", q_oa.victory_sub(i18n))
        self.assertIn("Siwa Oázis", q_oa.quest_title(i18n))
        self.assertIn("Aranyláz", q_gr.victory_title(i18n))
        self.assertIn("Aranyfog", q_gr.victory_sub(i18n))
        self.assertIn("Aranyláz", q_gr.quest_title(i18n))


    def test_bgm_channel_reserved_and_audio_indicator_pills(self) -> None:
        from tuxoterritory.audio import AudioManager
        from tuxoterritory.app import TuxoTerritoryApp
        am = AudioManager(muted=False)
        self.assertTrue(am.available)
        self.assertIsNotNone(am._bgm_channel)
        self.assertTrue(am._bgm_channel.get_busy())
        # Play many SFX; reserved channel 0 must remain busy with BGM
        for _ in range(12):
            am.play("rifle")
        self.assertTrue(am._bgm_channel.get_busy())
        # Toggle music off/on
        self.assertFalse(am.toggle_music())
        self.assertTrue(am.toggle_music())
        self.assertTrue(am._bgm_channel.get_busy())
        # Verify Menu & HUD expose clickable music_btn and sfx_btn rects
        app = TuxoTerritoryApp(muted=False, lang="hu")
        app._draw_menu()
        self.assertIn("music_btn", app._menu_rects)
        self.assertIn("sfx_btn", app._menu_rects)
        app.start_new_campaign("oasis_01_camp")
        app.render_frame(0.016)
        self.assertIn("music_btn", app._game_ui_rects)
        self.assertIn("sfx_btn", app._game_ui_rects)


class TestZExitConfirmations(unittest.TestCase):
    def _key(self, app, key):
        app.handle_event(pygame.event.Event(pygame.KEYDOWN, key=key, mod=0, unicode=""))

    def test_i18n_confirm_keys_bilingual(self) -> None:
        keys = ["confirm_menu_title", "confirm_menu_sub", "confirm_resume", "confirm_save_menu",
                "confirm_menu_nosave", "confirm_quit_title", "confirm_quit_sub", "confirm_cancel", "confirm_quit_yes"]
        hu, en = I18n("hu"), I18n("en")
        for k in keys:
            self.assertNotEqual(hu.t(k), k)
            self.assertNotEqual(en.t(k), k)
        self.assertEqual(hu.t("confirm_menu_title"), "Kilépés a főmenübe?")
        self.assertEqual(en.t("confirm_quit_title"), "Quit Tuxo Territory?")

    def test_esc_flows_never_lose_progress(self) -> None:
        app = TuxoTerritoryApp(start_editor=False, muted=True, lang="hu")
        app.start_new_campaign("fueldump_01_camp")
        self._key(app, pygame.K_ESCAPE)
        self.assertEqual(app.confirm, "confirm_menu")
        self.assertEqual(app.mode, "game")
        self._key(app, pygame.K_ESCAPE)  # second Esc resumes
        self.assertIsNone(app.confirm)
        self.assertEqual(app.mode, "game")
        self._key(app, pygame.K_ESCAPE)
        self._key(app, pygame.K_RETURN)
        self.assertIsNone(app.confirm)
        self.assertEqual(app.mode, "game")
        # overlays close with Esc without confirm
        app.show_inventory = True
        self._key(app, pygame.K_ESCAPE)
        self.assertFalse(app.show_inventory)
        self.assertIsNone(app.confirm)
        app.enter_aim_mode()
        self._key(app, pygame.K_ESCAPE)
        self.assertIsNone(app.confirm)
        # save & menu uses quick_save
        saved = []
        app.quick_save = lambda slot="quicksave": saved.append(slot) or True
        self._key(app, pygame.K_ESCAPE)
        self._key(app, pygame.K_2)
        self.assertEqual(saved, ["quicksave"])
        self.assertEqual(app.mode, "menu")
        # main menu Esc -> confirm_quit, second Esc cancels
        self._key(app, pygame.K_ESCAPE)
        self.assertEqual(app.confirm, "confirm_quit")
        self._key(app, pygame.K_ESCAPE)
        self.assertIsNone(app.confirm)
        self.assertTrue(app._running)
        self._key(app, pygame.K_ESCAPE)
        self._key(app, pygame.K_RETURN)
        self.assertFalse(app._running)
        pygame.quit()


if __name__ == "__main__":
    unittest.main()
