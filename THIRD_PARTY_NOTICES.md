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
| certifi (CA certificates for update downloads) | MPL-2.0 | https://github.com/certifi/python-certifi |

The Windows installer is made with Inno Setup (https://jrsoftware.org/isinfo.php), whose
license allows free use for creating installers.

Optional, macOS/Linux MIDI only: mido (MIT), python-rtmidi (MIT).

`LICENSE`, this file and `licenses/` are embedded in every build and are part of
the source repository.

Qt (PySide6) and FFmpeg are used under the LGPL. The Windows build is a single
self-extracting `.exe`: the libraries are unpacked as separate files at start-up,
and the complete source of LumenMesh and its build configuration are public, so
anyone can rebuild it against a different version of these libraries
(`LUMEN_ONEDIR=1` produces a folder build where they can be swapped directly).
