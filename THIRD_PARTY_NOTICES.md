# Third-party notices

LumenMesh is © 2026 CrossRoad LAB and released under the MIT License (see `LICENSE`).
It uses the following third-party components, each under its own license.

## Bundled in this folder

| Component | License | Files |
|---|---|---|
| JetBrains Mono font — Copyright 2020 The JetBrains Mono Project Authors | SIL Open Font License 1.1 | `lumenmesh/assets/JetBrainsMono-*.ttf`, full text in `licenses/OFL-JetBrainsMono.txt` |

## Installed from `requirements.txt` (and included in the Windows/macOS builds)

| Component | License | Website |
|---|---|---|
| Qt for Python (PySide6) / Qt 6 | LGPL-3.0 | https://www.qt.io/qt-for-python |
| moderngl, glcontext | MIT | https://github.com/moderngl/moderngl |
| PyAV | BSD-3-Clause | https://github.com/PyAV-Org/PyAV |
| FFmpeg (bundled inside PyAV) | LGPL-2.1+ | https://ffmpeg.org |
| NumPy | BSD-3-Clause | https://numpy.org |
| python-sounddevice | MIT | https://github.com/spatialaudio/python-sounddevice |
| PortAudio (bundled inside sounddevice) | MIT | https://www.portaudio.com |

Optional, macOS/Linux MIDI only: mido (MIT), python-rtmidi (MIT).

In the builds, PySide6/Qt and FFmpeg stay as separate, replaceable libraries
(PyInstaller "onedir" mode), as the LGPL requires. This file, `LICENSE` and
`licenses/` are copied into every build.
