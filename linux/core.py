"""Bind the shared Rust composer to the Linux input method."""
import ctypes as c
from enum import IntEnum
import os
from pathlib import Path
import sys


def aliases_path():
    if sys.platform == "win32":
        directory = Path(os.environ.get("APPDATA") or Path.home() / "AppData/Roaming")
    elif sys.platform == "darwin":
        directory = Path.home() / "Library/Application Support"
    else:
        directory = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    return directory / "nepali-input/aliases.tsv"


class Key(IntEnum):
    CHARACTER = 0
    BACKSPACE = 1
    NEXT = 2
    PREVIOUS = 3
    ACCEPT = 4
    KEEP_ROMAN = 5
    BOUNDARY = 6
    TOGGLE = 7
    CANCEL = 8


class Core:
    def __init__(self, library, learning_path, alias_file=None):
        self.api = c.CDLL(str(library))
        ptr = c.c_void_p

        def bind(name, result, *arguments):
            function = getattr(self.api, f"ni_{name}")
            function.argtypes = arguments
            function.restype = result
            return function

        bind("learning_new", ptr, c.c_char_p)
        bind("learning_free", None, ptr)
        bind("learning_clear", c.c_bool, ptr)
        bind("new", ptr, ptr, c.c_char_p)
        bind("valid_alias", c.c_bool, c.c_char_p, c.c_char_p)
        bind("reverse_keys", c.c_char_p, ptr, c.c_char_p)
        bind("free", None, ptr)
        bind("key", c.c_bool, ptr, c.c_uint32, c.c_uint32)
        bind("choose", c.c_bool, ptr, c.c_size_t)
        for name in ("commit", "roman", "candidates"):
            bind(name, c.c_char_p, ptr)
        bind("selected", c.c_size_t, ptr)
        bind("nepali", c.c_bool, ptr)
        self.alias_file = alias_file if alias_file is not None else aliases_path()
        self.learning = self.api.ni_learning_new(os.fsencode(learning_path) if learning_path else None)

    def close(self):
        if self.learning is not None:
            self.api.ni_learning_free(self.learning)
            self.learning = None

    def composer(self):
        return Composer(self.api, self.learning, self.alias_file)

    def valid_alias(self, roman, nepali):
        if "\0" in roman or "\0" in nepali:
            return False
        return self.api.ni_valid_alias(roman.encode(), nepali.encode())

    def clear_learning(self):
        return self.api.ni_learning_clear(self.learning)


class Composer:
    def __init__(self, api, learning, alias_file):
        self.api = api
        self.state = api.ni_new(learning, os.fsencode(alias_file))

    def close(self):
        if self.state is not None:
            self.api.ni_free(self.state)
            self.state = None

    def key(self, key, character=0):
        return self.api.ni_key(self.state, key, character)

    def choose(self, index):
        return self.api.ni_choose(self.state, index)

    def reverse_keys(self, nepali):
        if "\0" in nepali:
            return []
        output = self.api.ni_reverse_keys(self.state, nepali.encode()).decode()
        return [line.split("\t") for line in output.splitlines()]

    @property
    def commit(self):
        return self.api.ni_commit(self.state).decode()

    @property
    def roman(self):
        return self.api.ni_roman(self.state).decode()

    @property
    def candidates(self):
        return self.api.ni_candidates(self.state).decode().splitlines()

    @property
    def selected(self):
        return self.api.ni_selected(self.state)

    @property
    def nepali(self):
        return self.api.ni_nepali(self.state)


def default_learning_path():
    if os.environ.get("NEPALI_INPUT_LEARNING") == "0":
        return None
    directory = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state")
    return directory / "nepali-input/learned.tsv"


def default_library():
    local = Path(__file__).resolve().parent
    filename = {"win32": "nepali_input.dll", "darwin": "libnepali_input.dylib"}.get(
        sys.platform, "libnepali_input.so"
    )
    installed = local / filename
    return installed if installed.exists() else local.parent / "target/release" / filename


def default_icon(size=48):
    local = Path(__file__).resolve().parent
    source = local.parent / "assets/icons" / f"nepali-phonetic-{size}.png"
    if source.is_file():
        return source
    return local.parent.parent / "share/icons/hicolor" / f"{size}x{size}/apps/nepali-phonetic.png"
