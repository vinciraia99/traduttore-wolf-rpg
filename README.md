# WOLF RPG Translator

**Italiano** · [English](#english)

<p align="center"><img src="docs/3-translation.png" width="800" alt="Passo della traduzione con la cronologia dal vivo"></p>

<details>
<summary>Altre schermate</summary>

| | |
| --- | --- |
| ![Passo Cartelle](docs/1-folders.png) | ![Passo Lingua](docs/2-language.png) |
| ![Preparazione dell'AI su Google Colab](docs/3-preparing.png) | ![Passo Correzioni](docs/4-corrections.png) |
| ![Passo Risultato](docs/5-result.png) | |

Il gioco mostrato è un piccolo esempio inventato, con traduzioni e valori di avanzamento creati per le schermate. L'interfaccia qui è in inglese.

</details>

Traduce i giochi fatti con **WOLF RPG Editor** usando un'AI che gira sul tuo PC. I testi del gioco non escono dal tuo PC, a meno che tu non scelga Google Colab. L'interfaccia è in inglese e in italiano: si cambia in fondo alla barra laterale.

> **Pensato per l'italiano.** Il programma viene sviluppato e provato soprattutto per tradurre **in italiano**. Si può tradurre anche in inglese, spagnolo, francese e tedesco, ma queste lingue sono meno curate e non hanno le stesse correzioni.

Per l'italiano il programma:

- fa concordare verbi e aggettivi con il genere di chi parla;
- corregge le parole storpiate dall'AI con il dizionario italiano del sistema;
- evita errori tipici, come "X mi piace" al posto di "piaccio a X", e rende i versi come nei fumetti ("Sigh" diventa "Uff");
- scrive le accentate con l'apostrofo nei giochi vecchi, che non hanno le lettere accentate.

### Avvio

**Windows**: installa [Python 3.10 o successivo](https://www.python.org/downloads/), poi fai doppio clic su `Start.bat`.

**Linux**: esegui `./start.sh` in un terminale. Crea un ambiente virtuale in `.venv`, installa le librerie e avvia l'app. Se mancano Python, tkinter o un font giapponese, mostra il comando per installarli e prima chiede conferma. [Wine](https://www.winehq.org/) serve solo per estrarre i giochi impacchettati e per avviare il gioco tradotto.

La prima volta il programma scarica da solo Ollama portable e il modello AI: circa 5-9 GB di download per la maggior parte delle schede (18 GB da 20 GB di memoria video in su), con almeno il doppio libero sul disco. Se il download si interrompe, riparte da dove era arrivato. Tutto finisce nella cartella `runtime`: per disinstallare basta cancellare la cartella del programma.

### I passi

1. **Cartelle**: scegli il gioco e dove salvare la copia tradotta. L'originale non viene mai modificato.
2. **Lingua**: scegli da quale lingua e in quale tradurre, e dove far lavorare l'AI: su questo PC, la scelta predefinita, o su Google Colab. Le note sono facoltative: prima di tradurre l'AI legge alcune parti del gioco per capire la storia, chi sono i personaggi e quali parole tornano spesso. Due righe scritte da te aiutano comunque, e valgono più di quello che l'AI deduce.
3. **Traduzione**: puoi fermarti e riprendere quando vuoi, anche dopo aver chiuso il programma. Mentre l'AI si prepara vedi ogni passaggio con avanzamento e tempo; poi la cronologia mostra ogni testo appena tradotto.
4. **Correzioni**: cerca e modifica i testi. Quelli da controllare sono in arancione.
5. **Risultato**: il gioco viene scritto e riletto per conferma. Da qui puoi avviarlo.

Per riprendere una traduzione scegli lo stesso gioco e la stessa cartella di output. Ogni lingua ha la sua memoria, in `_traduzione` dentro la cartella di output. Se è già tutto tradotto l'AI non viene avviata; per tradurre da capo scegli una cartella di output nuova.

### Modelli AI

Il programma sceglie il modello adatto alla tua scheda video. Puoi sceglierne un altro nelle opzioni avanzate del passo 2. Sono tutti senza censura, perché i modelli normali rifiutano o addolciscono le scene violente e per adulti.

| Memoria video | Modello | Download |
| --- | --- | --- |
| 4 GB, o nessuna scheda trovata | Gemma 4 E2B | 3,5 GB |
| 6-8 GB | Gemma 4 E4B | 5,3 GB |
| 10-16 GB | Gemma 4 12B | 7,4 GB |
| 20 GB o più | Gemma 4 26B | 16,8 GB |

I modelli più piccoli sbagliano di più. Nelle nostre prove il 12B è stato il migliore; il 26B non è ancora stato provato.

### Cambiare il modello AI

I modelli AI possono sparire dai siti che li ospitano. Per questo nomi e indirizzi stanno nel file `.env`, nella cartella del programma, e non nel codice: aprilo con un editor di testo, cambia le righe e riavvia il programma. C'è un blocco di righe per ogni modello (`MODEL_1_...`, `MODEL_2_...`) e ogni riga è spiegata nel file.

- **Un file `.gguf`:** scrivi il link diretto in `MODEL_1_URL` e un nome nuovo in `MODEL_1_NAME`; aggiorna `MODEL_1_SIZE` e `MODEL_1_SHA256`, oppure lasciali vuoti.
- **Un modello della [libreria di Ollama](https://ollama.com/library):** scrivi il nome in `MODEL_1_NAME` e lascia vuoto `MODEL_1_URL`.

Di solito i file `.env` contengono password e non si pubblicano. Questo è nella repository di proposito: contiene solo indirizzi pubblici e serve a chiunque debba sostituire un modello sparito. Non scriverci password o chiavi.

### Google Colab (facoltativo)

Se la tua scheda video non è abbastanza potente, nel passo Lingua scegli "Su Google Colab".

1. Premi "Accedi con Google" e conferma nel browser. Se salti questo passaggio, l'accesso si apre quando avvii la traduzione.
2. Avvia la traduzione. La prima volta l'app installa gli strumenti Colab di Google nella cartella `runtime`, poi prepara la macchina.
3. La macchina viene spenta quando la traduzione finisce, si ferma o va in errore. Se l'app non ne ha la conferma, trovi un avviso in "Dettagli".

L'accesso resta nel portachiavi del sistema, non nella cartella del programma. "Esci da Google" lo toglie dal PC; per revocare anche il permesso, usa la pagina delle app collegate del tuo account Google.


- Sul PC serve Python 3.12 o successivo. Google supporta ufficialmente i suoi strumenti Colab solo su Linux e macOS; nella nostra prova hanno funzionato anche su Windows, senza WSL.
- I testi del gioco e le tue note vengono inviati ai server di Google.
- La pagina di accesso chiede anche l'accesso a Google Cloud e ai file di Drive creati con l'app: sono i permessi degli strumenti Colab di Google. L'app usa solo Colab.
- Nei piani a pagamento la macchina consuma unità di calcolo. Con un account gratuito la GPU può essere rifiutata e la sessione chiusa in qualsiasi momento.
- A ogni sessione l'AI viene riscaricata sulla macchina di Colab. Nella nostra prova con una GPU T4 gratuita le prime righe sono arrivate dopo circa 11 minuti, poi circa 20 righe al minuto.

### Requisiti

- Windows 10 o 11 a 64 bit, oppure Linux a 64 bit.
- Scheda video NVIDIA consigliata, con almeno 4 GB di memoria; con 10 GB o più la traduzione è migliore. Senza scheda funziona, ma è molto più lento.

### Dizionario

Le parole storpiate si trovano con il correttore ortografico di Windows, che di solito ha già le lingue installate nel sistema. Su Linux installa `hunspell` e il dizionario italiano, per esempio `hunspell-it` su Debian e Ubuntu. Se il dizionario manca, il controllo lo fa l'AI ed è meno preciso.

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
| La traduzione è molto lenta | Chiudi giochi e programmi che usano la scheda video, oppure prova Google Colab |
| Il modello AI non è più disponibile | Scegline un altro nelle opzioni avanzate del passo 2, o sostituiscilo nel file `.env` |
| Il collegamento a Colab si è interrotto | Premi "Riprendi"; i dettagli sono in `runtime/colab/colab.log` |
| Un nome cambia da una scena all'altra | Aggiungilo al glossario, nelle opzioni avanzate del passo 2, prima di tradurre |

### Controlli automatici

Ogni settimana una procedura su GitHub scarica i file di Ollama, li verifica e li butta. Se non sono più disponibili cerca una versione più recente; controlla anche se esce un nuovo UberWolf. Le modifiche vengono proposte per la revisione, mai applicate direttamente. Le versioni in uso sono in `downloads.json`.

### Riconoscimenti

- [Ollama](https://github.com/ollama/ollama)
- [UberWolf](https://github.com/Sinflower/UberWolf), incluso in `vendor` con la sua [licenza MIT](vendor/UberWolf-LICENSE.txt), e [WolfTL](https://github.com/Sinflower/WolfTL) di Sinflower
- [Google Colab CLI](https://pypi.org/project/google-colab-cli/), installato solo se usi Colab
- [wolftrans](https://github.com/elizagamedev/wolftrans), per la documentazione dei formati dei file
- Modelli Gemma 4 senza censura di HauhauCS: [E2B](https://huggingface.co/HauhauCS/Gemma-4-E2B-Uncensored-HauhauCS-Aggressive), [E4B](https://huggingface.co/HauhauCS/Gemma-4-E4B-Uncensored-HauhauCS-Aggressive), [12B](https://www.modelscope.ai/models/satgeze/Gemma4-12B-Uncensored-HauhauCS-1.5M-GGUF) (pubblicato da satgeze) e [26B](https://huggingface.co/HauhauCS/Gemma4-26B-A4B-QAT-Uncensored-HauhauCS-Balanced-MTP)

### Licenza

Il codice è distribuito con la [PolyForm Noncommercial License 1.0.0](LICENSE.md). Puoi usarlo, modificarlo e condividerlo per scopi non commerciali; l'uso commerciale non è permesso. Chi ne distribuisce una copia deve includere la licenza e la riga "Required Notice" in fondo a questa pagina. UberWolf è incluso con la sua licenza MIT. Ollama e i modelli AI vengono scaricati a parte e hanno le loro licenze.

---

## English

Translates games made with **WOLF RPG Editor** using an AI that runs on your own PC. Game text never leaves your PC, unless you choose Google Colab. The interface is available in English and Italian: switch it at the bottom of the sidebar.

> **Built for Italian.** The program is developed and tested mainly for translating **into Italian**. English, Spanish, French and German are available as targets too, but they get less care and do not have the same corrections.

### Getting started

**Windows**: install [Python 3.10 or later](https://www.python.org/downloads/), then double-click `Start.bat`.

**Linux**: run `./start.sh` in a terminal. It creates a virtual environment in `.venv`, installs the libraries and starts the app. If Python, tkinter or a Japanese font is missing, it shows the command to install it and asks first. [Wine](https://www.winehq.org/) is needed only to extract packed games and to launch the translated game.

On first run the program downloads portable Ollama and the AI model by itself: about 5 to 9 GB for most cards (18 GB from 20 GB of graphics memory up), with free disk space of at least twice that. An interrupted download resumes where it stopped. Everything goes in the `runtime` folder, so deleting the program folder uninstalls it.

### The steps

1. **Folders**: pick the game and where to save the translated copy. The original is never modified.
2. **Language**: pick the source and target languages (Italian, English, Spanish, French, German) and where the AI runs: on this PC, the default, or on Google Colab. Notes are optional: before translating, the AI reads parts of the game to work out the story, who the characters are and which words come back often. A couple of lines of your own still help, and always win over what the AI guesses.
3. **Translation**: stop and resume whenever you like, even after closing the program. While the AI gets ready you see each step with its progress and time; then the history shows every line as it is translated.
4. **Corrections**: search and edit the text. Lines that need checking are shown in orange.
5. **Result**: the game is written, then read back to confirm it. You can launch it from here.

To resume, pick the same game and the same output folder. Each target language has its own memory, stored in `_traduzione` inside the output folder. If everything is already translated, the AI is not started; to translate from scratch, pick a new output folder.

### AI models

The program picks the model for your graphics card. You can choose another one in the advanced options of step 2. All of them are uncensored, because normal models refuse or soften violent and adult scenes.

| Graphics memory | Model | Download |
| --- | --- | --- |
| 4 GB, or no card found | Gemma 4 E2B | 3.5 GB |
| 6-8 GB | Gemma 4 E4B | 5.3 GB |
| 10-16 GB | Gemma 4 12B | 7.4 GB |
| 20 GB or more | Gemma 4 26B | 16.8 GB |

Smaller models make more mistakes. In our tests the 12B was the best; the 26B has not been tested yet.

### Changing the AI model

AI models can disappear from the sites that host them. For this reason their names and addresses are in the `.env` file, in the program folder, and not in the code: open it with a text editor, change the lines and restart the program. There is one block of lines per model (`MODEL_1_...`, `MODEL_2_...`), and each line is explained in the file.

- **A `.gguf` file:** write its direct link in `MODEL_1_URL` and a new name in `MODEL_1_NAME`; update `MODEL_1_SIZE` and `MODEL_1_SHA256`, or leave them empty.
- **A model from the [Ollama library](https://ollama.com/library):** write its name in `MODEL_1_NAME` and leave `MODEL_1_URL` empty.

`.env` files usually hold passwords and are not published. This one is in the repository on purpose: it only contains public addresses, and everyone needs it to replace a missing model. Do not write passwords or keys in it.

### Google Colab (optional)

If your graphics card is not powerful enough, choose "On Google Colab" in the Language step.

1. Press "Sign in with Google" and confirm in the browser. If you skip this, sign-in opens when the translation starts.
2. Start the translation. The app installs Google's Colab tools into the `runtime` folder the first time, then prepares the machine.
3. The machine is turned off when the translation ends, stops or fails. If the app cannot confirm it, a warning appears under "Details".

The sign-in is kept in the system's credential store, not in the program folder. "Sign out of Google" removes it from your PC; to revoke the permission too, use the connected apps page of your Google account.


- Python 3.12 or later is needed on your PC. Google officially supports its Colab tools only on Linux and macOS; they also worked on Windows in our test, without WSL.
- Game text and your notes are sent to Google's servers.
- Google's sign-in page also asks for access to Google Cloud and to the Drive files created with the app: these are the permissions of Google's own Colab tools. The app only uses Colab.
- On paid plans the machine uses compute units. On free accounts a GPU may be refused and sessions may be closed at any time.
- Every session downloads the AI again on the Colab machine. In our test with a free T4 GPU, the first lines arrived after about 11 minutes, followed by about 20 lines per minute.

### Requirements

- 64-bit Windows 10 or 11, or 64-bit Linux.
- An NVIDIA graphics card with at least 4 GB of memory is recommended; with 10 GB or more the translation is better. Without a card it works, but much more slowly.

### Dictionary

Misspelled words are found with the Windows spell checker, which usually has the languages installed in the system. On Linux install `hunspell` and the dictionary of the target language, for example `hunspell-it` on Debian and Ubuntu. Without a dictionary the AI does the check, less accurately.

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
| Translation is very slow | Close games and programs that use the graphics card, or try Google Colab |
| The AI model is no longer available | Choose another one in the advanced options of step 2, or replace it in the `.env` file |
| The Colab connection stopped | Press "Resume"; details are in `runtime/colab/colab.log` |
| A name changes between scenes | Add it to the glossary, in the advanced options of step 2, before translating |

### Automatic checks

Every week a GitHub workflow downloads the Ollama files, verifies them and discards them. If they are no longer available it looks for a newer version; it also checks for new UberWolf releases. Changes are proposed for review, never applied directly. The versions in use are in `downloads.json`.

### Credits

- [Ollama](https://github.com/ollama/ollama)
- [UberWolf](https://github.com/Sinflower/UberWolf), included in `vendor` under its [MIT license](vendor/UberWolf-LICENSE.txt), and [WolfTL](https://github.com/Sinflower/WolfTL) by Sinflower
- [Google Colab CLI](https://pypi.org/project/google-colab-cli/), installed only if you use Colab
- [wolftrans](https://github.com/elizagamedev/wolftrans), for documenting the file formats
- Uncensored Gemma 4 models by HauhauCS: [E2B](https://huggingface.co/HauhauCS/Gemma-4-E2B-Uncensored-HauhauCS-Aggressive), [E4B](https://huggingface.co/HauhauCS/Gemma-4-E4B-Uncensored-HauhauCS-Aggressive), [12B](https://www.modelscope.ai/models/satgeze/Gemma4-12B-Uncensored-HauhauCS-1.5M-GGUF) (published by satgeze) and [26B](https://huggingface.co/HauhauCS/Gemma4-26B-A4B-QAT-Uncensored-HauhauCS-Balanced-MTP)

### License

The code is released under the [PolyForm Noncommercial License 1.0.0](LICENSE.md). You may use, modify and share it for noncommercial purposes; commercial use is not allowed. Anyone distributing a copy must include the license and the "Required Notice" line at the bottom of this page. UberWolf is included under its own MIT license. Ollama and the AI models are downloaded separately and have their own licenses.

---

Required Notice: Copyright 2026 vinciraia99 (https://github.com/vinciraia99/wolf-rpg-translator)
