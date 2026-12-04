#!/usr/bin/python3
"""Open a GTK typing pad using your active desktop input method."""
import argparse

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import GLib, Gtk

from core import Core, default_icon, default_library
from guide import Guide, ShortcutSettings
from preeti_tab import PreetiTab


def editor():
    view = Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD_CHAR)
    view.set_left_margin(16)
    view.set_right_margin(16)
    view.set_top_margin(12)
    view.set_bottom_margin(12)
    css = Gtk.CssProvider()
    css.load_from_data(b'textview { font-family: "Kalimati", "Noto Sans Devanagari", sans-serif; font-size: 18pt; }')
    view.get_style_context().add_provider(css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    view.set_input_purpose(Gtk.InputPurpose.FREE_FORM)
    return view


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--guide", action="store_true", help="open the typing guide")
    args = parser.parse_args()
    try:
        core = Core(default_library(), None)
    except OSError as error:
        parser.exit(1, f"Nepali Phonetic: {error}. Build with cargo build --release --offline.\n")

    GLib.set_prgname("nepali-phonetic")
    window = Gtk.Window(title="Nepali Phonetic")
    icon = default_icon(128)
    if icon.is_file():
        window.set_icon_from_file(str(icon))
    window.set_default_size(690, 540)
    layout = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
    layout.set_border_width(12)
    instructions = Gtk.Label(label="Select Nepali Phonetic from your input sources, then type mero naam.")
    instructions.set_line_wrap(True)
    instructions.set_xalign(0)
    layout.pack_start(instructions, False, False, 0)

    scroll = Gtk.ScrolledWindow(shadow_type=Gtk.ShadowType.IN)
    view = editor()
    scroll.add(view)
    layout.pack_start(scroll, True, True, 0)
    notebook = Gtk.Notebook()
    guide = Guide(core)
    shortcuts = ShortcutSettings(core, guide)
    preeti = PreetiTab(core)
    for page, title in [
        (layout, "Typing pad"),
        (guide.widget, "Typing guide"),
        (preeti.widget, "Paste Preeti"),
        (shortcuts.widget, "Shortcuts"),
    ]:
        notebook.append_page(page, Gtk.Label(label=title))
    window.add(notebook)
    window.connect("destroy", Gtk.main_quit)
    window.show_all()
    if args.guide:
        notebook.set_current_page(1)
        guide.search.grab_focus()
    else:
        view.grab_focus()
    try:
        Gtk.main()
    finally:
        guide.composer.close()
        preeti.composer.close()
        core.close()


if __name__ == "__main__":
    main()
