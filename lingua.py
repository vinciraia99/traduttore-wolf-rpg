"""Testi dell'interfaccia: nel codice sono in inglese, qui c'è la versione italiana.

T("...") restituisce il testo nella lingua scelta; prova.py controlla che non ne manchi nessuno.
"""
NAMES = {"en": "English", "it": "Italiano"}
lang = "en"


def T(text, /, **values):
    if lang == "it":
        text = IT.get(text, text)
    return text.format(**values) if values else text


IT = {
    "Folders": "Cartelle",
    "Language": "Lingua",
    "Translation": "Traduzione",
    "Corrections": "Correzioni",
    "Result": "Risultato",
    "WOLF RPG\nTranslator": "Traduttore\nWOLF RPG",
    "WOLF RPG Translator": "Traduttore WOLF RPG",
    "Back": "Indietro",
    "Next": "Avanti",
    "Start translating": "Inizia la traduzione",
    "Create translated game": "Crea il gioco tradotto",
    "Translate another game": "Traduci un altro gioco",
    "Some text is missing: you can resume, or continue anyway":
        "Mancano dei testi: puoi riprendere, oppure andare avanti lo stesso",
    "Choose the folders": "Scegli le cartelle",
    "The original game is never modified: the program works on a copy.":
        "Il gioco originale non viene mai modificato: lavoro su una copia.",
    "Game to translate (the folder with Game.exe)": "Gioco da tradurre (la cartella con Game.exe)",
    "Where to save the translated game": "Dove salvare il gioco tradotto",
    "Browse...": "Sfoglia...",
    "Folder that contains Game.exe": "Cartella che contiene Game.exe",
    "Empty folder for the translated game": "Cartella vuota per il gioco tradotto",
    " - translated": " - tradotto",
    "Choose the language": "Scegli la lingua",
    "Game language": "Lingua del gioco",
    "Translate into": "Traduci in",
    "Notes about the game (optional)": "Note sul gioco (facoltative)",
    "Characters, their gender, the tone of the story. If you leave this empty, the AI works it out from the game.":
        "Personaggi, il loro genere, il tono della storia. Se lasci vuoto, l'AI lo ricava dal gioco.",
    "{model}, for a graphics card with {gb:.0f} GB": "{model}, per una scheda video da {gb:.0f} GB",
    "{model}: no graphics card recognized, it will be slow":
        "{model}: nessuna scheda video riconosciuta, sarà lento",
    "This model is larger than the memory of your graphics card: it will be slow.":
        "Questo modello è più grande della memoria della tua scheda video: sarà lento.",
    "Chosen by the program": "Scelto dal programma",
    "No AI model in the .env file.": "Nel file .env non c'è nessun modello AI.",
    "Understanding the story": "Cerco di capire la storia",
    "Recognizing the characters": "Riconosco i personaggi",
    "Choosing the recurring words": "Scelgo le parole ricorrenti",
    "No notes about the game: the AI understood this. {text}": "Nessuna nota sul gioco: l'AI ha capito questo. {text}",
    "Characters: {names}.": "Personaggi: {names}.",
    "not in the dictionary: {words}": "non è nel dizionario: {words}",
    "Recurring words: {terms}.": "Parole ricorrenti: {terms}.",
    "Spelling corrected: {a!r} → {b!r}": "Ortografia corretta: {a!r} → {b!r}",
    "Show advanced options": "Mostra opzioni avanzate",
    "AI model": "Modello AI",
    "Glossary, one term per line: original = translation": "Glossario, un termine per riga: originale = traduzione",
    "You can stop at any time: text already translated stays saved.":
        "Puoi fermarti quando vuoi: i testi già tradotti restano salvati.",
    "AI ready": "AI pronta",
    "Game copy": "Copia del gioco",
    "Reading text": "Lettura dei testi",
    "Stop": "Ferma",
    "Details": "Dettagli",
    "Translation history": "Cronologia delle traduzioni",
    "Go to latest": "Vai all'ultima",
    "Stopping after the current batch...": "Mi fermo appena finito il gruppo in corso...",
    "Preparing the game copy...": "Preparo la copia del gioco...",
    "Reading the game text...": "Leggo i testi del gioco...",
    "Translation complete. Press Next to review it.": "Traduzione completata. Premi Avanti per controllarla.",
    "Select a line to edit it. If everything looks good, go ahead and create the game.":
        "Seleziona una riga per modificarla. Se va tutto bene, crea direttamente il gioco.",
    "Search": "Cerca",
    "Only lines to check": "Solo da controllare",
    "Save correction": "Salva correzione",
    "Original": "Originale",
    "Correction saved.": "Correzione salvata.",
    "lines written and verified": "testi scritti e riletti",
    "files updated": "file aggiornati",
    "to check": "da controllare",
    "Read back from the translated game": "Riletto dal gioco tradotto",
    "Before": "Prima",
    "After": "Dopo",
    "Launch game": "Avvia il gioco",
    "Open folder": "Apri la cartella",
    "List of lines to check": "Elenco da controllare",
    "Game translated!": "Gioco tradotto!",
    "Completed with warnings": "Completato con avvisi",
    "No text was written.": "Nessun testo è stato scritto.",
    "Stopped. You can resume at any time.": "Fermato. Puoi riprendere quando vuoi.",
    "An error occurred.": "Si è verificato un errore.",
    "Error": "Errore",
    "Resume": "Riprendi",
    "Work in progress": "Lavoro in corso",
    "Close the program? Text already translated stays saved.": "Chiudere? I testi già tradotti restano salvati.",
    "The AI is downloaded the first time only: about {gb:.0f} GB, into the program folder.":
        "Solo la prima volta scaricherò l'AI: circa {gb:.0f} GB, nella cartella del programma.",
    "  {done:.1f} of {total:.1f} GB": "  {done:.1f} di {total:.1f} GB",
    "about {n:.1f} hours": "circa {n:.1f} ore",
    "about {n:.0f} minutes": "circa {n:.0f} minuti",
    "about a minute": "circa un minuto",
    "{done} of {total} lines - {when} left": "{done} di {total} testi - {when} alla fine",
    " Showing {n}: use the search to find the others.": " Ne mostro {n}: usa la ricerca per trovare gli altri.",
    "{n} lines, {bad} to check (in orange).": "{n} testi, {bad} da controllare (in arancione).",
    "To check: {why}": "Da controllare: {why}",
    "Saved, but the game codes (such as \\c[2]) are not the same as in the original.":
        "Salvata, ma i codici del gioco (come \\c[2]) non sono gli stessi dell'originale.",
    "Left untranslated: ": "Lasciati in originale: ",
    "ERROR: ": "ERRORE: ",
    ",": ".",
    "Dialogue": "Dialoghi",
    "Choices": "Scelte",
    "On-screen text": "Testi a schermo",
    "Text in variables": "Testi in variabili",
    "Text passed to events": "Testi passati agli eventi",
    "Database (items, menus, descriptions)": "Database (oggetti, menu, descrizioni)",
    "Automatic": "Automatica",
    "Japanese": "Giapponese",
    "English": "Inglese",
    "Italian": "Italiano",
    "Spanish": "Spagnolo",
    "French": "Francese",
    "German": "Tedesco",
    "The game folder does not exist.": "La cartella del gioco non esiste.",
    "WOLF RPG game recognized.": "Gioco WOLF RPG riconosciuto.",
    "Packed WOLF RPG game: it will be extracted automatically.":
        "Gioco WOLF RPG impacchettato: lo estrarrò io in automatico.",
    "Data\\BasicData folder not found: is this a WOLF RPG Editor game?":
        "Non trovo la cartella Data\\BasicData: è un gioco WOLF RPG Editor?",
    "The output folder must be separate from the game folder.":
        "La cartella di output deve essere separata da quella del gioco.",
    "Translation already started: it will resume where you left off.":
        "Traduzione già iniziata: riprenderò da dove eri rimasto.",
    "The copy was interrupted last time: it will be completed.": "Copia interrotta la volta scorsa: la completerò.",
    "The output folder is not empty: choose a new one.": "La cartella di output non è vuota: scegline una nuova.",
    "A translated copy will be created here. The original is not touched.":
        "Qui creerò una copia tradotta. L'originale non viene toccato.",
    "Resuming the work already started in this folder.": "Riprendo il lavoro già iniziato in questa cartella.",
    "Copying the game to the output folder (the original is not touched)...":
        "Copio il gioco nella cartella di output (l'originale non viene toccato)...",
    "UberWolf is missing: it is needed to extract this game.": "Manca UberWolf, che serve a estrarre questo gioco.",
    "No readable files: the game may be protected (see README).":
        "Nessun file leggibile: il gioco potrebbe essere protetto (vedi README).",
    "invalid translation: original kept": "traduzione non valida: lasciato l'originale",
    "not translated yet": "non ancora tradotto",
    "UberWolf could not extract this game's data. ": "UberWolf non è riuscito a estrarre i dati di questo gioco. ",
    "Where": "Dove",
    "Type": "Tipo",
    "Reason": "Motivo",
    "This folder already contains the translation of another game: {saved}":
        "Questa cartella contiene già la traduzione di un altro gioco: {saved}",
    "WARNING: {name} was not extracted, its text stays untranslated.":
        "ATTENZIONE: {name} non è stato estratto, i suoi testi restano in originale.",
    "Extracting {n} archives with UberWolf...": "Estraggo {n} archivi con UberWolf...",
    "SKIPPED {rel}: {e}": "SALTATO {rel}: {e}",
    "Lines excluded because the game also uses them as internal keys: {n}.":
        "Testi esclusi perché il gioco li usa anche come chiavi interne: {n}.",
    "Faulty translations that will be redone: {n}.": "Traduzioni difettose che verranno rifatte: {n}.",
    "To translate: {n} different lines.": "Da tradurre: {n} testi diversi.",
    "Failed: {text!r}": "Non riuscito: {text!r}",
    "{n} rows, the window shows about {room}": "{n} righe, la finestra ne mostra circa {room}",
    "text read back differs from what was written: {text!r}": "testo riletto diverso da quello scritto: {text!r}",
    "ERROR in {rel}, original restored: {e}": "ERRORE in {rel}, ripristinato l'originale: {e}",
    "Lines written and verified: {n}. To check: {bad}.": "Testi scritti e riletti: {n}. Da controllare: {bad}.",
    "Starting the AI": "Avvio l'AI",
    "Downloading portable Ollama": "Scarico Ollama portable",
    "Extracting Ollama": "Estraggo Ollama",
    "Downloading the AI model": "Scarico il modello AI",
    "Preparing the AI model": "Preparo il modello AI",
    "Ollama did not start: see runtime/ollama.log for details.":
        "Ollama non si è avviato: i dettagli sono in runtime/ollama.log.",
    "Could not import the model: ": "Importazione del modello non riuscita: ",
    "Downloading model {model}": "Scarico il modello {model}",
    "The downloaded file is damaged ({name}): try again.": "Il file scaricato è danneggiato ({name}): riprova.",
    "Download failed: {e}. Try again: it resumes where it stopped.":
        "Download non riuscito: {e}. Riprova: riparte da dove era arrivato.",
    "Not enough space on {disk}: {need:.0f} GB free are needed, {free:.0f} available.":
        "Spazio insufficiente su {disk}: servono {need:.0f} GB liberi, ce ne sono {free:.0f}.",
    "file protected with WOLF RPG Editor Pro: it must be unlocked first with an external tool (see README)":
        "file protetto con WOLF RPG Editor Pro: va prima sbloccato con uno strumento esterno (vedi README)",
    "invalid LZ4 data": "dati LZ4 non validi",
    "incomplete LZ4 data": "dati LZ4 incompleti",
    "file too short": "file troppo corto",
    "unknown header": "intestazione sconosciuta",
    "not a valid map": "non è una mappa valida",
    "unexpected map structure": "struttura della mappa inattesa",
    "unexpected event structure": "struttura dell'evento inattesa",
    "unrecognized common event": "evento comune non riconosciuto",
    "CommonEvent.dat has an unexpected structure": "CommonEvent.dat ha una struttura inattesa",
    "the .dat and .project files do not match": "i file .dat e .project non corrispondono",
    "unexpected number of database fields": "numero di campi del database inatteso",
    "unexpected database structure": "database con struttura inattesa",
    ".project file protected or with an unexpected structure": "file .project protetto o con struttura inattesa",
    "unexpected end of file (position {p})": "fine file inattesa (posizione {p})",
    "invalid string (position {p})": "stringa non valida (posizione {p})",
    "{what}: expected {a}, found {b} (position {p})": "{what}: atteso {a}, trovato {b} (posizione {p})",
    "unrecognized command {code} (position {p})": "comando {code} non riconosciuto (posizione {p})",
    "Source language: {lang}. Files read: {files}. Lines: {lines} ({kinds}).":
        "Lingua d'origine: {lang}. File letti: {files}. Testi: {lines} ({kinds}).",
    "This game is packed: on Linux, install Wine to extract it.":
        "Questo gioco è impacchettato: su Linux serve Wine per estrarlo.",
    "Choose which language to translate from and into, and where the AI runs.":
        "Scegli da quale lingua e in quale tradurre, e dove far lavorare l'AI.",
    "Where the AI runs":
        "Dove lavora l'AI",
    "On this PC (recommended)":
        "Su questo PC (consigliato)",
    "On Google Colab":
        "Su Google Colab",
    "Sign out of Google":
        "Esci da Google",
    "Game text is sent to Google's servers. A Google account is needed: sign-in opens in the browser. On paid plans the machine uses compute units while it is on; free GPUs may not be available.":
        "I testi del gioco vengono inviati ai server di Google. Serve un account Google: l'accesso si apre nel browser. Nei piani a pagamento la macchina consuma unità di calcolo finché è accesa; le GPU gratuite potrebbero non essere disponibili.",
    "Game text never leaves your PC.":
        "I testi del gioco non escono dal tuo PC.",
    "Turning off the Colab machine...":
        "Spengo la macchina di Colab...",
    "Colab machine turned off.":
        "Macchina di Colab spenta.",
    "Google sign-in was not completed. Try again.":
        "Accesso a Google non completato. Riprova.",
    "Colab refused the machine: too many active sessions, or a temporary usage limit. Try again later.":
        "Colab ha rifiutato la macchina: troppe sessioni attive o un limite d'uso temporaneo. Riprova più tardi.",
    "Colab has no free GPU of this type right now. Try again later or choose another one.":
        "Colab ora non ha GPU libere di questo tipo. Riprova più tardi o scegline un'altra.",
    "Your Colab plan does not include this GPU. Choose T4.":
        "Il tuo piano Colab non comprende questa GPU. Scegli T4.",
    "Colab refused access. Open colab.research.google.com once, accept the terms, then try again.":
        "Colab ha rifiutato l'accesso. Apri una volta colab.research.google.com, accetta i termini e riprova.",
    "Colab closed the session. Text already translated is saved: press Resume to continue.":
        "Colab ha chiuso la sessione. I testi già tradotti sono salvati: premi Riprendi per continuare.",
    "Waiting for Google sign-in in the browser":
        "Aspetto l'accesso a Google nel browser",
    "Requesting a GPU from Colab":
        "Chiedo una GPU a Colab",
    "WARNING: could not confirm that the Colab machine is off. Check it at colab.research.google.com, under Runtime > Manage sessions.":
        "ATTENZIONE: non ho la conferma che la macchina di Colab sia spenta. Controlla su colab.research.google.com, in Runtime > Gestisci sessioni.",
    "Google Colab needs Python 3.12 or later on this PC.":
        "Google Colab richiede Python 3.12 o successivo su questo PC.",
    "Installing the Colab tools":
        "Installo gli strumenti di Colab",
    "Could not install the Colab tools: ":
        "Installazione degli strumenti di Colab non riuscita: ",
    "The Colab connection stopped: see runtime/colab/colab.log for details.":
        "Il collegamento a Colab si è interrotto: i dettagli sono in runtime/colab/colab.log.",
    "Google sign-in could not be saved: you will be asked again next time.":
        "Non ho potuto salvare l'accesso a Google: ti verrà richiesto la prossima volta.",
    "The AI model cannot be downloaded: {e}. It may have been removed: choose another one in the .env file.":
        "Non riesco a scaricare il modello AI: {e}. Forse è stato rimosso: scegline un altro nel file .env.",
    "The site does not declare the model size: write it in its SIZE line in the .env file.":
        "Il sito non dichiara la dimensione del modello: scrivila nella sua riga SIZE nel file .env.",
    "The file is no longer available ({e}): {url}. If it is the AI model, choose another one in the .env file.":
        "Il file non è più disponibile ({e}): {url}. Se è il modello AI, scegline un altro nel file .env.",
    "Loading the AI model into memory":
        "Carico il modello AI in memoria",
    "Signed in to Google":
        "Accesso a Google riuscito",
    "GPU ready: {name}":
        "GPU pronta: {name}",
    "Preparing the Colab machine":
        "Preparo la macchina di Colab",
    "AI model loaded: {n:.0%} on the graphics card":
        "Modello AI caricato: {n:.0%} sulla scheda video",
    "Translating the first lines...":
        "Traduco le prime righe...",
    "Preparing the AI":
        "Preparo l'AI",
    "Everything is already translated in this output folder: the AI was not started.":
        "In questa cartella di output è già tutto tradotto: l'AI non è stata avviata.",
    "Sign in with Google": "Accedi con Google",
    "Not signed in": "Accesso non effettuato",
    "Cancel": "Annulla",
}
