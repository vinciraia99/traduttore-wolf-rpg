"""Google Colab al posto dell'AI su questo PC: stessa interfaccia di ai.Runtime (ensure, close)."""
import json
import os
import queue
import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path

import ai
import lingua
import traduci
from lingua import T

GPUS = {"T4": 15, "L4": 22, "A100": 40}       # GB di memoria video
PACKAGES = ("google-colab-cli==0.8.1", "jupyter-kernel-client==0.9.0")
WORKER = Path(__file__).resolve().parent / "colab_remoto.py"
ERRORS = {
    "login": "Google sign-in was not completed. Try again.",
    "busy": "Colab refused the machine: too many active sessions, or a temporary usage limit. Try again later.",
    "no_gpu": "Colab has no free GPU of this type right now. Try again later or choose another one.",
    "not_allowed": "Your Colab plan does not include this GPU. Choose T4.",
    "terms": "Colab refused access. Open colab.research.google.com once, accept the terms, then try again.",
    "lost": "Colab closed the session. Text already translated is saved: press Resume to continue.",
}


class Runtime:
    def __init__(self, folder=ai.RUNTIME, gpu="T4", log=lambda text: None):
        self.dir = Path(folder) / "colab"
        self.python = self.dir / ("Scripts/python.exe" if ai.WINDOWS else "bin/python")
        self.gpu, self.log, self.on_gpu = gpu, log, 0
        self.stage = lambda text: None         # riceve il risultato di ogni passaggio completato
        self.proc, self.answers, self.stop = None, queue.Queue(), lambda: False

    @property
    def signed_in(self):
        """Il token sta nel portachiavi del sistema; questo file ricorda solo che c'è, per la finestra."""
        return (self.dir / "accesso.txt").exists()

    def _login(self, progress, stop):
        self.stop, self.unsaved = stop, False
        self._install(progress)
        self._start()
        progress(T("Waiting for Google sign-in in the browser"), 0, 0)
        self._call("login", progress)
        if not self.unsaved:
            (self.dir / "accesso.txt").touch()

    def login(self, stop=lambda: False):
        """Solo l'accesso, senza accendere nessuna macchina."""
        try:
            self._login(lambda *a: None, stop)
        finally:
            self.close()

    def ensure(self, model, progress, stop=lambda: False):
        self._login(progress, stop)
        self.stage(T("Signed in to Google"))
        progress(T("Requesting a GPU from Colab"), 0, 0)
        self.stage(T("GPU ready: {name}", name=self._call("gpu", progress, kind=self.gpu)["name"]))
        progress(T("Preparing the Colab machine"), 0, 0)
        self.on_gpu = self._call("open", progress, model=model, lang=lingua.lang)["on_gpu"]
        return self

    def chat(self, *args):
        return self._call("chat", args=args)["text"] or ""

    def usage(self):
        return self._call("usage")

    def logout(self):
        """Toglie l'accesso salvato su questo PC."""
        if self.python.exists():
            self._start()
            try:
                self._call("logout")
            finally:
                self.close()
        (self.dir / "accesso.txt").unlink(missing_ok=True)

    def close(self):
        """Spegne la macchina di Colab. Restituisce False se non c'è la conferma."""
        proc, self.proc = self.proc, None
        if not proc:
            return True
        ok, end = False, time.time() + 60
        try:
            proc.stdin.write(b'{"op": "close"}\n')
            proc.stdin.close()
            while time.time() < end:
                message = self.answers.get(timeout=max(.1, end - time.time()))
                if message is None:
                    break
                if "closed" in message:
                    ok = message["closed"]
                    break
        except (OSError, queue.Empty):
            pass
        if not ok:
            self.log(T("WARNING: could not confirm that the Colab machine is off. Check it at "
                       "colab.research.google.com, under Runtime > Manage sessions."))
        return ok

    # ------------------------------------------------------------ interno

    def _install(self, progress):
        done = self.dir / "pronto.txt"
        if done.exists() and done.read_text("utf-8") == " ".join(PACKAGES) and self.python.exists():
            return
        if sys.version_info < (3, 12):
            raise RuntimeError(T("Google Colab needs Python 3.12 or later on this PC."))
        progress(T("Installing the Colab tools"), 0, 0)
        base = Path(sys.executable)
        if base.name.lower() == "pythonw.exe":
            base = base.with_name("python.exe")
        self.dir.parent.mkdir(exist_ok=True)
        for command in ([str(base), "-m", "venv", "--clear", str(self.dir)],
                        [str(self.python), "-m", "pip", "install", "-q", "--disable-pip-version-check", *PACKAGES]):
            proc = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                    stderr=subprocess.PIPE, creationflags=ai.NO_WINDOW)
            while True:
                try:
                    _, err = proc.communicate(timeout=.3)
                    break
                except subprocess.TimeoutExpired:
                    if self.stop():
                        proc.kill()
                        proc.communicate()
                        raise traduci.Stopped from None
            if proc.returncode:
                raise RuntimeError(T("Could not install the Colab tools: ") + err.decode(errors="replace")[-300:])
        done.write_text(" ".join(PACKAGES), "utf-8")

    def _start(self):
        self.close()
        home = self.dir / "home"
        home.mkdir(parents=True, exist_ok=True)
        self.answers = answers = queue.Queue()
        with open(self.dir / "colab.log", "w") as log:
            self.proc = subprocess.Popen(
                [str(self.python), "-u", str(WORKER)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=log,
                creationflags=ai.NO_WINDOW, start_new_session=not ai.WINDOWS,
                env={**os.environ, "USERPROFILE": str(home), "HOME": str(home), "PYTHONDONTWRITEBYTECODE": "1"})

        def read(stream):
            for line in stream:
                answers.put(json.loads(line))
            answers.put(None)
        threading.Thread(target=read, args=(self.proc.stdout,), daemon=True).start()

    def _call(self, op, progress=lambda *a: None, **values):
        if not self.proc:
            raise RuntimeError(T(ERRORS["lost"]))
        try:
            self.proc.stdin.write(json.dumps({"op": op, **values}).encode() + b"\n")
            self.proc.stdin.flush()
        except OSError:
            raise RuntimeError(T(ERRORS["lost"])) from None
        while True:
            # Una richiesta di traduzione si lascia finire; accesso e preparazione si possono interrompere
            if op != "chat" and self.stop():
                raise traduci.Stopped
            try:
                message = self.answers.get(timeout=.3)
            except queue.Empty:
                continue
            if message is None or "closed" in message:
                self.answers.put(message)      # serve anche a close(), se l'app si sta chiudendo
                if not self.proc:
                    raise traduci.Stopped
                raise RuntimeError(T("The Colab connection stopped: see runtime/colab/colab.log for details."))
            if "url" in message:
                webbrowser.open(message["url"])
            elif "note" in message:
                self.unsaved = True
                self.log(T("Google sign-in could not be saved: you will be asked again next time."))
            elif "progress" in message:
                progress("Colab: " + message["progress"][0], *message["progress"][1:])
            elif "error" in message:
                known = ERRORS.get(message["error"])
                raise RuntimeError(T(known) if known else f"Colab: {message['detail']}")
            elif "done" in message:
                return message["done"]
