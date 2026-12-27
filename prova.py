"""Crea due piccoli giochi finti (formato 2.x e 3.5) e prova l'intero percorso.

python prova.py                 solo formato file, con traduzioni finte
python prova.py gemma4-hauhau:12b      anche traduzione vera con Ollama
"""
import ast
import re
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

import ai
import colab
import lingua
import ortografia
import traduci
import wolf

I = lambda n: struct.pack("<I", n)
REAL_SPELLING = ortografia.misspelled


class Maker:
    def __init__(self, new):
        self.new, self.enc = new, "utf-8" if new else "cp932"

    def s(self, t):
        b = t.replace("\n", "\r\n").encode(self.enc) + b"\0"
        return I(len(b)) + b

    def cmd(self, code, args=(), strs=(), move=False):
        out = bytes([len(args) + 1]) + I(code) + b"".join(map(I, args)) + b"\0" + bytes([len(strs)])
        out += b"".join(map(self.s, strs))
        out += (b"\1" + bytes(6) + I(1) + b"\2\1" + I(5) + b"\1\0") if move else b"\0"
        return out + (b"\2zz" if self.new else b"")

    def pack(self, head, body):
        if not self.new:
            return head + body
        c = wolf.lz4_store(body)
        return head + I(len(body)) + I(len(c)) + c

    def map(self, cmds):
        page = I(0) + self.s("chara/aya.png") + bytes(4 + 37 + 4 + 2) + I(0) + I(len(cmds)) + b"".join(cmds)
        page += I(4) + bytes(4) + b"\x7a"
        ev = b"\x6f\x39\x30\0\0" + I(0) + self.s("EV") + bytes(8) + I(1) + bytes(4) + b"\x79" + page + b"\x70"
        body = self.s("なし") + I(0) + I(2) + I(2) + I(1) + ((I(0) + I(3)) if self.new else b"") + bytes(48) + ev + b"\x66"
        magic = bytes(10) + b"WOLFM\0" + (b"\x55" if self.new else b"\0") + bytes(3)
        return self.pack(magic + I(0x67 if self.new else 0x64) + b"\0", body)

    def common(self, cmds):
        ev = b"\x8e" + I(0) + bytes(11) + self.s("処理") + I(len(cmds)) + b"".join(cmds) + self.s("") + self.s("メモ")
        ev += b"\x8f" + I(1) + self.s("引数") + I(1) + b"\0" + I(1) + I(1) + self.s("x") + I(1) + I(1) + I(7) + bytes(0x1D)
        ev += self.s("") * 100 + b"\x91" + self.s("") + b"\x92" + self.s("") + I(0) + b"\x92"
        v = b"\x93" if self.new else b"\x90"
        return self.pack(b"\0W\0\0OL" + (b"\x55" if self.new else b"\0") + b"FC\0" + v, I(1) + ev + v)

    def db(self, rows, name="アイテム"):
        proj = I(1) + self.s(name) + I(3) + self.s("名前") + self.s("値段") + self.s("画像")
        proj += I(len(rows)) + b"".join(self.s(r[0]) for r in rows) + self.s("") + I(3) + b"\0\0\1"
        proj += I(3) + self.s("") * 3 + I(3) + I(0) * 3 + I(3) + I(0) * 3 + I(3) + I(0) * 3
        dat = I(1) + b"\xfe\xff\xff\xff" + I(0) + I(3) + I(2000) + I(1000) + I(2001) + I(len(rows))
        dat += b"".join(I(r[1]) + self.s(r[0]) + self.s(r[2]) for r in rows)
        v = b"\xc4" if self.new else b"\xc1"
        return proj, self.pack(b"\0W\0\0OL" + (b"\x55" if self.new else b"\0") + b"FM\0" + v, dat + v)


def make(root, new):
    m, data = Maker(new), root / "Data"
    (data / "BasicData").mkdir(parents=True)
    (data / "MapData").mkdir()
    (root / "Game.exe").write_bytes(b"finto")
    (data / "MapData" / "Map001.mps").write_bytes(m.map([
        m.cmd(101, (), ["アヤ：\nお父さまの実験室から、\nまた\\c[2]悲鳴\\c[0]が聞こえる……。"]),
        m.cmd(101, (), ["アヤ：\nお母さまが亡くなって、今日でちょうど一年。"]),
        m.cmd(101, (), ["マリア：\nお嬢様、もうお休みの時間ですよ。"]),
        m.cmd(101, (), ["\\cself[5]は\\r[鍵,かぎ]を手に入れた！"]),
        m.cmd(102, (2,), ["実験室へ行く", "部屋に戻る"]),
        m.cmd(150, (0x20, 1), ["\\f[20]第一章　父の秘密"]),
        m.cmd(150, (0, 2), ["絵/窓.png"]),
        m.cmd(201, (0,), [], move=True),
        m.cmd(122, (3000000, 0), ["秘密の鍵"]),
        m.cmd(112, (1, 2), ["秘密の鍵"]),
    ]))
    (data / "BasicData" / "CommonEvent.dat").write_bytes(m.common([
        m.cmd(210, (500000,), ["扉には鍵がかかっている。"]), m.cmd(103, (), ["開発メモ"]), m.cmd(99)]))
    proj, dat = m.db([("古い鍵", 10, "絵/鍵.png"), ("ランプ", 50, "絵/灯.png")])
    (data / "BasicData" / "DataBase.project").write_bytes(proj)
    (data / "BasicData" / "DataBase.dat").write_bytes(dat)


class Fake:
    """Finto Ollama: risponde in modo prevedibile, sbagliando apposta la prima volta."""
    calls = 0

    def chat(self, model, system, user, temp, limit, penalty):
        import json
        import re
        self.calls += 1
        if "Translate:\n" not in user:         # domande sul gioco, fatte prima di tradurre
            if '"briefing"' in system:
                return json.dumps({"briefing": "Una storia di prova."})
            if '"characters"' in system:
                ask = json.loads(user.split("Characters:\n")[1])
                return json.dumps({"characters": [{"id": c["id"], "name": "Nome", "gender": "male"} for c in ask]})
            if '"wrong"' in system:
                return json.dumps({"wrong": [w for w in user.split("\n") if w in ("mazsa", "seminigrato", "svenhire")]})
            if '"fixes"' in system:
                right = {"mazsa": "mazza", "seminigrato": "seminterrato"}
                return json.dumps({"fixes": [{"id": i["id"], "right": [i["word"], right.get(i["word"], i["word"])]} for i in json.loads(user)]})
            return json.dumps({"terms": [{"source": "Metal Bat", "translation": "mazsa"},
                                         {"source": "assente", "translation": "x"}]})
        self.asked = getattr(self, "asked", []) + [(system, i) for i in json.loads(user.split("Translate:\n")[1])["items"]]
        items = json.loads(user.split("Translate:\n")[1])["items"]
        if len(self.asked) == len(items):      # la prima risposta a una traduzione è rotta
            return "{rotto"
        return json.dumps({"items": [{"id": i["id"], "text": "Perché è così, papà? " + " ".join(re.findall(r"<[xv]\d+>", i["text"]))}
                                     for i in items]})


def check(new, client, model, root):
    game, out = root / f"gioco{new}", root / f"tradotto{new}"
    make(game, new)
    before = {p: p.read_bytes() for p in game.rglob("*") if p.is_file()}
    for f in wolf.find_files(game / "Data"):
        w = wolf.open_file(f)
        assert w.build({}) == f.read_bytes(), f"{f}: riscrittura non identica"
    p = traduci.Project(game, out)
    p.prepare()
    p.analyze()
    assert p.source == "Giapponese"
    assert {u.cat for u in p.units} == {"dialogo", "scelta", "immagine", "argomento", "database"}
    p.translate(client, model, notes="Aya is an 11-year-old girl. Maria is the maid.",
                glossary={"アヤ": "Aya", "マリア": "Maria"})
    res = p.apply()
    assert res["written"] == 10 and res["files"] == 3 and not res["errors"] and len(res["samples"]) == 4
    assert before == {q: q.read_bytes() for q in before}, "originale modificato"
    m = wolf.open_file(out / "Data/MapData/Map001.mps")
    cmds = m.events[0][1]
    texts = [s.text for c in cmds for s in c.strings]
    assert texts[-1] == texts[-2] == "秘密の鍵", "chiave interna tradotta"
    assert "\\c[2]" in texts[0] and "\\c[0]" in texts[0] and "\\cself[5]" in texts[3]
    assert texts[7] == "絵/窓.png" and texts[6].startswith("\\f[20]")
    db = wolf.open_file(out / "Data/BasicData/DataBase.dat")
    assert [s.text for _, f, s in db.types[0].values if f.kind == 1] == ["絵/鍵.png", "絵/灯.png"]
    assert not any(traduci.KANA.search(t) for t in texts[:7])
    assert "\\cself[5]" != texts[3][:9] or texts[3][9] in " '" or isinstance(client, Fake)
    if not new:
        assert "?" not in "".join(texts[:7]) or isinstance(client, Fake)
        assert not any(c in "àèéìòù" for t in texts for c in t)
    assert not p.problems()
    es = traduci.Project(game, out, lambda *_: None, "Spagnolo")     # altra lingua, memoria a parte
    es.prepare()
    es.analyze()
    assert es.pending()
    q = traduci.Project(game, out, lambda *_: None)     # ripresa
    q.prepare()
    q.analyze()
    assert not q.pending()
    for t in texts[:7] + [s.text for _, _, s in db.types[0].values]:
        print("   ", repr(t))


# Ollama che interrompe il modello incantato: la frase si salta, la traduzione continua
def _aborted(*_, **__):
    raise RuntimeError('Ollama: {"error":"prediction aborted, token repeat limit reached"}')


_o = traduci.Ollama()
_o._open = _aborted
assert _o.chat("x", "", "", .1) == ""
assert traduci.protect("'s Attack rose!") == (": ", "Attack rose!", "", [])
_p = traduci.Project(".", "x")
_p.target = "Italiano"
assert traduci.repause("KI\\.\\^LL ME", "UCCIDIMI") == "UC\\.\\^CIDIMI"          # pausa in mezzo a una parola
assert traduci.PAUSE.sub("", "\\E\\.Hi yo\\.u") == "\\E\\.Hi you" and traduci.repause("a\\.", "b") == "b"
assert traduci.is_text("DATA 0\\cself[30]", "variabile", "Inglese") and not traduci.is_text("BGM\\cself[3]", "variabile", "Inglese")
assert _p._check("DOLORE{^}", ("", "IT HURTS", "", [])) is None                   # simboli inventati
assert _p._check("alla正常e", ("", "normal", "", [])) is None
assert _p._check("di <v0>", ("", "normal", "", [])) is None
# compressione vera (con ripetizioni sovrapposte) e cifratura 2.x
assert wolf.lz4_decompress(b"\x1fa\x01\x00\x05\x50bcdef", 30) == b"a" * 25 + b"bcdef"
assert wolf.crypt_v2(wolf.crypt_v2(b"prova" * 9, (1, 2, 3)), (1, 2, 3)) == b"prova" * 9
def check_texts():
    """Ogni testo dell'interfaccia deve avere la versione italiana, con gli stessi segnaposto."""
    used = {*traduci.CATEGORIES.values(), *traduci.LANGS.values(), *traduci.SOURCES.values(), *colab.ERRORS.values(), wolf.PROTETTO}
    for name in ("app.pyw", "traduci.py", "ai.py", "colab.py", "wolf.py"):
        for node in ast.walk(ast.parse((traduci.BASE / name).read_text("utf-8"))):
            if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "T" and isinstance(node.args[0], ast.Constant):
                used.add(node.args[0].value)
            if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") == "STEPS":
                used |= set(ast.literal_eval(node.value))
    assert used == set(lingua.IT), f"testi senza versione italiana o inutilizzati: {used ^ set(lingua.IT)}"
    fields = lambda t: sorted(re.findall(r"{[^}]*}", t))
    assert all(fields(a) == fields(b) for a, b in lingua.IT.items()), "segnaposto diversi"


def check_english(tmp):
    """Gioco già in inglese: parole sole, nomi delle righe mostrati, chi parla, contesto ricavato dall'AI."""
    ortografia.misspelled = lambda *_: None            # senza dizionario decide l'AI
    game, m = tmp / "inglese", Maker(False)
    (game / "Data/MapData").mkdir(parents=True)
    (game / "Data/BasicData").mkdir()
    face = lambda n: m.cmd(210, (500002, 2, n, 1))
    say = lambda t: m.cmd(101, (), [t])
    (game / "Data/MapData/Map001.mps").write_bytes(m.map([
        face(0), say("I am tired of waiting."), face(2), say("Take the metal bat, quickly!"),
        m.cmd(111, (2,)), m.cmd(401, (1,)), face(0), m.cmd(0), m.cmd(401, (2,)), face(1), m.cmd(0), m.cmd(499),
        say("I am so tired."), face(0xFFFFFFFF), say("GO AWAY NOW"), say("GO AW\\.AY NOW"), say("(This is far\n too long)"),
        m.cmd(210, (500007, 2), ["", "Keep going", "Yes"]), m.cmd(210, (500007, 2), ["", "Fight", "Run away now"]), m.cmd(150, (0x20, 1), ["Load"]),
        m.cmd(150, (0x20, 2), ["Music/Effects\nby Someone"]), m.cmd(122, (3000000, 0), ["Save"])]))
    (game / "Data/BasicData/CommonEvent.dat").write_bytes(m.common([m.cmd(250, (0, 1600000, 0xFFFFFFFD, 0x1200, 1), [""] * 4)]))
    proj, dat = m.db([("アキ♀", 1, "a.png"), ("アキ♂", 1, "b.png"), ("Bob", 1, "c.png"), ("Rusty Old Key", 1, "d.png")], "顔グラフィック")
    (game / "Data/BasicData/DataBase.project").write_bytes(proj)
    (game / "Data/BasicData/DataBase.dat").write_bytes(dat)
    p = traduci.Project(game, tmp / "inglese tradotto", lambda _: None)
    p.prepare()
    p.analyze()
    assert p.source == "Inglese"
    texts = {u.key: u for u in p.units}
    assert {"Yes", "Load", "Music/Effects\nby Someone"} <= set(texts) and "Save" not in texts, set(texts)
    assert texts["I am tired of waiting."].who == {"アキ♀"} and texts["I am so tired."].who == {"アキ♀", "アキ♂"}
    assert not texts["GO AWAY NOW"].who
    broken = traduci.Project(game, tmp / "inglese", lambda _: None)      # una riga impossibile non ferma le altre
    broken.memory, broken.units, broken.source, broken.files = {"names": {}, "texts": {}}, p.units, p.source, p.files
    broken.save_memory = lambda: None
    broken.translate(type("Muto", (), {"chat": lambda *_: "{}"})(), "x")
    assert len(broken.failed) == len(texts) and not broken.memory["texts"]
    fake = Fake()
    p.translate(fake, "x")
    assert p.memory["context"] and p.memory["terms"] == {"metal bat": "mazza"}
    assert p.memory["people"]["アキ♀"]["gender"] == "female" and p.memory["people"]["Bob"]["gender"] == "male"
    asked = {i["text"]: (i.get("speaker"), system) for system, i in fake.asked}
    assert "female" in asked["I am so tired."][0] and "(male)" in asked["I am so tired."][0]
    assert "mazza" in asked["Take the metal bat, quickly!"][1] and "Una storia di prova." in asked["Yes"][1]
    assert p.memory["texts"]["GO AWAY NOW"].isupper() and "\\." in p.memory["texts"]["GO AW\\.AY NOW"]
    assert sum(i["text"] == "GO AWAY NOW" for _, i in fake.asked) == 1       # con e senza pausa: una domanda sola
    # Le parole storpiate si correggono una per una: maiuscole, codici e parole giuste restano
    p.checked, p.stuck = set(), set()
    assert p._proof([("a", "Nel Seminigrato \\f[20]seminigrato, svenhire."), ("Mr. Seminigrato", None)]) == [
        ("a", "Nel Seminterrato \\f[20]seminterrato, svenhire."), ("Mr. Seminigrato", None)]
    assert p.stuck == {"svenhire"}
    row = {"text": "I faint.", "kind": "dialogue", "who": "", "max": 0}
    assert p._proofed([row], ["Sto per svenhire."], []) == ["Perché è così, papà?"]      # frase ritradotta
    res = p.apply()
    assert res["written"] and not res["errors"], res
    # I nomi delle righe mostrati dal gioco si scrivono nel .project; il .dat si legge ancora
    assert wolf.open_file(p.data / "BasicData/DataBase.project").types[0].rows[3].text.startswith("Perché".replace("é", "e"))
    # Con le note dell'utente la trama non si ricava
    q = traduci.Project(game, tmp / "inglese con note", lambda _: None)
    q.prepare()
    q.analyze()
    q.translate(Fake(), "x", notes="Note mie")
    assert "context" not in q.memory and q._about() == "Note mie"


def check_spelling():
    """Il dizionario del sistema, se c'è, distingue le parole storpiate da quelle giuste."""
    assert not REAL_SPELLING(["Germania"], "Italian")
    found = REAL_SPELLING(["seminigrato", "seminterrato", "nasconderlo"], "Italian")
    assert found in (None, {"seminigrato"}), found
    assert REAL_SPELLING(["x"], "Klingon") is None


def check_models():
    """Ogni scheda video riceve un modello che ci sta."""
    models = {"piccolo": {"vram": 4}, "medio": {"vram": 6}, "grande": {"vram": 10}, "a mano": {"vram": 0}}
    for vram, name in ((0, "piccolo"), (3.9, "piccolo"), (4, "piccolo"), (5.9, "medio"), (8, "medio"), (9.8, "grande"), (24, "grande")):
        assert ai.best_model(vram, models) == name, (vram, name)
    assert ai.best_model(4) in ai.MODELS and ai.MODELS[ai.best_model(4)]["vram"] == 4
    for name, m in ai.MODELS.items():
        assert not m["url"] or m["size"] and len(m["sha256"]) == 64, name
    assert ai.video_memory() >= 0


def imports(name):
    """Moduli del progetto importati da un file."""
    tree = ast.walk(ast.parse((traduci.BASE / name).read_text("utf-8")))
    found = {a.name for n in tree if isinstance(n, ast.Import) for a in n.names}
    return {f"{m}.py" for m in found if (traduci.BASE / f"{m}.py").exists()}


def check_colab():
    """Sulla macchina di Colab devono arrivare tutti i file che ai.py importa."""
    source = (traduci.BASE / "colab_remoto.py").read_text("utf-8")
    sent = set(ast.literal_eval(re.search(r"REMOTE_FILES = (\(.*?\))", source, re.S)[1]))
    need, new = set(), {"ai.py"}
    while new:
        need |= new
        new = set().union(*map(imports, new)) - need
    assert need <= sent, f"file mancanti su Colab: {need - sent}"


def check_uberwolf(tmp):
    """Impacchetta un gioco finto in Data.wolf e controlla che venga estratto e tradotto."""
    src, game = tmp / "pacco", tmp / "impacchettato"
    make(src, True)
    (src / "Data").rename(src / "T")
    (src / "Data").mkdir()
    (src / "T").rename(src / "Data/Data")
    subprocess.run([str(traduci.UBERWOLF), str(src / "Game.exe"), "-p", "5"], capture_output=True,
                   stdin=subprocess.DEVNULL, timeout=60)
    game.mkdir()
    shutil.copy(src / "Data/Data.wolf", game)
    (game / "Game.exe").write_bytes(b"finto")
    p = traduci.Project(game, tmp / "estratto", lambda _: None)
    p.prepare()
    p.analyze()
    assert p.todo()
    p.translate(Fake(), "x")
    assert not p.todo()
    res = p.apply()
    assert res["written"] and not res["errors"], res


check_texts()
check_models()
check_colab()
model = sys.argv[1] if len(sys.argv) > 1 else None
runtime = ai.Runtime()
client = runtime.ensure(model, lambda *_: None) if model else None
try:
    with tempfile.TemporaryDirectory() as tmp:
        for new in (False, True):
            print(f"--- formato {'3.5' if new else '2.x'}")
            check(new, client or Fake(), model, Path(tmp))
        print("--- gioco in inglese")
        check_spelling()
        check_english(Path(tmp))
        if ai.WINDOWS:
            print("--- estrazione con UberWolf")
            check_uberwolf(Path(tmp))
finally:
    runtime.close()
print("Tutto a posto")
