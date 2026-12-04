"""Bind the shared Rust composer to the Linux input method."""
import ctypes as c
from enum import IntEnum
import os
from pathlib import Path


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
    def __init__(self, library, learning_path):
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
        bind("new", ptr, ptr)
        bind("free", None, ptr)
        bind("key", c.c_bool, ptr, c.c_uint32, c.c_uint32)
        bind("choose", c.c_bool, ptr, c.c_size_t)
        for name in ("commit", "roman", "candidates"):
            bind(name, c.c_char_p, ptr)
        bind("selected", c.c_size_t, ptr)
        bind("nepali", c.c_bool, ptr)
        self.learning = self.api.ni_learning_new(os.fsencode(learning_path) if learning_path else None)

    def close(self):
        if self.learning is not None:
            self.api.ni_learning_free(self.learning)
            self.learning = None

    def composer(self):
        return Composer(self.api, self.learning)

    def clear_learning(self):
        return self.api.ni_learning_clear(self.learning)


class Composer:
    def __init__(self, api, learning):
        self.api = api
        self.state = api.ni_new(learning)

    def close(self):
        if self.state is not None:
            self.api.ni_free(self.state)
            self.state = None

    def key(self, key, character=0):
        return self.api.ni_key(self.state, key, character)

    def choose(self, index):
        return self.api.ni_choose(self.state, index)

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
    installed = local / "libnepali_input.so"
    return installed if installed.exists() else local.parent / "target/release/libnepali_input.so"
