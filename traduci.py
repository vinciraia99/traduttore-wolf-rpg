"""Estrazione dei testi, traduzione con Ollama e reinserimento nel gioco."""
import csv
import json
import os
import re
import shutil
import subprocess
import unicodedata
import urllib.error
import urllib.request
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import wolf
from lingua import T

BASE = Path(__file__).resolve().parent
CATEGORIES = {
    "dialogo": "Dialogue",
    "scelta": "Choices",
    "immagine": "On-screen text",
    "variabile": "Text in variables",
    "argomento": "Text passed to events",
    "database": "Database (items, menus, descriptions)",
}
# I nomi italiani sono i valori interni (impostazioni e file di memoria): non cambiarli
LANGS = {"Italiano": "Italian", "Inglese": "English", "Spagnolo": "Spanish",
         "Francese": "French", "Tedesco": "German"}
SOURCES = {"Automatica": "Automatic", "Giapponese": "Japanese", "Inglese": "English"}


class Stopped(Exception):
    pass


# ------------------------------------------------------------------ testo

CODE = re.compile(r"\\[A-Za-z_]*[-+]?\[(?:[^\[\]]|\[(?:[^\[\]]|\[[^\[\]]*\])*\])*\]"
                  r"|\\A[+-]|\\[A-Za-z]|\\[^\w\s]|<[CRL]>")
# Codici che il gioco sostituisce con un nome o un numero: fanno parte della frase
VARIABLE = re.compile(r"\\(c?self|v|s|udb|cdb|sdb|sys|sysS|n)\[")
FRAGMENT = re.compile(r"['’]s\s+(?=\w)")
LOOP = re.compile(r"(.{4,60}?)\1{3,}", re.S)
RUBY = re.compile(r"\\r\[([^,\[\]]*),[^\[\]]*\]")
JAPANESE = re.compile(r"[\u3041-\u3096\u30a1-\u30fa\u3400-\u9fff\uff66-\uff9d]")
KANA = re.compile(r"[\u3041-\u3096\u30a1-\u30fa\uff66-\uff9d]")
FILENAME = re.compile(r"[\\/]|\.(png|jpe?g|bmp|gif|ogg|mp3|wav|midi?|mps|txt|dat|wolf|ttf|otf|avi|mp4|ini|exe|sav)\b", re.I)
HEADER = re.compile(r"^(.{1,40}?)([:：])\s*$|^(【)(.{1,30})(】)\s*$")
SENTENCE_END = tuple("。！？!?.…」』）)♪―\"")


def width(text):
    """Larghezza in mezze colonne: i caratteri giapponesi ne occupano due."""
    total = 0
    for m in CODE.findall(text):
        if VARIABLE.match(m):
            total += 6                          # variabile: lunghezza stimata
    for ch in CODE.sub("", text):
        total += 2 if unicodedata.east_asian_width(ch) in "WF" else 1
    return total


def wrap(text, limit):
    lines = []
    for para in text.split("\n"):
        cur = ""
        for word in para.split(" "):
            trial = f"{cur} {word}" if cur else word
            if cur and width(trial) > limit:
                lines.append(cur)
                cur = word
            else:
                cur = trial
        lines.append(cur)
    return "\n".join(lines)


def reflow(text):
    """Unisce gli a capo messi solo per far stare il testo nella finestra."""
    out = ""
    for line in text.split("\n"):
        if not out:
            out = line
            continue
        prev = CODE.sub("", out).rstrip()
        if not prev or not line.strip() or prev.endswith(SENTENCE_END) or line.startswith((" ", "\u3000", "・", "-", "「", "『")):
            out += "\n" + line
        else:
            out += ("" if width(prev[-1]) == 2 else " ") + line
    return out


def split_text(text, message):
    """-> (prefisso da non toccare, nome di chi parla, forma del nome, corpo)"""
    text = RUBY.sub(r"\1", text.replace("\r\n", "\n"))
    prefix = ""
    while message and (m := re.match(r"@-?\d+[^\n]*\n", text)):
        prefix += m[0]
        text = text[m.end():]
    first, sep, rest = text.partition("\n")
    if message and sep and rest.strip():
        codes = ""
        while m := CODE.match(first):
            codes += m[0]
            first = first[m.end():]
        if m := HEADER.match(first):
            if m[1]:
                name, form = m[1], codes + "{}" + m[2] + "\n"
            else:
                name, form = m[4], codes + "【{}】\n"
            return prefix, name, form, rest
    return prefix, "", "", text


def protect(text):
    """Sostituisce i codici con segnaposto; quelli ai bordi vengono tolti del tutto."""
    head = tail = ""
    while (m := re.match(r"\s+", text) or CODE.match(text)) and not VARIABLE.match(m[0]):
        head += m[0]
        text = text[m.end():]
    # "'s Attack rose!": il gioco lo attacca a un nome -> "Slime: l'attacco è salito!"
    if m := FRAGMENT.match(text):
        head += ": "
        text = text[m.end():]
    while True:
        ends = [m for m in CODE.finditer(text) if m.end() == len(text) and not VARIABLE.match(m[0])]
        if ends:
            cut = ends[0].start()
        elif text != text.rstrip():
            cut = len(text.rstrip())
        else:
            break
        tail = text[cut:] + tail
        text = text[:cut]
    codes = []

    def sub(m):
        codes.append(m[0])
        return f"<{'v' if VARIABLE.match(m[0]) else 'x'}{len(codes) - 1}>"
    return head, CODE.sub(sub, text), tail, codes


def clean_for(text, utf8):
    """Rende il testo scrivibile nella codifica del gioco."""
    for a, b in {"“": '"', "”": '"', "’": "'", "‘": "'", "…": "...", "–": "-", "—": "-", "\u00a0": " "}.items():
        text = text.replace(a, b)
    if utf8:
        return "".join(c for c in text if ord(c) < 0x10000)
    out = []
    for i, ch in enumerate(text):
        try:
            ch.encode("cp932")
            out.append(ch)
            continue
        except UnicodeEncodeError:
            pass
        base = unicodedata.normalize("NFD", ch)
        plain = "".join(c for c in base if not unicodedata.combining(c))
        # Shift-JIS non ha le lettere accentate: a fine parola "è" diventa "e'"
        last = i + 1 == len(text) or not text[i + 1].isalpha()
        out.append(plain + ("'" if last and plain != ch and ch.lower() in "àèéìòù" else ""))
    return "".join(out).encode("cp932", "replace").decode("cp932")


# ------------------------------------------------------------- estrazione

@dataclass
class Unit:
    file: str
    where: str
    cat: str
    s: object                 # wolf.Str
    prefix: str
    name: str
    form: str
    body: str


def is_text(text, cat, lang):
    plain = CODE.sub("", text).strip()
    if lang == "Giapponese":
        if not JAPANESE.search(plain):
            return False
        return cat in ("dialogo", "scelta") or not FILENAME.search(plain)
    if JAPANESE.search(plain) or not re.search(r"[A-Za-z]{2}", plain):
        return False
    if cat in ("dialogo", "scelta"):
        return True
    if FILENAME.search(plain):
        return False
    # In inglese i nomi interni somigliano ai testi: si accettano solo le frasi
    return bool(re.search(r"[A-Za-z]{2,}[,']? +[A-Za-z]", plain))


def candidates(f, rel):
    """Coppie (dove, categoria, stringa) e insieme dei testi usati come chiavi."""
    found, keys = [], set()
    if isinstance(f, wolf.DatabaseFile):
        for t in f.types:
            for row, fld, s in t.values:
                if fld.kind == 0:
                    found.append((f"{t.name} / {row} / {fld.name}", "database", s))
                else:
                    keys.add(s.text)
        return found, keys
    for where, cmds in f.events:
        for c in cmds:
            strs = c.strings
            if c.code == 101:
                found += [(where, "dialogo", s) for s in strs[:1]]
            elif c.code == 102:
                found += [(where, "scelta", s) for s in strs]
            elif c.code == 122:
                found += [(where, "variabile", s) for s in strs[:1]]
            elif c.code == 150:
                if c.args and (c.args[0] >> 4) & 7 == 2:
                    found += [(where, "immagine", s) for s in strs[:1]]
                else:
                    keys.update(s.text for s in strs)
            elif c.code == 210:
                found += [(where, "argomento", s) for s in strs]
            elif c.code == 300:
                keys.update(s.text for s in strs[:1])
                found += [(where, "argomento", s) for s in strs[1:]]
            elif c.code == 250:
                found += [(where, "database", s) for s in strs[:1]]
                keys.update(s.text for s in strs[1:])
            elif c.code not in (103, 106):
                # Confronti, etichette, suoni...: cambiarli romperebbe il gioco
                keys.update(s.text for s in strs)
    return found, keys


# ----------------------------------------------------------------- Ollama

class Ollama:
    def __init__(self, url="http://127.0.0.1:11434"):
        self.url = url.rstrip("/")

    def _open(self, path, body=None, timeout=900):
        data = None if body is None else json.dumps(body).encode()
        req = urllib.request.Request(self.url + path, data, {"Content-Type": "application/json"})
        try:
            return urllib.request.urlopen(req, timeout=timeout)
        except urllib.error.HTTPError as e:
            raise RuntimeError(f"Ollama: {e.read().decode(errors='replace')[:300]}") from None

    def alive(self):
        try:
            with self._open("/api/version", timeout=3) as r:
                return json.load(r).get("version")
        except (OSError, ValueError, RuntimeError):
            return None

    def models(self):
        with self._open("/api/tags", timeout=10) as r:
            return sorted(m["name"] for m in json.load(r)["models"])

    def pull(self, model, progress):
        with self._open("/api/pull", {"model": model}) as r:
            for line in r:
                d = json.loads(line)
                if "error" in d:
                    raise RuntimeError(d["error"])
                progress(d.get("status", ""), d.get("completed", 0), d.get("total", 0))

    def load(self, model):
        """Mette il modello in memoria e dice quanta parte sta sulla scheda video (da 0 a 1)."""
        # num_ctx uguale a quello di chat, altrimenti alla prima richiesta verrebbe ricaricato
        with self._open("/api/generate", {"model": model, "keep_alive": "30m", "stream": False,
                                          "options": {"num_ctx": 8192}}) as r:
            r.read()
        with self._open("/api/ps") as r:
            for m in json.load(r)["models"]:
                if m["name"] in (model, model + ":latest"):
                    return m.get("size_vram", 0) / (m.get("size") or 1)
        return 0

    def chat(self, model, system, user, temperature, limit=3000, penalty=1.0):
        # "json" e non uno schema: con lo schema alcuni modelli entrano in ciclo e ripetono parole
        body = {"model": model, "stream": False, "think": False, "format": "json", "keep_alive": "30m",
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
                "options": {"temperature": temperature, "num_ctx": 8192, "num_predict": limit,
                            "repeat_penalty": penalty}}
        try:
            with self._open("/api/chat", body) as r:
                return json.load(r)["message"]["content"]
        except RuntimeError as e:
            if "repeat limit" in str(e):
                return ""                       # modello incantato: conta come risposta non valida
            raise


# --------------------------------------------------------------- progetto

UBERWOLF = BASE / "vendor" / "UberWolfCli.exe"       # nella repository, con la sua licenza MIT
ARCHIVES = {".wolf", ".data", ".pak", ".bin", ".assets", ".content", ".res", ".resource"}


def data_dir(root):
    for d in [root, *(p for p in root.iterdir() if p.is_dir())]:
        if (d / "BasicData").is_dir():
            return d
    return None


def packed_files(root):
    """Archivi dei dati: un solo Data.wolf, oppure Data/BasicData.wolf e simili."""
    root = Path(root)
    # Confronti senza maiuscole: su Linux "data" e "Data" sono cartelle diverse
    top = sorted(root.iterdir()) if root.is_dir() else []
    archives = lambda files: [p for p in files if p.suffix.lower() in ARCHIVES and p.is_file()]
    single = [p for p in archives(top) if p.stem.lower() == "data"]
    many = archives(p for d in top if d.name.lower() == "data" and d.is_dir() for p in sorted(d.iterdir()))
    return single + (many if any(p.stem.lower() == "basicdata" for p in many) else [])


def game_exe(root):
    names = {p.name.lower(): p for p in Path(root).iterdir()}
    return names.get("gamepro.exe") or names.get("game.exe")


def windows_command(exe, *paths):
    """Comando per un programma Windows; fuori da Windows passa da Wine."""
    if os.name == "nt":
        return [str(exe), *map(str, paths)]
    return ["wine", str(exe), *("Z:" + str(p).replace("/", "\\") for p in paths)]


def can_run_windows():
    return os.name == "nt" or shutil.which("wine") is not None


def check_game(game):
    """-> (utilizzabile, messaggio)"""
    game = Path(game)
    if not game.is_dir():
        return False, T("The game folder does not exist.")
    if data_dir(game):
        return True, T("WOLF RPG game recognized.")
    if packed_files(game):
        if not can_run_windows():
            return False, T("This game is packed: on Linux, install Wine to extract it.")
        return True, T("Packed WOLF RPG game: it will be extracted automatically.")
    return False, T("Data\\BasicData folder not found: is this a WOLF RPG Editor game?")


def check_out(game, out):
    game, out = Path(game).resolve(), Path(out).resolve()
    if out == game or game in out.parents or out in game.parents:
        return False, T("The output folder must be separate from the game folder.")
    marker = out / "_traduzione" / "progetto.json"
    if marker.exists():
        saved = json.loads(marker.read_text("utf-8"))["gioco"]
        if saved != str(game):
            return False, T("This folder already contains the translation of another game: {saved}", saved=saved)
        return True, T("Translation already started: it will resume where you left off.")
    if (out / "_traduzione" / "incompleto").exists():
        return True, T("The copy was interrupted last time: it will be completed.")
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        return False, T("The output folder is not empty: choose a new one.")
    return True, T("A translated copy will be created here. The original is not touched.")


class Project:
    def __init__(self, game, out, log=print, target="Italiano"):
        self.game, self.out, self.log = Path(game).resolve(), Path(out).resolve(), log
        self.work = self.out / "_traduzione"
        self.orig = self.work / "originali"
        self.memory = {"names": {}, "texts": {}}
        self.units, self.files, self.failed = [], {}, {}
        self.source, self.target = "", target
        self.line_width, self.max_lines = 50, 4

    # -- preparazione

    def prepare(self):
        for ok, message in (check_game(self.game), check_out(self.game, self.out)):
            if not ok:
                raise wolf.WolfError(message)
        marker = self.work / "progetto.json"
        if marker.exists():
            self.log(T("Resuming the work already started in this folder."))
        else:
            self.log(T("Copying the game to the output folder (the original is not touched)..."))
            started = self.work / "incompleto"
            self.work.mkdir(parents=True, exist_ok=True)
            started.touch()
            shutil.copytree(self.game, self.out, dirs_exist_ok=True)
            if not data_dir(self.out):
                self._unpack(UBERWOLF)
            data = data_dir(self.out)
            # Se restano gli archivi, il gioco leggerebbe quelli e non i file tradotti
            for p in packed_files(self.out):
                if p.with_suffix("").is_dir():
                    p.rename(p.with_name(p.name + ".bak"))
                else:
                    self.log(T("WARNING: {name} was not extracted, its text stays untranslated.", name=p.name))
            for f in wolf.find_files(data):
                for p in {f, f.with_suffix(".project")} if f.suffix == ".dat" else {f}:
                    if p.exists():
                        dest = self.orig / p.relative_to(data)
                        dest.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copy2(p, dest)
            marker.write_text(json.dumps({"gioco": str(self.game)}, ensure_ascii=False), "utf-8")
            started.unlink()
        self.data = data_dir(self.out)
        # Una memoria per lingua; "memoria.json" è quella, italiana, delle prime versioni
        self.mem_file = self.work / f"memoria_{self.target}.json"
        old = self.work / "memoria.json"
        for f in (self.mem_file, *([old] if self.target == "Italiano" else [])):
            if f.exists():
                self.memory = json.loads(f.read_text("utf-8"))
                break

    def _unpack(self, cli):
        if not cli.exists():
            raise wolf.WolfError(T("UberWolf is missing: it is needed to extract this game."))
        archives = packed_files(self.out)
        self.log(T("Extracting {n} archives with UberWolf...", n=len(archives)))
        exe = game_exe(self.out)
        # Prima come gioco intero (trova da solo la chiave), poi archivio per archivio
        for what in ([[exe]] if exe else []) + [archives]:
            res = subprocess.run(windows_command(cli, *what), cwd=cli.parent, stdin=subprocess.DEVNULL,
                                 capture_output=True, timeout=1800,
                                 creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            if data_dir(self.out):
                return
        detail = (res.stdout + res.stderr).decode(errors="replace").strip()[-400:]
        raise wolf.WolfError(T("UberWolf could not extract this game's data. ") + detail)

    # -- analisi

    def analyze(self, source="Automatica", cats=tuple(CATEGORIES)):
        found, keys = [], set()
        self.files, self.units = {}, []
        for path in wolf.find_files(self.orig):
            rel = str(path.relative_to(self.orig))
            try:
                f = wolf.open_file(path)
            except (wolf.WolfError, IndexError, OSError) as e:
                self.log(T("SKIPPED {rel}: {e}", rel=rel, e=e))
                continue
            self.files[rel] = f
            items, k = candidates(f, rel)
            keys |= k
            found += [(rel, *i) for i in items]
        if not self.files:
            raise wolf.WolfError(T("No readable files: the game may be protected (see README)."))
        if source == "Automatica":
            spoken = [s.text for _, _, c, s in found if c in ("dialogo", "scelta")]
            jp = sum(is_text(t, "dialogo", "Giapponese") for t in spoken)
            en = sum(is_text(t, "dialogo", "Inglese") for t in spoken)
            source = "Giapponese" if jp >= en else "Inglese"
        self.source = source
        keys = {k.strip() for k in keys}
        skipped = 0
        for rel, where, cat, s in found:
            if cat not in cats or not is_text(s.text, cat, source):
                continue
            if cat in ("variabile", "argomento", "database") and s.text.strip() in keys:
                skipped += 1
                continue
            self.units.append(Unit(rel, where, cat, s, *split_text(s.text, cat == "dialogo")))
        lines = [ln for u in self.units if u.cat == "dialogo" for ln in u.body.split("\n")]
        if lines:
            widths = sorted(map(width, lines))
            self.line_width = max(30, widths[int(len(widths) * .98)])
            counts = sorted((u.form + u.body).rstrip("\n").count("\n") + 1 for u in self.units if u.cat == "dialogo")
            self.max_lines = max(3, counts[int(len(counts) * .98)])
        n = Counter(u.cat for u in self.units)
        kinds = ", ".join(f"{T(CATEGORIES[c])}: {n[c]}" for c in CATEGORIES if n[c])
        self.log(T("Source language: {lang}. Files read: {files}. Lines: {lines} ({kinds}).", lang=T(SOURCES[source]),
                   files=len(self.files), lines=len(self.units), kinds=kinds))
        if skipped:
            self.log(T("Lines excluded because the game also uses them as internal keys: {n}.", n=skipped))
        return n

    # -- traduzione

    def save_memory(self):
        tmp = self.work / "memoria.tmp"
        tmp.write_text(json.dumps(self.memory, ensure_ascii=False, indent=1), "utf-8")
        tmp.replace(self.mem_file)

    def pending(self):
        """Gruppi di testi diversi ancora da tradurre, uno per evento."""
        groups, seen = {}, set(self.memory["texts"])
        for u in self.units:
            key = reflow(u.body)
            if key in seen or not is_text(key, "dialogo", self.source):
                continue
            seen.add(key)
            groups.setdefault((u.file, u.where if u.cat != "database" else ""), []).append((key, u))
        return groups

    def _faulty(self):
        return [k for k, v in self.memory["texts"].items() if JAPANESE.search(v)
                or (FRAGMENT.match(k) and not v.startswith(": "))]

    def todo(self, glossary=()):
        """Vero se resta qualcosa da tradurre: altrimenti è inutile accendere l'AI."""
        speakers = {CODE.sub("", u.name).strip() for u in self.units if u.name} - {""}
        return bool(self.pending() or self._faulty() or speakers - set(self.memory["names"]) - set(glossary))

    def translate(self, client, model, glossary=None, notes="",
                  progress=lambda *a: None, stop=lambda: False, batch=12):
        self.client, self.model = client, model
        self.glossary, self.notes = dict(glossary or {}), notes
        self.failed = {}
        # Rifà le traduzioni salvate da versioni precedenti con ideogrammi o frammenti sbagliati
        old = self._faulty()
        for k in old:
            del self.memory["texts"][k]
        if old:
            self.log(T("Faulty translations that will be redone: {n}.", n=len(old)))
        speakers = dict.fromkeys(CODE.sub("", u.name).strip() for u in self.units if u.name)
        self.memory["names"].update({n: self.glossary[n] for n in speakers if n in self.glossary})
        names = [n for n in speakers if n and n not in self.memory["names"]]
        groups = self.pending()
        total = len(names) + sum(map(len, groups.values()))
        done = 0
        self.log(T("To translate: {n} different lines.", n=total))
        try:
            for i in range(0, len(names), 20):
                if stop():
                    raise Stopped
                part = [{"text": n, "kind": "character name", "who": "", "max": 0} for n in names[i:i + 20]]
                for n, t in zip(names[i:i + 20], self._batch(part, [])):
                    if t:
                        self.memory["names"][n] = t.replace("\n", " ")
                done += len(part)
                progress(done, total, "", "")
            for items in groups.values():
                recent = []
                for i in range(0, len(items), batch):
                    if stop():
                        raise Stopped
                    chunk = items[i:i + batch]
                    ask = [{"text": k, "kind": CATEGORIES[u.cat] if u.cat != "dialogo" else "dialogue",
                            "who": self.memory["names"].get(CODE.sub("", u.name).strip(), u.name),
                            "max": self._budget(u)} for k, u in chunk]
                    for (key, u), t in zip(chunk, self._batch(ask, recent[-4:])):
                        done += 1
                        if t:
                            self.memory["texts"][key] = t
                            recent.append((key, t))
                            progress(done, total, key, t)
                        else:
                            self.failed[key] = T("invalid translation: original kept")
                            self.log(T("Failed: {text!r}", text=key[:60]))
                    self.save_memory()
        finally:
            self.save_memory()

    def _budget(self, u):
        return self.line_width * max(1, self.max_lines - bool(u.name)) if u.cat == "dialogo" else 0

    def _batch(self, items, recent):
        """Traduce un gruppo; quello che non supera i controlli viene ritentato da solo."""
        parts = [protect(i["text"]) for i in items]
        results = [None] * len(items)
        self._ask(range(len(items)), items, parts, results, recent, .2)
        for n, it in enumerate(items):
            # Ogni tentativo scoraggia di più le ripetizioni; l'ultimo è senza contesto
            for temp, penalty, ctx in ((.1, 1.0, recent), (.5, 1.15, recent), (.8, 1.3, [])):
                if results[n] is None:
                    self._ask([n], items, parts, results, ctx, temp, penalty=penalty)
            if results[n] and it["max"] and wrap(results[n], self.line_width).count("\n") + 1 > it["max"] // self.line_width:
                short = list(results)
                short[n] = None
                self._ask([n], items, parts, short, recent, .3, f" Be concise: at most {it['max'] * 85 // 100} characters.")
                if short[n] and width(short[n]) < width(results[n]):
                    results[n] = short[n]
        return results

    def _ask(self, idx, items, parts, results, recent, temp, extra="", penalty=1.0):
        lang = LANGS.get(self.target, self.target)
        payload = []
        for n in idx:
            entry = {"id": n, "kind": items[n]["kind"], "text": parts[n][1]}
            if items[n]["who"]:
                entry["speaker"] = items[n]["who"]
            payload.append(entry)
        text = " ".join(p["text"] for p in payload)
        terms = {**self.memory["names"], **self.glossary}
        terms = {k: v for k, v in terms.items() if k and k in text}
        src = {"Giapponese": "Japanese", "Inglese": "English"}[self.source]
        tags = "- The source has no tags: never add any.\n"
        if re.search(r"<[xv]\d+>", text):
            tags = (
                "- Tags like <x0> are game codes: copy every tag unchanged, once, at the matching point.\n"
                "- Tags like <v0> become a name or a number in the game: use them as a word of the sentence, with "
                "normal spaces around them, e.g. '<v0>は剣を拾った' => '<v0> picked up the sword' in the target language.\n")
        system = (
            f"You are an expert video game localizer translating a story-driven game from {src} into {lang}. "
            f"Write natural, idiomatic {lang} as a native speaker would say it, matching each character's tone. "
            "Lines are consecutive, so use the others as context.\n"
            "Rules:\n"
            '- Answer only with JSON in this form: {"items": [{"id": 0, "text": "translation"}]}\n'
            "- Return exactly one item for each id, translated and never merged with others.\n"
            + tags +
            "- Keep line breaks only where the source has them. Add no notes or explanations.\n"
            "- Menu entries, choices and item names must stay short.\n"
            f"- Do not leave any {src} words untranslated, except proper names, written in Latin letters." + extra)
        if self.notes.strip():
            system += "\nAbout this game: " + self.notes.strip()
        if terms:
            system += "\nAlways use these translations: " + "; ".join(f"{k} = {v}" for k, v in terms.items())
        user = ""
        if recent:
            user = "Previous lines (context only):\n" + "\n".join(f"{a} => {b}" for a, b in recent) + "\n\n"
        user += "Translate:\n" + json.dumps({"items": payload}, ensure_ascii=False)
        # Tetto proporzionato al testo: qualche modello a volte non si ferma più
        limit = 120 + sum(40 + 3 * len(p["text"]) for p in payload)
        raw = self.client.chat(self.model, system, user, temp, min(limit, 4000), penalty)
        try:
            answer = {int(i["id"]): str(i["text"]) for i in json.loads(raw)["items"]}
        except (ValueError, KeyError, TypeError):
            return
        for n in idx:
            if n in answer and results[n] is None:
                results[n] = self._check(answer[n], parts[n])

    def _check(self, text, part):
        head, source, tail, codes = part
        text = text.replace("\r", "").replace("\\n", "\n").replace("\\", "").strip()
        tags = re.findall(r"<[xv](\d+)>", text)
        if not text or sorted(tags, key=int) != [str(i) for i in range(len(codes))]:
            return None
        if JAPANESE.search(text):
            return None
        if len(text) > 60 + len(source) * 6:
            return None
        if LOOP.search(text) and not LOOP.search(source):
            return None
        return head + re.sub(r"<[xv](\d+)>", lambda m: codes[int(m[1])], text) + tail

    # -- scrittura

    def render(self, u, utf8):
        """-> (testo finale, avviso)"""
        key = reflow(u.body)
        body = self.memory["texts"].get(key)
        name = self.memory["names"].get(CODE.sub("", u.name).strip()) if u.name else None
        if body is None and name is None:
            return None, ""
        warn = ""
        if body is None:
            body = u.body
        else:
            body = clean_for(body, utf8)
            if u.cat == "dialogo":
                room = self.max_lines - (1 if u.name else 0)
                lines = wrap(body, self.line_width)
                if lines.count("\n") + 1 > room:
                    lines = wrap(body.replace("\n", " "), self.line_width)
                if lines.count("\n") + 1 > room:
                    warn = T("{n} rows, the window shows about {room}", n=lines.count(chr(10)) + 1, room=room)
                body = lines
            elif "\n" in u.body:
                body = wrap(body, max(20, *(width(ln) for ln in u.body.split("\n"))))
        header = u.form.replace("{}", clean_for(name, utf8)).replace("：", ":") if name else u.form.replace("{}", u.name)
        text = u.prefix + header + body
        return (text.replace("\n", "\r\n") if "\r\n" in u.s.text else text), warn

    def problems(self):
        """Testi da controllare: [(Unit, testo finale o None, motivo)]"""
        found = []
        for u in self.units:
            text, warn = self.render(u, self.files[u.file].utf8)
            key = reflow(u.body)
            if key not in self.memory["texts"] and is_text(key, "dialogo", self.source):
                warn = self.failed.get(key, T("not translated yet"))
            if warn:
                found.append((u, text, warn))
        return found

    def apply(self):
        """Scrive nel gioco i testi tradotti e rilegge i file per conferma."""
        edits, errors, written, samples = {}, [], 0, []
        for u in self.units:
            text, _ = self.render(u, self.files[u.file].utf8)
            if text is not None:
                edits.setdefault(u.file, {})[u.s.pos] = (u.s, text)
        for rel, f in self.files.items():
            dest, mine = self.data / rel, edits.get(rel, {})
            original = (self.orig / rel).read_bytes()
            dest.write_bytes(f.build(mine) if mine else original)
            try:
                again = candidates(wolf.open_file(dest), rel)[0]
                pairs = list(zip(candidates(f, rel)[0], again, strict=True))
                for (_, cat, a), (_, _, b) in pairs:
                    if b.text != (mine[a.pos][1] if a.pos in mine else a.text):
                        raise wolf.WolfError(T("text read back differs from what was written: {text!r}", text=b.text[:40]))
                    if a.pos in mine and cat == "dialogo" and len(samples) < 400:
                        samples.append((a.text, b.text))
                written += len(mine)
            except (wolf.WolfError, IndexError, ValueError) as e:
                dest.write_bytes(original)
                errors.append(f"{rel}: {e}")
                self.log(T("ERROR in {rel}, original restored: {e}", rel=rel, e=e))
        report, path = self.problems(), self.work / "da_controllare.csv"
        with open(path, "w", newline="", encoding="utf-8-sig") as fh:
            w = csv.writer(fh, delimiter=";")
            w.writerow(("File", T("Where"), T("Type"), T("Original"), T("Translation"), T("Reason")))
            w.writerows((u.file, u.where, T(CATEGORIES[u.cat]), u.s.text, t or "", why) for u, t, why in report)
        self.log(T("Lines written and verified: {n}. To check: {bad}.", n=written, bad=len(report)))
        return {"written": written, "files": sum(1 for r in edits if edits[r]), "problems": len(report),
                "errors": errors, "samples": samples, "report": path}
