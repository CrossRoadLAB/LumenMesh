"""Tick globale: audio/BPM, LFO, tempo delle scene. Un solo stato per frame,
letto da tutte le uscite → stesse identiche immagini nello stesso istante."""
from __future__ import annotations

import math
import time

from .audio import AudioIn


class Engine:
    def __init__(self, state, transport):
        self.st = state
        self.tr = transport
        self.audio = AudioIn()
        self.demo = False
        self.T = 0.0
        self.bass = self.mid = self.high = self.beat = 0.0
        self.avg = 0.0
        self.last_beat = 0.0
        self.beats = []
        self.bpm = None
        self.led_until = 0.0
        self.lfo_phase = 0.0
        self.hue = 0.1
        self.inten = 1.0
        self.media_br = 1.0
        self.media_hr = 0.0
        self.prev = time.perf_counter()
        self.fps = 0.0

    def reset_clock(self):
        self.T = 0.0
        self.lfo_phase = 0.0

    def _on_beat(self, now_ms):
        self.beat = 1.0
        self.last_beat = now_ms
        self.beats.append(now_ms)
        if len(self.beats) > 8:
            self.beats.pop(0)
        if len(self.beats) > 2:
            iv = sorted(b - a for a, b in zip(self.beats, self.beats[1:]))
            bpm = 60000 / max(1e-3, iv[len(iv) >> 1])
            while bpm < 70:
                bpm *= 2
            while bpm > 180:
                bpm /= 2
            self.bpm = round(bpm)
        self.led_until = now_ms + 90

    def _audio(self, now_ms):
        if self.demo:
            ph = (now_ms / 500) % 1
            self.bass = (1 - ph) ** 3
            self.mid = 0.5 + 0.5 * math.sin(now_ms / 900)
            self.high = 0.3
            if now_ms - self.last_beat > 500:
                self._on_beat(now_ms)
            return
        if not self.audio.running:
            return
        sens = self.st.params["sens"]
        self.bass = self.audio.band(1, 8) * sens
        self.mid = self.audio.band(8, 60) * sens
        self.high = self.audio.band(60, 200) * sens
        self.avg = self.avg * 0.95 + self.bass * 0.05
        if self.bass > self.avg * 1.15 + 0.01 and now_ms - self.last_beat > 260:
            self._on_beat(now_ms)

    def clear_audio(self):
        self.beats = []
        self.bpm = None
        self.bass = self.mid = self.high = self.beat = 0.0

    def tick(self):
        now = time.perf_counter()
        dt = min(0.1, now - self.prev)
        self.prev = now
        if dt > 0:
            self.fps = self.fps * 0.9 + (1 / dt) * 0.1
        now_ms = now * 1000
        self._audio(now_ms)
        self.beat *= 0.9 ** (dt * 60)
        P = self.st.params
        self.lfo_phase += dt * self.st.lfo_rate * 2 * math.pi
        tgt = self.st.lfo_target

        def mod(k):
            return math.sin(self.lfo_phase) * self.st.lfo_depth if tgt == k else 0.0

        speed = max(0.0, P["speed"] * (1 + mod("speed")))
        self.inten = max(0.0, P["inten"] * (1 + mod("inten")))
        self.hue = P["hue"] + mod("hue") * 0.5
        if self.tr.state == "run":
            self.T += dt * speed
        self.media_br = max(0.0, self.inten * (1 - P["pulse"] * 0.35 * (1 - self.beat)))
        self.media_hr = (self.hue - 0.1) * 2 * math.pi
        return now_ms
