# Changelog

All notable changes to LumenMesh. Each release section is used as the text of the GitHub release.

## [1.1.0] - 2026-12-28

### 🇬🇧 English

**New: video inputs IN 1, IN 2, IN 3**
- Three input channels, each holding one of your clips. Put any input on a whole output or inside single shapes, and mix them freely: three different clips on three projectors, or all three on the same output in different shapes.
- Change the clip of an input and it changes everywhere that input is used, without touching outputs or mapping. All clips stay in time with **GO SYNC**.
- Pick a clip from the library or with the **+** button next to each input. An empty input shows black.
- Keys **6–8** and MIDI notes **41–43** put IN 1–3 on the selected output; the shape menu lists the inputs too.
- Exported masks keep the inputs assigned to shapes, so a mapping can be reused with different clips.

### 🇮🇹 Italiano

**Novità: ingressi video IN 1, IN 2, IN 3**
- Tre canali di ingresso, ognuno con una delle tue clip. Metti un ingresso su un'uscita intera o dentro singole forme e combinali come vuoi: tre clip diverse su tre proiettori, oppure tutte e tre sulla stessa uscita in forme diverse.
- Cambi la clip di un ingresso e cambia ovunque quell'ingresso è usato, senza toccare uscite o mapping. Tutte le clip restano a tempo con **GO SYNC**.
- La clip si sceglie dalla libreria o con il pulsante **+** accanto a ogni ingresso. Un ingresso vuoto mostra nero.
- I tasti **6–8** e le note MIDI **41–43** mettono IN 1–3 sull'uscita selezionata; anche il menu della forma elenca gli ingressi.
- Le maschere esportate conservano gli ingressi assegnati alle forme, così un mapping si riusa con clip diverse.

## [1.0.2] - 2026-12-14

### 🇬🇧 English

**Fixes**
- **Output windows after F / Esc:** leaving fullscreen with F or Esc left the output borderless, stuck in the top-left corner and on top of the control window. Now it comes back as a normal window with its title bar, centered on the same screen, and can be moved and resized. Every switch between fullscreen and window opens a fresh, correctly configured window.
- The status messages now mention both Esc and F.

### 🇮🇹 Italiano

**Correzioni**
- **Finestre di uscita dopo F / Esc:** uscendo dal tutto schermo con F o Esc, l'uscita restava senza bordi, bloccata nell'angolo in alto a sinistra e sopra la finestra di controllo. Ora torna una finestra normale con la barra del titolo, centrata sullo stesso monitor, e si può spostare e ridimensionare. A ogni passaggio tra tutto schermo e finestra viene aperta una finestra nuova, configurata correttamente.
- I messaggi di stato ora indicano sia Esc sia F.

## [1.0.1] - 2026-12-14

### 🇬🇧 English

**Downloads are now a single file**
- **Windows:** one `LumenMesh-windows-x64.exe` with everything inside, nothing to unzip or install. A logo appears right away while it starts.
- **macOS:** one `.dmg` for Apple Silicon and one for Intel. Open it and drag LumenMesh into Applications.
- Settings are stored outside the app, so you can replace the file with a newer version without losing outputs, layouts and presets.

**Fixes**
- **F key:** it now works only inside an output window, where it switches that output between fullscreen and window on the screen it is on. It no longer puts the control window in fullscreen.
- If the control window had been closed in fullscreen with an older build, it now reopens maximized.

**Under the hood**
- Releases are built automatically on GitHub for Windows, macOS Apple Silicon and macOS Intel, and these notes come from `CHANGELOG.md`.
- `build_exe.bat` (Windows) and `build_mac.command` (macOS) produce the same single files locally. Set `LUMEN_ONEDIR=1` for a folder build when debugging.

### 🇮🇹 Italiano

**Ora si scarica un solo file**
- **Windows:** un unico `LumenMesh-windows-x64.exe` con tutto dentro, niente da estrarre o installare. All'avvio compare subito il logo.
- **macOS:** un `.dmg` per Apple Silicon e uno per Intel. Aprilo e trascina LumenMesh in Applicazioni.
- Le impostazioni sono salvate fuori dall'app: puoi sostituire il file con una versione nuova senza perdere uscite, layout e preset.

**Correzioni**
- **Tasto F:** ora funziona solo dentro una finestra di uscita, dove porta quell'uscita da finestra a tutto schermo e viceversa, sul monitor dove si trova. Non manda più a tutto schermo la finestra di controllo.
- Se con una versione precedente la finestra di controllo era stata chiusa a tutto schermo, ora si riapre ingrandita.

**Dietro le quinte**
- Le release vengono compilate automaticamente su GitHub per Windows, macOS Apple Silicon e macOS Intel, e queste note vengono da `CHANGELOG.md`.
- `build_exe.bat` (Windows) e `build_mac.command` (macOS) creano gli stessi file unici in locale. Imposta `LUMEN_ONEDIR=1` per una build a cartella quando fai debug.

## [1.0.0] - 2026-12-14

### 🇬🇧 English

First Python release of LumenMesh, rebuilt from the Electron version.

- Up to 6 independent video outputs (for example 3 projectors), each on its own screen and switched on only when needed.
- Frame-accurate sync: one master clock, pre-roll and simultaneous start with **GO SYNC**.
- Projection mapping with rectangles, triangles and ellipses, free corners, snapping and merging corners, 8 layouts.
- Five audio-reactive GLSL scenes, photos and videos, microphone BPM, LFO, 8 presets, MIDI.
- 8 languages, minimal monospace interface, window position and size remembered.
- Masks compatible with the Electron version.

### 🇮🇹 Italiano

Prima versione Python di LumenMesh, ricostruita dalla versione Electron.

- Fino a 6 uscite video indipendenti (per esempio 3 proiettori), ognuna sul suo schermo e accesa solo quando serve.
- Sincronizzazione al frame: un unico orologio master, pre-roll e partenza simultanea con **GO SYNC**.
- Projection mapping con rettangoli, triangoli ed ellissi, angoli liberi, aggancio e unione degli angoli, 8 layout.
- Cinque scene GLSL audio-reattive, foto e video, BPM dal microfono, LFO, 8 preset, MIDI.
- 8 lingue, interfaccia minimal monospace, posizione e dimensione della finestra ricordate.
- Maschere compatibili con la versione Electron.
