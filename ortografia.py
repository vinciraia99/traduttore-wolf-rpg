"""Parole che non esistono in una lingua, secondo il dizionario del sistema: Windows, oppure hunspell su Linux."""
import ctypes
import os
import shutil
import subprocess
import uuid

TAGS = {"Italian": "it-IT", "English": "en-US", "Spanish": "es-ES", "French": "fr-FR", "German": "de-DE"}


def misspelled(words, lang):
    """Insieme delle parole sbagliate, oppure None se per quella lingua non c'è un dizionario."""
    tag = TAGS.get(lang)
    if not tag:
        return None
    try:
        return _windows(words, tag) if os.name == "nt" else _hunspell(words, tag.replace("-", "_"))
    except (OSError, subprocess.SubprocessError):
        return None


def _hunspell(words, tag):
    exe = shutil.which("hunspell")
    if not exe:
        return None
    done = subprocess.run([exe, "-i", "utf-8", "-d", tag, "-l"], input="\n".join(words), capture_output=True,
                          encoding="utf-8", timeout=60)
    return None if done.returncode else set(done.stdout.split()) & set(words)


def _windows(words, tag):
    """Correttore ortografico di Windows (interfacce COM ISpellCheckerFactory e ISpellChecker)."""
    ole, ptr = ctypes.OleDLL("ole32"), ctypes.c_void_p

    def guid(text):
        return ctypes.create_string_buffer(uuid.UUID(text).bytes_le, 16)

    def call(obj, index, *args):
        table = ctypes.cast(obj, ctypes.POINTER(ctypes.POINTER(ptr))).contents
        kinds = [ctypes.c_wchar_p if isinstance(a, str) else ptr for a in args]
        return ctypes.WINFUNCTYPE(ctypes.c_long, ptr, *kinds)(table[index])(obj, *args)

    started = ctypes.WinDLL("ole32").CoInitializeEx(None, 0) >= 0      # negativo: il thread è già avviato in altro modo
    factory, checker = ptr(), ptr()
    try:
        ole.CoCreateInstance(guid("7AB36653-1796-484B-BDFA-E74F1DB7C1DC"), None, 1,
                             guid("8E018A9D-2415-4677-BF08-794EA61F94BB"), ctypes.byref(factory))
        known = ctypes.c_int()
        if call(factory, 4, tag, ctypes.byref(known)) or not known.value or call(factory, 5, tag, ctypes.byref(checker)):
            return None
        wrong = set()
        for w in words:
            errors, error = ptr(), ptr()
            if call(checker, 4, w, ctypes.byref(errors)):
                return None
            if call(errors, 3, ctypes.byref(error)) == 0:
                call(error, 2)
                wrong.add(w)
            call(errors, 2)
        return wrong
    finally:
        for obj in (checker, factory):
            if obj:
                call(obj, 2)
        if started:
            ole.CoUninitialize()
