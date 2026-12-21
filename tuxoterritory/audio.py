"""Procedural pygame mixer SFX and Antarctic tactical ambient loop (v0.3.0)."""
from __future__ import annotations

import numpy as np
import pygame

SAMPLE_RATE = 22050


def _make_sound(samples: np.ndarray, gain: float = 2.6) -> pygame.mixer.Sound:
    # Soft-limited master gain so SFX and music are punchy and clearly audible without harsh clipping
    boosted = np.tanh(samples * gain) * 0.96
    pcm = (boosted * 32767).astype(np.int16)
    stereo = np.column_stack((pcm, pcm))
    return pygame.sndarray.make_sound(stereo)


def _tone(freq: float, dur: float, vol: float = 0.25, wave: str = "sine", slide: float = 0.0) -> np.ndarray:
    n = max(1, int(SAMPLE_RATE * dur))
    t = np.linspace(0.0, dur, n, endpoint=False)
    f = freq + slide * (t / max(dur, 1e-6))
    phase = 2.0 * np.pi * np.cumsum(f) / SAMPLE_RATE
    if wave == "square":
        sig = np.sign(np.sin(phase))
    elif wave == "triangle":
        sig = 2.0 * np.abs(2.0 * ((phase / (2 * np.pi)) % 1.0) - 1.0) - 1.0
    elif wave == "noise":
        rng = np.random.default_rng(int(freq) + n)
        sig = rng.uniform(-1.0, 1.0, n)
    else:
        sig = np.sin(phase)
    env = np.exp(-4.5 * t / max(dur, 1e-6))
    return sig * env * vol


class AudioManager:
    def __init__(self, muted: bool = False) -> None:
        self.available = False
        self.music_on = not muted
        self.sfx_on = not muted
        self.sounds: dict[str, pygame.mixer.Sound] = {}
        self._bgm_channel: pygame.mixer.Channel | None = None
        self._bgm_sound: pygame.mixer.Sound | None = None

        if not muted:
            self._ensure_init()
            if self.music_on:
                self.start_music()

    def _ensure_init(self) -> bool:
        if self.available:
            return True
        try:
            cur = pygame.mixer.get_init()
            if not cur or cur[0] != SAMPLE_RATE or cur[2] != 2:
                if cur:
                    pygame.mixer.quit()
                pygame.mixer.init(frequency=SAMPLE_RATE, size=-16, channels=2, buffer=512)
            pygame.mixer.set_num_channels(16)
            pygame.mixer.set_reserved(1)  # Channel 0 reserved exclusively for BGM
            self.available = True
            if not self.sounds:
                self._build_sounds()
            return True
        except Exception:
            self.available = False
            return False

    def _build_sounds(self) -> None:
        self.sounds["step"] = _make_sound(_tone(160, 0.045, 0.10, "noise"))
        self.sounds["pistol"] = _make_sound(
            _tone(340, 0.09, 0.25, "noise") + _tone(240, 0.09, 0.20, "square", slide=-140)
        )
        self.sounds["rifle"] = _make_sound(
            _tone(520, 0.13, 0.30, "noise") + _tone(180, 0.13, 0.26, "square", slide=-120)
        )
        self.sounds["spreader"] = _make_sound(
            _tone(280, 0.18, 0.34, "noise") + _tone(150, 0.18, 0.28, "square", slide=-90)
        )
        self.sounds["melee"] = _make_sound(_tone(580, 0.08, 0.22, "triangle", slide=-320))
        self.sounds["hit"] = _make_sound(_tone(190, 0.09, 0.26, "square", slide=-90))
        self.sounds["miss"] = _make_sound(_tone(420, 0.06, 0.12, "sine", slide=-120))
        self.sounds["reload"] = _make_sound(
            np.concatenate([_tone(300, 0.05, 0.18, "triangle"), _tone(480, 0.06, 0.20, "triangle")])
        )
        self.sounds["door"] = _make_sound(_tone(140, 0.11, 0.18, "triangle", slide=80))
        self.sounds["pickup"] = _make_sound(
            np.concatenate([_tone(523, 0.06, 0.18, "sine"), _tone(659, 0.08, 0.20, "sine")])
        )
        self.sounds["portal"] = _make_sound(
            np.concatenate([_tone(330, 0.07, 0.18, "sine"), _tone(440, 0.07, 0.18, "sine"), _tone(660, 0.12, 0.22, "sine")])
        )
        self.sounds["spot"] = _make_sound(_tone(540, 0.10, 0.16, "triangle", slide=120))
        self.sounds["click"] = _make_sound(_tone(620, 0.035, 0.12, "sine"))
        self.sounds["gameover"] = _make_sound(
            np.concatenate([_tone(330, 0.14, 0.22, "triangle"), _tone(262, 0.16, 0.22, "triangle"), _tone(196, 0.28, 0.24, "triangle")])
        )
        # Phase 3 rich SFX
        g_a = _tone(110, 0.30, 0.38, "noise")
        g_b = _tone(140, 0.28, 0.30, "square", slide=-100)
        g_c = _tone(880, 0.16, 0.14, "sine", slide=-500)
        g_mix = np.zeros(max(len(g_a), len(g_b), len(g_c)), dtype=np.float64)
        g_mix[:len(g_a)] += g_a
        g_mix[:len(g_b)] += g_b
        g_mix[:len(g_c)] += g_c
        self.sounds["grenade"] = _make_sound(g_mix)
        self.sounds["levelup"] = _make_sound(
            np.concatenate([
                _tone(523.2, 0.08, 0.22, "triangle"),
                _tone(659.2, 0.08, 0.22, "triangle"),
                _tone(784.0, 0.09, 0.24, "triangle"),
                _tone(1046.5, 0.18, 0.26, "sine"),
            ])
        )
        self.sounds["heal"] = _make_sound(
            np.concatenate([_tone(440, 0.07, 0.18, "sine"), _tone(554.4, 0.08, 0.18, "sine"), _tone(659.2, 0.12, 0.20, "sine")])
        )
        self.sounds["armor"] = _make_sound(
            np.concatenate([_tone(720, 0.05, 0.20, "triangle"), _tone(960, 0.09, 0.20, "triangle")])
        )
        self.sounds["repair"] = _make_sound(
            np.concatenate([_tone(260, 0.06, 0.22, "square"), _tone(310, 0.06, 0.22, "square"), _tone(420, 0.10, 0.20, "triangle")])
        )
        self.sounds["victory"] = _make_sound(
            np.concatenate([
                _tone(523.2, 0.10, 0.24, "triangle"),
                _tone(659.2, 0.10, 0.24, "triangle"),
                _tone(784.0, 0.10, 0.24, "triangle"),
                _tone(1046.5, 0.14, 0.26, "sine"),
                _tone(1318.5, 0.26, 0.28, "sine"),
            ])
        )
        self.sounds["save"] = _make_sound(
            np.concatenate([_tone(587.3, 0.06, 0.16, "sine"), _tone(880.0, 0.10, 0.18, "sine")])
        )

        notes = [220.0, 261.6, 293.7, 261.6, 196.0, 246.9, 261.6, 220.0]
        parts = []
        for idx, nfreq in enumerate(notes):
            dur = 0.75
            n = int(SAMPLE_RATE * dur)
            t = np.linspace(0.0, dur, n, endpoint=False)
            bass = 0.16 * np.sin(2.0 * np.pi * (nfreq * 0.5) * t) * np.exp(-1.2 * t)
            pad = 0.07 * np.sin(2.0 * np.pi * nfreq * t) * (1.0 - 0.35 * (t / dur))
            bell = 0.11 * np.sin(2.0 * np.pi * (nfreq * (2.0 if idx % 2 else 1.5)) * t) * np.exp(-3.0 * t)
            parts.append(bass + pad + bell)
        self._bgm_sound = _make_sound(np.concatenate(parts), gain=2.8)

    def start_music(self) -> None:
        if not self._ensure_init() or not self._bgm_sound:
            return
        if self._bgm_channel is None:
            self._bgm_channel = pygame.mixer.Channel(0)
        if not self._bgm_channel.get_busy():
            self._bgm_channel.set_volume(0.88)
            self._bgm_channel.play(self._bgm_sound, loops=-1)

    def stop_music(self) -> None:
        if self._bgm_channel is not None:
            self._bgm_channel.stop()

    def toggle_music(self) -> bool:
        self.music_on = not self.music_on
        if self.music_on:
            self.start_music()
        else:
            self.stop_music()
        return self.music_on

    def toggle_sfx(self) -> bool:
        self.sfx_on = not self.sfx_on
        if self.sfx_on:
            self._ensure_init()
        return self.sfx_on

    def play(self, name: str) -> None:
        if not self.available or not self.sfx_on:
            return
        snd = self.sounds.get(name)
        if snd is not None:
            snd.play()
