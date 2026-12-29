"""Finestra "È disponibile una nuova versione" e controllo degli aggiornamenti."""
from __future__ import annotations

import webbrowser

from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtWidgets import (QDialog, QHBoxLayout, QLabel, QProgressBar,
                               QPushButton, QTextBrowser, QVBoxLayout)

from . import __version__, updater


class _Bridge(QObject):
    """Riporta i risultati dei thread nel thread dell'interfaccia."""
    done = Signal(object)
    error = Signal(object)
    progress = Signal(int, int)


def _mb(n):
    return f"{n / 1_048_576:.1f} MB" if n >= 1_048_576 else f"{max(1, n // 1024)} KB"


class UpdateDialog(QDialog):
    def __init__(self, main, plan: updater.Plan):
        super().__init__(main)
        self.main = main
        self.plan = plan
        self.job = None
        T = main.T
        self.T = T
        self.setObjectName("upd")
        self.setWindowTitle("LumenMesh")
        self.setMinimumWidth(520)
        self.setModal(False)

        v = QVBoxLayout(self)
        v.setContentsMargins(20, 18, 20, 18)
        v.setSpacing(10)
        title = QLabel(T("upTitle", v=plan.version))
        title.setObjectName("updtitle")
        cur = QLabel(T("upCurrent", v=__version__))
        cur.setObjectName("hint")
        v.addWidget(title)
        v.addWidget(cur)

        notes = QTextBrowser()
        notes.setObjectName("updnotes")
        notes.setOpenExternalLinks(True)
        notes.setMarkdown(plan.notes(main.state.lang) or "")
        notes.setMinimumHeight(200)
        v.addWidget(notes, 1)

        self.info = QLabel(self._info_text())
        self.info.setObjectName("hint")
        self.info.setWordWrap(True)
        v.addWidget(self.info)

        self.bar = QProgressBar()
        self.bar.setTextVisible(False)
        self.bar.setFixedHeight(6)
        self.bar.hide()
        v.addWidget(self.bar)

        row = QHBoxLayout()
        self.skip = QPushButton(T("upSkip"))
        self.skip.setObjectName("mini2")
        self.skip.clicked.connect(self._skip)
        self.later = QPushButton(T("upLater"))
        self.later.clicked.connect(self._later)
        self.go = QPushButton(T("upNow") if plan.asset else T("upOpenPage"))
        self.go.setObjectName("go")
        self.go.setDefault(True)
        self.go.clicked.connect(self._go)
        row.addWidget(self.skip)
        row.addStretch(1)
        row.addWidget(self.later)
        row.addWidget(self.go)
        v.addLayout(row)

        self.br = _Bridge()
        self.br.done.connect(self._done)
        self.br.error.connect(self._error)
        self.br.progress.connect(self._progress)

    def _info_text(self):
        p, T = self.plan, self.T
        size = _mb(p.size) if p.size else ""
        if not p.asset:
            return T("upManual")
        if p.light:
            return T("upLight", size=size)
        return {"installed": T("upFullInst", size=size), "portable": T("upFullPort", size=size),
                "macos": T("upFullMac", size=size)}.get(p.kind, T("upManual"))

    # -- pulsanti
    def _skip(self):
        self.main.state.skip_version = self.plan.version
        self.main.dirty()
        self.reject()

    def _later(self):
        if self.job is not None:                 # durante il download: annulla
            self.job.cancel.set()
            return
        self.reject()

    def _go(self):
        p = self.plan
        if not p.asset:
            if p.page:
                webbrowser.open(p.page)
            self.accept()
            return
        self.go.setEnabled(False)
        self.skip.setEnabled(False)
        self.later.setText(self.T("upCancel"))
        self.bar.show()
        self.bar.setRange(0, 0)
        self.info.setText(self.T("upDownloading", p=""))
        lang = self.main.state.lang
        prog = lambda d, t: self.br.progress.emit(d, t)
        if p.light:
            fn = lambda cancel: ("light", updater.apply_light(p, prog, cancel))
        else:
            fn = lambda cancel: ("full", updater.apply_full(p, lang, prog, cancel))
        self.job = updater.Job(fn, self.br.done.emit, self.br.error.emit)

    # -- risultati
    def _progress(self, done, total):
        if total:
            self.bar.setRange(0, 1000)
            self.bar.setValue(int(done / total * 1000))
            self.info.setText(self.T("upDownloading", p=f"{_mb(done)} / {_mb(total)}"))

    def _done(self, res):
        self.job = None
        kind, what = res
        self.bar.setRange(0, 1)
        self.bar.setValue(1)
        self.later.setText(self.T("upLater"))
        if kind == "light":
            self.info.setText(self.T("upReady"))
            self.go.setText(self.T("upRestart"))
            self.go.setEnabled(True)
            self.go.clicked.disconnect()
            self.go.clicked.connect(self._restart)
        elif what == "quit":
            self.info.setText(self.T("upClosing"))
            QTimer.singleShot(600, self.main.quit_for_update)
        else:                                    # macOS: .dmg aperto
            self.info.setText(self.T("upMacOpened"))
            self.later.setText("OK")

    def _error(self, e):
        self.job = None
        self.bar.hide()
        self.later.setText(self.T("upLater"))
        if isinstance(e, InterruptedError):
            self.info.setText(self._info_text())
        else:
            self.info.setText(self.T("upError", e=str(e) or e.__class__.__name__))
        self.go.setEnabled(True)
        self.skip.setEnabled(True)

    def _restart(self):
        updater.restart()
        self.main.quit_for_update()


class UpdateChecker:
    """Controllo all'avvio (silenzioso) e dal pulsante "Cerca aggiornamenti"."""

    def __init__(self, main):
        self.main = main
        self.br = _Bridge()
        self.br.done.connect(self._done)
        self.br.error.connect(self._error)
        self.manual = False
        self.busy = False
        self.dialog = None

    def check(self, manual=False):
        m = self.main
        if not updater.available():
            if manual:
                m.info_box(m.T("upNotAvail"))
            return
        if self.busy:
            return
        self.busy, self.manual = True, manual
        if manual:
            m.status(m.T("upChecking"), 10)
        updater.Job(lambda c: updater.fetch_manifest(), self.br.done.emit, self.br.error.emit)

    def _done(self, manifest):
        self.busy = False
        m = self.main
        if not updater.newer(manifest):
            if self.manual:
                m.status("", 0)
                m.info_box(m.T("upLatest", v=__version__))
            return
        if not self.manual and manifest.get("version") == m.state.skip_version:
            return
        if self.dialog is not None and self.dialog.isVisible():
            self.dialog.raise_()
            return
        self.dialog = UpdateDialog(m, updater.Plan(manifest))
        self.dialog.show()
        self.dialog.raise_()
        self.dialog.activateWindow()

    def _error(self, e):
        self.busy = False
        if self.manual:
            self.main.status("", 0)
            self.main.info_box(self.main.T("upCheckErr", e=str(e) or e.__class__.__name__))
