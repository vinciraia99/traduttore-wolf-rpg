"""Testi dell'interfaccia: nel codice sono in inglese, qui c'è la versione italiana.

T("...") restituisce il testo nella lingua scelta; prova.py controlla che non ne manchi nessuno.
"""
NAMES = {"en": "English", "it": "Italiano"}
lang = "en"


def T(text, **values):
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
    "The AI runs on your PC: game text is never sent to anyone.":
        "L'AI lavora sul tuo PC: i testi del gioco non vengono inviati a nessuno.",
    "Game language": "Lingua del gioco",
    "Translate into": "Traduci in",
    "Notes about the game (optional, but they improve the result a lot)":
        "Note sul gioco (facoltative, ma migliorano molto il risultato)",
    "Who the characters are, whether they are male or female, the tone of the story.":
        "Chi sono i personaggi, se sono maschi o femmine, che tono ha la storia.",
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
    "Loading the model: the first line takes a few seconds...":
        "Carico il modello: la prima frase richiede qualche secondo...",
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
    "Downloading UberWolf": "Scarico UberWolf",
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
}
