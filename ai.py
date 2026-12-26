"""Ollama portable: scaricato, avviato e chiuso dal programma, tutto dentro runtime/.

Non usa e non modifica un'eventuale installazione di Ollama già presente: ha
la sua porta e la sua cartella dei modelli.
"""
import hashlib
import json
import os
import platform
import re
import shutil
import signal
import subprocess
import tarfile
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

import traduci
from lingua import T

RUNTIME = Path(__file__).resolve().parent / "runtime"
PORT = 11535
WINDOWS = os.name == "nt"
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

# Versioni e impronte stanno in downloads.json, che la pipeline settimanale (aggiorna.py) sa aggiornare
_OLLAMA = json.loads((Path(__file__).resolve().parent / "downloads.json").read_text("utf-8"))["ollama"]


def ollama_file(info, system):
    """Nome, dimensione, impronta e indirizzo di Ollama per un sistema."""
    item = info["files"][system]
    return {**item, "url": info["url"].format(version=info["version"], file=item["file"])}


OLLAMA = ollama_file(_OLLAMA, "windows" if WINDOWS else
                     "aarch64" if platform.machine() in ("aarch64", "arm64") else "x86_64")


def read_env(path):
    """Righe NOME=valore; quelle vuote e i commenti si saltano. Senza file restituisce un dizionario vuoto."""
    try:
        lines = Path(path).read_text("utf-8-sig").splitlines()
    except FileNotFoundError:
        return {}
    pairs = (ln.split("=", 1) for ln in lines if "=" in ln and not ln.lstrip().startswith("#"))
    return {k.strip(): v.strip().strip("\"'") for k, v in pairs}


def read_models(env):
    """Modelli di .env, nell'ordine dei blocchi MODEL_<n>_... -> {nome: dati}"""
    number = lambda text: int(text) if text.isdigit() else 0
    models = {}
    for n in sorted({int(m[1]) for k in env if (m := re.fullmatch(r"MODEL_(\d+)_NAME", k))}):
        get = lambda field: env.get(f"MODEL_{n}_{field}", "")
        if name := get("NAME"):
            chat = get("FORMAT")
            models[name] = {
                "vram": number(get("VRAM")), "url": get("URL"), "size": number(get("SIZE")),
                "sha256": get("SHA256").lower(),
                "modelfile": "FROM ./{file}\n" + (f"RENDERER {chat}\nPARSER {chat}\n" if chat else "")
                             + "PARAMETER num_ctx 8192\n"}
    return models


# I modelli stanno in .env, che è pubblico e nella repository: se uno sparisce si cambia lì, non nel codice
MODELS = read_models(read_env(Path(__file__).resolve().parent / ".env"))


def best_model(vram, models=None):
    """L'ultimo modello che sta nella memoria video (in GB); senza una scheda adatta, il più piccolo."""
    models = MODELS if models is None else models
    rated = [n for n, m in models.items() if m["vram"]] or list(models)
    if not rated:
        raise RuntimeError(T("No AI model in the .env file."))
    # Mezzo GB di tolleranza: una scheda "da 8 GB" ne dichiara spesso un po' meno
    return next((n for n in reversed(rated) if models[n]["vram"] <= vram + .5), rated[0])


def video_memory():
    """GB della scheda video più grande, di qualsiasi marca; 0 se non si riesce a sapere."""
    sizes = [0]
    if WINDOWS:
        import winreg
        base = r"SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}"
        for n in range(32):
            try:
                with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, rf"{base}\{n:04}") as key:
                    sizes.append(int(winreg.QueryValueEx(key, "HardwareInformation.qwMemorySize")[0]))
            except (OSError, TypeError, ValueError):
                pass
    else:
        for f in Path("/sys/class/drm").glob("card*/device/mem_info_vram_total"):     # AMD
            try:
                sizes.append(int(f.read_text()))
            except (OSError, ValueError):
                pass
        try:
            out = subprocess.run(["nvidia-smi", "--query-gpu=memory.total", "--format=csv,noheader,nounits"],
                                 capture_output=True, text=True, timeout=10).stdout
            sizes += [int(ln) << 20 for ln in out.split() if ln.isdigit()]
        except (OSError, subprocess.TimeoutExpired):
            pass
    return max(sizes) / (1 << 30)


def need_space(folder, size):
    free = shutil.disk_usage(folder).free
    if free < size:
        raise RuntimeError(T("Not enough space on {disk}: {need:.0f} GB free are needed, {free:.0f} available.",
                             disk=Path(folder).anchor, need=size / 1e9, free=free / 1e9))


def remote_size(url):
    """Dimensione dichiarata dal sito, quando .env non la indica."""
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "wolf-translator"}), timeout=60) as r:
            size = int(r.headers.get("Content-Length") or 0)
    except (OSError, ValueError) as e:
        raise RuntimeError(T("The AI model cannot be downloaded: {e}. It may have been removed: "
                             "choose another one in the .env file.", e=e)) from None
    if not size:
        raise RuntimeError(T("The site does not declare the model size: write it in its SIZE line in the .env file."))
    return size


def download(url, dest, size, sha256, progress, stop):
    """Scarica con ripresa da dove si era interrotto e controlla l'hash."""
    dest = Path(dest)
    part = dest.with_name(dest.name + ".part")
    errors = best = 0
    while (have := part.stat().st_size if part.exists() else 0) < size:
        req = urllib.request.Request(url, headers={"User-Agent": "wolf-translator", "Range": f"bytes={have}-"})
        try:
            with urllib.request.urlopen(req, timeout=60) as r, open(part, "ab" if r.status == 206 else "wb") as f:
                have = f.tell()
                while block := r.read(1 << 20):
                    if stop():
                        raise traduci.Stopped
                    f.write(block)
                    have += len(block)
                    progress(have, size)
            if have < size:                    # connessione chiusa prima, o file più corto del previsto
                raise OSError(f"{have} / {size} bytes")
        except (OSError, urllib.error.URLError) as e:
            if getattr(e, "code", None) in (401, 403, 404, 410):       # il file non c'è più: inutile insistere
                raise RuntimeError(T("The file is no longer available ({e}): {url}. If it is the AI model, "
                                     "choose another one in the .env file.", e=e, url=url)) from None
            errors = 1 if have > best else errors + 1      # finché si va avanti si continua a riprendere
            best = max(best, have)
            if errors > 5:
                raise RuntimeError(T("Download failed: {e}. Try again: it resumes where it stopped.", e=e)) from None
            time.sleep(3)
    digest = hashlib.sha256()
    with open(part, "rb") as f:
        while block := f.read(1 << 22):
            if stop():
                raise traduci.Stopped
            digest.update(block)
    if sha256 and digest.hexdigest() != sha256:
        part.unlink()
        raise RuntimeError(T("The downloaded file is damaged ({name}): try again.", name=dest.name))
    part.replace(dest)


class Runtime:
    """progress(testo, fatto, totale) - totale 0 = durata non nota."""

    def __init__(self, folder=RUNTIME, port=PORT):
        self.dir = Path(folder)
        self.exe = self.dir / "ollama" / ("ollama.exe" if WINDOWS else "bin/ollama")
        self.client = traduci.Ollama(f"http://127.0.0.1:{port}")
        # USERPROFILE e HOME: altrimenti Ollama crea la cartella .ollama nel profilo dell'utente
        self.env = {**os.environ, "OLLAMA_HOST": f"127.0.0.1:{port}", "OLLAMA_MODELS": str(self.dir / "models"),
                    "OLLAMA_LOAD_TIMEOUT": "20m",   # su Colab il disco è lento: servono quasi 5 minuti
                    **dict.fromkeys(("USERPROFILE", "LOCALAPPDATA", "HOME"), str(self.dir / "home"))}
        self.proc, self.on_gpu = None, 0

    def missing(self, model):
        """Byte ancora da scaricare, per avvisare prima di iniziare."""
        size = 0 if self.exe.exists() else OLLAMA["size"]
        name, _, tag = model.partition(":")
        # Ollama cambia ogni tanto il percorso dei registri: basta trovare .../<nome>/<versione>
        where = {0: f"*/library/{name}", 1: f"*/{name}"}.get(name.count("/"), name)
        found = any((self.dir / "models").glob(f"manifests*/{where}/{tag or 'latest'}")) if name else True
        return size + (0 if found else MODELS.get(model, {}).get("size") or 8_000_000_000)

    def ensure(self, model, progress, stop=lambda: False):
        (self.dir / "home").mkdir(parents=True, exist_ok=True)
        self._install(progress, stop)
        progress(T("Starting the AI"), 0, 0)
        self.start()
        if model not in (names := self.client.models()) and model + ":latest" not in names:
            self._model(model, progress, stop)
        progress(T("Loading the AI model into memory"), 0, 0)
        self.on_gpu = self.client.load(model)
        return self.client

    def _install(self, progress, stop):
        if self.exe.exists():
            return
        need_space(self.dir, OLLAMA["size"] * 4)
        archive, tmp = self.dir / OLLAMA["file"], self.dir / "ollama.tmp"
        if not archive.exists():
            download(OLLAMA["url"], archive, OLLAMA["size"], OLLAMA["sha256"],
                     lambda a, b: progress(T("Downloading portable Ollama"), a, b), stop)
        shutil.rmtree(tmp, ignore_errors=True)

        def show(done, total):
            if stop():
                raise traduci.Stopped
            progress(T("Extracting Ollama"), done, total)
        (self._unzip if archive.suffix == ".zip" else self._untar)(archive, tmp, show)
        tmp.replace(self.dir / "ollama")
        archive.unlink()

    @staticmethod
    def _unzip(archive, dest, show):
        with zipfile.ZipFile(archive) as z:
            items = z.infolist()
            total, done = sum(i.file_size for i in items), 0
            for i in items:
                show(done, total)
                z.extract(i, dest)
                done += i.file_size

    @staticmethod
    def _untar(archive, dest, show):
        import zstandard                       # serve solo su Linux: la installa start.sh
        with open(archive, "rb") as f, zstandard.ZstdDecompressor().stream_reader(f) as z, \
                tarfile.open(fileobj=z, mode="r|") as tar:
            for item in tar:
                show(f.tell(), OLLAMA["size"])
                tar.extract(item, dest, filter="tar")

    def start(self):
        if self.client.alive():
            return
        with open(self.dir / "ollama.log", "w") as log:
            self.proc = subprocess.Popen([str(self.exe), "serve"], env=self.env, stdout=log, stderr=log,
                                         stdin=subprocess.DEVNULL, creationflags=NO_WINDOW,
                                         start_new_session=not WINDOWS)
        for _ in range(60):
            if self.client.alive():
                return
            if self.proc.poll() is not None:
                break
            time.sleep(1)
        raise RuntimeError(T("Ollama did not start: see runtime/ollama.log for details."))

    def _model(self, model, progress, stop):
        info = MODELS.get(model)
        if not info or not info["url"]:
            def show(status, done, total):
                if stop():
                    raise traduci.Stopped
                progress(T("Downloading model {model}", model=model), done, total)
            self.client.pull(model, show)
            return
        size = info["size"] or remote_size(info["url"])
        need_space(self.dir, size * 2 + 1_000_000_000)
        # Il nome dipende dall'indirizzo: cambiando modello non si riprende il download di un altro file
        gguf = self.dir / f"modello-{hashlib.sha256(info['url'].encode()).hexdigest()[:8]}.gguf"
        modelfile = self.dir / "Modelfile"
        if not gguf.exists():
            download(info["url"], gguf, size, info["sha256"],
                     lambda a, b: progress(T("Downloading the AI model"), a, b), stop)
        progress(T("Preparing the AI model"), 0, 0)
        modelfile.write_text(info["modelfile"].format(file=gguf.name), "utf-8")
        res = subprocess.run([str(self.exe), "create", model, "-f", str(modelfile)], env=self.env, cwd=self.dir,
                             capture_output=True, stdin=subprocess.DEVNULL, creationflags=NO_WINDOW)
        if res.returncode:
            raise RuntimeError(T("Could not import the model: ") + res.stderr.decode(errors="replace")[-300:])
        gguf.unlink()
        modelfile.unlink()

    def close(self):
        """Chiude solo il server avviato da questo programma, con i processi figli."""
        if self.proc and self.proc.poll() is None:
            if WINDOWS:
                subprocess.run(["taskkill", "/F", "/T", "/PID", str(self.proc.pid)], capture_output=True,
                               creationflags=NO_WINDOW)
            else:
                os.killpg(self.proc.pid, signal.SIGTERM)
                try:
                    self.proc.wait(10)
                except subprocess.TimeoutExpired:
                    os.killpg(self.proc.pid, signal.SIGKILL)
        self.proc = None
