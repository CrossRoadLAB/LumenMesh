"""Sorgenti media e orologio master.

Sincronizzazione: c'è UN solo orologio (Transport). Ogni video ha un thread di
decodifica che non va "a velocità propria" ma insegue la posizione del
Transport (pos % durata). Tutte le uscite leggono il frame dallo stesso
decoder, nello stesso tick di rendering: stesso file = stesso frame su tutti i
proiettori; file diversi = partono insieme e restano agganciati allo stesso
orologio (se uno resta indietro, salta avanti invece di accumulare ritardo).

GO sincronizzato: arm() ferma l'orologio a 0, ogni video si posiziona sul primo
frame (pre-roll); quando tutti sono pronti l'orologio riparte nello stesso
istante per tutti.
"""
from __future__ import annotations

import os
import threading
import time

import numpy as np

try:
    import av  # PyAV (FFmpeg)
except Exception:  # pragma: no cover
    av = None

from .model import IMAGE_EXT, VIDEO_EXT

MAX_W, MAX_H = 1920, 1080   # i frame più grandi vengono ridotti (risparmia banda verso la GPU)


class Transport:
    ARM_TIMEOUT = 3.0
    START_DELAY = 0.12

    def __init__(self):
        self._lock = threading.Lock()
        self.epoch = time.perf_counter()
        self.state = "run"           # run | pause | arm
        self.hold = 0.0              # posizione congelata (pause/arm)
        self.arm_since = 0.0
        self.generation = 0          # cambia ad ogni GO: i decoder riallineano

    def position(self, now=None) -> float:
        with self._lock:
            if self.state != "run":
                return self.hold
            now = time.perf_counter() if now is None else now
            return max(0.0, now - self.epoch)

    def arm(self):
        with self._lock:
            self.state, self.hold, self.arm_since = "arm", 0.0, time.perf_counter()
            self.generation += 1

    def toggle_pause(self):
        now = time.perf_counter()
        with self._lock:
            if self.state == "run":
                self.hold, self.state = max(0.0, now - self.epoch), "pause"
            elif self.state == "pause":
                self.epoch, self.state = now - self.hold, "run"

    def tick(self, sources) -> bool:
        """Da chiamare a ogni frame. Ritorna True nel frame in cui parte il GO."""
        if self.state != "arm":
            return False
        ready = all(s.cued(0.0) for s in sources)
        now = time.perf_counter()
        if ready or now - self.arm_since > self.ARM_TIMEOUT:
            with self._lock:
                self.epoch, self.state = now + self.START_DELAY, "run"
            return True
        return False


class ImageSource:
    kind = "i"

    def __init__(self, path):
        self.path = path
        self.frame = None
        self.seq = 0
        self.error = None
        self.active = False
        self.duration = 0.0
        try:
            from PySide6.QtGui import QImage
            img = QImage(path)
            if img.isNull():
                raise ValueError("immagine non leggibile")
            if img.width() > 3840 or img.height() > 2160:
                from PySide6.QtCore import Qt
                img = img.scaled(3840, 2160, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            img = img.convertToFormat(QImage.Format_RGB888)
            w, h, bpl = img.width(), img.height(), img.bytesPerLine()
            arr = np.frombuffer(img.constBits(), np.uint8, count=bpl * h).reshape(h, bpl)
            self.frame = np.ascontiguousarray(arr[:, : w * 3].reshape(h, w, 3))
            self.seq = 1
        except Exception as e:
            self.error = str(e)

    def snapshot(self):
        return self.frame, self.seq

    def cued(self, t):
        return True

    def stop(self):
        pass


class VideoSource(threading.Thread):
    kind = "v"

    def __init__(self, path, transport: Transport):
        super().__init__(daemon=True)
        self.path = path
        self.tr = transport
        self.active = False
        self.error = None
        self.duration = 0.0
        self.fd = 1 / 30
        self._frame = None
        self._seq = 0
        self._cur_t = None
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._opened = threading.Event()
        self.start()

    # -- API usata dal thread di rendering
    def snapshot(self):
        with self._lock:
            return self._frame, self._seq

    def cued(self, t) -> bool:
        if not self.active or self.error:
            return True
        c = self._cur_t
        return c is not None and abs(c - t) <= self.fd * 1.01

    def stop(self):
        self._stop.set()

    # -- thread di decodifica
    def _open(self):
        if av is None:
            raise RuntimeError("PyAV non installato")
        self.c = av.open(self.path)
        self.st = self.c.streams.video[0]
        self.st.thread_type = "AUTO"
        self.tb = float(self.st.time_base)
        self.t0 = self.st.start_time or 0
        rate = self.st.average_rate or self.st.guessed_rate or 30
        self.fd = 1.0 / float(rate)
        if self.st.duration:
            self.duration = float(self.st.duration * self.st.time_base)
        elif self.c.duration:
            self.duration = self.c.duration / 1_000_000
        w, h = self.st.codec_context.width, self.st.codec_context.height
        k = min(1.0, MAX_W / max(1, w), MAX_H / max(1, h))
        self.ow, self.oh = max(2, int(w * k) // 2 * 2), max(2, int(h * k) // 2 * 2)
        self.gen = self.c.decode(self.st)
        self.pending = None
        self.eof = False

    def _t(self, f):
        if f.pts is None:
            return float(f.time or 0.0)
        return (f.pts - self.t0) * self.tb

    def _publish(self, f, t):
        arr = f.to_ndarray(format="rgb24", width=self.ow, height=self.oh)
        with self._lock:
            self._frame = arr
            self._seq += 1
        self._cur_t = t

    def _next(self):
        try:
            return next(self.gen)
        except StopIteration:
            return None

    def _seek(self, target):
        self.c.seek(int(target / self.tb) + self.t0, stream=self.st, backward=True, any_frame=False)
        self.gen = self.c.decode(self.st)
        self.pending, self.eof = None, False
        last = None
        while True:
            f = self._next()
            if f is None:
                self.eof = True
                break
            t = self._t(f)
            if t + self.fd > target + 1e-4:
                if t > target + self.fd and last is not None:
                    self.pending = f            # primo frame utile è nel futuro: mostra il precedente
                    self._publish(last[0], last[1])
                else:
                    self._publish(f, t)
                return
            last = (f, t)
        if last is not None:
            self._publish(last[0], last[1])

    def run(self):
        try:
            self._open()
        except Exception as e:
            self.error = str(e)
            self._opened.set()
            return
        self._opened.set()
        gen_seen = -1
        while not self._stop.is_set():
            if not self.active:
                time.sleep(0.03)
                continue
            try:
                dur = self.duration if self.duration > 0 else 1e9
                target = self.tr.position() % dur
                c = self._cur_t
                if (c is None or gen_seen != self.tr.generation
                        or target < c - 0.08 or target > c + 1.0):
                    gen_seen = self.tr.generation
                    self._seek(target)
                    continue
                if self.pending is None:
                    if self.eof:
                        time.sleep(0.004)
                        continue
                    f = self._next()
                    if f is None:
                        self.eof = True
                        if self.duration <= 0 and c is not None:
                            self.duration = c + self.fd
                        continue
                    self.pending = f
                f = self.pending
                t = self._t(f)
                if t <= target + 0.002:
                    self.pending = None
                    if t + self.fd <= target:      # siamo indietro: salta la conversione
                        self._cur_t = t
                        continue
                    self._publish(f, t)
                else:
                    time.sleep(min(0.004, max(0.0005, t - target)))
            except Exception as e:  # file corrotto ecc.: riprova dall'inizio
                self.error = None
                self._cur_t = None
                time.sleep(0.05)
                try:
                    self.c.close()
                    self._open()
                except Exception as e2:
                    self.error = str(e2 or e)
                    return
        try:
            self.c.close()
        except Exception:
            pass


class Library:
    """Media dell'utente (percorsi su disco, ricaricati all'avvio)."""

    def __init__(self, transport: Transport):
        self.tr = transport
        self.src = {}

    @staticmethod
    def kind_of(path):
        e = os.path.splitext(path)[1].lower()
        return "v" if e in VIDEO_EXT else "i" if e in IMAGE_EXT else None

    def open(self, mid, path, kind):
        if not os.path.isfile(path):
            return None
        s = VideoSource(path, self.tr) if kind == "v" else ImageSource(path)
        self.src[mid] = s
        return s

    def get(self, mid):
        return self.src.get(mid)

    def remove(self, mid):
        s = self.src.pop(mid, None)
        if s:
            s.stop()

    def set_active(self, ids):
        for mid, s in self.src.items():
            s.active = mid in ids

    def videos_active(self):
        return [s for s in self.src.values() if s.kind == "v" and s.active]

    def shutdown(self):
        for s in self.src.values():
            s.stop()
