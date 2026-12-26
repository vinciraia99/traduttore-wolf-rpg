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
from difflib import SequenceMatcher
from pathlib import Path

import lingua
import ortografia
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


# "Sigh..." detto da un personaggio è un verso: i modelli lo rendono con un nome ("Sospiro...")
SOUNDS = {"Italian": {"sigh": "uff", "pant": "anf", "gasp": "ah", "sob": "sob", "sniff": "snif", "snore": "ronf"}}

# Errori tipici che i modelli ripetono in una lingua
HINTS = {"Italian": "- \"X likes me\" is \"piaccio a X\", never \"X mi piace\". \"How dare you\" is \"come osi\". "
         "\"To beat a game\" is \"completare\". \"For your sake\" is \"per il tuo bene\", \"my, my\" is \"ma guarda\", \"whatever happens\" is \"qualunque cosa accada\", a \"key\" to press is \"tasto\", \"DATA 1\" on a save slot is \"DATI 1\".\n- A servant calls a girl of the family \"signorina\", not \"signora\" or \"padrona\".\n- Address one person with \"tu\"; use \"lei\" only when a servant, an employee "
         "or a stranger speaks to a superior, and keep it for the whole dialogue. Never use \"voi\" for one person.\n"}
# Come i personaggi si chiamano fra loro: se cambia da una frase all'altra si nota subito
ADDRESS = ("father mother dad mom mum mama papa mister miss missus mistress master milady madam sir lord doctor professor "
           "teacher boss").split()


class Stopped(Exception):
    pass


# ------------------------------------------------------------------ testo

CODE = re.compile(r"\\[A-Za-z_]*[-+]?\[(?:[^\[\]]|\[(?:[^\[\]]|\[[^\[\]]*\])*\])*\]"
                  r"|\\A[+-]|\\[A-Za-z]|\\[^\w\s]|<[CRL]>")
# Codici che il gioco sostituisce con un nome o un numero: fanno parte della frase
VARIABLE = re.compile(r"\\(c?self|v|s|udb|cdb|sdb|sys|sysS|n)\[")
FRAGMENT = re.compile(r"['’]s\s+(?=\w)")
LOOP = re.compile(r"(.{4,60}?)\1{3,}", re.S)
# Le parole con l'apostrofo ("dell'", "gliel'") sono abbreviazioni, non errori
WORD = re.compile(r"(?<![^\W_])[^\W\d_]{4,}(?!['’]?[^\W_])")
# Risate e versi: ogni gioco li scrive a modo suo
NOISE = re.compile(r"[aeiouàèéìòùh]+|(?:puf|cof|snif|brr|grr|sss|mmm|uff|anf|ronf)\w?")
# Il "voi" italiano a una persona sola: le indicazioni all'AI non bastano sempre
PLURAL = {"Italian": re.compile(r"\b(voi|vostr[oaie]|siete|siate|avete|abbiate|venite|dite|fate|andate|restate|\w{3,}(?:ate|ete|ite)(?:vi|mi|ci|l[oaie]))\b", re.I)}
# Pause e chiusure in mezzo a una parola ("KI\\.\\^LL ME"): lo spezzone non si può tradurre
PAUSE = re.compile(r"(?<=[A-Za-z])(?<!\\[A-Za-z])(?:\\[.^|!])+(?=[A-Za-z])")
RUBY = re.compile(r"\\r\[([^,\[\]]*),[^\[\]]*\]")
JAPANESE = re.compile(r"[\u3041-\u3096\u30a1-\u30fa\u3400-\u9fff\uff66-\uff9d]")
KANA = re.compile(r"[\u3041-\u3096\u30a1-\u30fa\uff66-\uff9d]")
EXTENSION = re.compile(r"\.(png|jpe?g|bmp|gif|ogg|mp3|wav|midi?|mps|txt|dat|wolf|ttf|otf|avi|mp4|ini|exe|sav)\b", re.I)
HEADER = re.compile(r"^(.{1,40}?)([:：])\s*$|^(【)(.{1,30})(】)\s*$")
SENTENCE_END = tuple("。！？!?.…」』）)♪―\">＞】")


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
        words = para.lstrip(" ").split(" ")
        cur = para[:len(para) - len(para.lstrip(" "))] + words[0]
        for word in words[1:]:
            trial = f"{cur} {word}"
            if cur.strip() and width(trial) > limit:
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
        if not prev or not line.strip() or prev.endswith(SENTENCE_END) or line.startswith((" ", "<", "\u3000", "・", "-", "「", "『")):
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
        # "Found a parody of a foreign fairy tale:" non è il nome di chi parla
        if (m := HEADER.match(first)) and (JAPANESE.search(first) or len((m[1] or m[4]).split()) <= 3):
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


def repause(source, text):
    """Rimette nella traduzione le pause che nell'originale stanno in mezzo a una parola, in proporzione."""
    size = len(CODE.sub("", source)) or 1
    for m in reversed([*PAUSE.finditer(source)]):
        seen, goal = 0, round(len(CODE.sub("", source[:m.start()])) / size * len(CODE.sub("", text)))
        at = len(text)
        for piece in re.finditer(CODE.pattern + r"|(.)", text, re.S):
            if seen >= goal:
                at = piece.start()
                break
            seen += piece[0] == piece[1]
        text = text[:at] + m[0] + text[at:]
    return text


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
    who: frozenset = frozenset()     # personaggi che possono dire la frase, secondo il volto mostrato

    @property
    def key(self):
        """Il testo da tradurre. Nelle scritte a schermo gli a capo separano voci diverse: restano."""
        return self.body if self.cat == "immagine" else reflow(self.body)

    @property
    def speakers(self):
        name = CODE.sub("", self.name).strip()
        return frozenset({name}) if name else self.who


def is_path(plain, cat):
    """Nome di file o cartella. Una barra tra parole vere ("Music/Effects by ...") non basta."""
    if EXTENSION.search(plain):
        return True
    return bool(re.search(r"[\\/]", plain)) and not (cat in ("immagine", "database") and re.search(r"\s", plain))


def is_text(text, cat, lang):
    plain = CODE.sub("", text).strip()
    if lang == "Giapponese":
        if not JAPANESE.search(plain):
            return False
        return cat in ("dialogo", "scelta") or not is_path(plain, cat)
    if JAPANESE.search(plain) or not re.search(r"[A-Za-z]{2}", plain):
        return False
    if cat in ("dialogo", "scelta"):
        return True
    if is_path(plain, cat):
        return False
    if cat == "immagine":                      # è sempre visibile, tranne i comandi come <SQUARE>
        return not re.fullmatch(r"<[A-Z]+>", plain)
    # "DATA 0\\cself[30]": parola, spazio e numero messo dal gioco. I nomi interni non hanno spazi
    if re.fullmatch(r"[A-Za-z]{3,}:? 0?\\c?self\[\d+\]", text):
        return True
    # In inglese i nomi interni somigliano ai testi: si accettano solo le frasi
    return bool(re.search(r"[A-Za-z]{2,}[,']? +[A-Za-z]", plain))


def single_words(found):
    """Posti (tabelle, campi, parametri) che in inglese contengono frasi e mai nomi interni.

    Lì sono testi anche le parole sole come "Yes", "Save" o "Salt", che altrove si scartano.
    """
    good, bad = Counter(), Counter()
    for _, _, cat, s, slots, _ in found:
        plain = CODE.sub("", s.text).strip()
        if plain and not JAPANESE.search(plain):
            (good if is_text(s.text, cat, "Inglese") else
             bad if is_path(plain, cat) or "_" in plain else Counter()).update(slots)
    # Una tabella intera è meno affidabile di un campo solo: deve avere più di una frase
    return {p for p, n in good.items() if not bad[p] and n > (p[-1] is None)}


ITEMS = re.compile(r"アイテム|道具|武器|防具|装備|item|weapon|armor|tool", re.I)
PRONOUN = re.compile(r"\b(he|she|him|her|his|hers|girl|boy|man|woman|lady|guy|sister|brother|miss|mrs?)\b|彼|娘|息子|姉|妹|兄|弟|様|君|ちゃん", re.I)
FACE_TABLE = re.compile(r"顔|立ち?絵|キャラ|人物|face|chara", re.I)
PORTRAITS = re.compile(r"顔|立ち?絵|face", re.I)
SIGNED = 1 << 31


def base_name(label):
    """Il personaggio senza l'espressione: "[セピア]父(ヒステリー)" -> "父"; "Aki (F)" resta com'è."""
    plain = CODE.sub("", label).strip()
    short = re.sub(r"^(\[[^\]]*\]|セピア_?)|[(（](?![FM][)）])[^)）]*[)）]?$", "", plain).strip()
    return short or plain


def called(c):
    """Evento comune chiamato da un comando, per numero (210) o per nome (300); altrimenti None."""
    if c.code == 210 and c.args and 500000 <= c.args[0] < 600000:
        return c.args[0]
    return c.strings[0].text if c.code == 300 and c.strings else None


def find_faces(files):
    """Evento comune che riceve il numero di chi parla prima dei messaggi.

    -> (evento, posizione del numero, nomi delle righe della tabella dei volti) oppure None
    """
    calls, messages = {}, 0
    for f in files:
        for _, cmds in getattr(f, "events", ()):
            last = {}                          # chiamate fatte dopo il messaggio precedente
            for c in cmds:
                if (event := called(c)) is not None:
                    last[event] = c.args[2:]
                elif c.code == 101:
                    messages += 1
                    for event, args in last.items():
                        calls.setdefault(event, []).append(args)
                    last = {}
    best = None
    for event, seen in calls.items():
        if len(seen) < max(3, messages * .3):
            continue
        for f in files:
            if not isinstance(f, wolf.DatabaseFile) or f.path.name.lower().startswith("sys"):
                continue
            for t in f.types:
                if not FACE_TABLE.search(t.name):
                    continue
                names = [base_name(s.text) for s in t.rows]
                for n in range(max(map(len, seen))):
                    ids = [a[n] for a in seen if len(a) > n and a[n] < SIGNED]
                    if len(set(ids)) < 2 or max(ids) >= len(names):
                        continue
                    if sum(bool(names[i]) for i in ids) < len(ids) * .9:
                        continue
                    score = bool(PORTRAITS.search(t.name)), len(set(ids))
                    if not best or score > best[0]:
                        best = score, (event, n + 2, names)
    return best and best[1]


def who_speaks(cmds, faces, portraits):
    """Per ogni comando, l'insieme dei personaggi che possono parlare in quel punto.

    Il volto cambia spesso dentro una condizione (protagonista maschio o femmina): dopo la
    condizione valgono entrambi.
    """
    now, stack, result = frozenset(), [], []
    for c in cmds:
        if faces and called(c) == faces[0] and len(c.args) > faces[1]:
            i = c.args[faces[1]]
            now = frozenset({faces[2][i]} - {""}) if i < len(faces[2]) else frozenset()
        elif c.code in (102, 111, 112):
            stack.append((now, []))
        elif c.code in (401, 402, 420, 421) and stack:
            stack[-1][1].append(now)           # il primo valore è quello prima dei rami
            now = stack[-1][0]
        elif c.code == 499 and stack:
            before, ends = stack.pop()
            ends = ends[1:] + [now]
            now = frozenset().union(*(ends if len(ends) > 1 else [before, *ends]))
        here = now
        if c.code == 101 and c.strings and (m := re.match(r"@(\d+)", c.strings[0].text)):
            if name := dict(enumerate(portraits)).get(int(m[1])):      # volto standard di WOLF RPG Editor
                here = frozenset({name})
        result.append(here if len(here) < 4 else frozenset())
    return result


def shown_rows(files):
    """Tabelle di cui il gioco legge e mostra i nomi delle righe: {(database, numero)}"""
    names = {0: "cdatabase", 1: "sysdatabase", 2: "database"}
    return {(names.get(c.args[3] >> 8 & 15), c.args[0]) for f in files for _, cmds in getattr(f, "events", ())
            for c in cmds if c.code == 250 and len(c.args) > 3 and c.args[2] == 0xFFFFFFFD}


def candidates(f, faces=None, portraits=(), shown=()):
    """[(dove, categoria, stringa, posti simili, chi parla)] e insieme dei testi usati come chiavi."""
    found, keys = [], set()
    if isinstance(f, wolf.ProjectFile):
        for n, t in enumerate(f.types):
            if (f.path.stem.lower(), n) in shown:
                found += [(f"{t.name} / {s.text}", "database", s, ((f.path.stem, n, None),), frozenset()) for s in t.rows]
        return found, keys
    if isinstance(f, wolf.DatabaseFile):
        for t in f.types:
            for row, fld, s in t.values:
                if fld.kind == 0:
                    slots = (f.path.stem, t.name, None), (f.path.stem, t.name, fld.name)
                    found.append((f"{t.name} / {row} / {fld.name}", "database", s, slots, frozenset()))
                else:
                    keys.add(s.text)
        return found, keys
    for where, cmds in f.events:
        for c, who in zip(cmds, who_speaks(cmds, faces, portraits)):
            strs = c.strings
            add = lambda cat, some, slot=None: found.extend(
                (where, cat, s, ((*slot, n),) if slot else (), who if cat == "dialogo" else frozenset())
                for n, s in enumerate(some))
            if c.code == 101:
                add("dialogo", strs[:1])
            elif c.code == 102:
                add("scelta", strs)
            elif c.code == 122:
                add("variabile", strs[:1])
            elif c.code == 150:
                if c.args and (c.args[0] >> 4) & 7 == 2:
                    add("immagine", strs[:1])
                else:
                    keys.update(s.text for s in strs)
            elif c.code == 210:
                add("argomento", strs, ("call", c.args[0] if c.args else ""))
            elif c.code == 300:
                keys.update(s.text for s in strs[:1])
                add("argomento", strs[1:], ("call", strs[0].text if strs else ""))
            elif c.code == 250:
                add("database", strs[:1])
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
        # names: chi parla, scritto nel messaggio; people: nome e genere di ogni personaggio;
        # terms: parole ricorrenti; context: trama ricavata dall'AI
        self.units, self.files, self.failed = [], {}, {}
        self.source, self.target = "", target
        self.faces, self.portraits, self.shown = None, (), set()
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

    def _candidates(self, f):
        return candidates(f, self.faces, self.portraits, self.shown)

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
        if not self.files:
            raise wolf.WolfError(T("No readable files: the game may be protected (see README)."))
        files = list(self.files.values())
        self.shown = shown_rows(files)
        for name in sorted({name for name, _ in self.shown if name}):
            for rel, f in [*self.files.items()]:
                if isinstance(f, wolf.DatabaseFile) and f.path.stem.lower() == name:
                    p = f.path.with_suffix(".project")
                    self.files[str(p.relative_to(self.orig))] = wolf.open_file(p)
        self.faces = find_faces(files)
        self.portraits = next(([base_name(s.text) for s in t.rows] for f in files
                               if isinstance(f, wolf.DatabaseFile) and f.path.stem.lower() == "sysdatabase"
                               for t in f.types if t.name == "顔グラフィック名"), ())
        for rel, f in self.files.items():
            items, k = self._candidates(f)
            keys |= k
            found += [(rel, *i) for i in items]
        if source == "Automatica":
            spoken = [s.text for _, _, c, s, *_ in found if c in ("dialogo", "scelta")]
            jp = sum(is_text(t, "dialogo", "Giapponese") for t in spoken)
            en = sum(is_text(t, "dialogo", "Inglese") for t in spoken)
            source = "Giapponese" if jp >= en else "Inglese"
        self.source = source
        keys = {k.strip() for k in keys}
        skipped = 0
        words = single_words(found) if source == "Inglese" else ()
        for rel, where, cat, s, slots, who in found:
            # In un posto fatto di frasi una parola sola vale come un dialogo: basta che sia una parola
            if cat not in cats or not (is_text(s.text, cat, source) or
                                       any(p in words for p in slots) and is_text(s.text, "dialogo", source)):
                continue
            if cat in ("variabile", "argomento", "database") and s.text.strip() in keys:
                skipped += 1
                continue
            self.units.append(Unit(rel, where, cat, s, *split_text(s.text, cat == "dialogo"), who))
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
            key = u.key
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
                  progress=lambda *a: None, stop=lambda: False, batch=12, stage=lambda text: None):
        self.client, self.model = client, model
        self.glossary, self.notes = dict(glossary or {}), notes
        self.failed, self.checked, self.stuck = {}, set(), set()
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
        if groups or names:
            self.understand(stage, stop)
        self.spoken = {}
        for u in self.units:
            self.spoken[u.key] = self.spoken.get(u.key, frozenset()) | u.speakers
        same = {PAUSE.sub("", k): t for k, t in self.memory["texts"].items() if not PAUSE.search(k)}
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
                    ask = [{"text": PAUSE.sub("", k), "kind": self._kind(u), "who": self._who(self.spoken[k]),
                            "max": self._budget(u)} for k, u in chunk]
                    # La stessa frase con le pause in punti diversi (scritte che tremano) si traduce una volta sola
                    new = [n for n, a in enumerate(ask) if a["text"] not in same and a["text"] not in
                           {b["text"] for b in ask[:n]}]
                    todo = [ask[n] for n in new]
                    for a, t in zip(todo, self._proofed(todo, self._batch(todo, recent[-4:]), recent[-4:]) if todo else ()):
                        if t:
                            same[a["text"]] = t
                    for (key, u), t in zip(chunk, [same.get(a["text"]) for a in ask]):
                        done += 1
                        if t:
                            t = self.memory["texts"][key] = repause(key, t)
                            recent.append((key, t))
                            progress(done, total, key, t)
                        else:
                            self.failed[key] = T("invalid translation: original kept")
                            self.log(T("Failed: {text!r}", text=key[:60]))
                    self.save_memory()
        finally:
            self.save_memory()

    # -- contesto

    def _json(self, system, user, field, limit=1500, empty=False):
        """Domanda all'AI con risposta JSON; se dopo tre tentativi non è valida restituisce None."""
        for temp, penalty in ((.2, 1.0), (.5, 1.1), (.8, 1.2)):
            try:
                value = json.loads(self.client.chat(self.model, system, user, temp, limit, penalty))[field]
            except (ValueError, KeyError, TypeError):
                continue
            if value or empty:
                return value
        return None

    def _sample(self, room=4000, parts=10):
        """Brani di dialogo presi lungo tutto il gioco, con chi parla."""
        lines = []
        for k, u in {u.key: u for u in self.units if u.cat == "dialogo"}.items():
            who = " / ".join(sorted(u.speakers))
            lines.append((f"{who}: " if who else "") + " ".join(CODE.sub("", k).split()))
        out = []
        for n in range(parts):
            size = 0
            for ln in lines[len(lines) * n // parts:len(lines) * (n + 1) // parts]:
                if (size := size + len(ln)) > room // parts:
                    break
                out.append(ln)
            out.append("---")
        return "\n".join(out)

    def _labels(self):
        """Nomi brevi scritti nel database: oggetti, luoghi, personaggi."""
        plain = (" ".join(CODE.sub("", u.key).split()) for u in self.units if u.cat == "database" and "\n" not in u.key)
        return list(dict.fromkeys(p for p in plain if 1 < len(p) <= 40))

    def _cast(self):
        """Nomi dei personaggi scritti nel database, se il gioco ha una tabella che li elenca."""
        names = {}
        for f in self.files.values():
            for t in f.types if isinstance(f, wolf.DatabaseFile) else ():
                if re.search(r"キャラ|人物|chara", t.name, re.I):
                    for _, fld, s in t.values:
                        if fld.kind == 0 and re.search("名|name", fld.name, re.I) and 0 < len(s.text) <= 30 \
                                and not is_path(s.text, "variabile"):
                            names[CODE.sub("", s.text).strip()] = 1
        return ", ".join(list(names)[:40])

    def understand(self, stage=lambda text: None, stop=lambda: False):
        """Prima di tradurre ricava trama, personaggi e parole ricorrenti. Quello che manca si salta."""
        def check():
            self.save_memory()
            if stop():
                raise Stopped
        src, lang = SOURCES[self.source], LANGS.get(self.target, self.target)
        sample = self._sample()
        names = ", ".join(self._labels()[:80])
        if not self.notes.strip() and not self.memory.get("context") and sample.strip("-\n"):
            stage(T("Understanding the story"))
            text = self._json(
                "You prepare the briefing for the translators of a video game. Read the excerpts and work out what the "
                'game is about. Answer only with JSON: {"briefing": "..."}. In at most 120 words of '
                f"{lingua.NAMES[lingua.lang]} write: genre and setting, the plot, the relationships between the main "
                "characters, the tone, and how characters address each other. State only what the excerpts support.",
                f"Characters: {self._cast()}\n\nNames of objects and places: {names}\n\nExcerpts:\n{sample}", "briefing")
            if isinstance(text, str):
                self.memory["context"] = " ".join(text.split())
                self.log(T("No notes about the game: the AI understood this. {text}", text=self.memory["context"]))
            check()
        self._meet(stage)
        check()
        if self.memory.get("terms") is None:
            stage(T("Choosing the recurring words"))
            self.memory["terms"] = self._choose_terms(src, lang)
            check()

    def _about(self):
        """Note dell'utente oppure, se mancano, la trama ricavata dall'AI."""
        return self.notes.strip() or self.memory.get("context", "")

    def _meet(self, stage):
        """Nome e genere di chi parla: in molte lingue cambiano verbi e aggettivi."""
        people = self.memory.setdefault("people", {})
        lines = {}
        for u in self.units:
            for who in u.speakers:
                lines.setdefault(who, {})[" ".join(CODE.sub("", u.key).split())] = len(u.speakers)
        new = sorted((w for w in lines if w not in people), key=lambda w: -len(lines[w]))
        if not new:
            return
        stage(T("Recognizing the characters"))
        spoken = [ln for some in lines.values() for ln in some]
        # Le traduzioni inglesi lasciano spesso in giapponese i nomi interni: quelli mostrati stanno nel database
        shown = {}
        for f in self.files.values():
            for t in f.types if isinstance(f, wolf.DatabaseFile) and self.faces else ():
                if [base_name(s.text) for s in t.rows] == self.faces[2]:
                    for row, fld, s in t.values:
                        if fld.kind == 0 and 0 < len(s.text) <= 30 and not is_path(s.text, "variabile"):
                            shown.setdefault(base_name(row), s.text)
        # Le schede dei personaggi stanno nella stessa riga del nome: "Jean" / "A girl from a poor village..."
        cards = {}
        for f in self.files.values():
            for t in f.types if isinstance(f, wolf.DatabaseFile) else ():
                rows = {}
                for row, fld, s in t.values:
                    if fld.kind == 0:
                        rows.setdefault(row, []).append(" ".join(CODE.sub("", s.text).split()))
                for row, texts in rows.items():
                    if texts[0] and len(card := max(texts[1:], key=len, default="")) > 20:
                        cards.setdefault(texts[0].lower(), card[:160])
                        cards.setdefault(base_name(row).lower(), card[:160])
        for i in range(0, len(new), 15):
            part = new[i:i + 15]
            ask = []
            for n, who in enumerate(part):
                # Le frasi dette solo da lui, e di queste le più lunghe, dicono di più
                best = sorted(lines[who], key=lambda ln: (lines[who][ln], -len(ln[:90])))[:4]
                name = shown.get(who, who)
                about = [ln[:90] for ln in spoken if self._has(name, ln) and PRONOUN.search(ln)][:3]
                ask.append({"id": n, "label": who, "shown as": shown.get(who, ""), "lines": [ln[:90] for ln in best],
                            "lines about them": about,
                            "description": cards.get(name.lower()) or cards.get(who.lower(), "")})
            found = self._json(
                "You list the characters of a video game for its translators. For each id give the character's name in "
                "Latin letters, without honorifics or symbols, and the gender. If the label matches one of the known "
                "names, use that one, spelled the same way; otherwise transcribe or translate the label, without inventing. "
                'Judge the gender from the description, the label, the name, the lines and the game notes. Answer only with JSON: {"characters": [{"id": 0, "name": "...", "gender": "male"}]}. '
                'Gender is "male", "female" or "unknown".',
                f"Game notes: {self._about()}\n\nKnown names: {self._cast()}\n\nCharacters:\n" + json.dumps(ask, ensure_ascii=False), "characters", 2000)
            answer = {str(c.get("id")): c for c in found if isinstance(c, dict)} if isinstance(found, list) else {}
            for n, who in enumerate(part):
                c = answer.get(str(n), {})
                gender = c.get("gender") if c.get("gender") in ("male", "female") else ""
                for mark, sure in (("♀", "female"), ("♂", "male")):
                    if mark in who:
                        gender = sure
                name = shown.get(who) or str(c.get("name") or "")[:40] or who
                people[who] = {"name": name, "gender": gender}
        # Lo stesso personaggio può avere più etichette: il genere trovato per una vale per tutte
        known = {p["name"].lower(): p["gender"] for p in people.values() if p["gender"]}
        for p in people.values():
            p["gender"] = p["gender"] or known.get(p["name"].lower(), "")
        self.log(T("Characters: {names}.", names=", ".join(
            f"{p['name']} ({ {'male': 'M', 'female': 'F'}.get(p['gender'], '?')})" for p in people.values())))

    def _choose_terms(self, src, lang):
        """Una traduzione unica per le parole che tornano spesso: altrimenti cambia da una frase all'altra."""
        texts = [CODE.sub("", k) for k in {u.key for u in self.units}]
        words = re.compile(r"[\u3400-\u9fff々]{2,8}|[\u30a1-\u30faー]{3,}" if self.source == "Giapponese"
                           else r"[A-Za-z][a-z]{2,}")
        count = Counter(w.lower() for t in texts for w in set(words.findall(t)))
        often = [w for w, n in count.most_common(400) if n >= 4]
        people = {p["name"].lower() for p in self.memory.get("people", {}).values()} | set(self.memory["people"])
        labels = [x for x in self._labels() if x.lower() not in people]
        terms = {}

        def keep(found):
            for t in found if isinstance(found, list) else ():
                a, b = (str(t.get(f) or "").strip() for f in ("source", "translation")) if isinstance(t, dict) else ("", "")
                if 1 < len(a) <= 40 and 0 < len(b) <= 60 and a.lower() not in people - {*ADDRESS} | {b.lower()} and not JAPANESE.search(b) \
                        and any(self._has(a, x) for x in texts):
                    terms.setdefault(a.lower() if self.source == "Inglese" else a, b)
        # "Metal Bat" nei dialoghi diventa "bat": da solo l'AI lo scambia per un pipistrello
        heads = {}
        things = {" ".join(CODE.sub("", u.key).split()) for u in self.units
                  if u.cat == "database" and ITEMS.search(u.where.split(" / ")[0])}
        for x in (x for x in labels if x in things and self.source == "Inglese"):
            last = x.split()[-1].lower()
            if " " in x and last.isalpha() and len(last) > 2 and count[last] > 2 and last not in people:
                heads.setdefault(last, x)
        if heads:
            keep(self._json(
                f"You translate words of a video game from {src} into {lang}. In the dialogue each word is short for the "
                f"thing in brackets: translate only the word, with that meaning, as one common {lang} noun without article. "
                'Answer only with JSON: {"terms": [{"source": "...", "translation": "..."}]}',
                f"Game notes: {self._about()}\n\nWords: " + "; ".join(f"{a} ({b})" for a, b in [*heads.items()][:40]),
                "terms", 2000))
        calls = [w for w in ADDRESS if count[w] > 2] if self.source == "Inglese" else []
        if calls:
            quotes = {w: [" ".join(t.split())[:90] for t in texts if self._has(w, t)][:4] for w in calls}
            keep(self._json(
                f"You translate a video game from {src} into {lang}. Characters call each other with the words below. For each "
                f"one choose the single {lang} word to use in the whole game, natural when spoken to that person: consider "
                "who says it, and the age and gender of who is called so. Two words for the same person may share the same "
                'translation. No articles. Answer only with JSON: {"terms": [{"source": "...", "translation": "..."}]}\n' + HINTS.get(lang, ""),
                f"Game notes: {self._about()}\n\nCharacters: {self._cast()}\n\nWords, with some lines that use them:\n"
                + json.dumps(quotes, ensure_ascii=False), "terms", 1000))
        # Le due liste a parte: insieme, l'AI sceglie solo i nomi del database e salta le parole dei dialoghi
        for title, some in (("Frequent words", often[:200]), ("Names of objects and places", labels[:60])):
            found = some and self._json(
                f"You prepare the glossary for translating a video game from {src} into {lang}. From the list choose up to "
                "25 concrete nouns that must always be translated the same way: objects, places, rooms, creatures, titles. "
                "No verbs, adjectives, generic words or people's names. Beware of words with several meanings: use the names "
                f"and the excerpts to pick the one meant in this game. Give the usual {lang} word, lowercase unless it is a "
                'proper name. Answer only with JSON: {"terms": [{"source": "...", "translation": "..."}]}',
                f"Game notes: {self._about()}\n\nNames in the game: {', '.join(labels[:60])}\n\n"
                f"Excerpts:\n{self._sample(2000)}\n\n{title}: {', '.join(some)}", "terms", 2000)
            keep(found)
        # Una parola inesistente nel glossario finirebbe in tutto il gioco: meglio nessuna indicazione
        terms = {a: b for a, b in self._proof([*terms.items()], loose=True) if not set(WORD.findall(b.lower())) & self.stuck}
        if terms:
            self.log(T("Recurring words: {terms}.", terms=", ".join(f"{a} = {b}" for a, b in terms.items())))
        return terms

    def _proofed(self, items, results, recent):
        results = [b for _, b in self._proof([(i["text"], t) for i, t in zip(items, results)])]
        for n, t in enumerate(results):
            bad = {w.lower() for w in WORD.findall(CODE.sub(" ", t or ""))} & self.stuck
            if bad:                             # nessuna parola valida al suo posto: la frase si dice in un altro modo
                again = [None] * len(items)
                self._ask([n], items, [protect(i["text"]) for i in items], again, recent, .4,
                          f" These words do not exist, never write them, say it another way: {', '.join(sorted(bad))}.")
                if again[n]:
                    again = self._proof([(items[n]["text"], again[n])])[0][1]
                    if not {w.lower() for w in WORD.findall(CODE.sub(" ", again))} & self.stuck:
                        self.log(T("Spelling corrected: {a!r} → {b!r}", a=t[:60], b=again[:60]))
                        results[n] = again
        return results

    def _proof(self, pairs, loose=False):
        """Corregge le parole storpiate ("seminigrato" per "seminterrato") nelle coppie (originale, traduzione).

        L'AI le scrive senza accorgersene. Gli urli allungati ("aiutooo") non sono errori."""
        lang = LANGS.get(self.target, self.target)
        found = {}
        for n, (a, b) in enumerate(pairs):
            for w in self._words(a, b) - self.checked - self.stuck:
                found.setdefault(w, n)
        wrong = self._misspelled(found, lang)
        self.checked |= set(found) - wrong
        if not wrong:
            return pairs
        right, refused = {}, set(wrong)
        for _ in range(2):                      # al secondo giro si vietano le proposte già scartate
            left = sorted(wrong - set(right))
            if not left:
                break
            ask = [{"id": i, "word": w, "original": pairs[found[w]][0], "translation": pairs[found[w]][1]}
                   for i, w in enumerate(left)]
            fixes = self._json(
                f"Some words of a {lang} translation are misspelled or invented. For each id the word \"word\" does NOT "
                f"exist in {lang}: write three different existing {lang} words, one word each, that could replace it in "
                "that sentence, with the meaning of the original, best first. "
                f"These do not exist, never write them: {', '.join(sorted(refused))}. "
                'Answer only with JSON: {"fixes": [{"id": 0, "right": ["...", "...", "..."]}]}',
                json.dumps(ask, ensure_ascii=False), "fixes")
            offers = {}
            for f in fixes if isinstance(fixes, list) else ():
                if isinstance(f, dict) and str(f.get("id")).isdigit() and int(f["id"]) < len(ask) and isinstance(f.get("right"), list):
                    w = ask[int(f["id"])]["word"]
                    # Una parola molto diversa cambierebbe articoli e accordi, una molto più corta perderebbe un pezzo
                    # ("PASSERAINON" -> "passerai"): allora si ritraduce la frase
                    offers[w] = [
                        x for x in (str(x).strip().lower() for x in f["right"])
                        if x not in refused and (loose or SequenceMatcher(None, x, w).ratio() > .6 and len(x) > len(w) * .75) and re.fullmatch(r"[^\W\d_]+", x) and not JAPANESE.search(x)]
            refused |= self._misspelled({x for some in offers.values() for x in some}, lang)
            right.update({w: next(x for x in some if x not in refused) for w, some in offers.items() if set(some) - refused})
        self.stuck |= wrong - set(right)

        def fix(m):
            new = right.get(m[0].lower())
            if not new:
                return m[0]
            return new.upper() if m[0].isupper() else new.capitalize() if m[0][0].isupper() else new
        out = []
        for a, b in pairs:
            if b:
                # I codici del gioco restano fuori dalla correzione
                codes = CODE.findall(b)
                new = "".join(WORD.sub(fix, t) + c for t, c in zip(CODE.split(b), [*codes, ""]))
                if new != b:
                    self.log(T("Spelling corrected: {a!r} → {b!r}", a=b[:60], b=new[:60]))
                b = new
            out.append((a, b))
        return out

    def _words(self, source, text):
        """Parole da controllare di una traduzione: non i nomi, le parole dell'originale e gli urli allungati."""
        names = " ".join([source, *self.memory["names"].values(), *getattr(self, "glossary", {}).values(),
                          *(p["name"] for p in self.memory.get("people", {}).values())]).lower()
        found = WORD.findall(CODE.sub(" ", PAUSE.sub("", text or "")))
        return {w for w in (w.lower() for w in found if not re.search(r"[^\W\d_][A-ZÀ-Ý][a-zà-ÿ]", w))
                if not NOISE.fullmatch(w) and not re.search(r"(.)\1\1", w) and not re.search(rf"\b{w}\b", names)}

    @staticmethod
    def _unknown(words, lang):
        """Parole che il dizionario non conosce, None se non c'è. Alcune esistono solo maiuscole: "Germania"."""
        known = ortografia.misspelled(words, lang) if words else set()
        return known and known & {w.lower() for w in ortografia.misspelled([w.capitalize() for w in known], lang) or ()}

    def _misspelled(self, words, lang):
        """Le parole dell'elenco che non esistono: decide il dizionario del sistema o, se manca, l'AI."""
        words, wrong = sorted(words), set()
        known = self._unknown(words, lang)
        if known is not None:
            return known
        # Due letture in ordine diverso: secondo le parole vicine qualcuna sfugge
        for some in (words, sorted(words, key=lambda w: w[::-1])):
            for i in range(0, len(some), 60):
                part = some[i:i + 60]
                found = self._json(
                    f"You are a {lang} spell checker. From the list, report only the entries that are not real {lang} words: "
                    "misspelled, invented, or mixed with another language. Conjugated verbs, plurals, words with attached "
                    'pronouns and proper names are fine. Answer only with JSON: {"wrong": ["...", "..."]}. '
                    'If all are fine: {"wrong": []}.', "\n".join(part), "wrong", 800, empty=True)
                if isinstance(found, list):
                    wrong |= {str(w).lower() for w in found} & set(part)
        return wrong

    @staticmethod
    def _has(term, text):
        """Vero se il testo contiene il termine: parola intera, anche al plurale, nelle lingue con gli spazi."""
        if JAPANESE.search(term):
            return term in text
        return re.search(rf"(?<![A-Za-z]){re.escape(term)}(?:e?s)?(?![A-Za-z])", text, re.I) is not None

    def _who(self, labels):
        """Chi parla, per l'AI. Più persone possibili = la frase deve andare bene per tutte."""
        people = [self.memory["people"].get(w, {"name": w, "gender": ""}) for w in sorted(labels)]
        if len(people) > 3:
            return "various people, male and female"
        return " or ".join(dict.fromkeys(self.memory["names"].get(w, p["name"]) + f" ({p['gender'] or 'gender unknown'})"
                                         for w, p in zip(sorted(labels), people)))

    @staticmethod
    def _kind(u):
        if u.cat == "database":
            return "game database, " + CODE.sub("", " / ".join(u.where.split(" / ")[::2]))
        return {"dialogo": "dialogue", "scelta": "choice for the player", "argomento": "choice, question or message",
                }.get(u.cat, "text on screen, never longer than the original")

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
            # Molto più corta dell'originale: di solito manca una frase
            if results[n] and self.source == "Inglese" and len(it["text"]) > 30 and len(results[n]) < len(it["text"]) * .5:
                again = [None] * len(items)
                self._ask([n], items, parts, again, recent, .3, " Translate every sentence, skip nothing.")
                results[n] = max(results[n], again[n] or "", key=len)
            voi = PLURAL.get(LANGS.get(self.target, self.target))
            if results[n] and voi and voi.search(results[n]):
                again = [None] * len(items)
                self._ask([n], items, parts, again, recent, .3,
                          " If this line talks to one person, use the singular (tu or lei), never voi, siate, venite.")
                results[n] = again[n] or results[n]
            for share in (80, 65):
                if not (results[n] and it["max"] and self._rows(results[n]) > it["max"] // self.line_width):
                    break
                short = list(results)
                short[n] = None
                self._ask([n], items, parts, short, recent, .3, f" Be concise, but keep every sentence: at most {it['max'] * share // 100} characters.")
                # Più corta sì, ma non a costo di saltare una frase
                if short[n] and width(results[n]) > width(short[n]) > width(it["text"]) * (.6 if self.source == "Inglese" else 1):
                    results[n] = short[n]
        return results

    def _rows(self, text):
        """Righe occupate nella finestra, unendo gli a capo se serve a farle stare."""
        return min(wrap(t, self.line_width).count("\n") + 1 for t in (text, text.replace("\n", " ")))

    def _ask(self, idx, items, parts, results, recent, temp, extra="", penalty=1.0):
        lang = LANGS.get(self.target, self.target)
        payload = []
        for n in idx:
            entry = {"id": n, "kind": items[n]["kind"], "text": parts[n][1]}
            if items[n]["who"]:
                entry["speaker"] = items[n]["who"]
            payload.append(entry)
        text = " ".join(p["text"] for p in payload)
        sounds = SOUNDS.get(lang, {}) if self.source == "Inglese" else {}
        terms = {**sounds, **self.memory["names"], **self.memory.get("terms", {}), **self.glossary}
        terms = {k: v for k, v in terms.items() if k and self._has(k, text)}
        src = SOURCES[self.source]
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
            "- Menu entries, choices and item names must stay short. Choices are actions the player may take now: "
            f"phrase them as {lang} game menus do, never in the past.\n"
            "- \"speaker\" says who talks: words the speaker uses about themselves agree with that gender. When it lists "
            "people of different genders, an unknown one or none, choose words that fit any gender.\n"
            "- Two similar lines in a row are often alternatives for a male and a female hero: translate each on its own.\n"
            "- Translate titles and forms of address too (Sir, Mr., Teacher). Never drop a sentence.\n"
            "- Translate idioms, slang and puns by meaning, not word by word. Sounds and stage directions such as "
            f"\"Sigh\" or \"Gasp\" become the interjection {lang} comics use, not a noun.\n"
            + HINTS.get(lang, "") +
            f"- Use only correct {lang} words: check spelling and agreement, never mix in a third language.\n"
            f"- Do not leave any {src} words untranslated, except proper names, written in Latin letters." + extra)
        if about := self._about():
            system += "\nAbout this game: " + about
        if terms:
            system += "\nGlossary, to adapt to the sentence (plural, article, capital letters) and to ignore where the word means something else: " + "; ".join(f"{k} = {v}" for k, v in terms.items())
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
        # Simboli che l'originale non ha: codici inventati
        if any(c in text and c not in source for c in "{}^\t|"):
            return None
        if len(text) > 60 + len(source) * 6:
            return None
        if LOOP.search(text) and not LOOP.search(source):
            return None
        # Le urla restano maiuscole e le righe rientrate restano rientrate
        plain = re.sub(r"<[xv]\d+>", "", source)
        if len(re.findall(r"[A-Z]", plain)) > 2 and plain == plain.upper():
            text = "".join(t if re.fullmatch(r"<[xv]\d+>", t) else t.upper() for t in re.split(r"(<[xv]\d+>)", text))
        if text.count("\n") == source.count("\n"):
            text = "\n".join(re.match(r"[ \u3000]*", a)[0] + b.strip(" ") if n else b
                             for n, (a, b) in enumerate(zip(source.split("\n"), text.split("\n"))))
        return head + re.sub(r"<[xv](\d+)>", lambda m: codes[int(m[1])], text) + tail

    # -- scrittura

    def render(self, u, utf8):
        """-> (testo finale, avviso)"""
        key = u.key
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
        words = {u.key: self._words(u.key, self.memory["texts"].get(u.key)) for u in self.units}
        odd = self._unknown(set().union(*words.values()), LANGS.get(self.target, self.target)) or set()
        for u in self.units:
            text, warn = self.render(u, self.files[u.file].utf8)
            key = u.key
            if key not in self.memory["texts"] and is_text(key, "dialogo", self.source):
                warn = self.failed.get(key, T("not translated yet"))
            if not warn and words[key] & odd:
                warn = T("not in the dictionary: {words}", words=", ".join(sorted(words[key] & odd)))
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
                again = self._candidates(wolf.open_file(dest))[0]
                pairs = list(zip(self._candidates(f)[0], again, strict=True))
                for (_, cat, a, *_), (_, _, b, *_) in pairs:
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
