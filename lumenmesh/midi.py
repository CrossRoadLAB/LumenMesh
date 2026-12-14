"""Ingresso MIDI: usa mido+python-rtmidi se presenti, altrimenti su Windows
parla direttamente con winmm.dll (nessuna dipendenza extra)."""
from __future__ import annotations

import queue
import sys


class MidiIn:
    def __init__(self):
        self.q = queue.Queue()
        self.ports = []
        self._handles = []
        self._cb = None
        self.backend = None

    @property
    def running(self):
        return bool(self.ports or self._handles)

    def start(self) -> int:
        self.stop()
        try:
            import mido
            names = mido.get_input_names()
            for n in names:
                self.ports.append(mido.open_input(n, callback=self._mido_msg))
            self.backend = "mido"
            return len(self.ports)
        except Exception:
            self.ports = []
        if sys.platform == "win32":
            return self._start_winmm()
        raise RuntimeError("Installa mido e python-rtmidi per il MIDI")

    def _mido_msg(self, m):
        b = m.bytes()
        if len(b) >= 3:
            self.q.put((b[0], b[1], b[2]))

    def _start_winmm(self):
        import ctypes
        from ctypes import wintypes
        winmm = ctypes.WinDLL("winmm")
        PROC = ctypes.WINFUNCTYPE(None, wintypes.HANDLE, wintypes.UINT, ctypes.c_size_t,
                                  ctypes.c_size_t, ctypes.c_size_t)

        def cb(h, msg, inst, p1, p2):
            if msg == 0x3C3:  # MIM_DATA
                self.q.put((p1 & 0xFF, (p1 >> 8) & 0xFF, (p1 >> 16) & 0xFF))

        self._cb = PROC(cb)
        for i in range(winmm.midiInGetNumDevs()):
            h = wintypes.HANDLE()
            if winmm.midiInOpen(ctypes.byref(h), i, self._cb, 0, 0x30000) == 0:
                winmm.midiInStart(h)
                self._handles.append(h)
        self._winmm = winmm
        self.backend = "winmm"
        return len(self._handles)

    def stop(self):
        for p in self.ports:
            try:
                p.close()
            except Exception:
                pass
        self.ports = []
        if self._handles:
            for h in self._handles:
                try:
                    self._winmm.midiInStop(h)
                    self._winmm.midiInClose(h)
                except Exception:
                    pass
            self._handles = []

    def poll(self):
        out = []
        while True:
            try:
                out.append(self.q.get_nowait())
            except queue.Empty:
                return out
