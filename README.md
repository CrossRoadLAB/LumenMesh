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
- **Updates itself.** A window tells you when a new version is out; light updates download only the parts that changed.
- **Live control.** BPM detection from the microphone, an LFO, 8 effect presets, 8 layouts and MIDI (CC learn and notes).
- **8 languages:** Italiano, English, Español, Français, Deutsch, Português, 日本語, 中文.

![Three outputs running together](docs/screenshot-outputs-en.png)

<sub>Three outputs captured at the same instant: OUT 1 maps the video onto a shape, OUT 2 plays the same video full frame (same timecode), OUT 3 runs a shader.</sub>

## Download

Ready-made builds are on the [Releases page](../../releases/latest):

| System | File |
|---|---|
| **Windows 10/11 (64-bit)**, recommended | `LumenMesh-Setup-windows-x64.exe`: installer with Start menu entry, uninstaller and automatic updates |
| Windows, no installation | `LumenMesh-portable-windows-x64.exe`: a single file you can run from anywhere, also from a USB stick |
| macOS 11+ Apple Silicon (M1 and newer) | `LumenMesh-macos-apple-silicon.dmg` |
| macOS 11+ Intel | `LumenMesh-macos-intel.dmg` |

Your settings are saved separately (see *Project layout*), so updating or reinstalling never loses outputs, layouts and presets.

- **Windows installer:** installs in your user folder, without administrator rights. Windows SmartScreen may warn about an unknown publisher: click **More info › Run anyway**.
- **Windows portable:** the `.exe` unpacks itself at every start, so it takes a few seconds to open (the logo appears right away).
- **macOS:** open the `.dmg` and drag **LumenMesh** into **Applications**. The app is not notarized by Apple: if macOS blocks it the first time, go to **System Settings › Privacy & Security** and click **Open Anyway**, or run `xattr -dr com.apple.quarantine /Applications/LumenMesh.app` in Terminal.

## Updates

LumenMesh checks for a new version every time it starts. When there is one, a window shows what's new; you can update right away, close it and decide later, or skip that version.

- **Light update:** when only the LumenMesh code changed, the app downloads just the new parts (usually under 1 MB), then asks to restart. If you don't restart, the new version is used the next time you open LumenMesh.
- **Full update:** when the compiled engine changed (Python, Qt or FFmpeg), the app downloads the complete program: the installer runs by itself and reopens LumenMesh, the portable `.exe` is replaced, on macOS the new `.dmg` opens.
- **Check for updates** in the panel looks for a new version at any time; the automatic check can be turned off with the box next to it.
- If a downloaded update doesn't start, LumenMesh goes back to the previous working version by itself.

## Run from source

Requires Python 3.10–3.13.

- **Windows:** double-click `start.bat`. The first run installs the dependencies.
- **macOS:** double-click `start_mac.command`.
- **Any system:** `pip install -r requirements.txt`, then `python run.py`. On macOS/Linux also run `pip install mido python-rtmidi` for MIDI.

Automatic updates work only in the compiled versions; from source, *Check for updates* opens the releases page.

## Build the app yourself

| System | Script | Output |
|---|---|---|
| Windows | `build_exe.bat` (run `start.bat` once first) | `dist\LumenMesh-Setup-windows-x64.exe` (installer, needs [Inno Setup](https://jrsoftware.org/isdl.php)) and `dist\LumenMesh-portable-windows-x64.exe` |
| macOS | `build_mac.command` | `dist/LumenMesh.app` and `dist/LumenMesh.dmg` |

Both scripts use the same PyInstaller configuration, `LumenMesh.spec`; the installer is described in `packaging/LumenMesh.iss`. If macOS says a `.command` file can't be opened, run `chmod +x *.command` once in Terminal.

**Automatic builds:** the [Build workflow](.github/workflows/build.yml) builds the installer, the portable `.exe` and both `.dmg` on every push to `main` (download them from the run's *Artifacts*). Pushing a version tag publishes a release with all the files, plus `LumenMesh-app.zip` and `update.json` for the automatic updates:

```bash
git tag v1.2.0
git push origin v1.2.0
```

**How updates are built:** only the launcher (`run.py`) is compiled into the engine; the LumenMesh code ships as a normal folder that light updates can replace. `packaging/build_info.py` gives every build a *runtime id* computed from `requirements.txt`, `run.py`, `LumenMesh.spec` and `packaging/runtime.txt`: releases with the same id update lightly, a different id means a full update. Change the number in `packaging/runtime.txt` to force a full update.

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
  updater.py, update_ui.py  automatic updates
  locales/          translations (one JSON per language)
run.py              launcher (picks the newest installed update)
LumenMesh.spec      PyInstaller build configuration
packaging/          Windows installer, icons, build info, release script
.github/workflows/  automatic Windows and macOS builds
```

Settings are stored in `%APPDATA%\LumenMesh` (Windows) and `~/Library/Application Support/LumenMesh` (macOS).

## License

© 2026 CrossRoad LAB. Released under the [MIT License](LICENSE).
Third-party fonts and libraries keep their own licenses; see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
