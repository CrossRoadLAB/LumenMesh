"""LumenMesh (Python) – finestra principale.

© 2026 CrossRoad LAB · MIT License (vedi LICENSE)
"""
from __future__ import annotations

import json
import os
import sys
import threading
import time

from PySide6.QtCore import QByteArray, QCoreApplication, QEvent, QPointF, Qt, QTimer
from PySide6.QtGui import (QColor, QFontDatabase, QFont, QGuiApplication, QIcon, QImage,
                           QPainter, QPixmap, QPolygonF, QSurfaceFormat)
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QFileDialog, QFrame,
                               QGridLayout, QHBoxLayout, QLabel, QMainWindow, QMessageBox,
                               QPushButton, QScrollArea, QSizePolicy, QSlider, QSplashScreen,
                               QVBoxLayout, QWidget, QLineEdit, QAbstractSpinBox)

from . import __version__, i18n, updater
from .update_ui import UpdateChecker
from .engine import Engine
from .media import Library, Transport
from .midi import MidiIn
from .model import (INPUT_BASE, MAX_OUTPUTS, MEDIA_BASE, NINPUTS, NSCENES, NSLOTS, PARAMS, Output, State,
                    export_mask, import_mask, make_shape, outline)
from .widgets import ClickLabel, OutputCard, OutputWindow, PreviewGL, StageHost, setp

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(HERE, "assets")
QSS_PATH = os.path.join(HERE, "style.qss")
SHIFT_DIGITS = {"!": 1, '"': 2, "£": 3, "$": 4, "%": 5, "&": 6, "/": 7, "(": 8,
                "@": 2, "#": 3, "^": 6, "*": 8}


def asset(n):
    return os.path.join(ASSETS, n)


class Main(QMainWindow):
    def __init__(self, state: State, first_run=False):
        super().__init__()
        self.state = state
        self.T = lambda k, **kw: i18n.t(self.state.lang, k, **kw)
        self.tr_items = []          # (funzione, chiave)
        self.tr_ = Transport()
        self.lib = Library(self.tr_)
        self.eng = Engine(state, self.tr_)
        self.midi = MidiIn()
        self.learning = None
        self.windows = {}           # id(Output) → OutputWindow
        self.cards = []
        self._gl_err_shown = False
        self._status_until = 0.0
        self._ui_frame = 0

        for m in list(state.media):
            if self.lib.open(m["id"], m["path"], m["type"]) is None:
                m["missing"] = True

        if first_run:   # primo avvio: OUT 1 → secondo schermo, OUT 2 → terzo, ...
            for i, o in enumerate(state.outputs):
                o.screen = self.default_screen(i)
        self.setWindowTitle("LumenMesh")
        self.setWindowIcon(QIcon(asset("icon.ico")))
        self.setAcceptDrops(True)
        self.resize(1440, 860)
        self._build()
        self.retranslate()
        self.refresh_all()

        self.save_timer = QTimer(self, singleShot=True, interval=400, timeout=self.state.save)
        self.timer = QTimer(self, interval=16, timeout=self.tick)
        self.timer.setTimerType(Qt.PreciseTimer)
        self.timer.start()
        QGuiApplication.instance().screenAdded.connect(lambda *_: self.refresh_screens())
        QGuiApplication.instance().screenRemoved.connect(lambda *_: self.refresh_screens())
        QApplication.instance().installEventFilter(self)
        self.status(self.T("st_ready"), 6)
        self.updates = UpdateChecker(self)
        threading.Thread(target=updater.cleanup, daemon=True).start()
        if self.state.auto_update:
            QTimer.singleShot(3000, lambda: self.updates.check(manual=False))

    # ================================================================ UI
    def reg(self, fn, key):
        self.tr_items.append((fn, key))
        return fn

    def _btn(self, key=None, cb=None, text=None, obj=None):
        b = QPushButton(text or "")
        if key:
            self.reg(b.setText, key)
        if cb:
            b.clicked.connect(cb)
        if obj:
            b.setObjectName(obj)
        b.setFocusPolicy(Qt.NoFocus)
        return b

    def _hdr(self, key):
        l = QLabel()
        l.setObjectName("h")
        self.reg(lambda s, l=l: l.setText(s.upper()), key)
        return l

    def _hint(self, key):
        l = QLabel()
        l.setObjectName("hint")
        l.setWordWrap(True)
        self.reg(l.setText, key)
        return l

    def _build(self):
        root = QWidget()
        root.setObjectName("root")
        self.setCentralWidget(root)
        H = QHBoxLayout(root)
        H.setContentsMargins(12, 12, 12, 12)
        H.setSpacing(12)

        # ---------------- colonna sinistra: uscite, anteprima, trasporto
        left = QVBoxLayout()
        left.setSpacing(10)
        H.addLayout(left, 1)

        self.cards_row = QHBoxLayout()
        self.cards_row.setSpacing(8)
        self.add_out_btn = self._btn(cb=self.add_output, text="+", obj="addout")
        self.add_out_btn.setFixedWidth(44)
        self.add_out_btn.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Expanding)
        self.cards_row.addWidget(self.add_out_btn)
        self.cards_row.addStretch(1)
        left.addLayout(self.cards_row)

        self.preview = PreviewGL(self)
        self.preview.overlay.changed.connect(self.shapes_changed)
        self.preview.overlay.selection.connect(self.sync_shape_ui)
        self.stage = StageHost(self.preview)
        left.addWidget(self.stage, 1)

        bar = QHBoxLayout()
        bar.setSpacing(8)
        self.go_btn = self._btn("go", self.go, obj="go")
        self.go_btn.setMinimumWidth(150)
        self.pause_btn = self._btn("pause", self.pause)
        self.time_lbl = QLabel("00:00.00")
        self.time_lbl.setObjectName("time")
        self.fps_lbl = QLabel("")
        self.fps_lbl.setObjectName("dimsmall")
        self.status_lbl = QLabel("")
        self.status_lbl.setObjectName("status")
        self.status_lbl.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        for w in (self.go_btn, self.pause_btn, self.time_lbl, self.fps_lbl):
            bar.addWidget(w)
        bar.addSpacing(8)
        bar.addWidget(self.status_lbl, 1)
        left.addLayout(bar)

        # ---------------- pannello destro
        self.panel = QFrame()
        self.panel.setObjectName("panel")
        self.panel.setFixedWidth(344)
        pv = QVBoxLayout(self.panel)
        pv.setContentsMargins(0, 0, 0, 0)
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        sc.setFrameShape(QFrame.NoFrame)
        sc.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        pv.addWidget(sc)
        inner = QWidget()
        inner.setObjectName("inner")
        sc.setWidget(inner)
        P = QVBoxLayout(inner)
        P.setContentsMargins(14, 14, 14, 14)
        P.setSpacing(8)
        H.addWidget(self.panel)

        # header
        hd = QHBoxLayout()
        logo = QLabel()
        logo.setPixmap(QPixmap(asset("logo.png")).scaled(26, 26, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        title = QLabel("LumenMesh")
        title.setObjectName("title")
        self.lang = QComboBox()
        for c in i18n.CODES:
            self.lang.addItem(i18n.name(c), c)
        self.lang.setCurrentIndex(max(0, self.lang.findData(self.state.lang)))
        self.lang.currentIndexChanged.connect(self.set_lang)
        self.lang.setFixedWidth(118)
        brand = QLabel("CrossRoad LAB")
        brand.setObjectName("brand")
        brand.setToolTip(f"LumenMesh {__version__} · © 2026 CrossRoad LAB · MIT License")
        tcol = QVBoxLayout()
        tcol.setSpacing(0)
        tcol.addWidget(title)
        tcol.addWidget(brand)
        hd.addWidget(logo)
        hd.addLayout(tcol)
        hd.addStretch(1)
        hd.addWidget(self.lang)
        P.addLayout(hd)
        P.addWidget(self._hint("sub1"))

        bpm = QHBoxLayout()
        self.bpm_lbl = QLabel("--")
        self.bpm_lbl.setObjectName("bpm")
        b2 = QLabel("BPM")
        b2.setObjectName("dimsmall")
        self.led = QLabel("●")
        self.led.setObjectName("led")
        self.src_lbl = QLabel("off")
        self.src_lbl.setObjectName("dimsmall")
        bpm.addWidget(self.bpm_lbl)
        bpm.addWidget(b2, 0, Qt.AlignBottom)
        bpm.addWidget(self.led, 0, Qt.AlignBottom)
        bpm.addStretch(1)
        bpm.addWidget(self.src_lbl, 0, Qt.AlignBottom)
        P.addLayout(bpm)

        # uscita selezionata
        self.out_hdr = QLabel()
        self.out_hdr.setObjectName("h")
        P.addWidget(self.out_hdr)
        g = QGridLayout()
        g.setSpacing(6)
        self.scene_btns = []
        for i in range(NSCENES):
            b = self._btn(cb=lambda _=False, i=i: self.set_scene(i))
            self.scene_btns.append(b)
            g.addWidget(b, i // 2, i % 2)
        self.input_btns = []
        for i in range(NINPUTS):
            b = self._btn(cb=lambda _=False, i=i: self.set_scene(INPUT_BASE + i), obj="inbtn")
            b.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
            self.input_btns.append(b)
            k = NSCENES + i
            g.addWidget(b, k // 2, k % 2)
        P.addLayout(g)
        r = QHBoxLayout()
        lf = QLabel()
        lf.setObjectName("lab")
        self.reg(lf.setText, "mFit")
        self.fit_combo = QComboBox()
        self.fit_combo.currentIndexChanged.connect(self.set_fit)
        r.addWidget(lf)
        r.addStretch(1)
        r.addWidget(self.fit_combo)
        P.addLayout(r)
        self.rename = QLineEdit()
        self.rename.setMaxLength(24)
        self.rename.editingFinished.connect(self.rename_output)
        rr = QHBoxLayout()
        ln = QLabel()
        ln.setObjectName("lab")
        self.reg(ln.setText, "outName")
        rr.addWidget(ln)
        rr.addWidget(self.rename, 1)
        P.addLayout(rr)

        # effetti
        P.addSpacing(6)
        P.addWidget(self._hdr("fxL"))
        self.sliders = {}
        for p in PARAMS:
            P.addLayout(self._slider_row(p))
        r = QHBoxLayout()
        ll = QLabel()
        ll.setObjectName("lab")
        self.reg(ll.setText, "lfoL")
        self.lfo_t = QComboBox()
        self.lfo_t.currentIndexChanged.connect(self.set_lfo)
        r.addWidget(ll)
        r.addStretch(1)
        r.addWidget(self.lfo_t)
        P.addLayout(r)
        self.lfo_r = self._plain_slider("lfoSpd", 0.05, 2.0, self.state.lfo_rate, "lfo_rate", P, unit=" Hz")
        self.lfo_d = self._plain_slider("lfoDep", 0.0, 1.0, self.state.lfo_depth, "lfo_depth", P)

        # ingressi video
        P.addSpacing(6)
        P.addWidget(self._hdr("vinL"))
        self.input_combos = []
        self.input_add = []
        for i in range(NINPUTS):
            row = QHBoxLayout()
            row.setSpacing(6)
            lab = QLabel(f"IN {i + 1}")
            lab.setObjectName("inlab")
            lab.setFixedWidth(40)
            cb = QComboBox()
            cb.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
            cb.setMinimumContentsLength(10)
            cb.activated.connect(lambda _j, i=i: self.set_input(i, self.input_combos[i].currentData()))
            add = self._btn(text="+", cb=lambda _=False, i=i: self.pick_input_file(i))
            add.setFixedWidth(32)
            row.addWidget(lab)
            row.addWidget(cb, 1)
            row.addWidget(add)
            P.addLayout(row)
            self.input_combos.append(cb)
            self.input_add.append(add)
        P.addWidget(self._hint("vinHint"))

        # media
        P.addSpacing(6)
        P.addWidget(self._hdr("mediaL"))
        P.addWidget(self._btn("btnAddM", self.pick_media))
        self.media_box = QVBoxLayout()
        self.media_box.setSpacing(4)
        P.addLayout(self.media_box)
        P.addWidget(self._hint("mediaSub"))

        # mapping
        P.addSpacing(6)
        P.addWidget(self._hdr("mapL"))
        g = QGridLayout()
        g.setSpacing(6)
        g.addWidget(self._btn("btnAddR", lambda: self.add_shape("rect")), 0, 0)
        g.addWidget(self._btn("btnAddT", lambda: self.add_shape("tri")), 0, 1)
        g.addWidget(self._btn("btnAddE", lambda: self.add_shape("ell")), 1, 0)
        g.addWidget(self._btn("btnDel", self.del_shape), 1, 1)
        P.addLayout(g)
        self.edit_btn = self._btn(cb=self.toggle_edit)
        P.addWidget(self.edit_btn)
        P.addWidget(self._btn("btnRes", self.reset_all_shapes))
        P.addWidget(self._hint("mapHint"))
        self.snap_cb = QCheckBox()
        self.snap_cb.setChecked(self.state.snap)
        self.snap_cb.toggled.connect(self.set_snap)
        self.snap_cb.setFocusPolicy(Qt.NoFocus)
        self.reg(self.snap_cb.setText, "snapL")
        P.addWidget(self.snap_cb)
        P.addWidget(self._hint("snapHint"))
        self.shape_box = QWidget()
        sb = QVBoxLayout(self.shape_box)
        sb.setContentsMargins(0, 4, 0, 0)
        sb.setSpacing(6)
        l2 = QLabel()
        l2.setObjectName("lab")
        self.reg(l2.setText, "shScL")
        self.sh_scene = QComboBox()
        self.sh_scene.activated.connect(self.set_shape_scene)
        self.sh_fit = QCheckBox()
        self.sh_fit.setFocusPolicy(Qt.NoFocus)
        self.reg(self.sh_fit.setText, "shFitL")
        self.sh_fit.toggled.connect(self.set_shape_fit)
        sb.addWidget(l2)
        sb.addWidget(self.sh_scene)
        sb.addWidget(self.sh_fit)
        P.addWidget(self.shape_box)

        # layout
        P.addSpacing(6)
        P.addWidget(self._hdr("layL"))
        g = QGridLayout()
        g.setSpacing(6)
        self.slot_btns = []
        for i in range(NSLOTS):
            b = self._btn(cb=lambda _=False, i=i: self.load_slot(i), text=str(i + 1))
            b.setToolTip(f"Shift+{i + 1}")
            self.slot_btns.append(b)
            g.addWidget(b, i // 4, i % 4)
        P.addLayout(g)
        P.addWidget(self._hint("layHint"))
        l3 = QLabel()
        l3.setObjectName("lab")
        self.reg(l3.setText, "maskL")
        P.addWidget(l3)
        g = QGridLayout()
        g.setSpacing(6)
        g.addWidget(self._btn("btnExp", self.export_mask), 0, 0)
        g.addWidget(self._btn("btnImp", self.pick_mask), 0, 1)
        P.addLayout(g)
        P.addWidget(self._btn("btnPng", self.export_png))

        # preset
        P.addSpacing(6)
        P.addWidget(self._hdr("presL"))
        g = QGridLayout()
        g.setSpacing(6)
        self.preset_btns = []
        for i in range(NSLOTS):
            b = self._btn(cb=lambda _=False, i=i: self.load_preset(i), text=f"P{i + 1}")
            b.setToolTip(f"Alt+{i + 1}")
            self.preset_btns.append(b)
            g.addWidget(b, i // 4, i % 4)
        P.addLayout(g)
        self.save_preset_btn = self._btn("btnSaveP", self.save_preset)
        P.addWidget(self.save_preset_btn)

        # ingressi
        P.addSpacing(6)
        P.addWidget(self._hdr("inL"))
        self.demo_btn = self._btn(cb=self.toggle_demo)
        self.mic_btn = self._btn("btnMic", self.toggle_mic)
        self.midi_btn = self._btn("btnMidi", self.toggle_midi)
        for b in (self.demo_btn, self.mic_btn, self.midi_btn):
            P.addWidget(b)
        self.vsync_cb = QCheckBox()
        self.vsync_cb.setFocusPolicy(Qt.NoFocus)
        self.vsync_cb.setChecked(self.state.vsync)
        self.vsync_cb.toggled.connect(self.set_vsync)
        self.reg(self.vsync_cb.setText, "vsync")
        P.addWidget(self.vsync_cb)
        P.addWidget(self._hint("vsyncHint"))
        P.addWidget(self._hint("statHint"))

        # aggiornamenti
        P.addSpacing(6)
        P.addWidget(self._hdr("updL"))
        self.ver_lbl = QLabel()
        self.ver_lbl.setObjectName("lab")
        P.addWidget(self.ver_lbl)
        self.auto_upd_cb = QCheckBox()
        self.auto_upd_cb.setFocusPolicy(Qt.NoFocus)
        self.auto_upd_cb.setChecked(self.state.auto_update)
        self.auto_upd_cb.toggled.connect(self.set_auto_update)
        self.reg(self.auto_upd_cb.setText, "updAuto")
        P.addWidget(self.auto_upd_cb)
        P.addWidget(self._btn("updCheck", lambda: self.updates.check(manual=True)))
        P.addStretch(1)

    def _slider_row(self, p):
        v = QVBoxLayout()
        v.setSpacing(2)
        top = QHBoxLayout()
        lab = ClickLabel()
        lab.setObjectName("lab")
        lab.setCursor(Qt.PointingHandCursor)
        lab.clicked.connect(lambda k=p["k"]: self.start_learn(k))
        self.reg(lab.setText, "p_" + p["k"])
        val = QLabel()
        val.setObjectName("val")
        top.addWidget(lab)
        top.addStretch(1)
        top.addWidget(val)
        s = QSlider(Qt.Horizontal)
        s.setRange(0, 1000)
        s.setFocusPolicy(Qt.NoFocus)

        def ch(i, p=p, val=val):
            x = p["min"] + i / 1000 * (p["max"] - p["min"])
            self.state.params[p["k"]] = x
            val.setText(f"{x:.2f}")
            self.dirty()

        s.valueChanged.connect(ch)
        self.sliders[p["k"]] = (s, lab, val, p)
        v.addLayout(top)
        v.addWidget(s)
        return v

    def _plain_slider(self, key, lo, hi, init, attr, P, unit=""):
        top = QHBoxLayout()
        lab = QLabel()
        lab.setObjectName("lab")
        self.reg(lab.setText, key)
        val = QLabel()
        val.setObjectName("val")
        top.addWidget(lab)
        top.addStretch(1)
        top.addWidget(val)
        s = QSlider(Qt.Horizontal)
        s.setRange(0, 1000)
        s.setFocusPolicy(Qt.NoFocus)

        def ch(i):
            x = lo + i / 1000 * (hi - lo)
            setattr(self.state, attr, x)
            val.setText(f"{x:.2f}{unit}")
            self.dirty()

        s.valueChanged.connect(ch)
        s.setValue(int(round((init - lo) / (hi - lo) * 1000)))
        ch(s.value())
        P.addLayout(top)
        P.addWidget(s)
        return (s, lo, hi, ch)

    # ================================================================ testi
    def retranslate(self):
        for fn, key in self.tr_items:
            fn(self.T(key))
        names = i18n.scenes(self.state.lang)
        for i, b in enumerate(self.scene_btns):
            b.setText(f"{i + 1} {names[i]}")
        if hasattr(self, "input_btns"):
            self.refresh_inputs()
        self.fit_combo.blockSignals(True)
        self.fit_combo.clear()
        self.fit_combo.addItems([self.T("mFitC"), self.T("mFitI")])
        self.fit_combo.blockSignals(False)
        self.lfo_t.blockSignals(True)
        self.lfo_t.clear()
        for k, key in (("", "optNone"), ("hue", "optHue"), ("speed", "optSpd"), ("inten", "optInt")):
            self.lfo_t.addItem(self.T(key), k)
        self.lfo_t.setCurrentIndex(max(0, self.lfo_t.findData(self.state.lfo_target)))
        self.lfo_t.blockSignals(False)
        if hasattr(self, "ver_lbl"):
            kind = updater.install_kind()
            self.ver_lbl.setText(self.T("updVersion", v=__version__) + ("" if kind == "source" else f" · {self.T('kind_' + kind)}"))
        self.refresh_all()

    def set_lang(self, i):
        self.state.lang = self.lang.itemData(i) or "en"
        self.retranslate()
        self.dirty()

    # ================================================================ refresh
    def refresh_all(self):
        if not hasattr(self, "fit_combo"):
            return
        self.rebuild_cards()
        self.sync_output_ui()
        self.sync_params_ui()
        self.render_media()
        self.sync_slots()
        self.sync_presets()
        self.sync_shape_ui()
        self.sync_inputs()
        self.edit_btn.setText(self.T("editOn") if self.state.edit else self.T("editOff"))
        setp(self.edit_btn, active="true" if self.state.edit else "false")

    def sync_params_ui(self):
        for k, (s, lab, val, p) in self.sliders.items():
            s.blockSignals(True)
            x = self.state.params[k]
            s.setValue(int(round((x - p["min"]) / (p["max"] - p["min"]) * 1000)))
            val.setText(f"{x:.2f}")
            s.blockSignals(False)
            setp(lab, learn="true" if self.learning == k else "false")

    def sync_output_ui(self):
        o = self.state.out
        self.out_hdr.setText(self.T("outL", name=o.name).upper())
        cur = o.scene
        for i, b in enumerate(self.scene_btns):
            setp(b, active="true" if cur == i else "false")
        for i, b in enumerate(self.input_btns):
            setp(b, active="true" if cur == INPUT_BASE + i else "false")
        self.fit_combo.blockSignals(True)
        self.fit_combo.setCurrentIndex(1 if o.fit == "contain" else 0)
        self.fit_combo.blockSignals(False)
        if not self.rename.hasFocus():
            self.rename.setText(o.name)
        self.stage.set_aspect(self.aspect_of(o))
        self.refresh_cards()
        self.mark_media()

    def sync_inputs(self):
        setp(self.demo_btn, active="true" if self.eng.demo else "false")
        self.demo_btn.setText(self.T("demoOn") if self.eng.demo else self.T("demoOff"))
        setp(self.mic_btn, active="true" if self.eng.audio.running else "false")
        setp(self.midi_btn, active="true" if self.midi.running else "false")
        self.src_lbl.setText("demo" if self.eng.demo else "mic" if self.eng.audio.running else "off")

    # ================================================================ uscite
    def screens(self):
        return QGuiApplication.screens()

    def screen_for(self, o):
        if not o.screen:
            return None
        for s in self.screens():
            if s.name() == o.screen:
                return s
        return None

    def aspect_of(self, o):
        s = self.screen_for(o)
        if s:
            g = s.geometry()
            return g.width() / max(1, g.height())
        w = self.windows.get(id(o))
        if w and w.isVisible() and w.height() > 0:
            return w.width() / w.height()
        return 16 / 9

    def screen_items(self):
        items = []
        prim = QGuiApplication.primaryScreen()
        for i, s in enumerate(self.screens()):
            g = s.geometry()
            nm = next((x.strip() for x in (s.model(), s.manufacturer(), s.name()) if x and x.strip()), "")
            tag = " ★" if s is prim else ""
            items.append((f"{i + 1}{tag} · {g.width()}×{g.height()} · {nm[:18]}", s.name()))
        return items

    def rebuild_cards(self):
        for c in self.cards:
            self.cards_row.removeWidget(c)
            c.deleteLater()
        self.cards = []
        for i, o in enumerate(self.state.outputs):
            c = OutputCard(o)
            c.select.connect(self.select_output)
            c.toggle.connect(self.toggle_output)
            c.screen.connect(self.set_output_screen)
            c.remove.connect(self.remove_output)
            c.setToolTip(f"Ctrl+{i + 1}")
            self.cards_row.insertWidget(i, c)
            self.cards.append(c)
        self.add_out_btn.setVisible(len(self.state.outputs) < MAX_OUTPUTS)
        self.refresh_screens()

    def refresh_screens(self):
        items = self.screen_items()
        for c in self.cards:
            c.fill_screens(items, self.T("windowed"))
        self.refresh_cards()
        self.stage.set_aspect(self.aspect_of(self.state.out))

    def refresh_cards(self):
        n = len(self.state.outputs)
        for c in self.cards:
            o = c.out
            s = self.screen_for(o)
            res = f"{s.geometry().width()}×{s.geometry().height()}" if s else ""
            c.refresh(o is self.state.out, o.enabled, res)
            c.x.setVisible(n > 1)

    def select_output(self, o):
        if o not in self.state.outputs:
            return
        self.state.selected = self.state.outputs.index(o)
        self.preview.overlay.sel = -1
        self.sync_output_ui()
        self.sync_shape_ui()
        self.sync_slots()
        self.dirty()

    def default_screen(self, idx):
        sc = self.screens()
        prim = QGuiApplication.primaryScreen()
        others = [s for s in sc if s is not prim]
        used = {o.screen for o in self.state.outputs}
        for s in others:
            if s.name() not in used:
                return s.name()
        return ""

    def add_output(self):
        if len(self.state.outputs) >= MAX_OUTPUTS:
            return
        n = len(self.state.outputs)
        names = {o.name for o in self.state.outputs}
        o = Output(n, self.default_screen(n))
        k = n + 1
        while o.name in names:
            k += 1
            o.name = f"OUT {k}"
        self.state.outputs.append(o)
        self.rebuild_cards()
        self.select_output(o)

    def remove_output(self, o):
        if len(self.state.outputs) <= 1:
            return
        if QMessageBox.question(self, "LumenMesh", self.T("askRemove", name=o.name)) != QMessageBox.Yes:
            return
        self.close_window(o)
        i = self.state.outputs.index(o)
        self.state.outputs.remove(o)
        self.state.selected = min(self.state.selected if self.state.selected < i else max(0, self.state.selected - 1),
                                  len(self.state.outputs) - 1)
        self.rebuild_cards()
        self.select_output(self.state.out)

    def toggle_output(self, o, on):
        o.enabled = on
        if on:
            self.open_window(o)
        else:
            self.close_window(o)
        self.refresh_cards()
        self.select_output(o)

    def set_output_screen(self, o, key, home=None):
        o.screen = key
        if o.enabled:
            self.open_window(o, home)
        self.refresh_cards()
        if o is self.state.out:
            self.stage.set_aspect(self.aspect_of(o))
        self.dirty()

    def output_windowed(self, o):
        """Esc/F su un'uscita a tutto schermo: torna in finestra sullo stesso monitor."""
        w = self.windows.get(id(o))
        home = w.screen() if w is not None else None
        self.set_output_screen(o, "", home)
        self.refresh_screens()

    def output_toggle_full(self, o):
        """Tasto F in una finestra di uscita: tutto schermo ↔ finestra, sul monitor dove si trova."""
        w = self.windows.get(id(o))
        if w is None:
            return
        if w._full:
            self.output_windowed(o)
        else:
            scr = w.screen() or QGuiApplication.primaryScreen()
            self.set_output_screen(o, scr.name())
            self.refresh_screens()

    def open_window(self, o, home=None):
        """(Ri)apre la finestra dell'uscita. A ogni cambio di schermo o modalità viene creata
        una finestra nuova, così cornice, posizione e dimensioni sono sempre quelle giuste."""
        old = self.windows.get(id(o))
        if home is None and old is not None:
            home = old.screen()
        if old is not None:
            self.close_window(o)
        w = OutputWindow(self, o)
        w.closed_by_user.connect(self.window_closed)
        w.key.connect(self.handle_key)
        self.windows[id(o)] = w
        scr = self.screen_for(o)
        if o.screen and scr is None:
            self.status(self.T("st_noScreen", name=o.name), 6)
        w.place(scr, home)
        if scr is not None and scr is self.screen():
            self.status(self.T("st_sameScreen", name=o.name), 8)
        elif scr is not None:
            self.status(self.T("st_outOn", name=o.name), 5)

    def close_window(self, o):
        w = self.windows.pop(id(o), None)
        if w is not None:
            w.close_from_app()
            w.deleteLater()

    def window_closed(self, o):
        self.windows.pop(id(o), None)
        o.enabled = False
        self.refresh_cards()

    def rename_output(self):
        t = self.rename.text().strip()[:24]
        if t and t != self.state.out.name:
            self.state.out.name = t
            w = self.windows.get(id(self.state.out))
            if w:
                w.setTitle(f"LumenMesh – {t}")
            self.sync_output_ui()
            self.dirty()

    # ================================================================ scena / media
    def set_scene(self, sc, o=None):
        o = o or self.state.out
        o.scene = sc
        self.sync_output_ui()
        self.dirty()

    def set_fit(self, i):
        self.state.out.fit = "contain" if i == 1 else "cover"
        self.dirty()

    def pick_media(self):
        fs, _ = QFileDialog.getOpenFileNames(
            self, self.T("btnAddM"), "",
            "Media (*.mp4 *.mov *.mkv *.avi *.webm *.m4v *.wmv *.mpg *.mpeg *.gif *.png *.jpg *.jpeg *.bmp *.webp *.tif *.tiff)")
        if fs:
            self.add_files(fs)

    def add_files(self, paths):
        n = 0
        new_ids = []
        for p in paths:
            k = Library.kind_of(p)
            if not k:
                continue
            mid = self.state.next_media_id
            self.state.next_media_id += 1
            s = self.lib.open(mid, p, k)
            if s is None or getattr(s, "error", None):
                self.lib.remove(mid)
                continue
            self.state.media.append({"id": mid, "path": p, "name": os.path.basename(p), "type": k})
            new_ids.append(mid)
            n += 1
        self.render_media()
        self.status(self.T("st_added", n=n) if n else self.T("st_noValid"), 6)
        self.dirty()
        return new_ids

    def del_media(self, mid):
        self.lib.remove(mid)
        self.state.media = [m for m in self.state.media if m["id"] != mid]
        for o in self.state.outputs:
            if o.scene == MEDIA_BASE + mid:
                o.scene = 0
        for x in self.state.inputs:
            if x.get("media") == mid:
                x["media"] = None
        self.render_media()
        self.sync_output_ui()
        self.dirty()

    # ---------------------------------------------------------------- ingressi video
    def input_label(self, i, short=False):
        mid = self.state.input_media(i)
        name = next((m["name"] for m in self.state.media if m["id"] == mid), None)
        if name is None:
            return f"IN {i + 1}"
        if short and len(name) > 14:
            name = name[:13] + "…"
        return f"IN {i + 1} · {name}"

    def refresh_inputs(self):
        ok = [m for m in self.state.media if not m.get("missing")]
        for i, cb in enumerate(self.input_combos):
            cb.blockSignals(True)
            cb.clear()
            cb.addItem(self.T("vinEmpty"), None)
            for m in ok:
                cb.addItem(("▶ " if m["type"] == "v" else "▣ ") + m["name"], m["id"])
            cb.setCurrentIndex(max(0, cb.findData(self.state.input_media(i))))
            cb.blockSignals(False)
            self.input_add[i].setToolTip(self.T("vinPick", inp=f"IN {i + 1}"))
        for i, b in enumerate(self.input_btns):
            b.setText(f"{NSCENES + i + 1} " + self.input_label(i, short=True))
            b.setToolTip(self.input_label(i))

    def set_input(self, i, mid):
        self.state.inputs[i]["media"] = mid
        self.refresh_inputs()
        self.fill_shape_scenes()
        name = next((m["name"] for m in self.state.media if m["id"] == mid), self.T("vinEmpty"))
        self.status(self.T("st_vin", inp=f"IN {i + 1}", file=name), 4)
        self.dirty()

    def pick_input_file(self, i):
        fs, _ = QFileDialog.getOpenFileNames(
            self, self.T("vinPick", inp=f"IN {i + 1}"), "",
            "Media (*.mp4 *.mov *.mkv *.avi *.webm *.m4v *.wmv *.mpg *.mpeg *.gif *.png *.jpg *.jpeg *.bmp *.webp *.tif *.tiff)")
        if fs:
            ids = self.add_files(fs[:1])
            if ids:
                self.set_input(i, ids[0])

    def render_media(self):
        while self.media_box.count():
            it = self.media_box.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        self.media_btns = {}
        for m in self.state.media:
            row = QWidget()
            h = QHBoxLayout(row)
            h.setContentsMargins(0, 0, 0, 0)
            h.setSpacing(4)
            icon = "▶ " if m["type"] == "v" else "▣ "
            miss = m.get("missing")
            b = self._btn(text=(icon + m["name"] + ("  ⚠" if miss else "")))
            b.setObjectName("mname")
            b.setToolTip(m["path"] + ("\n" + self.T("missing") if miss else ""))
            b.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
            if not miss:
                b.clicked.connect(lambda _=False, mid=m["id"]: self.set_scene(MEDIA_BASE + mid))
            x = self._btn(text="×", cb=lambda _=False, mid=m["id"]: self.del_media(mid))
            x.setFixedWidth(32)
            h.addWidget(b, 1)
            h.addWidget(x)
            self.media_box.addWidget(row)
            self.media_btns[m["id"]] = b
        self.mark_media()
        self.refresh_inputs()
        self.fill_shape_scenes()

    def mark_media(self):
        cur = self.state.out.scene
        for mid, b in getattr(self, "media_btns", {}).items():
            setp(b, active="true" if cur == MEDIA_BASE + mid else "false")

    # ================================================================ forme
    def shapes_changed(self):
        self.sync_slots()
        self.dirty()

    def add_shape(self, kind):
        sh = self.state.shapes()
        sh.append(make_shape(kind, len(sh)))
        self.preview.overlay.sel = len(sh) - 1
        if not self.state.edit:
            self.toggle_edit()
        self.after_shape_edit()

    def del_shape(self):
        ov = self.preview.overlay
        sh = self.state.shapes()
        if 0 <= ov.sel < len(sh):
            sh.pop(ov.sel)
            ov.sel = -1
            self.after_shape_edit()

    def after_shape_edit(self):
        self.preview.overlay.update()
        self.sync_shape_ui()
        self.sync_slots()
        self.dirty()

    def reset_all_shapes(self):
        for s in self.state.shapes():
            s["scene"] = -1
        self.sync_shape_ui()
        self.status(self.T("st_resetAll"), 4)
        self.dirty()

    def toggle_edit(self):
        self.state.edit = not self.state.edit
        self.preview.overlay.setAttribute(Qt.WA_TransparentForMouseEvents, not self.state.edit)
        self.edit_btn.setText(self.T("editOn") if self.state.edit else self.T("editOff"))
        setp(self.edit_btn, active="true" if self.state.edit else "false")
        self.preview.overlay.update()

    def set_snap(self, v):
        self.state.snap = v
        self.dirty()

    def fill_shape_scenes(self):
        c = self.sh_scene
        c.blockSignals(True)
        c.clear()
        c.addItem(self.T("asOutput"), -1)
        for i, n in enumerate(i18n.scenes(self.state.lang)):
            c.addItem(f"{i + 1} {n}", i)
        for i in range(NINPUTS):
            c.addItem(self.input_label(i), INPUT_BASE + i)
        for m in self.state.media:
            if not m.get("missing"):
                c.addItem(("▶ " if m["type"] == "v" else "▣ ") + m["name"], MEDIA_BASE + m["id"])
        c.blockSignals(False)
        self.sync_shape_ui()

    def sync_shape_ui(self):
        sh = self.state.shapes()
        i = self.preview.overlay.sel
        ok = 0 <= i < len(sh)
        self.shape_box.setVisible(ok)
        if ok:
            s = sh[i]
            self.sh_scene.blockSignals(True)
            self.sh_scene.setCurrentIndex(max(0, self.sh_scene.findData(s.get("scene", -1))))
            self.sh_scene.blockSignals(False)
            self.sh_fit.blockSignals(True)
            self.sh_fit.setChecked(bool(s.get("fit")))
            self.sh_fit.blockSignals(False)

    def _sel_shape(self):
        sh = self.state.shapes()
        i = self.preview.overlay.sel
        return sh[i] if 0 <= i < len(sh) else None

    def set_shape_scene(self, _i):
        s = self._sel_shape()
        if s is not None:
            s["scene"] = int(self.sh_scene.currentData())
            self.dirty()

    def set_shape_fit(self, v):
        s = self._sel_shape()
        if s is not None:
            s["fit"] = bool(v)
            self.dirty()

    # ================================================================ layout / maschere
    def sync_slots(self):
        for i, b in enumerate(self.slot_btns):
            filled = any(o.layouts[i] for o in self.state.outputs)
            setp(b, active="true" if i == self.state.active_layout else "false",
                 filled="true" if filled else "false")

    def load_slot(self, i):
        self.state.active_layout = i
        self.preview.overlay.sel = -1
        self.preview.overlay.update()
        self.sync_slots()
        self.sync_shape_ui()
        self.dirty()

    def export_mask(self):
        sh = self.state.shapes()
        if not sh:
            self.status(self.T("st_noShapes"), 4)
            return
        o = self.state.out
        name = f"lumenmesh-{o.name.replace(' ', '')}-layout{self.state.active_layout + 1}.json"
        p, _ = QFileDialog.getSaveFileName(self, self.T("btnExp"), name, "JSON (*.json)")
        if not p:
            return
        with open(p, "w", encoding="utf-8") as f:
            json.dump(export_mask(sh), f, indent=1)
        self.status(self.T("st_maskExp", n=len(sh)), 8)

    def pick_mask(self):
        p, _ = QFileDialog.getOpenFileName(self, self.T("btnImp"), "", "JSON (*.json)")
        if p:
            self.import_mask_file(p)

    def import_mask_file(self, p):
        try:
            with open(p, encoding="utf-8") as f:
                arr = import_mask(json.load(f))
        except Exception:
            self.status(self.T("st_maskBad"), 6)
            return
        o = self.state.out
        if self.state.shapes() and QMessageBox.question(
                self, "LumenMesh", self.T("askReplace", n=self.state.active_layout + 1, name=o.name)) != QMessageBox.Yes:
            return
        self.state.set_shapes(arr)
        self.preview.overlay.sel = -1
        self.after_shape_edit()
        self.status(self.T("st_maskImp", n=len(arr), l=self.state.active_layout + 1, name=o.name), 6)

    def export_png(self):
        sh = self.state.shapes()
        if not sh:
            self.status(self.T("st_noShapes"), 4)
            return
        o = self.state.out
        s = self.screen_for(o)
        W, H = (s.geometry().width(), s.geometry().height()) if s else (1920, 1080)
        name = f"lumenmesh-{o.name.replace(' ', '')}-layout{self.state.active_layout + 1}.png"
        p, _ = QFileDialog.getSaveFileName(self, self.T("btnPng"), name, "PNG (*.png)")
        if not p:
            return
        img = QImage(W, H, QImage.Format_RGB32)
        img.fill(QColor(0, 0, 0))
        pa = QPainter(img)
        pa.setRenderHint(QPainter.Antialiasing)
        pa.setPen(Qt.NoPen)
        pa.setBrush(QColor(255, 255, 255))
        for x in sh:
            pa.drawPolygon(QPolygonF([QPointF(q[0] * W, q[1] * H) for q in outline(x, 96)]))
        pa.end()
        img.save(p, "PNG")
        self.status(self.T("st_png", w=W, h=H), 8)

    # ================================================================ preset
    def sync_presets(self):
        for i, b in enumerate(self.preset_btns):
            setp(b, active="true" if i == self.state.active_preset else "false",
                 filled="true" if self.state.presets[i] else "false")

    def save_preset(self):
        st = self.state
        st.presets[st.active_preset] = {
            **{k: st.params[k] for k in st.params},
            "lfoT": st.lfo_target, "lfoR": st.lfo_rate, "lfoD": st.lfo_depth,
            "scenes": [o.scene for o in st.outputs],
        }
        self.sync_presets()
        self.status(self.T("st_presetSaved", n=st.active_preset + 1), 4)
        b = self.save_preset_btn
        b.setText(self.T("saved"))
        setp(b, active="true")
        QTimer.singleShot(500, lambda: (b.setText(self.T("btnSaveP")), setp(b, active="false")))
        self.dirty()

    def load_preset(self, i):
        st = self.state
        st.active_preset = i
        p = st.presets[i]
        if p:
            for k in st.params:
                if k in p:
                    st.params[k] = float(p[k])
            if "lfoT" in p:
                st.lfo_target = p["lfoT"] or ""
                self.lfo_t.setCurrentIndex(max(0, self.lfo_t.findData(st.lfo_target)))
            for key, (s, lo, hi, ch) in (("lfoR", self.lfo_r), ("lfoD", self.lfo_d)):
                if key in p:
                    s.setValue(int(round((float(p[key]) - lo) / (hi - lo) * 1000)))
            sc = p.get("scenes")
            if isinstance(sc, list):
                for o, v in zip(st.outputs, sc):
                    o.scene = int(v)
            elif "scene" in p:          # preset della versione Electron
                st.out.scene = int(p["scene"])
            self.sync_params_ui()
            self.sync_output_ui()
        self.sync_presets()
        self.dirty()

    def set_lfo(self, _i):
        self.state.lfo_target = self.lfo_t.currentData() or ""
        self.dirty()

    # ================================================================ ingressi
    def toggle_demo(self):
        e = self.eng
        e.demo = not e.demo
        e.clear_audio()
        if e.demo and e.audio.running:
            e.audio.stop()
        self.sync_inputs()

    def toggle_mic(self):
        e = self.eng
        if e.audio.running:
            e.audio.stop()
            e.clear_audio()
            self.status(self.T("st_micOff"), 4)
        else:
            try:
                e.audio.start()
                e.demo = False
                e.clear_audio()
                self.status(self.T("st_micOn"), 8)
            except Exception:
                self.status(self.T("st_micNo"), 8)
        self.sync_inputs()

    def toggle_midi(self):
        if self.midi.running:
            self.midi.stop()
            self.status(self.T("st_midiOff"), 4)
        else:
            try:
                n = self.midi.start()
                self.status(self.T("st_midiOn", n=n), 10)
            except Exception:
                self.status(self.T("st_midiNo"), 8)
        self.sync_inputs()

    def start_learn(self, k):
        self.learning = k
        self.sync_params_ui()
        self.status(self.T("st_learn", name=self.T("p_" + k)), 30)

    def on_midi(self, st, d1, d2):
        t = st & 0xF0
        if t == 0xB0:
            if self.learning:
                self.state.midi_map[d1] = self.learning
                self.learning = None
                self.sync_params_ui()
                self.status(self.T("st_cc", n=d1), 4)
                self.dirty()
            k = self.state.midi_map.get(d1)
            if k in self.sliders:
                s, *_ = self.sliders[k]
                s.setValue(int(d2 / 127 * 1000))
        elif t == 0x90 and d2 > 0:
            if d1 == 35:
                self.go()
            elif 36 <= d1 < 36 + NSCENES:
                self.set_scene(d1 - 36)
            elif 41 <= d1 < 41 + NINPUTS:
                self.set_scene(INPUT_BASE + d1 - 41)
            elif 48 <= d1 < 56:
                self.load_slot(d1 - 48)
            elif 60 <= d1 < 76:
                ok = [m for m in self.state.media if not m.get("missing")]
                if d1 - 60 < len(ok):
                    self.set_scene(MEDIA_BASE + ok[d1 - 60]["id"])
            elif 24 <= d1 < 24 + len(self.state.outputs):
                self.select_output(self.state.outputs[d1 - 24])

    def set_auto_update(self, v):
        self.state.auto_update = v
        self.dirty()

    def info_box(self, text):
        box = QMessageBox(self)
        box.setWindowTitle("LumenMesh")
        box.setText(text)
        box.setIcon(QMessageBox.NoIcon)
        box.exec()

    def quit_for_update(self):
        """Chiude tutto per lasciare spazio all'aggiornamento (o al riavvio)."""
        self.close()
        QApplication.instance().quit()

    def set_vsync(self, v):
        self.state.vsync = v
        self.status(self.T("st_vsync"), 6)
        self.dirty()

    # ================================================================ trasporto
    def go(self):
        self.eng.reset_clock()
        self.tr_.arm()
        self.status(self.T("st_arm"), 3)

    def pause(self):
        self.tr_.toggle_pause()

    # ================================================================ loop
    def gl_error(self, e):
        if not self._gl_err_shown:
            self._gl_err_shown = True
            print("Errore GL:", e, file=sys.stderr)
            self.status(f"GL: {e}", 15)

    def used_media(self):
        ids = set()
        for o in self.state.outputs:
            if o.enabled or o is self.state.out:
                for s in (self.state.shapes(o) or [None]):
                    sc = self.state.scene_of(o, s)
                    if sc >= MEDIA_BASE:
                        ids.add(sc - MEDIA_BASE)
        return ids

    def tick(self):
        now_ms = self.eng.tick()
        for m in self.midi.poll():
            self.on_midi(*m)
        self.lib.set_active(self.used_media())
        if self.tr_.tick(self.lib.videos_active()):
            self.status(self.T("st_go"), 3)
        for w in list(self.windows.values()):
            if w.isVisible():
                w.update()
        self.preview.update()
        # etichette (non ad ogni frame)
        self._ui_frame += 1
        e = self.eng
        on = now_ms < e.led_until
        if getattr(self, "_led_on", None) != on:
            self._led_on = on
            setp(self.led, on="true" if on else "false")
        if self._ui_frame % 4 == 0:
            self.bpm_lbl.setText(str(e.bpm) if e.bpm else "--")
            pos = self.tr_.position()
            self.time_lbl.setText(f"{int(pos // 60):02d}:{pos % 60:05.2f}")
            stt = self.tr_.state
            self.go_btn.setText(self.T("arming") if stt == "arm" else self.T("go"))
            setp(self.go_btn, armed="true" if stt == "arm" else "false")
            setp(self.pause_btn, active="true" if stt == "pause" else "false")
        if self._ui_frame % 30 == 0:
            live = sum(1 for o in self.state.outputs if o.enabled)
            self.fps_lbl.setText(f"{e.fps:4.0f} fps · {live}/{len(self.state.outputs)} out")
            if time.time() > self._status_until and self.status_lbl.text():
                self.status_lbl.setText("")

    def status(self, text, secs=5):
        self.status_lbl.setText(text)
        self._status_until = time.time() + secs

    def dirty(self):
        if hasattr(self, "save_timer"):
            self.save_timer.start()

    # ================================================================ tastiera
    def eventFilter(self, obj, e):
        if e.type() == QEvent.KeyPress and self.isActiveWindow():
            fw = QApplication.focusWidget()
            if isinstance(fw, (QLineEdit, QAbstractSpinBox)):
                return False
            if isinstance(fw, QComboBox) and fw.view().isVisible():
                return False
            if self.handle_key(e):
                return True
        return False

    @staticmethod
    def digit(e):
        vk = e.nativeVirtualKey()
        if sys.platform == "win32" and 0x31 <= vk <= 0x39:
            return vk - 0x30
        k = e.key()
        if Qt.Key_1 <= k <= Qt.Key_9:
            return k - Qt.Key_0
        return SHIFT_DIGITS.get(e.text())

    def handle_key(self, e):
        if e.isAutoRepeat():
            return False
        mods = e.modifiers()
        k = e.key()
        d = self.digit(e)
        if d and mods & Qt.ControlModifier:
            if d <= len(self.state.outputs):
                self.select_output(self.state.outputs[d - 1])
            return True
        if d and mods & Qt.AltModifier:
            if d <= NSLOTS:
                self.load_preset(d - 1)
            return True
        if d and mods & Qt.ShiftModifier:
            if d <= NSLOTS:
                self.load_slot(d - 1)
            return True
        if d and 1 <= d <= NSCENES + NINPUTS and not mods & (Qt.ControlModifier | Qt.AltModifier | Qt.ShiftModifier):
            self.set_scene(d - 1 if d <= NSCENES else INPUT_BASE + d - NSCENES - 1)
            return True
        if k == Qt.Key_H:
            self.panel.setVisible(not self.panel.isVisible())
            self.state.panel = self.panel.isVisible()
            self.dirty()
        elif k == Qt.Key_E:
            self.toggle_edit()
        elif k in (Qt.Key_Delete, Qt.Key_Backspace):
            self.del_shape()
        elif k == Qt.Key_Space:
            self.go()
        else:
            return False
        return True

    # ================================================================ drag&drop
    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        paths = [u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()]
        js = [p for p in paths if p.lower().endswith(".json")]
        med = [p for p in paths if Library.kind_of(p)]
        if js:
            self.import_mask_file(js[0])
        if med:
            self.add_files(med)

    def remember_window(self):
        st = self.state
        st.win_mode = "max" if (self.isMaximized() or self.isFullScreen()) else "normal"
        st.win_geom = bytes(self.saveGeometry().toBase64()).decode("ascii")
        st.panel = self.panel.isVisible()

    def restore_window(self):
        """Riapre la finestra com'era: stessa posizione, dimensione e modalità."""
        st = self.state
        self.panel.setVisible(st.panel)
        if st.win_geom:
            try:
                self.restoreGeometry(QByteArray.fromBase64(st.win_geom.encode("ascii")))
            except Exception:
                pass
        # la finestra di controllo non va più a tutto schermo: un vecchio stato "full" diventa ingrandita
        if st.win_mode in ("full", "max") or self.isFullScreen():
            if self.isFullScreen():
                self.showNormal()
            self.showMaximized()
        else:
            self.show()

    def changeEvent(self, e):
        super().changeEvent(e)
        if e.type() == QEvent.WindowStateChange and self.isVisible():
            self.remember_window()
            self.dirty()

    def closeEvent(self, e):
        self.remember_window()
        self.timer.stop()
        for o in list(self.state.outputs):
            self.close_window(o)
        self.eng.audio.stop()
        self.midi.stop()
        self.lib.shutdown()
        self.state.save()
        super().closeEvent(e)


def close_native_splash():
    """Chiude la schermata di avvio dell'exe a file unico (se c'è)."""
    if "_PYI_SPLASH_IPC" not in os.environ:
        return
    try:
        import pyi_splash
        pyi_splash.close()
    except Exception:
        pass


def main():
    state = State()
    first_run = not state.load()
    if first_run:
        state.lang = i18n.system_lang()
    fmt = QSurfaceFormat()
    fmt.setVersion(3, 3)
    fmt.setProfile(QSurfaceFormat.CoreProfile)
    fmt.setSwapInterval(0)
    QSurfaceFormat.setDefaultFormat(fmt)
    QCoreApplication.setAttribute(Qt.AA_ShareOpenGLContexts)
    app = QApplication(sys.argv)
    app.setApplicationName("LumenMesh")
    app.setOrganizationName("CrossRoad LAB")
    app.setApplicationVersion(__version__)
    app.setWindowIcon(QIcon(asset("icon.ico")))
    for f in ("JetBrainsMono-Regular.ttf", "JetBrainsMono-Bold.ttf"):
        QFontDatabase.addApplicationFont(asset(f))
    font = QFont("JetBrains Mono")
    font.setStyleHint(QFont.Monospace)
    font.setPixelSize(12)
    app.setFont(font)
    with open(QSS_PATH, encoding="utf-8") as f:
        app.setStyleSheet(f.read().replace("@ARROW@", asset("arrow.svg").replace("\\", "/")))

    splash = None
    if "--no-splash" not in sys.argv:
        pm = QPixmap(asset("splash.png")).scaled(350, 350, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        splash = QSplashScreen(pm, Qt.WindowStaysOnTopHint)
        splash.show()
        app.processEvents()
        close_native_splash()   # la schermata dell'exe singolo lascia il posto a quella Qt
    if splash is None:
        close_native_splash()
    w = Main(state, first_run)

    def show():
        w.restore_window()
        if splash:
            splash.finish(w)

    QTimer.singleShot(1500 if splash else 0, show)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
