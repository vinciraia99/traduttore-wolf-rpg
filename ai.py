"""Ollama portable: scaricato, avviato e chiuso dal programma, tutto dentro runtime/.

Non usa e non modifica un'eventuale installazione di Ollama già presente: ha
la sua porta e la sua cartella dei modelli.
"""
import hashlib
import os
import platform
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

_RELEASE = "https://github.com/ollama/ollama/releases/download/v0.40.26/"
OLLAMA = {
    "windows": {"file": "ollama-windows-amd64.zip", "size": 1812044673,
                "sha256": "29af00634c3e9122d0c48bc4973b96b5a1fd62ce359b0a25043c36c522bfc891"},
    "x86_64": {"file": "ollama-linux-amd64.tar.zst", "size": 1757318934,
               "sha256": "af4d3fd9162092b20626fcf1c28903d45fffe4b32a58a10343121467122a802d"},
    "aarch64": {"file": "ollama-linux-arm64.tar.zst", "size": 1822722683,
                "sha256": "9be76f2e6c315b9d60b4a4bdcf6620e91bb742ab238f0daffb71a4c8e110aaaa"},
}["windows" if WINDOWS else "aarch64" if platform.machine() in ("aarch64", "arm64") else "x86_64"]
# Estrae i giochi impacchettati (.wolf); progetto di Sinflower, licenza MIT
UBERWOLF = {
    "url": "https://github.com/Sinflower/UberWolf/releases/download/v0.6.4/UberWolfCli.exe",
    "size": 1827328,
    "sha256": "0c9645733ae9544df11ee0c859a7f2cb51aa547d5d13f7935cb480bdab96fb3a",
}
DEFAULT_MODEL = "gemma4-hauhau:12b"
# Modelli importati da un file GGUF; tutti gli altri nomi passano da "ollama pull"
GGUF = {
    DEFAULT_MODEL: {
        "url": "https://www.modelscope.ai/models/satgeze/Gemma4-12B-Uncensored-HauhauCS-1.5M-GGUF"
               "/resolve/master/gemma4-12b-uncensored-1.5M-Q4.gguf",
        "size": 7381381920,
        "sha256": "47a286af2c4cb8b914e190040c56ee3e0f189083c9da8c85efe3ecef8d991ae4",
        "modelfile": "FROM ./{file}\nRENDERER gemma4\nPARSER gemma4\nPARAMETER num_ctx 8192\n",
    },
}
MODELS = [DEFAULT_MODEL, "gemma4:12b", "gemma4:26b", "qwen3.5:9b"]


def need_space(folder, size):
    free = shutil.disk_usage(folder).free
    if free < size:
        raise RuntimeError(T("Not enough space on {disk}: {need:.0f} GB free are needed, {free:.0f} available.",
                             disk=Path(folder).anchor, need=size / 1e9, free=free / 1e9))


def download(url, dest, size, sha256, progress, stop):
    """Scarica con ripresa da dove si era interrotto e controlla l'hash."""
    dest = Path(dest)
    part = dest.with_name(dest.name + ".part")
    errors = 0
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
        except (OSError, urllib.error.URLError) as e:
            errors += 1
            if errors > 5:
                raise RuntimeError(T("Download failed: {e}. Try again: it resumes where it stopped.", e=e)) from None
            time.sleep(3)
    digest = hashlib.sha256()
    with open(part, "rb") as f:
        while block := f.read(1 << 22):
            if stop():
                raise traduci.Stopped
            digest.update(block)
    if digest.hexdigest() != sha256:
        part.unlink()
        raise RuntimeError(T("The downloaded file is damaged ({name}): try again.", name=dest.name))
    part.replace(dest)


def ensure_uberwolf(progress, stop=lambda: False):
    if not traduci.UBERWOLF.exists():
        traduci.UBERWOLF.parent.mkdir(exist_ok=True)
        download(UBERWOLF["url"], traduci.UBERWOLF, UBERWOLF["size"], UBERWOLF["sha256"],
                 lambda a, b: progress(T("Downloading UberWolf"), a, b), stop)


class Runtime:
    """progress(testo, fatto, totale) - totale 0 = durata non nota."""

    def __init__(self, folder=RUNTIME, port=PORT):
        self.dir = Path(folder)
        self.exe = self.dir / "ollama" / ("ollama.exe" if WINDOWS else "bin/ollama")
        self.client = traduci.Ollama(f"http://127.0.0.1:{port}")
        # USERPROFILE e HOME: altrimenti Ollama crea la cartella .ollama nel profilo dell'utente
        self.env = {**os.environ, "OLLAMA_HOST": f"127.0.0.1:{port}", "OLLAMA_MODELS": str(self.dir / "models"),
                    **dict.fromkeys(("USERPROFILE", "LOCALAPPDATA", "HOME"), str(self.dir / "home"))}
        self.proc = None

    def missing(self, model=DEFAULT_MODEL):
        """Byte ancora da scaricare, per avvisare prima di iniziare."""
        size = 0 if self.exe.exists() else OLLAMA["size"]
        name, _, tag = model.partition(":")
        # Ollama cambia ogni tanto il percorso dei registri: basta trovare .../<nome>/<versione>
        found = any((self.dir / "models").glob(f"manifests*/*/library/{name}/{tag or 'latest'}")) if name else True
        return size + (0 if found else GGUF.get(model, {"size": 8_000_000_000})["size"])

    def ensure(self, model, progress, stop=lambda: False):
        (self.dir / "home").mkdir(parents=True, exist_ok=True)
        self._install(progress, stop)
        progress(T("Starting the AI"), 0, 0)
        self.start()
        if model not in (names := self.client.models()) and model + ":latest" not in names:
            self._model(model, progress, stop)
        return self.client

    def _install(self, progress, stop):
        if self.exe.exists():
            return
        need_space(self.dir, OLLAMA["size"] * 4)
        archive, tmp = self.dir / OLLAMA["file"], self.dir / "ollama.tmp"
        if not archive.exists():
            download(_RELEASE + OLLAMA["file"], archive, OLLAMA["size"], OLLAMA["sha256"],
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
        info = GGUF.get(model)
        if not info:
            def show(status, done, total):
                if stop():
                    raise traduci.Stopped
                progress(T("Downloading model {model}", model=model), done, total)
            self.client.pull(model, show)
            return
        need_space(self.dir, info["size"] * 2 + 1_000_000_000)
        gguf, modelfile = self.dir / "modello.gguf", self.dir / "Modelfile"
        if not gguf.exists():
            download(info["url"], gguf, info["size"], info["sha256"],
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
