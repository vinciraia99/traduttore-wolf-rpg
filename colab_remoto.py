"""Processo che parla con Google Colab. Lo avvia colab.py con il Python di runtime/colab.

Riceve comandi JSON, uno per riga, e risponde allo stesso modo. Sta in un processo a parte perché
usa le librerie della CLI ufficiale di Colab, che al resto dell'app non servono.
La macchina viene spenta al comando "close" e anche se l'app sparisce (fine dell'input).
"""
import base64
import json
import os
import sys
import threading
import uuid
import webbrowser
from pathlib import Path

OUT, sys.stdout = sys.stdout, sys.stderr       # le librerie non devono sporcare le risposte
HERE = Path(__file__).resolve().parent
REMOTE_FILES = (".env", "downloads.json", "ai.py", "traduci.py", "wolf.py", "ortografia.py", "lingua.py")
MARK = "@@wolf "
write_lock = threading.Lock()


def send(**message):
    with write_lock:
        OUT.write(json.dumps(message) + "\n")
        OUT.flush()


class Failure(Exception):
    def __init__(self, code, detail=""):
        super().__init__(detail)
        self.code = code


class Browser:
    """Il browser lo apre l'app: da qui erediterebbe le cartelle private di questo processo."""

    def open(self, url, *_, **__):
        send(url=url)
        return True


class Session:
    def __init__(self):
        from colab_cli.common import State
        self.state = State()
        self.info = self.runtime = None
        self.machine = threading.Lock()        # tenuto durante creazione e spegnimento della macchina
        self.closing = False

    # ---------------------------------------------------------------- accesso

    def login(self):
        from colab_cli import auth
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        try:
            token = auth._get_token_from_keyring()
            creds = Credentials.from_authorized_user_info(json.loads(token)) if token else None
            if creds and not creds.valid:
                creds.refresh(Request())
        except Exception as e:
            print("accesso salvato non utilizzabile:", type(e).__name__)
            creds = None
        if not creds:
            creds = self._ask_login(auth)
        try:
            auth._save_token_to_keyring(creds.to_json())
        except Exception as e:                 # senza portachiavi l'accesso vale solo per questa volta
            print("accesso non salvato:", type(e).__name__)
            send(note="not_saved")
        auth._get_google_auth_credentials = lambda _: creds
        return {}

    @staticmethod
    def _ask_login(auth):
        """Accesso nel browser: Google rimanda la conferma a questo PC, senza codici da copiare."""
        from importlib import resources
        from google_auth_oauthlib.flow import InstalledAppFlow
        config = json.loads(resources.files("colab_cli").joinpath("oauth_config.json").read_text())
        flow = InstalledAppFlow.from_client_config(config, auth.PUBLIC_SCOPES)
        webbrowser.get = lambda *_: Browser()
        try:
            return flow.run_local_server(port=0, timeout_seconds=300, authorization_prompt_message="",
                                         success_message="Done: you can close this page. / Fatto: puoi chiudere questa pagina.")
        except Exception as e:
            raise Failure("login", type(e).__name__) from None

    def logout(self):
        from colab_cli import auth
        return {"removed": auth.clear_oauth_token()}

    # --------------------------------------------------------------- macchina

    def gpu(self, kind):
        """Accende la macchina e restituisce il nome della scheda video che Colab ha dato davvero."""
        with self.machine:
            if self.closing:
                raise Failure("closed")
            self._assign(kind)
        name = self._run(f"""
import json, subprocess
try:
    _name = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"],
                           capture_output=True, text=True).stdout.strip()
except OSError:
    _name = ""
print("\\n{MARK}" + json.dumps(_name), flush=True)
""")
        if not name:
            raise Failure("no_gpu", "nvidia-smi")
        return {"name": name}

    def open(self, model, lang):
        files = {n: (HERE / n).read_text("utf-8") for n in REMOTE_FILES if (HERE / n).exists()}
        result = self._run(f"""
import base64, json, os, subprocess, sys
os.makedirs("/content/wolf", exist_ok=True)
os.chdir("/content/wolf")
for name, text in json.loads(base64.b64decode("{pack(files)}")).items():
    open(name, "w", encoding="utf-8").write(text)
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "zstandard"], check=True, capture_output=True)
sys.path.insert(0, "/content/wolf")
import ai, lingua
lingua.lang = {lang!r}
_last = [None]
def _show(label, done, total):
    now = (label, int(100 * done / total) if total else -1)
    if now != _last[0]:
        _last[0] = now
        print("\\n{MARK}" + json.dumps([label, done, total]), flush=True)
_wolf = ai.Runtime()
_wolf.ensure({model!r}, _show)
print("\\n{MARK}" + json.dumps(_wolf.on_gpu), flush=True)
""", progress=True)
        return {"on_gpu": result}

    def _assign(self, gpu):
        import requests
        from colab_cli.client import ColabRequestError, TooManyAssignmentsError
        from colab_cli.commands.session import resolve_runtime_options
        from colab_cli.state import SessionState
        from colab_cli.utils import get_status_code
        variant, accelerator, shape = resolve_runtime_options(gpu=gpu)
        try:
            res = self.state.client.assign(uuid.uuid4(), variant=variant, accelerator=accelerator, shape=shape)
        except TooManyAssignmentsError:
            raise Failure("busy") from None
        except requests.exceptions.ReadTimeout:
            raise Failure("no_gpu", "timeout") from None
        except ColabRequestError as e:
            status = get_status_code(e)
            raise Failure({400: "not_allowed", 401: "login", 403: "terms"}.get(
                status, "no_gpu" if status in (502, 503, 504) else "other"), f"HTTP {status}") from None
        proxy = res.runtime_proxy_info
        self.info = SessionState(name="wolf-translator", token=proxy.token, url=proxy.url, endpoint=res.endpoint,
                                 token_expires_at=proxy.expires_at(), variant=variant.value,
                                 accelerator=accelerator.value, machine_shape=shape.name)

    def _connect(self):
        from colab_cli.runtime import ColabRuntime
        old = self.runtime
        if old:
            old.stop()
            # I permessi della macchina scadono: a ogni nuova connessione si chiedono aggiornati
            mine = [a for a in self.state.client.list_assignments() if a.endpoint == self.info.endpoint]
            if not mine:
                raise Failure("lost")
            self.info.token, self.info.url = mine[0].runtime_proxy_info.token, mine[0].runtime_proxy_info.url
        self.runtime = ColabRuntime(self.info.url, self.info.token, kernel_id=old and old.kernel_id,
                                    session_id=old and old.session_id)

    def _run(self, code, progress=False, attempts=3):
        """Esegue codice sulla macchina e restituisce l'ultimo messaggio contrassegnato."""
        def hook(out):
            if progress and out.get("output_type") == "stream" and isinstance(found := marked(out.get("text", "")), list):
                send(progress=found)
        for left in range(attempts - 1, -1, -1):
            try:
                if not self.runtime:
                    self._connect()
                outputs = self.runtime.execute_code(code, output_hook=hook, timeout=900)
                break
            except Failure:
                raise
            except Exception as e:
                print("connessione:", type(e).__name__, e)
                if self.closing or not left:
                    raise Failure("lost", type(e).__name__) from None
                self._connect()
        for out in outputs:
            if out.get("output_type") == "error":
                raise Failure("remote", f"{out.get('ename')}: {out.get('evalue')}"[:400])
        return marked("".join(o.get("text", "") for o in outputs if o.get("output_type") == "stream"))

    def chat(self, args):
        return {"text": self._run(f"""
import base64, json
print("\\n{MARK}" + json.dumps(_wolf.client.chat(*json.loads(base64.b64decode("{pack(args)}")))), flush=True)
""")}

    def usage(self):
        info = self.state.client.get_consumption_user_info()
        return {"balance": info.paid_compute_units_balance, "rate": info.consumption_rate_hourly}

    def close(self):
        """Spegne la macchina: altrimenti continuerebbe a consumare unità di calcolo."""
        self.closing = True
        with self.machine:
            if self.info:
                self.state.client.unassign(self.info.endpoint)
                self.info = None


def pack(data):
    return base64.b64encode(json.dumps(data).encode()).decode()


def marked(text):
    """Ultimo messaggio completo: il testo può arrivare a pezzi, quindi si cerca all'indietro."""
    for line in reversed(text.split("\n")):
        if line.startswith(MARK):
            try:
                return json.loads(line[len(MARK):])
            except ValueError:
                continue
    return None


def main():
    session, jobs, ready = Session(), [], threading.Condition()

    def read():
        for line in sys.stdin:
            job = json.loads(line)
            if job["op"] == "close":
                break
            with ready:
                jobs.append(job)
                ready.notify()
        ok = False
        for _ in range(3):
            try:
                session.close()
                ok = True
                break
            except Exception as e:
                print("spegnimento:", type(e).__name__, e)
        try:
            send(closed=ok)
        finally:
            os._exit(0)
    threading.Thread(target=read, daemon=True).start()
    while True:
        with ready:
            while not jobs:
                ready.wait()
            job = jobs.pop(0)
        try:
            send(done=getattr(session, job.pop("op"))(**job))
        except Failure as e:
            send(error=e.code, detail=str(e))
        except Exception as e:
            send(error="other", detail=f"{type(e).__name__}: {e}"[:400])


if __name__ == "__main__":
    main()
