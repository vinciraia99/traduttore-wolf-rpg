"""Interfaccia a passi: cartelle, lingua, traduzione, correzioni, risultato."""
import ctypes
import json
import os
import queue
import threading
import time
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from tkinter.scrolledtext import ScrolledText

import ai
import traduci

SETTINGS = Path(__file__).resolve().parent / "impostazioni.json"
STEPS = ("Cartelle", "Lingua", "Traduzione", "Correzioni", "Risultato")
BG, SIDE, INK, SOFT = "#f6f7fb", "#232946", "#1f2430", "#667085"
ACCENT, GREEN, RED, AMBER, LINE = "#4f5bd5", "#1e9e5a", "#c93a3a", "#b7791f", "#d9dce6"
FONT = "Segoe UI"
MAX_ROWS = 3000


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Traduttore WOLF RPG")
        self.geometry("1060x760")
        self.minsize(1000, 740)
        self.configure(bg=BG)
        self.q = queue.Queue()
        self.busy = self.halt = False
        self.step = self.reached = 0
        self.project, self.result, self.rows = None, None, {}
        self.runtime = ai.Runtime()
        try:
            self.cfg = json.loads(SETTINGS.read_text("utf-8"))
        except (OSError, ValueError):
            self.cfg = {}
        self._style()
        self._layout()
        self.show(0)
        self.protocol("WM_DELETE_WINDOW", self._close)
        self.after(80, self._poll)

    # ------------------------------------------------------------ struttura

    def _style(self):
        st = ttk.Style(self)
        st.theme_use("clam")
        st.configure(".", background=BG, foreground=INK, font=(FONT, 10))
        st.configure("TEntry", padding=7, fieldbackground="white", bordercolor=LINE, lightcolor=LINE)
        st.configure("TCombobox", padding=6, fieldbackground="white", bordercolor=LINE, arrowsize=14)
        st.map("TCombobox", fieldbackground=[("readonly", "white")], foreground=[("readonly", INK)],
               selectbackground=[("readonly", "white")], selectforeground=[("readonly", INK)])
        st.configure("TButton", padding=(14, 8), background="white", bordercolor=LINE, lightcolor="white",
                     darkcolor="white", relief="flat")
        st.map("TButton", background=[("active", "#eceefb")], foreground=[("disabled", "#a5aab8")])
        st.configure("Go.TButton", background=ACCENT, foreground="white", bordercolor=ACCENT, lightcolor=ACCENT,
                     darkcolor=ACCENT, font=(FONT, 10, "bold"), padding=(20, 9))
        st.map("Go.TButton", background=[("disabled", "#c9cde8"), ("active", "#3f4abd")],
               foreground=[("disabled", "white")])
        st.configure("Horizontal.TProgressbar", background=ACCENT, troughcolor="#e4e7f2", bordercolor="#e4e7f2",
                     lightcolor=ACCENT, darkcolor=ACCENT, thickness=14)
        st.configure("Treeview", rowheight=26, fieldbackground="white", background="white", bordercolor=LINE)
        st.configure("Treeview.Heading", font=(FONT, 10, "bold"), background="#eceef6", relief="flat", padding=6)
        st.map("Treeview", background=[("selected", ACCENT)], foreground=[("selected", "white")])

    def _layout(self):
        side = tk.Frame(self, bg=SIDE, width=210)
        side.pack(side="left", fill="y")
        side.pack_propagate(False)
        tk.Label(side, text="Traduttore\nWOLF RPG", bg=SIDE, fg="white", font=(FONT, 16, "bold"),
                 justify="left").pack(anchor="w", padx=22, pady=(26, 28))
        self.marks = []
        for i, name in enumerate(STEPS):
            row = tk.Frame(side, bg=SIDE)
            row.pack(fill="x", padx=20, pady=7)
            dot = tk.Canvas(row, width=30, height=30, bg=SIDE, highlightthickness=0)
            dot.pack(side="left")
            label = tk.Label(row, text=name, bg=SIDE, font=(FONT, 11))
            label.pack(side="left", padx=10)
            for w in (dot, label):
                w.bind("<Button-1>", lambda _, n=i: self._jump(n))
            self.marks.append((dot, label))

        main = ttk.Frame(self, padding=(30, 24, 30, 18))
        main.pack(side="left", fill="both", expand=True)
        nav = ttk.Frame(main)
        nav.pack(side="bottom", fill="x", pady=(14, 0))
        self.back = ttk.Button(nav, text="Indietro", command=lambda: self.show(self.step - 1))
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

    @staticmethod
    def _title(page, title, text):
        ttk.Label(page, text=title, font=(FONT, 19, "bold")).pack(anchor="w")
        ttk.Label(page, text=text, foreground=SOFT, wraplength=740).pack(anchor="w", pady=(2, 18))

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
            dot.create_text(15, 15, text="✓" if done else i + 1, fill="white", font=(FONT, 11, "bold"))
            label.configure(fg="white" if now or done else "#9aa1c4", font=(FONT, 11, "bold" if now else "normal"))
        text = ("Avanti", "Inizia la traduzione", "Avanti", "Crea il gioco tradotto", "Traduci un altro gioco")[self.step]
        ready = not self.busy
        hint = ""
        if self.step == 0:
            ready = ready and self.folders_ok
        elif self.step == 2:
            done = bool(self.project and self.project.files and self.project.memory["texts"])
            ready = ready and done
            if ready and self.project.pending():
                hint = "Mancano dei testi: puoi riprendere, oppure andare avanti lo stesso"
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
        self._title(page, "Scegli le cartelle", "Il gioco originale non viene mai modificato: lavoro su una copia.")
        self.game = tk.StringVar(value=self.cfg.get("game", ""))
        self.out = tk.StringVar(value=self.cfg.get("out", ""))
        self.checks = []
        for title, var, pick in (("Gioco da tradurre (la cartella con Game.exe)", self.game, self._pick_game),
                                 ("Dove salvare il gioco tradotto", self.out, self._pick_out)):
            ttk.Label(page, text=title, font=(FONT, 11, "bold")).pack(anchor="w", pady=(8, 4))
            row = ttk.Frame(page)
            row.pack(fill="x")
            ttk.Entry(row, textvariable=var).pack(side="left", fill="x", expand=True)
            ttk.Button(row, text="Sfoglia...", command=pick).pack(side="left", padx=(8, 0))
            note = ttk.Label(page, wraplength=740)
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
        if d := filedialog.askdirectory(title="Cartella che contiene Game.exe"):
            d = os.path.normpath(d)
            old = self.game.get()
            if not self.out.get() or self.out.get() == old + " - tradotto":
                self.out.set(d + " - tradotto")
            self.game.set(d)

    def _pick_out(self):
        if d := filedialog.askdirectory(title="Cartella vuota per il gioco tradotto"):
            self.out.set(os.path.normpath(d))

    # -------------------------------------------------------- passo 2: lingua

    def _page_language(self, page):
        self._title(page, "Scegli la lingua", "L'AI lavora sul tuo PC: i testi del gioco non vengono inviati a nessuno.")
        row = ttk.Frame(page)
        row.pack(fill="x")
        self.source = tk.StringVar(value=self.cfg.get("source", "Automatica"))
        self.target = tk.StringVar(value=self.cfg.get("target", "Italiano"))
        for title, var, values in (("Lingua del gioco", self.source, traduci.SOURCES),
                                   ("Traduci in", self.target, list(traduci.LANGS))):
            box = ttk.Frame(row)
            box.pack(side="left", padx=(0, 24))
            ttk.Label(box, text=title, font=(FONT, 11, "bold")).pack(anchor="w", pady=(0, 4))
            ttk.Combobox(box, textvariable=var, values=values, state="readonly", width=24).pack()
        ttk.Label(page, text="Note sul gioco (facoltative, ma migliorano molto il risultato)",
                  font=(FONT, 11, "bold")).pack(anchor="w", pady=(18, 2))
        ttk.Label(page, text="Chi sono i personaggi, se sono maschi o femmine, che tono ha la storia.",
                  foreground=SOFT).pack(anchor="w", pady=(0, 4))
        self.notes = self._text(page, 3)
        self.notes.pack(fill="x")
        self.notes.insert("1.0", self.cfg.get("notes", ""))

        self.more = tk.BooleanVar()
        self._check(page, "Mostra opzioni avanzate", self.more, self._toggle_more).pack(anchor="w", pady=(14, 6))
        self.extra = ttk.Frame(page)
        kinds = ttk.Frame(self.extra)
        kinds.pack(side="bottom", fill="x", pady=(10, 0))
        left, right = ttk.Frame(self.extra), ttk.Frame(self.extra)
        left.pack(side="left", anchor="n", padx=(0, 24))
        right.pack(side="left", fill="both", expand=True)
        ttk.Label(left, text="Modello AI").pack(anchor="w")
        self.model = tk.StringVar(value=self.cfg.get("model", ai.DEFAULT_MODEL))
        ttk.Combobox(left, textvariable=self.model, values=ai.MODELS, width=24).pack(anchor="w", pady=(2, 8))
        self.model.trace_add("write", lambda *_: self._show_need())
        self.cats = {}
        for i, (cat, label) in enumerate(traduci.CATEGORIES.items()):
            v = self.cats[cat] = tk.BooleanVar(value=self.cfg.get("cats", {}).get(cat, True))
            self._check(kinds, label, v).grid(row=i // 3, column=i % 3, sticky="w", padx=(0, 22))
        ttk.Label(right, text="Glossario, un termine per riga: originale = traduzione").pack(anchor="w")
        self.gloss = self._text(right, 4)
        self.gloss.pack(fill="both", expand=True, pady=(2, 0))
        self.gloss.insert("1.0", self.cfg.get("glossary", ""))
        self.need = ttk.Label(page, foreground=AMBER, wraplength=740)
        self.need.pack(side="bottom", anchor="w")

    @staticmethod
    def _check(parent, text, var, command=None):
        return tk.Checkbutton(parent, text=text, variable=var, command=command or (lambda: None), bg=BG, fg=INK,
                              activebackground=BG, selectcolor="white", font=(FONT, 10), bd=0, highlightthickness=0)

    @staticmethod
    def _text(parent, height):
        return tk.Text(parent, height=height, wrap="word", font=(FONT, 10), relief="flat", padx=8, pady=6,
                       highlightthickness=1, highlightbackground=LINE, highlightcolor=ACCENT, undo=True)

    def _toggle_more(self):
        if self.more.get():
            self.extra.pack(fill="both", expand=True)
        else:
            self.extra.pack_forget()

    def _show_need(self):
        size = self.runtime.missing(self.model.get().strip())
        self.need.configure(text=f"Solo la prima volta scaricherò l'AI: circa {size / 1e9:.0f} GB, nella cartella "
                                 "del programma." if size else "")

    # ---------------------------------------------------- passo 3: traduzione

    def _page_run(self, page):
        self._title(page, "Traduzione", "Puoi fermarti quando vuoi: i testi già tradotti restano salvati.")
        row = ttk.Frame(page)
        row.pack(fill="x")
        self.phases = []
        for name in ("AI pronta", "Copia del gioco", "Lettura dei testi", "Traduzione"):
            label = ttk.Label(row, font=(FONT, 10))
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
        self.toggle = ttk.Button(line, text="Ferma", command=self._toggle_run)
        self.toggle.pack(side="right")
        card = tk.Frame(page, bg="white", highlightthickness=1, highlightbackground=LINE)
        card.pack(fill="x", pady=12)
        card.pack_propagate(False)
        card.configure(height=150)
        self.live_a = tk.Label(card, bg="white", fg=SOFT, font=(FONT, 11), wraplength=740, justify="left", anchor="w")
        self.live_a.pack(fill="x", padx=16, pady=(14, 6))
        self.live_b = tk.Label(card, bg="white", fg=INK, font=(FONT, 13, "bold"), wraplength=740, justify="left", anchor="w")
        self.live_b.pack(fill="x", padx=16)
        ttk.Label(page, text="Dettagli", foreground=SOFT).pack(anchor="w")
        self.logbox = ScrolledText(page, height=6, state="disabled", wrap="word", font=(FONT, 9), relief="flat",
                                   highlightthickness=1, highlightbackground=LINE)
        self.logbox.pack(fill="both", expand=True)

    def _phase(self, n, failed=False):
        for i, label in enumerate(self.phases):
            mark, color = ("✓", GREEN) if i < n else ("✕", RED) if i == n and failed else ("●", ACCENT) if i == n else ("○", SOFT)
            label.configure(text=f"{mark}  {label.name}", foreground=color)
        self.phase = n

    def _toggle_run(self):
        if self.busy:
            self.halt = True
            self.toggle.configure(state="disabled")
            self.status.configure(text="Mi fermo appena finito il gruppo in corso...")
        else:
            self._start()

    def _start(self):
        self.project = None                    # quello vecchio potrebbe essere di un altro gioco
        self._run(self._translate, dict(self.cfg))

    def _translate(self, cfg):
        """Gira in un thread: parla con la finestra solo attraverso la coda."""
        put = lambda *a: self.q.put(a)
        put("phase", 0)

        def fetch(label, done, total):
            size = f"  {done / 1e9:.1f} di {total / 1e9:.1f} GB" if total else "..."
            put("bar", done / total if total else None, label + size)
        client = self.runtime.ensure(cfg["model"], fetch, lambda: self.halt)
        put("phase", 1)
        if not traduci.data_dir(Path(cfg["game"])):
            ai.ensure_uberwolf(fetch, lambda: self.halt)
        put("bar", None, "Preparo la copia del gioco...")
        p = traduci.Project(cfg["game"], cfg["out"], self.log, cfg["target"])
        p.prepare()
        put("phase", 2)
        put("bar", None, "Leggo i testi del gioco...")
        p.analyze(cfg["source"], [c for c, on in cfg["cats"].items() if on])
        self.project = p
        put("phase", 3)
        saved = len(p.memory["texts"])
        glossary = dict(map(str.strip, ln.split("=", 1)) for ln in cfg["glossary"].splitlines() if "=" in ln)
        t0 = time.time()

        def show(done, total, a, b):
            left = (time.time() - t0) / done * (total - done) / 60
            when = f"circa {left / 60:.1f} ore" if left > 90 else f"circa {left:.0f} minuti" if left >= 1 else "meno di un minuto"
            put("bar", (saved + done) / (saved + total), f"{saved + done} di {saved + total} testi - {when} alla fine")
            if b:
                put("live", a, b)
        put("bar", None, "Carico il modello: la prima frase richiede qualche secondo...")
        p.translate(client, cfg["model"], glossary, cfg["notes"], show, lambda: self.halt)
        put("phase", 4)
        put("bar", 1, "Traduzione completata. Premi Avanti per controllarla.")

    # ---------------------------------------------------- passo 4: correzioni

    def _page_review(self, page):
        self._title(page, "Correzioni", "Seleziona una riga per modificarla. Se va tutto bene, crea direttamente il gioco.")
        line = ttk.Frame(page)
        line.pack(fill="x", pady=(0, 8))
        self.find = tk.StringVar()
        entry = ttk.Entry(line, textvariable=self.find)
        entry.pack(side="left", fill="x", expand=True)
        entry.bind("<Return>", lambda _: self._fill())
        ttk.Button(line, text="Cerca", command=self._fill).pack(side="left", padx=8)
        self.only = tk.BooleanVar()
        self._check(line, "Solo da controllare", self.only, self._fill).pack(side="left")
        self.count = ttk.Label(page, foreground=SOFT)
        self.count.pack(anchor="w", pady=(0, 4))
        bottom = ttk.Frame(page)
        bottom.pack(side="bottom", fill="x")
        self.why = ttk.Label(bottom, foreground=AMBER, wraplength=740)
        self.why.pack(anchor="w", pady=(8, 2))
        self.edit = self._text(bottom, 4)
        self.edit.pack(fill="x")
        ttk.Button(bottom, text="Salva correzione", command=self._save_edit).pack(anchor="w", pady=(8, 0))
        box = ttk.Frame(page)
        box.pack(fill="both", expand=True)
        self.table = ttk.Treeview(box, columns=("a", "b"), show="headings", height=6)
        self.table.heading("a", text="Originale", anchor="w")
        self.table.heading("b", text="Traduzione", anchor="w")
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
            bad.setdefault(traduci.reflow(u.body), why)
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
        more = f" Ne mostro {MAX_ROWS}: usa la ricerca per trovare gli altri." if shown > MAX_ROWS else ""
        self.count.configure(text=f"{shown} testi, {len(bad)} da controllare (in arancione).{more}")

    def _select(self, _):
        sel = self.table.selection()
        if not sel or sel[0] == self.current:
            return
        self._save_edit()
        self.current = sel[0]
        kind, key, why = self.rows[self.current]
        self.edit.delete("1.0", "end")
        self.edit.insert("1.0", self.project.memory[kind].get(key, ""))
        self.why.configure(text=f"Da controllare: {why}" if why else "")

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
        self.why.configure(text="Correzione salvata." if same else
                           "Salvata, ma i codici del gioco (come \\c[2]) non sono gli stessi dell'originale.")

    # ----------------------------------------------------- passo 5: risultato

    def _write_game(self):
        self.result = None
        result = self.project.apply()
        self.q.put(("result", result))

    def _page_done(self, page):
        self.badge = tk.Canvas(page, width=110, height=110, bg=BG, highlightthickness=0)
        self.badge.pack(pady=(4, 6))
        self.done_title = ttk.Label(page, font=(FONT, 21, "bold"))
        self.done_title.pack()
        self.done_text = ttk.Label(page, foreground=SOFT, justify="center", wraplength=720)
        self.done_text.pack(pady=(4, 14))
        stats = ttk.Frame(page)
        stats.pack()
        self.stats = []
        for name in ("testi scritti e riletti", "file aggiornati", "da controllare"):
            box = tk.Frame(stats, bg="white", highlightthickness=1, highlightbackground=LINE)
            box.pack(side="left", padx=8, ipadx=18, ipady=8)
            value = tk.Label(box, bg="white", font=(FONT, 20, "bold"))
            value.pack()
            tk.Label(box, bg="white", fg=SOFT, text=name).pack()
            self.stats.append(value)
        ttk.Label(page, text="Riletto dal gioco tradotto", font=(FONT, 11, "bold")).pack(anchor="w", pady=(18, 4))
        self.proof = ttk.Treeview(page, columns=("a", "b"), show="headings", height=4, selectmode="none")
        self.proof.heading("a", text="Prima", anchor="w")
        self.proof.heading("b", text="Dopo", anchor="w")
        self.proof.pack(fill="x")
        row = ttk.Frame(page)
        row.pack(pady=16)
        self.play = ttk.Button(row, text="Avvia il gioco", style="Go.TButton", command=self._play)
        self.play.pack(side="left", padx=5)
        ttk.Button(row, text="Apri la cartella", command=lambda: os.startfile(self.project.out)).pack(side="left", padx=5)
        self.list_btn = ttk.Button(row, text="Elenco da controllare",
                                   command=lambda: os.startfile(self.result["report"]))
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
            self.badge.create_text(55, 55, text="!", fill="white", font=(FONT, 44, "bold"))
        self.done_title.configure(text="Gioco tradotto!" if good else "Completato con avvisi")
        self.done_text.configure(text=str(self.project.out) if good else
                                 "Lasciati in originale: " + "; ".join(res["errors"][:3]) if res["errors"] else
                                 "Nessun testo è stato scritto.")
        for label, value in zip(self.stats, (res["written"], res["files"], res["problems"])):
            label.configure(text=f"{value:,}".replace(",", "."), fg=INK)
        self.stats[2].configure(fg=AMBER if res["problems"] else GREEN)
        self.proof.delete(*self.proof.get_children())
        flat = lambda t: " ".join(traduci.CODE.sub("", t).split())
        for a, b in res["samples"][:4]:
            self.proof.insert("", "end", values=(flat(a), flat(b)))
        self.play.configure(state="normal" if self._exe() else "disabled")
        self.list_btn.configure(state="normal" if res["problems"] else "disabled")
        self.show(4)

    def _exe(self):
        return next((e for n in ("GamePro.exe", "Game.exe") if (e := self.project.out / n).exists()), None)

    def _play(self):
        os.startfile(self._exe(), cwd=self.project.out)

    # ------------------------------------------------- lavoro in altri thread

    def log(self, text):
        self.q.put(("log", text))

    def _run(self, job, *args):
        if self.busy:
            return
        self.busy, self.halt = True, False
        self.toggle.configure(text="Ferma", state="normal")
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
        self.after(80, self._poll)

    def _on_log(self, text):
        self.logbox.configure(state="normal")
        self.logbox.insert("end", text + "\n")
        self.logbox.see("end")
        self.logbox.configure(state="disabled")

    def _on_phase(self, n):
        self._phase(n)

    def _on_bar(self, value, text):
        if value is None:
            if str(self.bar["mode"]) != "indeterminate":
                self.bar.configure(mode="indeterminate")
                self.bar.start(15)
        else:
            self.bar.stop()
            self.bar.configure(mode="determinate", value=value)
        if not self.halt:
            self.status.configure(text=text)

    def _on_live(self, a, b):
        self.live_a.configure(text=a[:220])
        self.live_b.configure(text=b[:220])

    def _on_result(self, res):
        self._show_result(res)

    def _on_stopped(self):
        self._on_bar(0 if str(self.bar["mode"]) == "indeterminate" else float(self.bar["value"]), "")
        self.status.configure(text="Fermato. Puoi riprendere quando vuoi.")

    def _on_error(self, text):
        self._on_stopped()
        self.status.configure(text="Si è verificato un errore.")
        self._phase(self.phase, failed=True)
        self._on_log("ERRORE: " + text)
        messagebox.showerror("Errore", text)

    def _on_done(self):
        self.busy = False
        finished = self.phase == 4
        if finished and self.step == 2:
            self.status.configure(text="Traduzione completata. Premi Avanti per controllarla.")
        self.toggle.configure(text="Riprendi", state="disabled" if finished else "normal")
        self._refresh()

    # ---------------------------------------------------------- impostazioni

    def _save_cfg(self):
        self.cfg = {"game": self.game.get().strip(), "out": self.out.get().strip(), "source": self.source.get(),
                    "target": self.target.get(), "model": self.model.get().strip() or ai.DEFAULT_MODEL,
                    "cats": {c: v.get() for c, v in self.cats.items()},
                    "glossary": self.gloss.get("1.0", "end-1c"), "notes": self.notes.get("1.0", "end-1c")}
        SETTINGS.write_text(json.dumps(self.cfg, ensure_ascii=False, indent=1), "utf-8")

    def _close(self):
        if self.busy and not messagebox.askyesno("Lavoro in corso", "Chiudere? I testi già tradotti restano salvati."):
            return
        self._save_edit()
        self._save_cfg()
        self.runtime.close()
        self.destroy()


if __name__ == "__main__":
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except (AttributeError, OSError):
        pass
    App().mainloop()
