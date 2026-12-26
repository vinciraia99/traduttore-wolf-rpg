"""Interfaccia a passi: cartelle, lingua, traduzione, correzioni, risultato."""
import ctypes
import json
import os
import queue
import subprocess
import threading
import time
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from tkinter.scrolledtext import ScrolledText

import ai
import colab
import lingua
import traduci
from lingua import T

SETTINGS = Path(__file__).resolve().parent / "impostazioni.json"
STEPS = ("Folders", "Language", "Translation", "Corrections", "Result")
BG, SIDE, INK, SOFT = "#f6f7fb", "#232946", "#1f2430", "#667085"
ACCENT, GREEN, RED, AMBER, LINE = "#4f5bd5", "#1e9e5a", "#c93a3a", "#b7791f", "#d9dce6"
FONT = "Segoe UI" if os.name == "nt" else "sans-serif"
MAX_ROWS = 3000


def open_path(path):
    if os.name == "nt":
        os.startfile(path)
    else:
        subprocess.Popen(["xdg-open", str(path)], start_new_session=True)


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        # Le misure seguono l'ingrandimento di Windows, come già fanno i caratteri
        self.k = max(1, self.winfo_fpixels("1i") / 96)
        room = self.winfo_screenwidth(), self.winfo_screenheight() - self.px(90)
        w, h = min(self.px(1180), room[0]), min(self.px(780), room[1])
        self.geometry(f"{w}x{h}+{(room[0] - w) // 2}+{(room[1] - h) // 2}")
        self.minsize(min(self.px(960), w), min(self.px(680), h))
        self.configure(bg=BG)
        self.q = queue.Queue()
        self.busy = self.halt = False
        self.step = self.reached = 0
        self.project, self.result, self.rows = None, None, {}
        self.runtime = ai.Runtime()
        self.vram = ai.video_memory()
        self.cloud = colab.Runtime(log=self.log)
        self.steps, self.drawn = [], -1        # passaggi della preparazione dell'AI
        self.waiting = None                    # (testo, inizio) di un'attesa senza percentuale
        try:
            self.cfg = json.loads(SETTINGS.read_text("utf-8"))
        except (OSError, ValueError):
            self.cfg = {}
        lingua.lang = self.cfg.get("ui", "en")
        self.title(T("WOLF RPG Translator"))
        self._style()
        self._layout()
        self.show(0)
        self.protocol("WM_DELETE_WINDOW", self._close)
        self.after(80, self._poll)

    def px(self, n):
        return round(n * self.k)

    # ------------------------------------------------------------ struttura

    def _style(self):
        st = ttk.Style(self)
        st.theme_use("clam")
        st.configure(".", background=BG, foreground=INK, font=(FONT, 9))
        st.configure("TEntry", padding=7, fieldbackground="white", bordercolor=LINE, lightcolor=LINE)
        st.configure("TCombobox", padding=6, fieldbackground="white", bordercolor=LINE, arrowsize=14)
        st.map("TCombobox", fieldbackground=[("readonly", "white")], foreground=[("readonly", INK)],
               selectbackground=[("readonly", "white")], selectforeground=[("readonly", INK)])
        st.configure("TButton", padding=(14, 8), background="white", bordercolor=LINE, lightcolor="white",
                     darkcolor="white", relief="flat")
        st.map("TButton", background=[("active", "#eceefb")], foreground=[("disabled", "#a5aab8")])
        st.configure("Go.TButton", background=ACCENT, foreground="white", bordercolor=ACCENT, lightcolor=ACCENT,
                     darkcolor=ACCENT, font=(FONT, 9, "bold"), padding=(20, 9))
        st.map("Go.TButton", background=[("disabled", "#c9cde8"), ("active", "#3f4abd")],
               foreground=[("disabled", "white")])
        st.configure("Horizontal.TProgressbar", background=ACCENT, troughcolor="#e4e7f2", bordercolor="#e4e7f2",
                     lightcolor=ACCENT, darkcolor=ACCENT, thickness=14)
        st.configure("Treeview", rowheight=self.px(23), fieldbackground="white", background="white", bordercolor=LINE)
        st.configure("Treeview.Heading", font=(FONT, 9, "bold"), background="#eceef6", relief="flat", padding=6)
        st.map("Treeview", background=[("selected", ACCENT)], foreground=[("selected", "white")])

    def _layout(self):
        side = tk.Frame(self, bg=SIDE, width=self.px(210))
        side.pack(side="left", fill="y")
        side.pack_propagate(False)
        tk.Label(side, text=T("WOLF RPG\nTranslator"), bg=SIDE, fg="white", font=(FONT, 15, "bold"),
                 justify="left").pack(anchor="w", padx=22, pady=(26, 28))
        self.marks = []
        for i, name in enumerate(STEPS):
            row = tk.Frame(side, bg=SIDE)
            row.pack(fill="x", padx=20, pady=7)
            dot = tk.Canvas(row, width=30, height=30, bg=SIDE, highlightthickness=0)
            dot.pack(side="left")
            label = tk.Label(row, text=T(name), bg=SIDE, font=(FONT, 10))
            label.pack(side="left", padx=10)
            for w in (dot, label):
                w.bind("<Button-1>", lambda _, n=i: self._jump(n))
            self.marks.append((dot, label))

        row = tk.Frame(side, bg=SIDE)
        row.pack(side="bottom", anchor="w", padx=22, pady=20)
        self.langs = {}
        for code, name in lingua.NAMES.items():
            self.langs[code] = tk.Label(row, text=name, bg=SIDE, font=(FONT, 9))
            self.langs[code].pack(side="left", padx=(0, 14))
            self.langs[code].bind("<Button-1>", lambda _, c=code: self._set_ui(c))

        main = ttk.Frame(self, padding=(30, 24, 30, 18))
        main.pack(side="left", fill="both", expand=True)
        nav = ttk.Frame(main)
        nav.pack(side="bottom", fill="x", pady=(14, 0))
        self.back = ttk.Button(nav, text=T("Back"), command=lambda: self.show(self.step - 1))
        self.back.pack(side="left")
        self.next = ttk.Button(nav, style="Go.TButton", command=self._next)
        self.next.pack(side="right")
        self.hint = ttk.Label(nav, foreground=SOFT)
        self.hint.pack(side="right", padx=14)
        self.pages = []
        for make in (self._page_folders, self._page_language, self._page_run, self._page_review, self._page_done):
            page = ttk.Frame(main)
            make(page)
            self.pages.append(page)

    def _title(self, page, title, text):
        ttk.Label(page, text=title, font=(FONT, 17, "bold")).pack(anchor="w")
        ttk.Label(page, text=text, foreground=SOFT, wraplength=self.px(880)).pack(anchor="w", pady=(2, 18))

    def show(self, n):
        self.pages[self.step].pack_forget()
        self.step = n
        self.reached = max(self.reached, n)
        self.pages[n].pack(fill="both", expand=True)
        if n == 1:
            self._show_need()
        if n == 3:
            self._fill()
        self._refresh()

    def _set_ui(self, code):
        """Cambia la lingua dell'interfaccia ricostruendo la finestra allo stesso passo."""
        if self.busy or code == lingua.lang:
            return
        self._save_edit()
        lingua.lang = code
        self._save_cfg()
        step, phase = self.step, self.phase
        for w in self.winfo_children():
            w.destroy()
        self.title(T("WOLF RPG Translator"))
        self.step = 0
        self._layout()
        self._phase(phase)
        self._check_folders()
        if self.project:
            self.history_of = (self.cfg["out"], self.cfg["target"])
            self._on_saved(list(self.project.memory["texts"].items())[-200:])
        if step >= 2:
            self._on_done()
            if self.phase == 4:
                self._on_bar(1, T("Translation complete. Press Next to review it."))
        if step == 4:
            self._show_result(self.result)
        else:
            self.show(step)

    def _jump(self, n):
        """Dal menu laterale si torna solo a passi già visti e ancora validi."""
        if not self.busy and n < self.step:
            self.show(n)

    def _refresh(self):
        for i, (dot, label) in enumerate(self.marks):
            done, now = i < self.step or (i == 4 and self.result is not None and self.step == 4), i == self.step
            dot.delete("all")
            color = GREEN if done else ACCENT if now else "#3b4268"
            dot.create_oval(2, 2, 28, 28, fill=color, outline=color)
            dot.create_text(15, 15, text="✓" if done else i + 1, fill="white", font=(FONT, 10, "bold"))
            label.configure(fg="white" if now or done else "#9aa1c4", font=(FONT, 10, "bold" if now else "normal"))
        for code, label in self.langs.items():
            now = code == lingua.lang
            label.configure(fg="white" if now else "#5b6390" if self.busy else "#9aa1c4",
                            font=(FONT, 9, "bold" if now else "normal"), cursor="" if now or self.busy else "hand2")
        text = (T("Next"), T("Start translating"), T("Next"), T("Create translated game"), T("Translate another game"))[self.step]
        ready = not self.busy
        hint = ""
        if self.step == 0:
            ready = ready and self.folders_ok
        elif self.step == 2:
            done = bool(self.project and self.project.files and self.project.memory["texts"])
            ready = ready and done
            if ready and self.project.pending():
                hint = T("Some text is missing: you can resume, or continue anyway")
        self.next.configure(text=text, state="normal" if ready else "disabled")
        self.back.configure(state="normal" if self.step and not self.busy else "disabled")
        self.hint.configure(text=hint)

    def _next(self):
        if self.step == 1:
            self._save_cfg()
            self.show(2)
            self._start()
        elif self.step == 3:
            self._save_edit()
            self._run(self._write_game)
        elif self.step == 4:
            self.project = self.result = None
            self.game.set("")
            self.out.set("")
            self.reached = 0
            self.show(0)
        else:
            self.show(self.step + 1)

    # ------------------------------------------------------ passo 1: cartelle

    def _page_folders(self, page):
        self._title(page, T("Choose the folders"), T("The original game is never modified: the program works on a copy."))
        self.game = tk.StringVar(value=self.cfg.get("game", ""))
        self.out = tk.StringVar(value=self.cfg.get("out", ""))
        self.checks = []
        for title, var, pick in ((T("Game to translate (the folder with Game.exe)"), self.game, self._pick_game),
                                 (T("Where to save the translated game"), self.out, self._pick_out)):
            ttk.Label(page, text=title, font=(FONT, 10, "bold")).pack(anchor="w", pady=(8, 4))
            row = ttk.Frame(page)
            row.pack(fill="x")
            ttk.Entry(row, textvariable=var).pack(side="left", fill="x", expand=True)
            ttk.Button(row, text=T("Browse..."), command=pick).pack(side="left", padx=(8, 0))
            note = ttk.Label(page, wraplength=self.px(880))
            note.pack(anchor="w", pady=(5, 14))
            self.checks.append(note)
            var.trace_add("write", lambda *_: self._check_folders())
        self.folders_ok = False
        self.after_idle(self._check_folders)

    def _check_folders(self):
        game, out = self.game.get().strip(), self.out.get().strip()
        try:
            a = traduci.check_game(game) if game else (None, "")
            b = traduci.check_out(game, out) if game and out else (None, "")
        except (OSError, ValueError, KeyError) as e:
            a, b = (False, str(e)), (None, "")
        for note, (ok, text) in zip(self.checks, (a, b)):
            note.configure(text=f"{'✓' if ok else '✕'}  {text}" if text else "", foreground=GREEN if ok else RED)
        self.folders_ok = bool(a[0] and b[0])
        self._refresh()

    def _pick_game(self):
        if d := filedialog.askdirectory(title=T("Folder that contains Game.exe")):
            d = os.path.normpath(d)
            old = self.game.get()
            if self.out.get() in ("", old + " - tradotto", old + " - translated"):
                self.out.set(d + T(" - translated"))
            self.game.set(d)

    def _pick_out(self):
        if d := filedialog.askdirectory(title=T("Empty folder for the translated game")):
            self.out.set(os.path.normpath(d))

    # -------------------------------------------------------- passo 2: lingua

    def _page_language(self, page):
        self._title(page, T("Choose the language"), T("Choose which language to translate from and into, and where the AI runs."))
        row = ttk.Frame(page)
        row.pack(fill="x")
        self.source = tk.StringVar(value=self.cfg.get("source", "Automatica"))
        self.target = tk.StringVar(value=self.cfg.get("target", "Italiano"))
        for title, var, options in ((T("Game language"), self.source, traduci.SOURCES),
                                    (T("Translate into"), self.target, traduci.LANGS)):
            box = ttk.Frame(row)
            box.pack(side="left", padx=(0, 24))
            ttk.Label(box, text=title, font=(FONT, 10, "bold")).pack(anchor="w", pady=(0, 4))
            self._choice(box, var, options).pack()
        ttk.Label(page, text=T("Where the AI runs"), font=(FONT, 10, "bold")).pack(anchor="w", pady=(16, 2))
        row = ttk.Frame(page)
        row.pack(fill="x")
        self.engine = tk.StringVar(value=self.cfg.get("engine", "local"))
        for value, text in (("local", T("On this PC (recommended)")), ("colab", T("On Google Colab"))):
            tk.Radiobutton(row, text=text, value=value, variable=self.engine, command=self._show_need, bg=BG, fg=INK,
                           activebackground=BG, selectcolor="white", font=(FONT, 9), bd=0,
                           highlightthickness=0).pack(side="left", padx=(0, 18))
        self.gpu = tk.StringVar(value=self.cfg.get("gpu", "T4"))
        self.gpu_box = ttk.Frame(row)
        ttk.Label(self.gpu_box, text="GPU").pack(side="left", padx=(0, 6))
        ttk.Combobox(self.gpu_box, textvariable=self.gpu, values=list(colab.GPUS), state="readonly", width=6).pack(side="left")
        self.gpu.trace_add("write", lambda *_: self._show_model())
        self.account = ttk.Button(self.gpu_box, command=self._google)
        self.account.pack(side="left", padx=12)
        self.account_state = ttk.Label(self.gpu_box)
        self.account_state.pack(side="left")
        self.where = ttk.Label(page, wraplength=self.px(880))
        self.where.pack(anchor="w", pady=(4, 0))
        ttk.Label(page, text=T("Notes about the game (optional)"),
                  font=(FONT, 10, "bold")).pack(anchor="w", pady=(18, 2))
        ttk.Label(page, text=T("Characters, their gender, the tone of the story. If you leave this empty, the AI works it out from the game."),
                  foreground=SOFT).pack(anchor="w", pady=(0, 4))
        self.notes = self._text(page, 3)
        self.notes.pack(fill="x")
        self.notes.insert("1.0", self.cfg.get("notes", ""))

        self.more = tk.BooleanVar()
        self._check(page, T("Show advanced options"), self.more, self._toggle_more).pack(anchor="w", pady=(14, 6))
        self.extra = ttk.Frame(page)
        kinds = ttk.Frame(self.extra)
        kinds.pack(side="bottom", fill="x", pady=(10, 0))
        left, right = ttk.Frame(self.extra), ttk.Frame(self.extra)
        left.pack(side="left", anchor="n", padx=(0, 24))
        right.pack(side="left", fill="both", expand=True)
        ttk.Label(left, text=T("AI model")).pack(anchor="w")
        saved = self.cfg.get("model")
        self.model = tk.StringVar(value=saved if saved in ai.MODELS else T("Chosen by the program"))
        ttk.Combobox(left, textvariable=self.model, values=[T("Chosen by the program"), *ai.MODELS], state="readonly",
                     width=26).pack(anchor="w", pady=(2, 4))
        self.chosen = ttk.Label(left, foreground=SOFT, wraplength=self.px(210), justify="left")
        self.chosen.pack(anchor="w", pady=(0, 8))
        self.model.trace_add("write", lambda *_: self._show_need())
        self.cats = {}
        for i, (cat, label) in enumerate(traduci.CATEGORIES.items()):
            v = self.cats[cat] = tk.BooleanVar(value=self.cfg.get("cats", {}).get(cat, True))
            self._check(kinds, T(label), v).grid(row=i // 3, column=i % 3, sticky="w", padx=(0, 22))
        ttk.Label(right, text=T("Glossary, one term per line: original = translation")).pack(anchor="w")
        self.gloss = self._text(right, 4)
        self.gloss.pack(fill="both", expand=True, pady=(2, 0))
        self.gloss.insert("1.0", self.cfg.get("glossary", ""))
        self.need = ttk.Label(page, foreground=AMBER, wraplength=self.px(880))
        self.need.pack(side="bottom", anchor="w")

    @staticmethod
    def _choice(parent, var, options):
        """Menu che mostra i nomi nella lingua dell'interfaccia e tiene in var il valore interno."""
        keys, box = list(options), ttk.Combobox(parent, values=[T(v) for v in options.values()], state="readonly", width=24)
        update = lambda *_: box.current(keys.index(var.get())) if var.get() in keys else None
        update()
        var.trace_add("write", update)
        box.bind("<<ComboboxSelected>>", lambda _: var.set(keys[box.current()]))
        return box

    @staticmethod
    def _check(parent, text, var, command=None):
        return tk.Checkbutton(parent, text=text, variable=var, command=command or (lambda: None), bg=BG, fg=INK,
                              activebackground=BG, selectcolor="white", font=(FONT, 9), bd=0, highlightthickness=0)

    @staticmethod
    def _text(parent, height):
        return tk.Text(parent, height=height, wrap="word", font=(FONT, 9), relief="flat", padx=8, pady=6,
                       highlightthickness=1, highlightbackground=LINE, highlightcolor=ACCENT, undo=True)

    def _toggle_more(self):
        if self.more.get():
            self.extra.pack(fill="both", expand=True)
        else:
            self.extra.pack_forget()

    def _google(self):
        """Un solo pulsante: accedi, annulla l'accesso in corso oppure esci, secondo lo stato."""
        if self.busy:
            self.halt = True
            self.account.configure(state="disabled")
            return
        if self.cloud.signed_in:
            self._run(self.cloud.logout)
        else:
            self._run(self.cloud.login, lambda: self.halt)
        self._show_account()

    def _show_account(self):
        inside = self.cloud.signed_in
        if self.busy and not inside:
            button, text, color = T("Cancel"), T("Waiting for Google sign-in in the browser") + "...", SOFT
        elif inside:
            button, text, color = T("Sign out of Google"), "✓  " + T("Signed in to Google"), GREEN
        else:
            button, text, color = T("Sign in with Google"), T("Not signed in"), SOFT
        self.account.configure(text=button, state="disabled" if self.busy and inside else "normal")
        self.account_state.configure(text=text, foreground=color)

    def _model_name(self, cfg):
        """Il modello scelto oppure, in automatico, quello adatto alla scheda video che lo farà girare."""
        if cfg.get("model") in ai.MODELS:
            return cfg["model"]
        return ai.best_model(colab.GPUS.get(cfg.get("gpu"), 15) if cfg.get("engine") == "colab" else self.vram)

    def _show_model(self):
        remote = self.engine.get() == "colab"
        name = self._model_name({"model": self.model.get(), "engine": self.engine.get(), "gpu": self.gpu.get()})
        vram = colab.GPUS.get(self.gpu.get(), 15) if remote else self.vram
        self.chosen.configure(text=T("{model}, for a graphics card with {gb:.0f} GB", model=name, gb=vram) if vram else
                              T("{model}: no graphics card recognized, it will be slow", model=name))
        return name

    def _show_need(self):
        model = self._show_model()
        if self.engine.get() == "colab":
            self.gpu_box.pack(side="left")
            self._show_account()
            self.where.configure(foreground=AMBER, text=T(
                "Game text is sent to Google's servers. A Google account is needed: sign-in opens in the browser. "
                "On paid plans the machine uses compute units while it is on; free GPUs may not be available."))
            self.need.configure(text="")
            return
        self.gpu_box.pack_forget()
        self.where.configure(foreground=SOFT, text=T("Game text never leaves your PC."))
        size = self.runtime.missing(model)
        text = T("The AI is downloaded the first time only: about {gb:.0f} GB, into the program folder.",
                 gb=size / 1e9) if size else ""
        if ai.MODELS[model]["vram"] > self.vram + .5:
            text += ("  " if text else "") + T("This model is larger than the memory of your graphics card: it will be slow.")
        self.need.configure(text=text)

    # ---------------------------------------------------- passo 3: traduzione

    def _page_run(self, page):
        self._title(page, T("Translation"), T("You can stop at any time: text already translated stays saved."))
        row = ttk.Frame(page)
        row.pack(fill="x")
        self.phases = []
        for name in (T("Game copy"), T("Reading text"), T("AI ready"), T("Translation")):
            label = ttk.Label(row, font=(FONT, 9))
            label.name = name
            label.pack(side="left", padx=(0, 26))
            self.phases.append(label)
        self._phase(-1)
        self.bar = ttk.Progressbar(page, maximum=1)
        self.bar.pack(fill="x", pady=(16, 6))
        line = ttk.Frame(page)
        line.pack(fill="x")
        self.status = ttk.Label(line, foreground=SOFT)
        self.status.pack(side="left")
        self.toggle = ttk.Button(line, text=T("Stop"), command=self._toggle_run)
        self.toggle.pack(side="right")
        self.logbox = ScrolledText(page, height=4, state="disabled", wrap="word", font=(FONT, 9), relief="flat",
                                   highlightthickness=1, highlightbackground=LINE)
        self.logbox.pack(side="bottom", fill="x")
        ttk.Label(page, text=T("Details"), foreground=SOFT).pack(side="bottom", anchor="w", pady=(8, 2))
        head = ttk.Frame(page)
        head.pack(fill="x", pady=(10, 4))
        self.below = ttk.Label(head, text=T("Translation history"), font=(FONT, 10, "bold"))
        self.below.pack(side="left")
        self.latest = ttk.Button(head, text=T("Go to latest"), command=lambda: self.history.see("end"))
        self.latest.pack(side="right")
        box = ttk.Frame(page)
        box.pack(fill="both", expand=True)
        self.history = tk.Text(box, height=5, state="disabled", wrap="word", font=(FONT, 10), relief="flat",
                               padx=14, pady=6, highlightthickness=1, highlightbackground=LINE, cursor="arrow")
        self.history.tag_configure("a", foreground=SOFT, font=(FONT, 9), spacing1=self.px(7))
        self.history.tag_configure("b", foreground=INK, spacing3=self.px(5))
        self.history_bar = ttk.Scrollbar(box, command=self.history.yview)
        self.history_bar.pack(side="right", fill="y")
        self.history.pack(side="left", fill="both", expand=True)
        self.history.configure(yscrollcommand=self._history_moved)
        self.history_of = None
        # Mentre l'AI si prepara non arrivano traduzioni: al posto della cronologia si vedono i passaggi
        self.prep = tk.Text(box, state="disabled", wrap="word", font=(FONT, 10), relief="flat", padx=14, pady=10,
                            highlightthickness=1, highlightbackground=LINE, cursor="arrow", spacing1=self.px(5))
        for tag, color in (("ok", GREEN), ("now", ACCENT), ("bad", RED), ("soft", SOFT)):
            self.prep.tag_configure(tag, foreground=color)

    def _on_prep(self, label, detail=""):
        """Nuovo passaggio della preparazione dell'AI, o avanzamento di quello in corso."""
        if not self.steps or self.steps[-1]["label"] != label:
            self._end_step()
            self.steps.append({"label": label, "text": label, "start": time.time(), "end": None})
        self.steps[-1]["detail"] = detail
        self._draw_prep()

    def _on_prepped(self, text):
        """Il passaggio in corso è riuscito: al suo posto si mostra il risultato."""
        if self.steps:
            self.steps[-1]["text"] = text
        self._end_step()
        self._draw_prep()

    def _end_step(self):
        if self.steps and not self.steps[-1]["end"]:
            self.steps[-1].update(end=time.time(), detail="")

    def _draw_prep(self, failed=False):
        self.prep.configure(state="normal")
        self.prep.delete("1.0", "end")
        for st in self.steps:
            mark, tag = ("✓", "ok") if st["end"] else ("✕", "bad") if failed else ("●", "now")
            n = int((st["end"] or time.time()) - st["start"])
            self.prep.insert("end", mark + "  ", tag, st["text"] + st["detail"], "", f"   {n // 60}:{n % 60:02}\n", "soft")
        self.prep.see("end")
        self.prep.configure(state="disabled")

    def _on_prep_view(self, on):
        """Scambia la cronologia con i passaggi della preparazione."""
        if on:
            self.steps = []
            self._draw_prep()
            self.prep.place(relwidth=1, relheight=1)
            self.latest.pack_forget()
        else:
            self.prep.place_forget()
            self.latest.pack(side="right")
        self.below.configure(text=T("Preparing the AI") if on else T("Translation history"))

    def _history_moved(self, first, last):
        self.history_bar.set(first, last)
        self.latest.configure(state="disabled" if float(last) > .999 else "normal")

    def _phase(self, n, failed=False):
        for i, label in enumerate(self.phases):
            mark, color = ("✓", GREEN) if i < n else ("✕", RED) if i == n and failed else ("●", ACCENT) if i == n else ("○", SOFT)
            label.configure(text=f"{mark}  {label.name}", foreground=color)
        self.phase = n

    def _toggle_run(self):
        if self.busy:
            self.halt = True
            self.toggle.configure(state="disabled")
            self.status.configure(text=T("Stopping after the current batch..."))
        else:
            self._start()

    def _start(self):
        if self.history_of != (now := (self.cfg["out"], self.cfg["target"])):
            self.history_of = now
            self.history.configure(state="normal")
            self.history.delete("1.0", "end")
            self.history.configure(state="disabled")
        self.project = None                    # quello vecchio potrebbe essere di un altro gioco
        self._run(self._translate, dict(self.cfg))

    def _translate(self, cfg):
        """Gira in un thread: parla con la finestra solo attraverso la coda."""
        put = lambda *a: self.q.put(a)
        put("phase", 0)

        def fetch(label, done, total):
            size = T("  {done:.1f} of {total:.1f} GB", done=done / 1e9, total=total / 1e9) if total else "..."
            put("bar", done / total if total else None, label + size)
        put("bar", None, T("Preparing the game copy..."))
        p = traduci.Project(cfg["game"], cfg["out"], self.log, cfg["target"])
        p.prepare()
        put("phase", 1)
        put("bar", None, T("Reading the game text..."))
        p.analyze(cfg["source"], [c for c, on in cfg["cats"].items() if on])
        self.project = p
        put("phase", 2)
        saved = len(p.memory["texts"])
        put("saved", list(p.memory["texts"].items())[-200:])
        glossary = dict(map(str.strip, ln.split("=", 1)) for ln in cfg["glossary"].splitlines() if "=" in ln)

        def show(done, total, a, b):
            if not start[0]:
                start[0] = time.time(), done - 1
            left = (time.time() - start[0][0]) / (done - start[0][1]) * (total - done) / 60
            when = T("about {n:.1f} hours", n=left / 60) if left > 90 else T("about {n:.0f} minutes", n=left) \
                if left >= 1.5 else T("about a minute")
            put("bar", (saved + done) / (saved + total),
                T("{done} of {total} lines - {when} left", done=saved + done, total=saved + total, when=when))
            if b:
                put("live", a, b)
        if not p.todo(glossary):
            put("phase", 4)
            put("bar", 1, T("Translation complete. Press Next to review it."))
            self.log(T("Everything is already translated in this output folder: the AI was not started."))
            return
        remote = cfg.get("engine") == "colab"
        model = self._model_name(cfg)
        runtime = self.cloud if remote else self.runtime
        self.cloud.gpu = cfg.get("gpu", "T4")
        self.cloud.stage = lambda text: put("prepped", text)

        def prepare(label, done, total):
            fetch(label, done, total)
            put("prep", label, f"   {done / total:.0%}" if total else "")
        put("prep_view", True)
        try:
            client = runtime.ensure(model, prepare, lambda: self.halt)
            loaded = T("AI model loaded: {n:.0%} on the graphics card", n=runtime.on_gpu)
            put("prepped", loaded)
            self.log(loaded)
            put("prep_view", False)
            put("phase", 3)
            put("bar", None, T("Translating the first lines..."))
            start = [None]                     # parte con la prima riga: prima l'AI studia il gioco
            p.translate(client, model, glossary, cfg["notes"], show, lambda: self.halt,
                        stage=lambda text: put("bar", None, text + "..."))
        finally:
            if remote:                         # accesa consumerebbe unità anche senza lavorare
                put("bar", None, T("Turning off the Colab machine..."))
                if self.cloud.close():
                    self.log(T("Colab machine turned off."))
        put("phase", 4)
        put("bar", 1, T("Translation complete. Press Next to review it."))

    # ---------------------------------------------------- passo 4: correzioni

    def _page_review(self, page):
        self._title(page, T("Corrections"), T("Select a line to edit it. If everything looks good, go ahead and create the game."))
        line = ttk.Frame(page)
        line.pack(fill="x", pady=(0, 8))
        self.find = tk.StringVar()
        entry = ttk.Entry(line, textvariable=self.find)
        entry.pack(side="left", fill="x", expand=True)
        entry.bind("<Return>", lambda _: self._fill())
        ttk.Button(line, text=T("Search"), command=self._fill).pack(side="left", padx=8)
        self.only = tk.BooleanVar()
        self._check(line, T("Only lines to check"), self.only, self._fill).pack(side="left")
        self.count = ttk.Label(page, foreground=SOFT)
        self.count.pack(anchor="w", pady=(0, 4))
        bottom = ttk.Frame(page)
        bottom.pack(side="bottom", fill="x")
        self.why = ttk.Label(bottom, foreground=AMBER, wraplength=self.px(880))
        self.why.pack(anchor="w", pady=(8, 2))
        self.edit = self._text(bottom, 4)
        self.edit.pack(fill="x")
        ttk.Button(bottom, text=T("Save correction"), command=self._save_edit).pack(anchor="w", pady=(8, 0))
        box = ttk.Frame(page)
        box.pack(fill="both", expand=True)
        self.table = ttk.Treeview(box, columns=("a", "b"), show="headings", height=6)
        self.table.heading("a", text=T("Original"), anchor="w")
        self.table.heading("b", text=T("Translation"), anchor="w")
        self.table.tag_configure("bad", foreground=AMBER)
        bar = ttk.Scrollbar(box, command=self.table.yview)
        self.table.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        self.table.pack(side="left", fill="both", expand=True)
        self.table.bind("<<TreeviewSelect>>", self._select)
        self.current = None

    def _fill(self):
        self._save_edit()
        self.current = None
        self.edit.delete("1.0", "end")
        self.why.configure(text="")
        self.table.delete(*self.table.get_children())
        self.rows = {}
        p = self.project
        if not p:
            return
        bad = {}
        for u, _, why in p.problems():
            bad.setdefault(u.key, why)
        items = [("names", a, b) for a, b in p.memory["names"].items()]
        items += [("texts", a, b) for a, b in p.memory["texts"].items()]
        items += [("texts", a, "") for a in bad if a not in p.memory["texts"]]
        what, shown = self.find.get().lower(), 0
        for kind, a, b in items:
            why = bad.get(a, "") if kind == "texts" else ""
            if (self.only.get() and not why) or (what not in a.lower() and what not in b.lower()):
                continue
            shown += 1
            if shown <= MAX_ROWS:
                row = self.table.insert("", "end", values=(a.replace("\n", " / "), b.replace("\n", " / ")),
                                        tags=("bad",) if why else ())
                self.rows[row] = (kind, a, why)
        more = T(" Showing {n}: use the search to find the others.", n=MAX_ROWS) if shown > MAX_ROWS else ""
        self.count.configure(text=T("{n} lines, {bad} to check (in orange).", n=shown, bad=len(bad)) + more)

    def _select(self, _):
        sel = self.table.selection()
        if not sel or sel[0] == self.current:
            return
        self._save_edit()
        self.current = sel[0]
        kind, key, why = self.rows[self.current]
        self.edit.delete("1.0", "end")
        self.edit.insert("1.0", self.project.memory[kind].get(key, ""))
        self.why.configure(text=T("To check: {why}", why=why) if why else "")

    def _save_edit(self):
        if not self.current or not self.project:
            return
        kind, key, _ = self.rows[self.current]
        text = self.edit.get("1.0", "end-1c")
        memory = self.project.memory[kind]
        if not text.strip() or text == memory.get(key):
            return
        memory[key] = text
        self.project.failed.pop(key, None)
        self.project.save_memory()
        self.table.set(self.current, "b", text.replace("\n", " / "))
        same = sorted(traduci.CODE.findall(key)) == sorted(traduci.CODE.findall(text))
        self.why.configure(text=T("Correction saved.") if same else
                           T("Saved, but the game codes (such as \\c[2]) are not the same as in the original."))

    # ----------------------------------------------------- passo 5: risultato

    def _write_game(self):
        self.result = None
        result = self.project.apply()
        self.q.put(("result", result))

    def _page_done(self, page):
        self.badge = tk.Canvas(page, width=110, height=110, bg=BG, highlightthickness=0)
        self.badge.pack(pady=(4, 6))
        self.done_title = ttk.Label(page, font=(FONT, 19, "bold"))
        self.done_title.pack()
        self.done_text = ttk.Label(page, foreground=SOFT, justify="center", wraplength=self.px(880))
        self.done_text.pack(pady=(4, 14))
        stats = ttk.Frame(page)
        stats.pack()
        self.stats = []
        for name in (T("lines written and verified"), T("files updated"), T("to check")):
            box = tk.Frame(stats, bg="white", highlightthickness=1, highlightbackground=LINE)
            box.pack(side="left", padx=8, ipadx=18, ipady=8)
            value = tk.Label(box, bg="white", font=(FONT, 18, "bold"))
            value.pack()
            tk.Label(box, bg="white", fg=SOFT, text=name).pack()
            self.stats.append(value)
        ttk.Label(page, text=T("Read back from the translated game"), font=(FONT, 10, "bold")).pack(anchor="w", pady=(18, 4))
        self.proof = ttk.Treeview(page, columns=("a", "b"), show="headings", height=4, selectmode="none")
        self.proof.heading("a", text=T("Before"), anchor="w")
        self.proof.heading("b", text=T("After"), anchor="w")
        self.proof.pack(fill="x")
        row = ttk.Frame(page)
        row.pack(pady=16)
        self.play = ttk.Button(row, text=T("Launch game"), style="Go.TButton", command=self._play)
        self.play.pack(side="left", padx=5)
        ttk.Button(row, text=T("Open folder"), command=lambda: open_path(self.project.out)).pack(side="left", padx=5)
        self.list_btn = ttk.Button(row, text=T("List of lines to check"),
                                   command=lambda: open_path(self.result["report"]))
        self.list_btn.pack(side="left", padx=5)

    def _show_result(self, res):
        self.result = res
        good = res["written"] and not res["errors"]
        color = GREEN if good else AMBER
        self.badge.delete("all")
        self.badge.create_oval(6, 6, 104, 104, fill=color, outline=color)
        if good:
            self.badge.create_line(32, 57, 49, 74, 79, 39, fill="white", width=9, capstyle="round", joinstyle="round")
        else:
            self.badge.create_text(55, 55, text="!", fill="white", font=(FONT, 42, "bold"))
        self.done_title.configure(text=T("Game translated!") if good else T("Completed with warnings"))
        self.done_text.configure(text=str(self.project.out) if good else
                                 T("Left untranslated: ") + "; ".join(res["errors"][:3]) if res["errors"] else
                                 T("No text was written."))
        for label, value in zip(self.stats, (res["written"], res["files"], res["problems"])):
            label.configure(text=f"{value:,}".replace(",", T(",")), fg=INK)
        self.stats[2].configure(fg=AMBER if res["problems"] else GREEN)
        self.proof.delete(*self.proof.get_children())
        flat = lambda t: " ".join(traduci.CODE.sub("", t).split())
        for a, b in res["samples"][:4]:
            self.proof.insert("", "end", values=(flat(a), flat(b)))
        self.play.configure(state="normal" if self._exe() else "disabled")
        self.list_btn.configure(state="normal" if res["problems"] else "disabled")
        self.show(4)

    def _exe(self):
        return traduci.game_exe(self.project.out) if traduci.can_run_windows() else None

    def _play(self):
        if os.name == "nt":
            os.startfile(self._exe(), cwd=self.project.out)
        else:
            subprocess.Popen(traduci.windows_command(self._exe()), cwd=self.project.out, start_new_session=True)

    # ------------------------------------------------- lavoro in altri thread

    def log(self, text):
        self.q.put(("log", text))

    def _run(self, job, *args):
        if self.busy:
            return
        self.busy, self.halt = True, False
        self.toggle.configure(text=T("Stop"), state="normal")
        self._refresh()

        def work():
            try:
                job(*args)
            except traduci.Stopped:
                self.q.put(("stopped",))
            except Exception as e:
                self.q.put(("error", str(e) or type(e).__name__))
            self.q.put(("done",))
        threading.Thread(target=work, daemon=True).start()

    def _poll(self):
        try:
            while True:
                kind, *v = self.q.get_nowait()
                getattr(self, "_on_" + kind)(*v)
        except queue.Empty:
            pass
        if self.busy and self.steps and not self.steps[-1]["end"] and self.prep.winfo_ismapped():
            if (n := int(time.time() - self.steps[-1]["start"])) != self.drawn:
                self.drawn = n
                self._draw_prep()
        if self.waiting and self.busy and not self.halt:
            text, since = self.waiting
            seconds = int(time.time() - since)
            if seconds >= 3:                   # nelle attese lunghe il tempo che scorre dice che non è bloccato
                self.status.configure(text=f"{text}  {seconds // 60}:{seconds % 60:02}")
        self.after(80, self._poll)

    def _on_log(self, text):
        self.logbox.configure(state="normal")
        self.logbox.insert("end", text + "\n")
        self.logbox.see("end")
        self.logbox.configure(state="disabled")

    def _on_phase(self, n):
        self._phase(n)

    def _on_bar(self, value, text):
        if value is not None:
            self.waiting = None
        elif not self.waiting or self.waiting[0] != text:
            self.waiting = (text, time.time())
        if value is None:
            if str(self.bar["mode"]) != "indeterminate":
                self.bar.configure(mode="indeterminate")
                self.bar.start(15)
        else:
            self.bar.stop()
            self.bar.configure(mode="determinate", value=value)
        if not self.halt:
            self.status.configure(text=text)

    def _on_saved(self, pairs):
        """All'avvio mostra gli ultimi testi già tradotti, se la cronologia è vuota."""
        if self.history.index("end-1c") == "1.0":
            for a, b in pairs:
                self._on_live(a, b)

    def _on_live(self, a, b):
        h = self.history
        follow = h.yview()[1] > .999           # se l'utente sta rileggendo più su, non spostarlo
        h.configure(state="normal")
        h.insert("end", " ".join(a.split()) + "\n", "a", " ".join(b.split()) + "\n", "b")
        if follow and (extra := int(h.index("end-1c").split(".")[0]) - 1 - 2 * MAX_ROWS) > 0:
            h.delete("1.0", f"{extra + 1}.0")
        h.configure(state="disabled")
        if follow:
            h.see("end")

    def _on_result(self, res):
        self._show_result(res)

    def _on_stopped(self):
        self._on_bar(0 if str(self.bar["mode"]) == "indeterminate" else float(self.bar["value"]), "")
        self.status.configure(text=T("Stopped. You can resume at any time."))

    def _on_error(self, text):
        self._on_stopped()
        self.status.configure(text=T("An error occurred."))
        self._phase(self.phase, failed=True)
        self._draw_prep(failed=True)
        self._on_log(T("ERROR: ") + text)
        messagebox.showerror(T("Error"), text)

    def _on_done(self):
        self.busy = False
        finished = self.phase == 4
        if finished and self.step == 2:
            self.status.configure(text=T("Translation complete. Press Next to review it."))
        self.toggle.configure(text=T("Resume"), state="disabled" if finished else "normal")
        self._show_account()
        self._refresh()

    # ---------------------------------------------------------- impostazioni

    def _save_cfg(self):
        self.cfg = {"ui": lingua.lang, "game": self.game.get().strip(), "out": self.out.get().strip(), "source": self.source.get(),
                    "target": self.target.get(), "model": model if (model := self.model.get()) in ai.MODELS else "",
                    "engine": self.engine.get(), "gpu": self.gpu.get(),
                    "cats": {c: v.get() for c, v in self.cats.items()},
                    "glossary": self.gloss.get("1.0", "end-1c"), "notes": self.notes.get("1.0", "end-1c")}
        SETTINGS.write_text(json.dumps(self.cfg, ensure_ascii=False, indent=1), "utf-8")

    def _close(self):
        if self.busy and not messagebox.askyesno(T("Work in progress"), T("Close the program? Text already translated stays saved.")):
            return
        self._save_edit()
        self._save_cfg()
        self.cloud.close()
        self.runtime.close()
        self.destroy()


if __name__ == "__main__":
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except (AttributeError, OSError):
        pass
    App().mainloop()
