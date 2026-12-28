<p align="center">
  <img src="lumenmesh/assets/logo.png" width="72" alt="LumenMesh logo">
</p>

<h1 align="center">LumenMesh</h1>

<p align="center">
  Live visuals and projection mapping for several projectors at once, perfectly in sync.<br>
  <sub>by CrossRoad LAB · Windows & macOS · MIT License</sub>
</p>

<p align="center">
  <b>English</b> · <a href="README.it.md">Italiano</a>
</p>

![LumenMesh control window](docs/screenshot-control-en.png)

## What it does

- **Multiple video outputs.** Up to 6 outputs (for example 3 projectors), each on its own screen and with its own content. An output window exists only while its output is switched **ON**.
- **Frame-accurate sync.** One master clock drives every output. The same file on several outputs always shows the same frame; different files start together and stay locked to the clock.
- **Projection mapping.** Rectangles, triangles and ellipses with free corners. Nearby corners snap and merge, so mapped surfaces have no black seams. Each shape can show its own scene and can stretch the visual to fit.
- **Three video inputs.** IN 1, IN 2 and IN 3 each hold one of your clips and can go on any output or inside any shape. Swap the clip of an input and it changes everywhere, still in sync.
- **Built-in visuals.** Five audio-reactive GLSL scenes (Plasma, Tunnel, Rings, Kaleidoscope, Flow) plus your own photos and videos.
- **Live control.** BPM detection from the microphone, an LFO, 8 effect presets, 8 layouts and MIDI (CC learn and notes).
- **8 languages:** Italiano, English, Español, Français, Deutsch, Português, 日本語, 中文.

![Three outputs running together](docs/screenshot-outputs-en.png)

<sub>Three outputs captured at the same instant: OUT 1 maps the video onto a shape, OUT 2 plays the same video full frame (same timecode), OUT 3 runs a shader.</sub>

## Download

Ready-made builds are on the [Releases page](../../releases/latest):

| System | File |
|---|---|
| Windows 10/11 (64-bit) | `LumenMesh-windows-x64.exe`: a single file, nothing to install |
| macOS 11+ Apple Silicon (M1–M4) | `LumenMesh-macos-apple-silicon.dmg` |
| macOS 11+ Intel | `LumenMesh-macos-intel.dmg` |

Everything the app needs is inside that one file. Your settings are saved separately (see *Project layout*), so you can replace the file with a newer version without losing them.

- **Windows:** the `.exe` unpacks itself at every start, so it takes a few seconds to open (the logo appears right away). Windows SmartScreen may warn about an unknown publisher: click **More info › Run anyway**.
- **macOS:** open the `.dmg` and drag **LumenMesh** into **Applications**. The app is not notarized by Apple: if macOS blocks it the first time, go to **System Settings › Privacy & Security** and click **Open Anyway**, or run `xattr -dr com.apple.quarantine /Applications/LumenMesh.app` in Terminal.

## Run from source

Requires Python 3.10–3.13.

- **Windows:** double-click `start.bat`. The first run installs the dependencies.
- **macOS:** double-click `start_mac.command`.
- **Any system:** `pip install -r requirements.txt`, then `python run.py`. On macOS/Linux also run `pip install mido python-rtmidi` for MIDI.

## Build the app yourself

| System | Script | Output |
|---|---|---|
| Windows | `build_exe.bat` (run `start.bat` once first) | `dist\LumenMesh.exe` (single file) |
| macOS | `build_mac.command` | `dist/LumenMesh.app` and `dist/LumenMesh.dmg` |

Both scripts use the same PyInstaller configuration, `LumenMesh.spec`. Set `LUMEN_ONEDIR=1` before building to get a folder instead of a single file (faster start, handy for debugging). If macOS says a `.command` file can't be opened, run `chmod +x *.command` once in Terminal.

**Automatic builds:** the [Build workflow](.github/workflows/build.yml) builds Windows and macOS (Apple Silicon and Intel) on every push to `main`. The files can be downloaded from the run's *Artifacts* (GitHub wraps each one in a zip there). Pushing a version tag publishes a release with the `.exe` and the two `.dmg` files attached directly:

```bash
git tag v1.1.0
git push origin v1.1.0
```

## Using it

### Outputs

The cards above the preview are the outputs. In each card:

1. Choose the **screen** of the projector. *Window* opens a normal window, handy for testing.
2. Switch it **ON**: the output opens fullscreen on that screen, borderless and without a cursor. Press **Esc** or **F** on the output to bring it back to a window, and **F** again to make it fullscreen.
3. **Click the card** to edit that output. The preview, scene, shapes and mask in the panel always refer to the selected output.

Each output has its own scene, media fit and shapes. Effects (speed, color, LFO, audio) are shared by all outputs.

### Video inputs

The **Video inputs** section has three channels, **IN 1–3**. Assign a clip to each one from the menu, or with **+** to load a new file. Then use the inputs as sources:

- **On a whole output:** select the output and press the **IN 1–3** buttons next to the scenes (or keys 6–8).
- **Inside a shape:** select the shape and choose the input in *Shape scene*.

The same input can be on several outputs and shapes at once and always shows the same frame there. Change its clip and every place that uses it follows. All inputs start together with GO SYNC.

### Sync

Press **▶ GO SYNC** (or Space, or MIDI note 35). Every video moves to its first frame (pre-roll), then all outputs restart at the same instant, shader scenes included. If a decoder falls behind, it jumps ahead to the clock instead of drifting.

**VSync** is off by default, so several fullscreen windows don't slow each other down. If you see tearing on a projector, turn it on in the panel and switch the outputs off and on again.

### Shortcuts

| Key | Action |
|---|---|
| H | Show or hide the panel |
| F *(in an output window)* | Switch that output between fullscreen and window, on the screen it is on |
| 1–5 | Scene of the selected output |
| 6–8 | Video input IN 1–3 on the selected output |
| Shift+1…8 | Layout (recalls the shapes of every output at once) |
| Alt+1…8 | Effect preset |
| Ctrl+1…6 | Select an output (⌘ on macOS) |
| E / Delete | Edit shapes / delete the selected shape |
| Space | GO SYNC |

In the editor, drag a shape or its corners. Mouse wheel scales, Shift+wheel rotates, and holding Alt while dragging disables snapping.

**MIDI:** click a slider's name, then move a knob to assign it (CC learn). Notes: 35 GO · 36–40 scenes · 41–43 inputs · 48–55 layouts · 60+ media · 24+ select output.

### Masks

The **Export** button saves the selected output's shapes as `.json`; **Export as PNG** saves a black-and-white matte at the projector's resolution. Masks exported by the earlier Electron version can be imported.

## Languages

The language follows the system on first launch and can be changed from the menu at the top of the panel. To add a language, copy `lumenmesh/locales/en.json` to `<code>.json` (for example `ru.json`) and translate the values, keeping the `{placeholders}` unchanged. It appears in the menu automatically.

## Project layout

```
lumenmesh/          application package
  app.py            main window
  widgets.py        output windows, preview, shape editor
  render.py         OpenGL renderer (moderngl) and GLSL scenes
  media.py          master clock and synced video decoders (PyAV)
  engine.py         per-frame state: audio, BPM, LFO
  audio.py, midi.py inputs
  model.py          settings, shapes, mask import/export
  locales/          translations (one JSON per language)
LumenMesh.spec      PyInstaller build configuration
.github/workflows/  automatic Windows and macOS builds
```

Settings are stored in `%APPDATA%\LumenMesh` (Windows) and `~/Library/Application Support/LumenMesh` (macOS).

## License

© 2026 CrossRoad LAB. Released under the [MIT License](LICENSE).
Third-party fonts and libraries keep their own licenses; see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
