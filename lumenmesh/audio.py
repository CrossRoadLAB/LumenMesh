"""Ingresso microfono con analisi spettrale simile all'AnalyserNode del browser
(fftSize 1024, smoothing 0.6, finestra Blackman, scala in dB → 0..255)."""
from __future__ import annotations

import threading

import numpy as np

try:
    import sounddevice as sd
except Exception:  # pragma: no cover
    sd = None

FFT = 1024
SMOOTH = 0.6
MIN_DB, MAX_DB = -100.0, -30.0


class AudioIn:
    def __init__(self):
        self.stream = None
        self._buf = np.zeros(FFT, "f4")
        self._mag = np.zeros(FFT // 2, "f4")
        self._fd = np.zeros(FFT // 2, "f4")   # valori 0..255
        self._win = np.blackman(FFT).astype("f4")
        self._lock = threading.Lock()

    @property
    def available(self):
        return sd is not None

    @property
    def running(self):
        return self.stream is not None

    def start(self):
        if sd is None:
            raise RuntimeError("sounddevice non installato")
        self.stream = sd.InputStream(channels=1, samplerate=44100, blocksize=512,
                                     dtype="float32", callback=self._cb)
        self.stream.start()

    def stop(self):
        if self.stream is not None:
            try:
                self.stream.stop()
                self.stream.close()
            except Exception:
                pass
        self.stream = None
        self._fd[:] = 0

    def _cb(self, indata, frames, t, status):
        x = indata[:, 0]
        n = len(x)
        if n >= FFT:
            self._buf[:] = x[-FFT:]
        else:
            self._buf[:-n] = self._buf[n:]
            self._buf[-n:] = x
        spec = np.abs(np.fft.rfft(self._buf * self._win))[: FFT // 2] / FFT
        self._mag = SMOOTH * self._mag + (1 - SMOOTH) * spec
        db = 20 * np.log10(np.maximum(self._mag, 1e-12))
        fd = np.clip((db - MIN_DB) / (MAX_DB - MIN_DB), 0, 1) * 255
        with self._lock:
            self._fd = np.floor(fd)

    def band(self, a, b):
        with self._lock:
            return float(self._fd[a:b].sum() / ((b - a) * 255))
