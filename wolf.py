"""Lettura e scrittura dei testi nei file di WOLF RPG Editor (2.x e 3.x non protetti).

Non ricostruisce i file da zero: annota la posizione di ogni stringa e, in
scrittura, sostituisce solo quelle tradotte. Tutto il resto resta identico.

Struttura dei file ricavata dai progetti liberi wolftrans (elizagamedev) e
WolfTL (Sinflower, licenza MIT).
"""
import struct
from dataclasses import dataclass, field
from pathlib import Path

from lingua import T


class WolfError(Exception):
    pass


PROTETTO = ("file protected with WOLF RPG Editor Pro: it must be unlocked first with an "
            "external tool (see README)")


# ---------------------------------------------------------------- LZ4 (3.5+)

def lz4_decompress(src, expected):
    out = bytearray()
    i, n = 0, len(src)
    while i < n:
        token = src[i]
        i += 1
        length = token >> 4
        if length == 15:
            while True:
                b = src[i]
                i += 1
                length += b
                if b != 255:
                    break
        out += src[i:i + length]
        i += length
        if i >= n:
            break
        offset = src[i] | src[i + 1] << 8
        i += 2
        length = token & 15
        if length == 15:
            while True:
                b = src[i]
                i += 1
                length += b
                if b != 255:
                    break
        length += 4
        start = len(out) - offset
        if offset == 0 or start < 0:
            raise WolfError(T("invalid LZ4 data"))
        if offset >= length:
            out += out[start:start + length]
        else:
            chunk = bytes(out[start:])
            out += (chunk * (length // offset + 1))[:length]
    if len(out) != expected:
        raise WolfError(T("incomplete LZ4 data"))
    return bytes(out)


def lz4_store(data):
    """Blocco LZ4 valido di soli letterali: non comprime, ma non richiede librerie."""
    n = len(data)
    if n < 15:
        return bytes([n << 4]) + data
    rest = n - 15
    return b"\xf0" + b"\xff" * (rest // 255) + bytes([rest % 255]) + data


# --------------------------------------------------- cifratura semplice 2.x

def crypt_v2(data, seeds):
    data = bytearray(data)
    for seed, step in zip(seeds, (1, 2, 5)):
        for i in range(0, len(data), step):
            seed = (seed * 0x343FD + 0x269EC3) & 0xFFFFFFFF
            data[i] ^= (seed >> 28) & 7
    return bytes(data)


# ---------------------------------------------------------------- lettore

@dataclass
class Str:
    pos: int          # posizione del campo lunghezza
    size: int         # byte della stringa, terminatore incluso
    text: str


class Reader:
    def __init__(self, data, utf8, pos=0):
        self.d, self.utf8, self.p = data, utf8, pos

    def take(self, n):
        if n < 0 or self.p + n > len(self.d):
            raise WolfError(T("unexpected end of file (position {p})", p=self.p))
        self.p += n
        return self.d[self.p - n:self.p]

    def byte(self):
        return self.take(1)[0]

    def int(self):
        return struct.unpack("<I", self.take(4))[0]

    def str(self):
        pos = self.p
        size = self.int()
        if size == 0:
            raise WolfError(T("invalid string (position {p})", p=pos))
        raw = self.take(size)
        raw = raw.split(b"\0", 1)[0]
        return Str(pos, size, raw.decode("utf-8" if self.utf8 else "cp932", "replace"))

    def expect(self, value, what):
        got = self.take(len(value))
        if got != value:
            raise WolfError(T("{what}: expected {a}, found {b} (position {p})", what=what, a=value.hex(), b=got.hex(), p=self.p))


@dataclass
class Command:
    code: int
    args: list
    strings: list


def read_routes(r):
    for _ in range(r.int()):
        r.byte()
        r.take(4 * r.byte())
        r.expect(b"\x01\x00", "percorso")


def read_command(r, v35):
    nargs = r.byte() - 1
    code = r.int()
    args = [r.int() for _ in range(nargs)]
    r.byte()                                   # indentazione
    strings = [r.str() for _ in range(r.byte())]
    end = r.byte()
    if end == 1:
        r.take(6)
        read_routes(r)
    elif end != 0:
        raise WolfError(T("unrecognized command {code} (position {p})", code=code, p=r.p))
    if v35:
        r.take(r.byte())
    return Command(code, args, strings)


# ---------------------------------------------------------------- file

class WolfFile:
    """body = parte (decifrata/decompressa) che contiene le stringhe."""

    def __init__(self, path):
        self.path = Path(path)
        self.raw = self.path.read_bytes()
        self.prefix = b""
        self.seeds = None
        self.packed = False
        self.utf8 = False
        self.body = self.raw

    def build(self, edits):
        """edits: {posizione: (Str, nuovo_testo)} -> byte del file completo."""
        out, last = [], 0
        enc = "utf-8" if self.utf8 else "cp932"
        for pos in sorted(edits):
            s, text = edits[pos]
            data = text.encode(enc, "replace") + b"\0"
            out += [self.body[last:pos], struct.pack("<I", len(data)), data]
            last = pos + 4 + s.size
        out.append(self.body[last:])
        body = b"".join(out)
        if self.packed:
            comp = lz4_store(body)
            body = struct.pack("<II", len(body), len(comp)) + comp
        elif self.seeds:
            body = crypt_v2(body, self.seeds)
        return self.prefix + body

    def _unpack(self, at):
        dec, enc = struct.unpack_from("<II", self.raw, at)
        self.prefix = self.raw[:at]
        self.body = lz4_decompress(self.raw[at + 8:at + 8 + enc], dec)
        self.packed = True

    def _open_dat(self, magic, packed_versions):
        """Intestazione comune a CommonEvent.dat e ai database."""
        raw = self.raw
        if len(raw) < 12:
            raise WolfError(T("file too short"))
        if raw[1] == 0x50:
            raise WolfError(T(PROTETTO))
        if raw[0] != 0:
            self.seeds = [raw[0], raw[3], raw[9]]
            self.prefix = raw[:10]
            self.body = crypt_v2(raw[10:], self.seeds)
            return self.body[0], 1
        head = bytearray(raw[1:10])
        self.utf8 = head[5] == 0x55
        head[5] = 0
        if bytes(head) != magic:
            raise WolfError(T("unknown header"))
        version = raw[10]
        if version in packed_versions:
            self._unpack(11)
        else:
            self.prefix, self.body = raw[:11], raw[11:]
        return version, 0


class MapFile(WolfFile):
    def __init__(self, path):
        super().__init__(path)
        raw = self.raw
        if len(raw) < 26 or raw[10:15] != b"WOLFM":
            raise WolfError(T(PROTETTO) if len(raw) > 5 and raw[1] == 0x50 else T("not a valid map"))
        self.utf8 = 0x55 in raw[15:20]
        version = struct.unpack_from("<I", raw, 20)[0]
        if version >= 0x65:
            self._unpack(25)
        else:
            self.prefix, self.body = raw[:25], raw[25:]
        v35 = version >= 0x67
        r = Reader(self.body, self.utf8)
        r.str()
        r.int()
        w, h, count = r.int(), r.int(), r.int()
        layers = 3
        if v35:
            r.int()
            layers = r.int()
        self.events = []                       # [(nome evento, [comandi]), ...]
        if r.p == len(r.d) - 1:
            return
        if not (self.utf8 and r.d[r.p:r.p + 4] == b"\xff" * 4):
            r.take(w * h * layers * 4)
        else:
            r.take(4)
        while (mark := r.byte()) == 0x6F:
            self._event(r, v35)
        if mark != 0x66 or self.n_events != count or r.p != len(r.d):
            raise WolfError(T("unexpected map structure"))

    n_events = 0

    def _event(self, r, v35):
        self.n_events += 1
        r.expect(b"\x39\x30\0\0", "evento")
        ident = r.int()
        name = r.str().text
        r.take(8)
        pages = r.int()
        r.expect(b"\0\0\0\0", "evento")
        n = 0
        while (mark := r.byte()) == 0x79:
            n += 1
            r.int()
            r.str()
            r.take(4 + 37 + 4 + 2)
            read_routes(r)
            cmds = [read_command(r, v35) for _ in range(r.int())]
            features = r.int()
            r.take(4 if features > 3 else 3)
            r.expect(b"\x7a", "pagina evento")
            self.events.append((f"evento {ident} {name} pag. {n}", cmds))
        if mark != 0x70 or n != pages:
            raise WolfError(T("unexpected event structure"))


class CommonEventFile(WolfFile):
    def __init__(self, path):
        super().__init__(path)
        version, start = self._open_dat(b"W\0\0OL\0FC\0", (0x93, 0xCC))
        v35 = version in (0x93, 0xCC)
        r = Reader(self.body, self.utf8, start)
        self.events = []
        for _ in range(r.int()):
            r.expect(b"\x8e", "evento comune")
            ident = r.int()
            r.take(11)
            name = r.str().text
            cmds = [read_command(r, v35) for _ in range(r.int())]
            r.str()
            r.str()
            r.expect(b"\x8f", "evento comune")
            for _ in range(r.int()):
                r.str()
            r.take(r.int())
            for _ in range(r.int()):
                for _ in range(r.int()):
                    r.str()
            for _ in range(r.int()):
                r.take(4 * r.int())
            r.take(0x1D)
            for _ in range(100):
                r.str()
            r.expect(b"\x91", "evento comune")
            r.str()
            mark = r.byte()
            if mark == 0x92:
                r.str()
                r.int()
                r.expect(b"\x92", "evento comune")
            elif mark != 0x91:
                raise WolfError(T("unrecognized common event"))
            self.events.append((f"evento comune {ident} {name}", cmds))
        if r.byte() < 0x89 or r.p != len(r.d):
            raise WolfError(T("CommonEvent.dat has an unexpected structure"))


@dataclass
class DbField:
    name: str
    kind: int = 0             # 1 = nome di file
    index: int = 0


@dataclass
class DbType:
    name: str
    fields: list
    rows: list                # nomi delle righe (Str del file .project)
    values: list = field(default_factory=list)   # [(riga, DbField, Str)]


def read_project(data, utf8):
    r = Reader(data, utf8)
    types = []
    for _ in range(r.int()):
        name = r.str().text
        fields = [DbField(r.str().text) for _ in range(r.int())]
        rows = [r.str() for _ in range(r.int())]
        r.str()
        kinds = r.take(r.int())
        for f, k in zip(fields, kinds):
            f.kind = k
        for _ in range(r.int()):
            r.str()
        for _ in range(r.int()):
            for _ in range(r.int()):
                r.str()
        for _ in range(r.int()):
            r.take(4 * r.int())
        r.take(4 * r.int())
        types.append(DbType(name, fields, rows))
    if r.p != len(data):
        raise WolfError(T(".project file protected or with an unexpected structure"))
    return types


class DatabaseFile(WolfFile):
    """Il .dat contiene i valori; i nomi di tabelle, campi e righe stanno nel .project."""

    def __init__(self, path):
        super().__init__(path)
        version, start = self._open_dat(b"W\0\0OL\0FM\0", (0xC4,))
        self.types = read_project(self.path.with_suffix(".project").read_bytes(), self.utf8)
        r = Reader(self.body, self.utf8, start)
        if r.int() != len(self.types):
            raise WolfError(T("the .dat and .project files do not match"))
        for t in self.types:
            r.expect(b"\xfe\xff\xff\xff", "database")
            flag, nf = r.int(), r.int()
            if flag == 0x1D4C0:
                r.str()
            if nf > len(t.fields):
                raise WolfError(T("unexpected number of database fields"))
            for f in t.fields[:nf]:
                f.index = r.int()
            used = t.fields[:nf]
            texts = sorted((f for f in used if f.index >= 2000), key=lambda f: f.index)
            for row in range(r.int()):
                r.take(4 * (nf - len(texts)))
                label = t.rows[row].text if row < len(t.rows) else str(row)
                for f in texts:
                    t.values.append((label, f, r.str()))
        if r.byte() != version or r.p != len(r.d):
            raise WolfError(T("unexpected database structure"))


class ProjectFile(WolfFile):
    """Il .project di un database: qui servono solo i nomi delle righe, che qualche gioco mostra."""

    def __init__(self, path):
        super().__init__(path)
        self.utf8 = DatabaseFile(self.path.with_suffix(".dat")).utf8
        self.types = read_project(self.raw, self.utf8)


def open_file(path):
    path = Path(path)
    if path.suffix.lower() == ".mps":
        return MapFile(path)
    if path.name.lower() == "commonevent.dat":
        return CommonEventFile(path)
    if path.suffix.lower() == ".project":
        return ProjectFile(path)
    return DatabaseFile(path)


def find_files(data_dir):
    """File di gioco con testi, nell'ordine in cui conviene tradurli."""
    data_dir = Path(data_dir)
    basic = data_dir / "BasicData"
    files = [p.with_suffix(".dat") for p in sorted(basic.glob("*.project"))
             if p.name.lower() != "sysdatabasebasic.project" and p.with_suffix(".dat").exists()]
    common = basic / "CommonEvent.dat"
    if common.exists():
        files.append(common)
    return files + sorted(data_dir.rglob("*.mps"))
