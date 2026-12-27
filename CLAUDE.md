# WOLF RPG Translator

Windows and Linux app (Python + tkinter, standard library only; Linux also needs `zstandard` to unpack Ollama) that translates WOLF RPG Editor games with a local model on portable Ollama. The project focuses on translating into Italian: quality work and tests target it first, the other languages stay available. The README has Italian first, then English; interface texts are written in English in the code with an Italian table. Update both languages in the interface and in the README. Code comments and docstrings are in Italian.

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
- `ai.py`: downloads and verifies (SHA-256) Ollama and the model into `runtime/`; starts and stops the server on port 11535.
- `colab.py`: Google Colab with the same interface as `ai.Runtime`. Installs the official CLI in `runtime/colab` and talks to `colab_remoto.py` in JSON lines.
- `colab_remoto.py`: separate process that signs in, turns the machine on and off, and runs `ai.py` on it. `REMOTE_FILES` must list every module `ai.py` imports; `prova.py` checks it.
- `app.pyw`: five-step wizard. Work runs in a thread and talks to the window only through `self.q`.
- `ortografia.py`: misspelled words according to the system dictionary (Windows COM spell checker, `hunspell` on Linux). `None` means no dictionary: then the AI decides.
- `lingua.py`: `T("English text", name=value)` and the Italian table. Call `T` when the text is shown, never at import time.
- `prova.py`: builds two fake games (2.x and 3.5) and checks the whole path.
- `Start.bat`, `start.sh`: launchers. `start.sh` creates `.venv` and installs `requirements.txt`.
- `vendor/`: UberWolfCli with its MIT license, kept in the repository.
- `downloads.json`: Ollama and UberWolf versions, sizes and hashes. `aggiorna.py` updates it.
- `aggiorna.py`, `.github/workflows/components.yml`: weekly check. Ollama is downloaded, verified and discarded, and its version changes only if the current one no longer downloads; UberWolf follows the latest release. Changes arrive as a pull request, never directly on `main`.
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
- The Colab machine must always be turned off: on completion, stop, error, and when the app disappears (end of input in `colab_remoto.py`).
- The local AI stays the default choice.
- `runtime/`, `impostazioni.json` and any game content stay out of the repository.

## Lessons learned

- With Ollama use `format: "json"`, not a schema: with a schema the default model falls into endless repetition.
- "token repeat limit reached" is an invalid answer to retry (rising temperature and penalty), not a fatal error.
- Reject any translation that still contains Japanese characters.
- Run UberWolfCli on the game executable first (it finds the key), then on the single archives. The exit code is not enough: what matters is that `BasicData` appears.
- On Linux, Windows programs (UberWolfCli, the game) go through Wine with `Z:\` paths: UberWolfCli reads arguments starting with `/` as options.
- `colab_remoto.py` uses private functions of `google-colab-cli`: its version is pinned in `colab.py`; check sign-in and shutdown before raising it.
- Fonts already follow Windows scaling, pixel sizes do not: wrap them in `self.px()`.
- Models are defined in `.env`, read by `ai.py`. It is public and versioned on purpose (models can disappear, users must be able to replace them): never put secrets in it. It is also copied to the Colab machine.
- `.env` has one block per model (`MODEL_<n>_...`), from the smallest to the largest, all uncensored. `ai.best_model` picks the last one that fits the card. The automatic choice is saved as an empty string in the settings.
- Before translating, `Project.understand` works out story, characters (with gender) and recurring words, and keeps them in the memory file. The user's notes and glossary win over them.
- The 12B model misspells some words the same way at any temperature ("seminigrato" for "seminterrato"): `Project._proof` replaces single words, `_proofed` retranslates the line when no replacement is valid.
- An AI proofreading pass over the finished translation was tried: it missed the real errors and added new ones.
