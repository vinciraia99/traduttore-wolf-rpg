# Traduttore WOLF RPG

App Windows (Python + tkinter, solo libreria standard) che traduce giochi WOLF RPG Editor con un modello locale su Ollama portable. Interfaccia, commenti e messaggi sono in italiano; il README è bilingue: aggiorna sempre entrambe le lingue.

## Comandi

```powershell
python prova.py                      # autotest con giochi finti e AI simulata, pochi secondi
python prova.py gemma4-hauhau:12b    # lo stesso con l'AI vera: la scarica se manca, usa la GPU
py -3 app.pyw                        # avvia l'app con gli errori visibili in console
```

Esegui `python prova.py` dopo ogni modifica a `wolf.py` o `traduci.py`.

## File

- `wolf.py`: legge e riscrive `.mps`, `CommonEvent.dat`, database (`.dat` + `.project`). Formati 2.x (cp932) e 3.x (UTF-8, LZ4 dalla 3.5).
- `traduci.py`: `check_game`/`check_out`, client `Ollama`, `Project` (copia, analisi, traduzione, memoria, scrittura e rilettura).
- `ai.py`: scarica e verifica (SHA-256) Ollama, modello e UberWolfCli in `runtime/`; avvia e chiude il server sulla porta 11535.
- `app.pyw`: procedura a cinque passi. Il lavoro gira in un thread e parla con la finestra solo tramite `self.q`.
- `prova.py`: crea due giochi finti (2.x e 3.5) e controlla l'intero percorso.

## Regole da non rompere

- La cartella del gioco originale è in sola lettura: si lavora sulla copia.
- `WolfFile.build` sostituisce solo le stringhe modificate; tutto il resto deve restare identico byte per byte.
- I testi usati anche come chiavi interne (confronti, nomi di file, ricerche nel database) non si traducono.
- `<x0>` sono codici di formato, `<v0>` variabili che stanno al posto di un nome o numero: devono tornare tutti nella risposta.
- I frammenti che iniziano con `'s ` sono pezzi di frase uniti a un nome dal gioco: hanno una gestione a parte (`FRAGMENT`).
- cp932 non ha le lettere accentate: nei giochi 2.x i testi passano da `clean_for`.
- Memoria: `_traduzione/memoria_<lingua>.json` nell'output. `memoria.json` è il vecchio nome, solo italiano, e va ancora letto.
- `runtime/`, `impostazioni.json` e qualunque contenuto di giochi non vanno nel repository.

## Cose imparate

- Con Ollama usare `format: "json"`, non uno schema: con lo schema il modello predefinito entra in ripetizione infinita.
- "token repeat limit reached" è una risposta non valida da ritentare (temperatura e penalità crescenti), non un errore fatale.
- Va rifiutata ogni traduzione che contiene ancora caratteri giapponesi.
- UberWolfCli va prima lanciato sull'eseguibile del gioco (trova la chiave), poi sui singoli archivi. Il codice di uscita non basta: conta che compaia `BasicData`.
- Il modello predefinito viene da un GGUF importato con `ollama create`; per cambiarlo aggiorna URL, dimensione e hash in `ai.py`.
