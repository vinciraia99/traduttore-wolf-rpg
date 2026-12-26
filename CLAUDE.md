# WOLF RPG Translator

Windows and Linux app (Python + tkinter, standard library only; Linux also needs `zstandard` to unpack Ollama) that translates WOLF RPG Editor games with a local model on portable Ollama. English is the main language, Italian the second: update both in the interface and in the README. Code comments and docstrings are in Italian.

## Commands

```powershell
python prova.py                      # self-test with fake games and a simulated AI, a few seconds
python prova.py gemma4-hauhau:12b    # same with the real AI: downloads it if missing, uses the GPU
py -3 app.pyw                        # run the app with errors visible in the console
```

Run `python prova.py` after every change: it also checks that every interface text has its Italian version.

## Files

- `wolf.py`: reads and rewrites `.mps`, `CommonEvent.dat` and databases (`.dat` + `.project`). Formats 2.x (cp932) and 3.x (UTF-8, LZ4 since 3.5).
- `traduci.py`: `check_game`/`check_out`, the `Ollama` client, `Project` (copy, analysis, translation, memory, writing and reading back).
- `ai.py`: downloads and verifies (SHA-256) Ollama, the model and UberWolfCli into `runtime/`; starts and stops the server on port 11535.
- `app.pyw`: five-step wizard. Work runs in a thread and talks to the window only through `self.q`.
- `lingua.py`: `T("English text", name=value)` and the Italian table. Call `T` when the text is shown, never at import time.
- `prova.py`: builds two fake games (2.x and 3.5) and checks the whole path.
- `Start.bat`, `start.sh`: launchers. `start.sh` creates `.venv` and installs `requirements.txt`.
- `docs/`: README screenshots, taken with an invented game and neutral paths.

## Rules not to break

- The original game folder is read-only: work happens on the copy.
- `WolfFile.build` replaces only the edited strings; everything else must stay byte-identical.
- Text also used as an internal key (comparisons, file names, database lookups) is not translated.
- `<x0>` are formatting codes, `<v0>` are variables standing for a name or number: all of them must come back in the answer.
- Fragments starting with `'s ` are pieces of a sentence the game joins to a name: they are handled separately (`FRAGMENT`).
- cp932 has no accented letters: in 2.x games text goes through `clean_for`.
- Language names such as `Italiano` or `Giapponese` are internal values used in settings and memory file names: only their labels are translated.
- Memory: `_traduzione/memoria_<language>.json` in the output. `memoria.json` is the old name, Italian only, and must still be read.
- `runtime/`, `impostazioni.json` and any game content stay out of the repository.

## Lessons learned

- With Ollama use `format: "json"`, not a schema: with a schema the default model falls into endless repetition.
- "token repeat limit reached" is an invalid answer to retry (rising temperature and penalty), not a fatal error.
- Reject any translation that still contains Japanese characters.
- Run UberWolfCli on the game executable first (it finds the key), then on the single archives. The exit code is not enough: what matters is that `BasicData` appears.
- On Linux, Windows programs (UberWolfCli, the game) go through Wine with `Z:\` paths: UberWolfCli reads arguments starting with `/` as options.
- Fonts already follow Windows scaling, pixel sizes do not: wrap them in `self.px()`.
- The default model comes from a GGUF imported with `ollama create`; to change it, update URL, size and hash in `ai.py`.
