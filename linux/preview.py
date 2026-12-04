#!/usr/bin/python3
"""Open a GTK typing pad using your active desktop input method."""
import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk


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
    window = Gtk.Window(title="Nepali Phonetic Preview")
    window.set_default_size(630, 350)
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
    window.add(layout)
    window.connect("destroy", Gtk.main_quit)
    window.show_all()
    view.grab_focus()
    Gtk.main()


if __name__ == "__main__":
    main()
