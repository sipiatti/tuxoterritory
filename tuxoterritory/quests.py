"""Multi-episode storyline quest log and branching bilingual NPC dialogue system (v0.4.0)."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from .i18n import I18n

if TYPE_CHECKING:
    from .world import WorldState


CAMPAIGN_START_ZONE: dict[str, str] = {
    "fueldump": "fueldump_01_camp",
    "oasis": "oasis_01_camp",
    "goldrush": "goldrush_01_depot",
}


@dataclass
class QuestState:
    campaign_id: str = "fueldump"
    talked_commander: bool = False
    bridge_repaired: bool = False   # Fueldump: bridge, Oasis: water pump, Goldrush: damaged tank
    has_breach_item: bool = False
    gate_breached: bool = False     # Fueldump: outer gate, Oasis: old city wall, Goldrush: vault door
    tanks_destroyed: int = 0        # Fueldump: 3 fuel tanks, Oasis: 2 pak guns, Goldrush: 2 gold crates loaded
    tanks_total: int = 3
    gold_collected: int = 0         # Goldrush: 0..2 gold crates picked up in vault
    gold_loaded: bool = False       # Goldrush: gold loaded onto escape truck
    boss_defeated: bool = False

    def steps(self, i18n: I18n) -> list[tuple[str, str, str]]:
        """Return list of (step_id, status: done|active|pending, localized_text)."""
        if self.campaign_id == "oasis":
            raw = [
                ("talk_commander", self.talked_commander, i18n.t("qo_talk_commander")),
                ("repair_pump", self.bridge_repaired, i18n.t("qo_repair_pump")),
                ("catacombs_gear", self.has_breach_item or self.gate_breached, i18n.t("qo_catacombs_gear")),
                ("breach_wall", self.gate_breached, i18n.t("qo_breach_wall")),
                (
                    "destroy_pak",
                    self.tanks_destroyed >= self.tanks_total and self.boss_defeated,
                    i18n.t("qo_destroy_pak", done=self.tanks_destroyed, total=self.tanks_total),
                ),
            ]
        elif self.campaign_id == "goldrush":
            raw = [
                ("talk_commander", self.talked_commander, i18n.t("qg_talk_commander")),
                ("repair_tank", self.bridge_repaired, i18n.t("qg_repair_tank")),
                ("sewer_key", self.has_breach_item or self.gate_breached, i18n.t("qg_sewer_key")),
                (
                    "steal_gold",
                    self.gate_breached and self.gold_collected >= 2,
                    i18n.t("qg_steal_gold", done=self.gold_collected),
                ),
                (
                    "load_truck",
                    self.gold_loaded and self.boss_defeated,
                    i18n.t("qg_load_truck", done=1 if self.gold_loaded else 0),
                ),
            ]
        else:
            raw = [
                ("talk_commander", self.talked_commander, i18n.t("q_talk_commander")),
                ("repair_bridge", self.bridge_repaired, i18n.t("q_repair_bridge")),
                ("tunnel_supplies", self.has_breach_item or self.gate_breached, i18n.t("q_tunnel_supplies")),
                ("breach_gate", self.gate_breached, i18n.t("q_breach_gate")),
                (
                    "destroy_depot",
                    self.tanks_destroyed >= self.tanks_total and self.boss_defeated,
                    i18n.t("q_destroy_depot", done=self.tanks_destroyed),
                ),
            ]

        out: list[tuple[str, str, str]] = []
        found_active = False
        for sid, is_done, text in raw:
            if is_done:
                out.append((sid, "done", text))
            elif not found_active:
                out.append((sid, "active", text))
                found_active = True
            else:
                out.append((sid, "pending", text))
        return out

    def active_objective_text(self, i18n: I18n) -> str:
        for _sid, st, txt in self.steps(i18n):
            if st == "active":
                return txt
        return self.victory_title(i18n)

    def victory_title(self, i18n: I18n) -> str:
        if self.campaign_id == "oasis":
            return i18n.t("victory_title_oasis")
        if self.campaign_id == "goldrush":
            return i18n.t("victory_title_goldrush")
        return i18n.t("victory_title")

    def victory_sub(self, i18n: I18n) -> str:
        if self.campaign_id == "oasis":
            return i18n.t("victory_sub_oasis")
        if self.campaign_id == "goldrush":
            return i18n.t("victory_sub_goldrush")
        return i18n.t("victory_sub")

    def quest_title(self, i18n: I18n) -> str:
        if self.campaign_id == "oasis":
            return i18n.t("quest_title_oasis")
        if self.campaign_id == "goldrush":
            return i18n.t("quest_title_goldrush")
        return i18n.t("quest_title")

    @property
    def is_victory(self) -> bool:
        if self.campaign_id == "goldrush":
            return self.gold_loaded and self.boss_defeated
        return self.tanks_destroyed >= self.tanks_total and self.boss_defeated


@dataclass
class DialogueChoice:
    label: str
    action: str  # "close", "accept_mission", "recruit_medic", "recruit_engineer", "status"


@dataclass
class DialogueNode:
    npc_id: str
    speaker_name: str
    sprite_key: str
    lines: list[str]
    choices: list[DialogueChoice] = field(default_factory=list)


def build_dialogue(npc_id: str, world: "WorldState", i18n: I18n) -> DialogueNode:
    hu = i18n.lang == "hu"
    q = world.quests
    speaker = i18n.t(f"npc_{npc_id}")

    if npc_id == "commander_pengu":
        if q.is_victory:
            lines = (
                [
                    "Fantasztikus munka, Tuxo! Dr. Fagyos üzemanyagraktára már csak füstölgő jégkása.",
                    "Az Antarktisz újra szabad – az egész pingvinosztag büszke rád!",
                ]
                if hu
                else [
                    "Outstanding work, Tuxo! Dr. Frost's fuel depot is nothing but icy rubble.",
                    "Antarctica is safe again - the entire penguin squad salutes you!",
                ]
            )
            choices = [DialogueChoice("Köszönöm, parancsnok!" if hu else "Thank you, Commander!", "close")]
        elif not q.talked_commander:
            lines = (
                [
                    "Tuxo, végre itt vagy! A Fueldump hadművelet rajtad áll.",
                    "A keleti folyó hídja megsérült. Nézz le a tábori Jégpincébe (lila lejárat) a Hídjavító készletért!",
                    "Utána kelj át a hídon és a Jégalagúton, törd át a külső kaput, és semmisítsd meg Dr. Fagyos 3 tartályát!",
                    "Tipp: Beszélj Dr. Pinguval itt a táborban – szívesen csatlakozik szanitécként!",
                ]
                if hu
                else [
                    "Tuxo, glad you're here! Operation Fueldump depends on you.",
                    "The eastern river bridge is damaged. Raid the Ice Supply Cellar hatch here in camp for the Bridge Repair Kit!",
                    "Then cross the bridge and Mountain Tunnel, breach the Outer Gate, and destroy Dr. Frost's 3 Fuel Tanks!",
                    "Tip: Talk to Dr. Pingu here in camp - he can join your squad as a Medic!",
                ]
            )
            choices = [
                DialogueChoice("Értettem, indulok a küldetésre!" if hu else "Understood, I'm on it!", "accept_mission"),
                DialogueChoice("Később visszanézek." if hu else "I'll check back later.", "close"),
            ]
        else:
            obj = q.active_objective_text(i18n)
            lines = (
                [f"Jelenlegi feladatod: {obj}", "A [J] gombbal bármikor megnézheted a küldetésnaplót!"]
                if hu
                else [f"Current objective: {obj}", "Press [J] anytime for your Quest Log!"]
            )
            choices = [DialogueChoice("Folytatom az akciót!" if hu else "Back to the mission!", "close")]
        return DialogueNode(npc_id=npc_id, speaker_name=speaker, sprite_key="npc_commander_pengu", lines=lines, choices=choices)

    if npc_id == "cmdr_sandtux":
        if q.is_victory:
            lines = (
                [
                    "Szuper munka, Tuxo! Délibáb ezredes és a két páncéltörő ágyú már a múlté.",
                    "A Siwa Oázis ismét a szövetséges pingvineké!",
                ]
                if hu
                else [
                    "Splendid job, Tuxo! Colonel Mirage and both Pak Guns are out of commission.",
                    "Siwa Oasis belongs to the Allied penguins once more!",
                ]
            )
            choices = [DialogueChoice("Köszönöm, kapitány!" if hu else "Thank you, Captain!", "close")]
        elif not q.talked_commander:
            lines = (
                [
                    "Üdv a sivatagban, Tuxo! Ez a Siwa Oázis hadművelet.",
                    "Szerezd meg a Szivattyú alkatrészt az Ősi Ciszternából (lila lejárat), és javítsd meg a vízszivattyút!",
                    "Utána juss be az Óvárosba, a Katakombákból hozz Dinamitot vagy Kulcsot, törd át a Falat, és semmisítsd meg a 2 Pak ágyút meg Délibáb ezredest!",
                ]
                if hu
                else [
                    "Welcome to the desert, Tuxo! This is Operation Siwa Oasis.",
                    "Recover the Pump Parts from the Ancient Cistern (purple hatch) and repair the Oasis Water Pump!",
                    "Then push through the Old City, grab Key or Dynamite in the Catacombs, breach the Garrison Wall, and destroy both Pak Guns & Colonel Mirage!",
                ]
            )
            choices = [
                DialogueChoice("Indulok a sivatagba!" if hu else "Moving out to the Oasis!", "accept_mission"),
                DialogueChoice("Még készülök." if hu else "Give me a moment.", "close"),
            ]
        else:
            obj = q.active_objective_text(i18n)
            lines = (
                [f"Aktuális cél: {obj}", "Vigyázz a hőségre és használd a homokzsákokat fedezéknek!"]
                if hu
                else [f"Current objective: {obj}", "Stay sharp and use the sandbags for cover!"]
            )
            choices = [DialogueChoice("Értettem!" if hu else "Copy that!", "close")]
        return DialogueNode(npc_id=npc_id, speaker_name=speaker, sprite_key="npc_cmdr_sandtux", lines=lines, choices=choices)

    if npc_id == "cmdr_tank":
        if q.is_victory:
            lines = (
                [
                    "Bravó, Tuxo! Az aranyládák biztonságban a teherautón vannak, Aranyfog tábornok pedig vereséget szenvedett!",
                    "Az Aranyláz küldetés teljes siker!",
                ]
                if hu
                else [
                    "Bravo, Tuxo! Both Gold Crates are secured on the Escape Truck and General Goldtooth is defeated!",
                    "Operation Goldrush is a complete triumph!",
                ]
            )
            choices = [DialogueChoice("Indulhat a teherautó!" if hu else "Roll out the truck!", "close")]
        elif not q.talked_commander:
            lines = (
                [
                    "Tuxo! Az Aranyláz hadművelet elkezdődött!",
                    "A szövetséges hótank megsérült itt az udvaron. Menj le a Szerelőműhelybe a Tank alkatrészért, és javítsd meg [E]-vel!",
                    "Utána törd át a Főteret, szerezz Páncélterem kulcsot/Dinamitot a Bankcsatornából, rabolj el 2 aranyládát a Bankból, és pakold fel a Menekülő teherautóra!",
                ]
                if hu
                else [
                    "Tuxo! Operation Goldrush is underway!",
                    "Our Allied tank broke down here in the courtyard. Raid the Repair Garage for Tank Parts and fix it with [E]!",
                    "Then fight across Town Square, grab the Vault Key or Dynamite from the Bank Sewers, secure 2 Gold Crates in the Vault, and load the Escape Truck!",
                ]
            )
            choices = [
                DialogueChoice("Szerezzük meg az aranyat!" if hu else "Let's get that gold!", "accept_mission"),
                DialogueChoice("Mindjárt jövök." if hu else "Hold on a second.", "close"),
            ]
        else:
            obj = q.active_objective_text(i18n)
            lines = (
                [f"Aktuális cél: {obj}", "Aranyfog tábornok a menekülő udvarban vár – készülj fel!"]
                if hu
                else [f"Current objective: {obj}", "General Goldtooth guards the extraction courtyard - gear up!"]
            )
            choices = [DialogueChoice("Meglesz!" if hu else "On it!", "close")]
        return DialogueNode(npc_id=npc_id, speaker_name=speaker, sprite_key="npc_cmdr_tank", lines=lines, choices=choices)

    if npc_id == "medic_pingu":
        already = any(c.npc_id == "medic_pingu" for c in world.companions)
        if already:
            lines = (
                [
                    "Melletted vagyok, Tuxo! Ha 75% alá esik az életerőd, azonnal kapsz egy friss halas gyógyítást.",
                    "A [C] gombbal válthatsz Követés és Helyben marad között.",
                ]
                if hu
                else [
                    "Right behind you, Tuxo! If your HP drops below 75%, I'll patch you up with fresh fish.",
                    "Press [C] anytime to switch me between Follow and Hold.",
                ]
            )
            choices = [DialogueChoice("Kösz, Dr. Pingu!" if hu else "Thanks, Dr. Pingu!", "close")]
        else:
            lines = (
                [
                    "Szia Tuxo! Dr. Pingu vagyok, az osztag szanitéce.",
                    "Friss halas elsősegélycsomaggal és hógolyó pisztollyal indulok. Bevegyél a csapatodba?",
                ]
                if hu
                else [
                    "Hey Tuxo! I'm Dr. Pingu, squad medic.",
                    "I carry fresh-fish medkits and a snowball pistol. Want me to join your squad?",
                ]
            )
            choices = [
                DialogueChoice("Csatlakozz hozzám! (Szanitéc)" if hu else "Join my squad! (Medic)", "recruit_medic"),
                DialogueChoice("Most egyedül megyek." if hu else "Not right now.", "close"),
            ]
        return DialogueNode(npc_id=npc_id, speaker_name=speaker, sprite_key="npc_medic_pingu", lines=lines, choices=choices)

    # engineer_tux
    already = any(c.npc_id == "engineer_tux" for c in world.companions)
    if already:
        lines = (
            [
                "A csavarkulcsom és a puskám is készen áll! Velem gyorsan javíthatsz és szabotálhatsz bármilyen célpontot.",
                "Mutasd az irányt!",
            ]
            if hu
            else [
                "Wrench and rifle ready! With me in the squad you can repair gear and sabotage objectives fast.",
                "Lead the way!",
            ]
        )
        choices = [DialogueChoice("Remek, induljunk!" if hu else "Great, let's move!", "close")]
    else:
        lines = (
            [
                "Kovács Tux mérnök jelentkezik! Itt szorultam be az ellenséges őrjáratok miatt.",
                "Ha felveszel a csapatba, segítek a javításokban, robbantásokban és tűztámogatást is adok!",
            ]
            if hu
            else [
                "Engineer Tux reporting! Enemy patrols pinned me down here.",
                "Recruit me and I'll help with repairs, sabotage, and lay down covering fire!",
            ]
        )
        choices = [
            DialogueChoice("Csatlakozz hozzám! (Mérnök)" if hu else "Join my squad! (Engineer)", "recruit_engineer"),
            DialogueChoice("Maradj itt fedezékben." if hu else "Stay in cover for now.", "close"),
        ]
    return DialogueNode(npc_id=npc_id, speaker_name=speaker, sprite_key="npc_engineer_tux", lines=lines, choices=choices)
