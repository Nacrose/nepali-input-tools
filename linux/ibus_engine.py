#!/usr/bin/python3
"""IBus frontend for Nepali Phonetic."""
import argparse
from pathlib import Path
import subprocess
import sys

import gi

gi.require_version("IBus", "1.0")
from gi.repository import GLib, IBus

from core import Core, Key, default_icon, default_learning_path, default_library

NAME = "nepali-phonetic"
SERVICE = "org.freedesktop.IBus.NepaliPhonetic"
TITLE = "Nepali Phonetic"
text = IBus.Text.new_from_string
MASK = IBus.ModifierType
KEYS = {
    IBus.KEY_BackSpace: Key.BACKSPACE,
    IBus.KEY_Down: Key.NEXT,
    IBus.KEY_Up: Key.PREVIOUS,
    IBus.KEY_Return: Key.ACCEPT,
    IBus.KEY_KP_Enter: Key.ACCEPT,
    IBus.KEY_Escape: Key.KEEP_ROMAN,
    IBus.KEY_Tab: Key.BOUNDARY,
    IBus.KEY_ISO_Left_Tab: Key.BOUNDARY,
    IBus.KEY_Left: Key.BOUNDARY,
    IBus.KEY_Right: Key.BOUNDARY,
    IBus.KEY_Home: Key.BOUNDARY,
    IBus.KEY_End: Key.BOUNDARY,
    IBus.KEY_Delete: Key.BOUNDARY,
}
SHORTCUT_MASK = (MASK.CONTROL_MASK | MASK.MOD1_MASK | MASK.MOD4_MASK |
                 MASK.SUPER_MASK | MASK.HYPER_MASK | MASK.META_MASK)
PRIVATE_PURPOSES = (IBus.InputPurpose.PASSWORD, IBus.InputPurpose.PIN)
LITERAL_PURPOSES = (*PRIVATE_PURPOSES, IBus.InputPurpose.EMAIL, IBus.InputPurpose.URL,
                    IBus.InputPurpose.DIGITS, IBus.InputPurpose.NUMBER, IBus.InputPurpose.PHONE)
MODIFIER_NAMES = {
    "Shift_L", "Shift_R", "Control_L", "Control_R", "Alt_L", "Alt_R", "Meta_L",
    "Meta_R", "Super_L", "Super_R", "Hyper_L", "Hyper_R", "ISO_Level3_Shift",
    "Caps_Lock", "Num_Lock",
}


class Engine(IBus.Engine):
    def __init__(self, core, **properties):
        super().__init__(**properties)
        self.core = core
        self.composer = core.composer()
        self.literal = False

    def do_destroy(self):
        self.composer.close()
        super().do_destroy()

    def do_reset(self):
        self.composer.key(Key.CANCEL)
        self.render()

    def do_focus_in(self):
        self.literal = False
        self.properties()

    def do_focus_out(self):
        self.do_reset()

    def do_disable(self):
        self.do_reset()

    def do_set_content_type(self, purpose, hints):
        self.literal = purpose in LITERAL_PURPOSES or bool(hints & IBus.InputHints.PRIVATE)
        if self.literal:
            self.do_reset()

    def mode_property(self):
        mode = "Nepali" if self.composer.nepali else "English"
        prop = IBus.Property.new(
            "mode", IBus.PropType.NORMAL, text(mode), None,
            text("Switch Nepali and English (Ctrl+Shift+Space)"),
            True, True, IBus.PropState.UNCHECKED, None,
        )
        prop.set_symbol(text("ने" if self.composer.nepali else "EN"))
        return prop

    def properties(self):
        items = IBus.PropList()
        items.append(self.mode_property())
        items.append(IBus.Property.new(
            "typing-guide", IBus.PropType.NORMAL, text("Typing guide and shortcuts"), None,
            text("Open the Kalimati guide and personal shortcuts"),
            True, True, IBus.PropState.UNCHECKED, None,
        ))
        items.append(IBus.Property.new(
            "clear-learning", IBus.PropType.NORMAL, text("Clear learned choices"), None,
            text("Remove local candidate preferences"),
            True, True, IBus.PropState.UNCHECKED, None,
        ))
        self.register_properties(items)

    def do_property_activate(self, name, state):
        if name == "mode" and not self.literal:
            self.send(Key.TOGGLE)
        elif name == "typing-guide":
            subprocess.Popen([sys.executable, str(Path(__file__).with_name("preview.py")), "--guide"])
        elif name == "clear-learning":
            if self.core.clear_learning():
                self.do_reset()

    def render(self):
        roman = self.composer.roman
        if not roman:
            self.update_preedit_text_with_mode(text(""), 0, False, IBus.PreeditFocusMode.CLEAR)
            self.hide_lookup_table()
            return

        preedit = text(roman)
        preedit.append_attribute(IBus.AttrType.UNDERLINE, IBus.AttrUnderline.SINGLE, 0, len(roman))
        self.update_preedit_text_with_mode(preedit, len(roman), True, IBus.PreeditFocusMode.CLEAR)
        table = IBus.LookupTable.new(5, 0, True, True)
        for index, candidate in enumerate(self.composer.candidates):
            table.append_candidate(text(candidate))
            table.append_label(text(str(index + 1)))
        table.set_cursor_pos(self.composer.selected)
        self.update_lookup_table(table, True)

    def deliver(self, consumed):
        if self.composer.commit:
            self.commit_text(text(self.composer.commit))
        self.render()
        return consumed

    def send(self, key, character=0):
        consumed = self.composer.key(key, character)
        if key == Key.TOGGLE:
            self.update_property(self.mode_property())
        return self.deliver(consumed)

    def do_candidate_clicked(self, index, button, state):
        if button == 1 and not self.literal:
            self.deliver(self.composer.choose(index))

    def do_cursor_up(self):
        self.send(Key.PREVIOUS)

    def do_cursor_down(self):
        self.send(Key.NEXT)

    def do_process_key_event(self, keyval, keycode, state):
        if self.literal or state & MASK.RELEASE_MASK:
            return False
        if keyval == IBus.KEY_space and state & SHORTCUT_MASK == MASK.CONTROL_MASK and state & MASK.SHIFT_MASK:
            return self.send(Key.TOGGLE)
        if IBus.keyval_name(keyval) in MODIFIER_NAMES:
            return False
        if state & SHORTCUT_MASK:
            return self.send(Key.CANCEL) if self.composer.roman else False
        if keyval in KEYS:
            return self.send(KEYS[keyval])
        character = IBus.keyval_to_unicode(keyval)
        if character and character.isprintable():
            return self.send(Key.CHARACTER, ord(character))
        if self.composer.roman:
            return self.send(Key.CANCEL)
        return False


class Factory(IBus.Factory):
    def __init__(self, bus, core):
        super().__init__(connection=bus.get_connection(), object_path=IBus.PATH_FACTORY)
        self.core = core
        self.serial = 0

    def do_create_engine(self, name):
        if name != NAME:
            return None
        self.serial += 1
        return Engine(self.core, engine_name=name, connection=self.get_connection(),
                      object_path=f"/org/freedesktop/IBus/Engine/NepaliPhonetic/{self.serial}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ibus", action="store_true", help="serve an installed IBus component")
    parser.add_argument("--library", default=default_library(), help="path to libnepali_input.so")
    args = parser.parse_args()

    IBus.init()
    bus = IBus.Bus()
    if not bus.is_connected():
        parser.exit(1, "Nepali Phonetic: IBus is not running in this session.\n")

    try:
        core = Core(args.library, default_learning_path())
    except OSError as error:
        parser.exit(1, f"Nepali Phonetic: {error}. Build with cargo build --release --offline.\n")
    factory = Factory(bus, core)
    loop = GLib.MainLoop()
    bus.connect("disconnected", lambda *_: loop.quit())
    if args.ibus:
        registered = bus.request_name(SERVICE, 0) == 1
    else:
        component = IBus.Component.new(SERVICE, TITLE, "0.1.7", "", "", "", "", "")
        component.add_engine(IBus.EngineDesc.new(
            NAME, TITLE, "Type Roman Nepali with word suggestions", "ne", "", "", str(default_icon()), "us",
        ))
        registered = bus.register_component(component)

    try:
        if not registered:
            parser.exit(1, "Nepali Phonetic: failed to register with IBus.\n")
        loop.run()
    except KeyboardInterrupt:
        pass
    finally:
        factory.destroy()
        core.close()


if __name__ == "__main__":
    sys.exit(main())
