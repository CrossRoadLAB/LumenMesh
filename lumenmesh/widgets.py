"""Widget Qt: anteprima GL, editor delle forme, finestre di uscita, card uscite."""
from __future__ import annotations

import math

import moderngl
from PySide6.QtCore import QEvent, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import (QColor, QCursor, QGuiApplication, QPainter, QPainterPath, QPen, QPolygonF,
                           QSurfaceFormat)
from PySide6.QtOpenGL import QOpenGLWindow
from PySide6.QtOpenGLWidgets import QOpenGLWidget
from PySide6.QtWidgets import (QComboBox, QFrame, QHBoxLayout, QLabel, QPushButton,
                               QSizePolicy, QVBoxLayout, QWidget)

from .model import centroid, clone, outline
from .render import Renderer

COOL = QColor("#5ff0d2")
HOT = QColor("#ff5c93")
DIM = QColor(255, 255, 255, 115)


def setp(w, **props):
    for k, v in props.items():
        w.setProperty(k, v)
    w.style().unpolish(w)
    w.style().polish(w)


class ClickLabel(QLabel):
    clicked = Signal()

    def mousePressEvent(self, e):
        self.clicked.emit()


# ------------------------------------------------------------------ GL
class _GLMixin:
    def _init_gl(self):
        self.ctx = moderngl.create_context()
        self.rnd = Renderer(self.ctx)

    def _paint(self, out):
        if self.rnd is None or out is None:
            return
        dpr = self.devicePixelRatio() if callable(getattr(self, "devicePixelRatio", None)) else 1.0
        w, h = max(1, int(self.width() * dpr)), max(1, int(self.height() * dpr))
        fbo = self.ctx.detect_framebuffer(self.defaultFramebufferObject())
        a = self.app
        try:
            self.rnd.render(a.state, out, a.eng, a.lib, fbo, w, h)
        except Exception as e:  # non bloccare lo show per un frame
            a.gl_error(e)


class PreviewGL(QOpenGLWidget, _GLMixin):
    def __init__(self, app, parent=None):
        super().__init__(parent)
        self.app = app
        self.rnd = None
        self.overlay = StageOverlay(app, self)

    def initializeGL(self):
        self._init_gl()

    def paintGL(self):
        self._paint(self.app.state.out)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.overlay.setGeometry(self.rect())


class OutputWindow(QOpenGLWindow, _GLMixin):
    closed_by_user = Signal(object)
    key = Signal(object)

    def __init__(self, app, out):
        super().__init__(QOpenGLWindow.NoPartialUpdate)
        self.app = app
        self.out = out
        self.rnd = None
        self._app_close = False
        self._full = False
        fmt = QSurfaceFormat.defaultFormat()
        fmt.setSwapInterval(1 if app.state.vsync else 0)
        self.setFormat(fmt)
        self.setIcon(app.windowIcon())
        self.setTitle(f"LumenMesh – {out.name}")
        self.resize(960, 540)

    def initializeGL(self):
        self._init_gl()

    def paintGL(self):
        self._paint(self.out)

    def place(self, screen, home=None):
        """Chiamata una sola volta, prima di mostrare la finestra.
        screen=None → finestra normale (centrata su `home`); altrimenti tutto schermo su quel monitor.
        Per cambiare modalità l'app crea una finestra nuova: su Windows cambiare i flag di una
        finestra già mostrata (tutto schermo ↔ finestra) lascia cornice e posizione sbagliate."""
        self.setTitle(f"LumenMesh – {self.out.name}")
        if screen is None:
            self.setFlags(Qt.Window)
            self._full = False
            ref = home or QGuiApplication.primaryScreen()
            area = ref.availableGeometry()
            w, h = min(960, area.width() - 80), min(540, area.height() - 80)
            self.setScreen(ref)
            self.setGeometry(area.x() + (area.width() - w) // 2, area.y() + (area.height() - h) // 2, w, h)
            self.unsetCursor()
            self.showNormal()
            self.requestActivate()
            return
        self.setFlags(Qt.Window | Qt.FramelessWindowHint)
        self.setScreen(screen)
        self.setGeometry(screen.geometry())
        self.showFullScreen()
        self.setCursor(QCursor(Qt.BlankCursor))
        self._full = True

    def close_from_app(self):
        self._app_close = True
        self.close()

    def keyPressEvent(self, e):
        plain = not (e.modifiers() & (Qt.ControlModifier | Qt.AltModifier | Qt.MetaModifier))
        if e.key() == Qt.Key_F and plain and not e.isAutoRepeat():
            self.app.output_toggle_full(self.out)      # F: solo nelle finestre di uscita
        elif e.key() == Qt.Key_Escape and self._full:
            self.app.output_windowed(self.out)
        else:
            self.key.emit(e)

    def event(self, e):
        if e.type() == QEvent.Close and not self._app_close:
            self.closed_by_user.emit(self.out)
        return super().event(e)


# ------------------------------------------------------------------ editor
class StageOverlay(QWidget):
    changed = Signal()
    selection = Signal()

    HANDLE = 7
    PICK = 13
    SNAP = 15

    def __init__(self, app, parent):
        super().__init__(parent)
        self.app = app
        self.sel = -1
        self.drag = None
        self.snap_pt = None
        self.setFocusPolicy(Qt.NoFocus)

    # -- coordinate
    def px(self, q):
        return QPointF(q[0] * self.width(), q[1] * self.height())

    def nz(self, x, y):
        return [x / max(1, self.width()), y / max(1, self.height())]

    def shapes(self):
        return self.app.state.shapes()

    def path_of(self, s):
        pp = QPainterPath()
        pp.addPolygon(QPolygonF([self.px(q) for q in outline(s, 64)]))
        pp.closeSubpath()
        return pp

    # -- disegno
    def paintEvent(self, e):
        if not self.app.state.edit:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        shapes = self.shapes()
        for i, s in enumerate(shapes):
            p.setPen(QPen(COOL if i == self.sel else DIM, 2))
            p.drawPath(self.path_of(s))
            if i == self.sel and s["type"] == "ell":
                p.setPen(QPen(COOL, 1, Qt.DashLine))
                p.drawPolygon(QPolygonF([self.px(q) for q in s["pts"]]))
        if 0 <= self.sel < len(shapes):
            p.setPen(Qt.NoPen)
            p.setBrush(COOL)
            k = self.HANDLE
            for q in shapes[self.sel]["pts"]:
                c = self.px(q)
                p.drawRect(QRectF(c.x() - k, c.y() - k, 2 * k, 2 * k))
        if self.snap_pt is not None:
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(HOT, 3))
            p.drawEllipse(self.px(self.snap_pt), 15, 15)
        p.end()

    # -- snap
    def _snap_target(self, x, y, skip=()):
        best, bd = None, self.SNAP
        for k, t in enumerate(self.shapes()):
            if k == self.sel:
                continue
            for j, q in enumerate(t["pts"]):
                if (k, j) in skip:
                    continue
                c = self.px(q)
                d = math.hypot(c.x() - x, c.y() - y)
                if d < bd:
                    bd, best = d, q
        return best

    def _snap_on(self, e):
        return self.app.state.snap and not (e.modifiers() & Qt.AltModifier)

    # -- mouse
    def mousePressEvent(self, e):
        if not self.app.state.edit or e.button() != Qt.LeftButton:
            return
        pos = e.position()
        shapes = self.shapes()
        self.drag = None
        if 0 <= self.sel < len(shapes):
            for i, q in enumerate(shapes[self.sel]["pts"]):
                c = self.px(q)
                if math.hypot(c.x() - pos.x(), c.y() - pos.y()) < self.PICK:
                    mates = []
                    if self._snap_on(e):
                        for k, t in enumerate(shapes):
                            if k != self.sel:
                                for j, r in enumerate(t["pts"]):
                                    if abs(r[0] - q[0]) < 1e-4 and abs(r[1] - q[1]) < 1e-4:
                                        mates.append((k, j))
                    self.drag = {"m": "v", "i": i, "mates": mates}
                    return
        self.sel = -1
        for i in range(len(shapes) - 1, -1, -1):
            if self.path_of(shapes[i]).contains(pos):
                self.sel = i
                self.drag = {"m": "move", "x": pos.x(), "y": pos.y(), "orig": clone(shapes[i]["pts"])}
                break
        self.selection.emit()
        self.update()

    def mouseMoveEvent(self, e):
        shapes = self.shapes()
        if not self.drag or not (0 <= self.sel < len(shapes)):
            return
        pos = e.position()
        s = shapes[self.sel]
        self.snap_pt = None
        sn = self._snap_on(e)
        if self.drag["m"] == "v":
            q = self.nz(pos.x(), pos.y())
            if sn:
                t = self._snap_target(pos.x(), pos.y(), set(self.drag["mates"]))
                if t is not None:
                    q = list(t)
                    self.snap_pt = q
            s["pts"][self.drag["i"]] = list(q)
            for k, j in self.drag["mates"]:
                shapes[k]["pts"][j] = list(q)
        else:
            dx, dy = pos.x() - self.drag["x"], pos.y() - self.drag["y"]
            ax = ay = 0.0
            if sn:
                bd = self.SNAP
                for q in self.drag["orig"]:
                    c = self.px(q)
                    t = self._snap_target(c.x() + dx, c.y() + dy)
                    if t is not None:
                        tc = self.px(t)
                        d = math.hypot(tc.x() - c.x() - dx, tc.y() - c.y() - dy)
                        if d < bd:
                            bd = d
                            ax, ay = tc.x() - c.x() - dx, tc.y() - c.y() - dy
                            self.snap_pt = list(t)
            W, H = max(1, self.width()), max(1, self.height())
            s["pts"] = [[q[0] + (dx + ax) / W, q[1] + (dy + ay) / H] for q in self.drag["orig"]]
            if self.snap_pt is not None:   # aggancio esatto (vertici identici → si uniscono)
                best = min(range(len(s["pts"])), key=lambda k: math.hypot(
                    s["pts"][k][0] - self.snap_pt[0], s["pts"][k][1] - self.snap_pt[1]))
                s["pts"][best] = list(self.snap_pt)
        self.update()

    def mouseReleaseEvent(self, e):
        if self.drag:
            self.changed.emit()
        self.drag = None
        self.snap_pt = None
        self.update()

    def wheelEvent(self, e):
        shapes = self.shapes()
        if not self.app.state.edit or not (0 <= self.sel < len(shapes)):
            return
        s = shapes[self.sel]
        W, H = max(1, self.width()), max(1, self.height())
        P = [(q[0] * W, q[1] * H) for q in s["pts"]]
        cx, cy = centroid(P)
        d = e.angleDelta().y() or e.angleDelta().x()
        k = 1 if d > 0 else -1
        if e.modifiers() & Qt.ShiftModifier:
            a = k * 0.05
            c, n = math.cos(a), math.sin(a)
            P = [(cx + (x - cx) * c - (y - cy) * n, cy + (x - cx) * n + (y - cy) * c) for x, y in P]
        else:
            f = 1.05 ** k
            P = [(cx + (x - cx) * f, cy + (y - cy) * f) for x, y in P]
        s["pts"] = [[x / W, y / H] for x, y in P]
        self.changed.emit()
        self.update()
        e.accept()


class StageHost(QWidget):
    """Contiene l'anteprima mantenendo le proporzioni dell'uscita selezionata."""

    def __init__(self, gl: PreviewGL):
        super().__init__()
        self.gl = gl
        gl.setParent(self)
        self.aspect = 16 / 9
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setMinimumSize(320, 180)

    def set_aspect(self, a):
        self.aspect = a or 16 / 9
        self._fit()

    def resizeEvent(self, e):
        self._fit()

    def _fit(self):
        W, H = self.width(), self.height()
        w = min(W, int(H * self.aspect))
        h = int(w / self.aspect)
        self.gl.setGeometry((W - w) // 2, (H - h) // 2, w, h)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setPen(QPen(QColor("#262a3a"), 1))
        g = self.gl.geometry().adjusted(-1, -1, 0, 0)
        p.drawRect(g)
        p.end()


# ------------------------------------------------------------------ card uscita
class OutputCard(QFrame):
    select = Signal(object)
    toggle = Signal(object, bool)
    screen = Signal(object, str)
    remove = Signal(object)

    def __init__(self, out):
        super().__init__()
        self.out = out
        self.setObjectName("card")
        self.setCursor(Qt.PointingHandCursor)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(10, 8, 10, 10)
        lay.setSpacing(6)
        top = QHBoxLayout()
        top.setSpacing(6)
        self.dot = QLabel("●")
        self.dot.setObjectName("dot")
        self.name = QLabel(out.name)
        self.name.setObjectName("cardname")
        self.res = QLabel("")
        self.res.setObjectName("dimsmall")
        self.x = QPushButton("×")
        self.x.setObjectName("mini")
        self.x.setFixedSize(20, 20)
        self.x.clicked.connect(lambda: self.remove.emit(self.out))
        top.addWidget(self.dot)
        top.addWidget(self.name)
        top.addStretch(1)
        top.addWidget(self.res)
        top.addWidget(self.x)
        lay.addLayout(top)
        row = QHBoxLayout()
        row.setSpacing(6)
        self.combo = QComboBox()
        self.combo.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.combo.setMinimumContentsLength(14)
        self.combo.activated.connect(lambda _i: self.screen.emit(self.out, self.combo.currentData() or ""))
        self.on = QPushButton("OFF")
        self.on.setCheckable(True)
        self.on.setObjectName("onbtn")
        self.on.setFixedWidth(52)
        self.on.toggled.connect(lambda v: self.toggle.emit(self.out, v))
        row.addWidget(self.combo, 1)
        row.addWidget(self.on)
        lay.addLayout(row)

    def mousePressEvent(self, e):
        self.select.emit(self.out)

    def fill_screens(self, items, windowed_label):
        self.combo.blockSignals(True)
        self.combo.clear()
        self.combo.addItem(windowed_label, "")
        for label, key in items:
            self.combo.addItem(label, key)
        i = self.combo.findData(self.out.screen)
        self.combo.setCurrentIndex(max(0, i))
        self.combo.blockSignals(False)

    def refresh(self, selected, live, res_text):
        self.name.setText(self.out.name)
        self.res.setText(res_text)
        self.on.blockSignals(True)
        self.on.setChecked(live)
        self.on.setText("ON" if live else "OFF")
        self.on.blockSignals(False)
        setp(self, sel="true" if selected else "false")
        setp(self.dot, live="true" if live else "false")
        setp(self.on, active="true" if live else "false")
