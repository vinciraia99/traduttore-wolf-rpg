# WOLF RPG Translator

**English** · [Italiano](#italiano)

<p align="center"><img src="docs/3-translation.png" width="800" alt="Translation step with the live history"></p>

<details>
<summary>More screenshots</summary>

| | |
| --- | --- |
| ![Folders step](docs/1-folders.png) | ![Language step](docs/2-language.png) |
| ![Corrections step](docs/4-corrections.png) | ![Result step](docs/5-result.png) |

The game shown is a small invented example, with sample translations written for the screenshots.

</details>

Translates games made with **WOLF RPG Editor** using an AI that runs on your own PC. Game text is never sent to an external service. The interface is available in English and Italian: switch it at the bottom of the sidebar.

### Getting started

**Windows**: install [Python 3.10 or later](https://www.python.org/downloads/), then double-click `Start.bat`.

**Linux**: run `./start.sh` in a terminal. It creates a virtual environment in `.venv`, installs the libraries and starts the app. If Python, tkinter or a Japanese font is missing, it shows the command to install it and asks first. [Wine](https://www.winehq.org/) is needed only to extract packed games and to launch the translated game.

On first run the program downloads portable Ollama and the AI model by itself: about 9 GB, with at least 20 GB of free disk space. An interrupted download resumes where it stopped. Everything goes in the `runtime` folder, so deleting the program folder uninstalls it.

### The steps

1. **Folders**: pick the game and where to save the translated copy. The original is never modified.
2. **Language**: pick the source and target languages (Italian, English, Spanish, French, German). A couple of lines about the characters improve the result a lot.
3. **Translation**: stop and resume whenever you like, even after closing the program. The history shows every line as it is translated.
4. **Corrections**: search and edit the text. Lines that need checking are shown in orange.
5. **Result**: the game is written, then read back to confirm it. You can launch it from here.

To resume, pick the same game and the same output folder. Each target language has its own memory, stored in `_traduzione` inside the output folder.

### Requirements

- 64-bit Windows 10 or 11, or 64-bit Linux.
- An NVIDIA graphics card with at least 10-12 GB of memory is recommended. It works with less, but much more slowly.

### Limitations

- Games packed into `.wolf` files are extracted automatically with UberWolf. Some protections may not be supported. On Linux this goes through Wine and has not been tested yet.
- Files protected with the Pro version of the editor cannot be translated.
- Text drawn inside images is left as it is.
- Text the game also uses as internal keys is left untranslated, because changing it could break the game.
- This is machine translation: proofread at least the important scenes.
- Only translate games you own, and ask the author before distributing a translation.

### Troubleshooting

| Problem | What to do |
| --- | --- |
| The download stops | Press "Resume" |
| "Ollama did not start" | Check `runtime/ollama.log` |
| Japanese text shows as empty boxes (Linux) | Install a Japanese font, for example `fonts-noto-cjk` on Debian and Ubuntu |
| Translation is very slow | Close games and programs that use the graphics card |
| A name changes between scenes | Add it to the glossary, in the advanced options of step 2, before translating |

### Credits

- [Ollama](https://github.com/ollama/ollama)
- [UberWolf](https://github.com/Sinflower/UberWolf) and [WolfTL](https://github.com/Sinflower/WolfTL) by Sinflower
- [wolftrans](https://github.com/elizagamedev/wolftrans), for documenting the file formats
- [Gemma4-12B-Uncensored-HauhauCS-1.5M-GGUF](https://www.modelscope.ai/models/satgeze/Gemma4-12B-Uncensored-HauhauCS-1.5M-GGUF)

### License

The code is released under the [PolyForm Noncommercial License 1.0.0](LICENSE.md). You may use, modify and share it for noncommercial purposes; commercial use is not allowed. Anyone distributing a copy must include the license and the "Required Notice" line at the bottom of this page. Ollama, UberWolf and the AI models are downloaded separately and have their own licenses.

---

## Italiano

Traduce i giochi fatti con **WOLF RPG Editor** usando un'AI che gira sul tuo PC. I testi del gioco non vengono inviati a nessun servizio esterno. L'interfaccia è in inglese e in italiano: si cambia in fondo alla barra laterale.

### Avvio

**Windows**: installa [Python 3.10 o successivo](https://www.python.org/downloads/), poi fai doppio clic su `Start.bat`.

**Linux**: esegui `./start.sh` in un terminale. Crea un ambiente virtuale in `.venv`, installa le librerie e avvia l'app. Se mancano Python, tkinter o un font giapponese, mostra il comando per installarli e prima chiede conferma. [Wine](https://www.winehq.org/) serve solo per estrarre i giochi impacchettati e per avviare il gioco tradotto.

La prima volta il programma scarica da solo Ollama portable e il modello AI: circa 9 GB di download, con almeno 20 GB liberi sul disco. Se il download si interrompe, riparte da dove era arrivato. Tutto finisce nella cartella `runtime`: per disinstallare basta cancellare la cartella del programma.

### I passi

1. **Cartelle**: scegli il gioco e dove salvare la copia tradotta. L'originale non viene mai modificato.
2. **Lingua**: scegli da quale lingua e in quale tradurre. Due righe di note sui personaggi migliorano molto il risultato.
3. **Traduzione**: puoi fermarti e riprendere quando vuoi, anche dopo aver chiuso il programma. La cronologia mostra ogni testo appena tradotto.
4. **Correzioni**: cerca e modifica i testi. Quelli da controllare sono in arancione.
5. **Risultato**: il gioco viene scritto e riletto per conferma. Da qui puoi avviarlo.

Per riprendere una traduzione scegli lo stesso gioco e la stessa cartella di output. Ogni lingua ha la sua memoria, in `_traduzione` dentro la cartella di output.

### Requisiti

- Windows 10 o 11 a 64 bit, oppure Linux a 64 bit.
- Scheda video NVIDIA consigliata, con almeno 10-12 GB di memoria. Con meno memoria funziona, ma è molto più lento.

### Limiti

- I giochi impacchettati in file `.wolf` vengono estratti in automatico con UberWolf. Alcune protezioni potrebbero non essere supportate. Su Linux si passa da Wine e questa parte non è ancora stata provata.
- I file protetti con la versione Pro dell'editor non si possono tradurre.
- Il testo disegnato dentro le immagini resta com'è.
- I testi che il gioco usa anche come chiavi interne restano in originale, altrimenti il gioco potrebbe rompersi.
- La traduzione è automatica: rileggi almeno le scene importanti.
- Traduci solo giochi che possiedi e chiedi all'autore prima di distribuire una traduzione.

### Problemi comuni

| Problema | Cosa fare |
| --- | --- |
| Il download si ferma | Premi "Riprendi" |
| "Ollama non si è avviato" | Guarda `runtime/ollama.log` |
| Il giapponese appare come quadratini (Linux) | Installa un font giapponese, per esempio `fonts-noto-cjk` su Debian e Ubuntu |
| La traduzione è molto lenta | Chiudi giochi e programmi che usano la scheda video |
| Un nome cambia da una scena all'altra | Aggiungilo al glossario, nelle opzioni avanzate del passo 2, prima di tradurre |

### Licenza

Il codice è distribuito con la [PolyForm Noncommercial License 1.0.0](LICENSE.md). Puoi usarlo, modificarlo e condividerlo per scopi non commerciali; l'uso commerciale non è permesso. Chi ne distribuisce una copia deve includere la licenza e la riga "Required Notice" in fondo a questa pagina. Ollama, UberWolf e i modelli AI vengono scaricati a parte e hanno le loro licenze.

---

Required Notice: Copyright 2026 vinciraia99 (https://github.com/vinciraia99/wolf-rpg-translator)
