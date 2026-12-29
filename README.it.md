<p align="center">
  <img src="lumenmesh/assets/logo.png" width="72" alt="Logo LumenMesh">
</p>

<h1 align="center">LumenMesh</h1>

<p align="center">
  Visual live e projection mapping su più proiettori insieme, perfettamente sincronizzati.<br>
  <sub>di CrossRoad LAB · Windows e macOS · Licenza MIT</sub>
</p>

<p align="center">
  <a href="README.md">English</a> · <b>Italiano</b>
</p>

![Finestra di controllo di LumenMesh](docs/screenshot-control-it.png)

## Cosa fa

- **Più uscite video.** Fino a 6 uscite (per esempio 3 proiettori), ognuna sul proprio schermo e con contenuti propri. La finestra di un'uscita esiste solo quando l'uscita è accesa (**ON**).
- **Sincronizzazione al frame.** Un unico orologio master pilota tutte le uscite. Lo stesso file su più uscite mostra sempre lo stesso frame; file diversi partono insieme e restano agganciati all'orologio.
- **Projection mapping.** Rettangoli, triangoli ed ellissi con angoli liberi. Gli angoli vicini si agganciano e si uniscono, così tra le superfici mappate non restano righe nere. Ogni forma può avere la sua scena e può deformare il visual per adattarlo.
- **Tre ingressi video.** IN 1, IN 2 e IN 3 contengono ognuno una tua clip e si possono mettere su qualsiasi uscita o dentro qualsiasi forma. Cambi la clip di un ingresso e cambia ovunque, sempre sincronizzata.
- **Visual inclusi.** Cinque scene GLSL che reagiscono all'audio (Plasma, Tunnel, Anelli, Caleidoscopio, Flusso), più le tue foto e i tuoi video.
- **Si aggiorna da solo.** Una finestra avvisa quando esce una versione nuova; gli aggiornamenti leggeri scaricano solo le parti cambiate.
- **Controllo dal vivo.** BPM letti dal microfono, LFO, 8 preset di effetti, 8 layout e MIDI (CC learn e note).
- **8 lingue:** Italiano, English, Español, Français, Deutsch, Português, 日本語, 中文.

![Tre uscite in funzione insieme](docs/screenshot-outputs-it.png)

<sub>Tre uscite catturate nello stesso istante: OUT 1 mappa il video su una forma, OUT 2 riproduce lo stesso video a pieno schermo (stesso timecode), OUT 3 esegue uno shader.</sub>

## Download

Le versioni pronte sono nella [pagina Releases](../../releases/latest):

| Sistema | File |
|---|---|
| **Windows 10/11 (64 bit)**, consigliato | `LumenMesh-Setup-windows-x64.exe`: installer con voce nel menu Start, disinstallazione e aggiornamenti automatici |
| Windows, senza installazione | `LumenMesh-portable-windows-x64.exe`: un solo file da avviare dove vuoi, anche da chiavetta USB |
| macOS 11+ Apple Silicon (M1 e successivi) | `LumenMesh-macos-apple-silicon.dmg` |
| macOS 11+ Intel | `LumenMesh-macos-intel.dmg` |

Le impostazioni sono salvate a parte (vedi *Struttura del progetto*): aggiornando o reinstallando non perdi mai uscite, layout e preset.

- **Installer Windows:** installa nella tua cartella utente, senza permessi di amministratore. Windows SmartScreen può avvisare che l'editore è sconosciuto: fai clic su **Ulteriori informazioni › Esegui comunque**.
- **Windows portatile:** il `.exe` si scompatta a ogni avvio, quindi ci mette qualche secondo ad aprirsi (il logo compare subito).
- **macOS:** apri il `.dmg` e trascina **LumenMesh** in **Applicazioni**. L'app non è notarizzata da Apple: se la prima volta macOS la blocca, vai in **Impostazioni di Sistema › Privacy e sicurezza** e fai clic su **Apri comunque**, oppure esegui `xattr -dr com.apple.quarantine /Applications/LumenMesh.app` nel Terminale.

## Aggiornamenti

A ogni avvio LumenMesh controlla se c'è una versione nuova. Se c'è, una finestra mostra le novità: puoi aggiornare subito, chiuderla e decidere più tardi, oppure saltare quella versione.

- **Aggiornamento leggero:** quando è cambiato solo il codice di LumenMesh, l'app scarica solo le parti nuove (di solito meno di 1 MB) e poi chiede di riavviare. Se non riavvii, la versione nuova viene usata alla prossima apertura.
- **Aggiornamento completo:** quando è cambiato il motore compilato (Python, Qt o FFmpeg), l'app scarica il programma completo: l'installer parte da solo e riapre LumenMesh, l'`.exe` portatile viene sostituito, su macOS si apre il nuovo `.dmg`.
- **Cerca aggiornamenti** nel pannello controlla quando vuoi; il controllo automatico si spegne con la casella accanto.
- Se un aggiornamento scaricato non parte, LumenMesh torna da solo alla versione precedente funzionante.

## Avvio dai sorgenti

Serve Python 3.10–3.13.

- **Windows:** doppio clic su `start.bat`. Al primo avvio installa le dipendenze.
- **macOS:** doppio clic su `start_mac.command`.
- **Qualsiasi sistema:** `pip install -r requirements.txt`, poi `python run.py`. Su macOS/Linux, per il MIDI, esegui anche `pip install mido python-rtmidi`.

Gli aggiornamenti automatici funzionano solo nelle versioni compilate; dai sorgenti *Cerca aggiornamenti* apre la pagina delle release.

## Compilare l'app da soli

| Sistema | Script | Risultato |
|---|---|---|
| Windows | `build_exe.bat` (prima avvia una volta `start.bat`) | `dist\LumenMesh-Setup-windows-x64.exe` (installer, serve [Inno Setup](https://jrsoftware.org/isdl.php)) e `dist\LumenMesh-portable-windows-x64.exe` |
| macOS | `build_mac.command` | `dist/LumenMesh.app` e `dist/LumenMesh.dmg` |

Entrambi usano la stessa configurazione PyInstaller, `LumenMesh.spec`; l'installer è descritto in `packaging/LumenMesh.iss`. Se macOS dice che un file `.command` non si può aprire, esegui una volta `chmod +x *.command` nel Terminale.

**Build automatiche:** il [workflow Build](.github/workflows/build.yml) compila installer, `.exe` portatile e i due `.dmg` a ogni push su `main` (si scaricano dagli *Artifacts* dell'esecuzione). Se pubblichi un tag di versione, viene creata una release con tutti i file, più `LumenMesh-app.zip` e `update.json` per gli aggiornamenti automatici:

```bash
git tag v1.2.0
git push origin v1.2.0
```

**Come sono fatti gli aggiornamenti:** nel motore viene compilato solo il launcher (`run.py`); il codice di LumenMesh è una normale cartella che gli aggiornamenti leggeri possono sostituire. `packaging/build_info.py` assegna a ogni build un *runtime id* calcolato da `requirements.txt`, `run.py`, `LumenMesh.spec` e `packaging/runtime.txt`: release con lo stesso id si aggiornano in modo leggero, un id diverso richiede l'aggiornamento completo. Cambia il numero in `packaging/runtime.txt` per forzare l'aggiornamento completo.

## Come si usa

### Uscite

Le card sopra l'anteprima sono le uscite. In ogni card:

1. Scegli lo **schermo** del proiettore. *Finestra* apre una finestra normale, comoda per le prove.
2. Accendi con **ON**: l'uscita si apre a tutto schermo su quel monitor, senza bordi e senza cursore. **Esc** o **F** sull'uscita la riportano in finestra, e **F** la rimette a tutto schermo.
3. **Clicca la card** per modificare quell'uscita. Anteprima, scena, forme e maschera del pannello si riferiscono sempre all'uscita selezionata.

Ogni uscita ha la sua scena, il suo adattamento dei media e le sue forme. Gli effetti (velocità, colore, LFO, audio) sono comuni a tutte le uscite.

### Ingressi video

La sezione **Ingressi video** ha tre canali, **IN 1–3**. Assegna a ognuno una clip dal menu, oppure con **+** per caricare un file nuovo. Poi usa gli ingressi come sorgenti:

- **Su un'uscita intera:** seleziona l'uscita e premi i pulsanti **IN 1–3** accanto alle scene (o i tasti 6–8).
- **Dentro una forma:** seleziona la forma e scegli l'ingresso in *Scena della forma*.

Lo stesso ingresso può stare su più uscite e forme insieme e lì mostra sempre lo stesso frame. Se cambi la sua clip, tutti i punti che lo usano si aggiornano. Tutti gli ingressi partono insieme con GO SYNC.

### Sincronizzazione

Premi **▶ GO SYNC** (oppure Spazio o la nota MIDI 35). Ogni video si posiziona sul primo frame (pre-roll), poi tutte le uscite ripartono nello stesso istante, scene shader comprese. Se un decoder resta indietro, salta avanti all'orologio invece di accumulare ritardo.

Il **VSync** è spento di default, così più finestre a tutto schermo non si rallentano a vicenda. Se su un proiettore vedi l'immagine spezzata (tearing), attivalo dal pannello, poi spegni e riaccendi le uscite.

### Comandi

| Tasto | Azione |
|---|---|
| H | Mostra o nascondi il pannello |
| F *(nella finestra di un'uscita)* | Porta quell'uscita da finestra a tutto schermo e viceversa, sul monitor dove si trova |
| 1–5 | Scena dell'uscita selezionata |
| 6–8 | Ingresso video IN 1–3 sull'uscita selezionata |
| Maiusc+1…8 | Layout (richiama insieme le forme di tutte le uscite) |
| Alt+1…8 | Preset effetti |
| Ctrl+1…6 | Seleziona un'uscita (⌘ su macOS) |
| E / Canc | Modifica forme / elimina la forma selezionata |
| Spazio | GO SYNC |

Nell'editor trascini una forma o i suoi angoli. La rotella ridimensiona, Maiusc+rotella ruota, e tenendo Alt mentre trascini l'aggancio si disattiva.

**MIDI:** clicca il nome di un cursore, poi muovi una manopola per assegnarla (CC learn). Note: 35 GO · 36–40 scene · 41–43 ingressi · 48–55 layout · 60+ media · 24+ seleziona l'uscita.

### Maschere

Il pulsante **Esporta** salva le forme dell'uscita selezionata in `.json`; **Esporta come immagine PNG** salva una maschera in bianco e nero alla risoluzione del proiettore. Si possono importare anche le maschere esportate dalla precedente versione Electron.

## Lingue

Al primo avvio la lingua segue quella del sistema; si cambia dal menu in alto nel pannello. Per aggiungere una lingua copia `lumenmesh/locales/en.json` in `<codice>.json` (per esempio `ru.json`) e traduci i testi, lasciando invariati i `{segnaposto}`. La nuova lingua compare da sola nel menu.

## Struttura del progetto

```
lumenmesh/          pacchetto dell'applicazione
  app.py            finestra principale
  widgets.py        finestre delle uscite, anteprima, editor delle forme
  render.py         renderer OpenGL (moderngl) e scene GLSL
  media.py          orologio master e decoder video sincronizzati (PyAV)
  engine.py         stato di ogni frame: audio, BPM, LFO
  audio.py, midi.py ingressi
  model.py          impostazioni, forme, import/export maschere
  updater.py, update_ui.py  aggiornamenti automatici
  locales/          traduzioni (un JSON per lingua)
run.py              launcher (sceglie l'aggiornamento più recente)
LumenMesh.spec      configurazione di build PyInstaller
packaging/          installer Windows, icone, info di build, script di release
.github/workflows/  build automatiche per Windows e macOS
```

Le impostazioni sono salvate in `%APPDATA%\LumenMesh` (Windows) e in `~/Library/Application Support/LumenMesh` (macOS).

## Licenza

© 2026 CrossRoad LAB. Rilasciato con [licenza MIT](LICENSE).
Font e librerie di terze parti mantengono le proprie licenze: vedi [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
