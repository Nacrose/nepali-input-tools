"""Exercise the real IBus client protocol on a disposable desktop bus."""
import argparse
from contextlib import nullcontext
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from xml.etree import ElementTree

import gi

gi.require_version("IBus", "1.0")
from gi.repository import GLib, IBus

ROOT = Path(__file__).resolve().parents[1]


def wait_for(predicate):
    loop = GLib.MainContext.default()
    until = time.monotonic() + 5
    while time.monotonic() < until:
        while loop.pending():
            loop.iteration(False)
        if predicate():
            return
        time.sleep(.02)
    raise AssertionError("Timed out waiting for IBus")


def check_gtk_editor():
    gi.require_version("Gtk", "3.0")
    gi.require_version("Gdk", "3.0")
    from gi.repository import Gdk, Gtk

    sys.path.insert(0, str(ROOT / "linux"))
    from core import Core, default_library
    from guide import Guide, ShortcutSettings
    from preview import editor

    assert Gtk.init_check()[0], "The GTK test needs a display"
    core = Core(default_library(), None)
    guide = Guide(core)
    settings = ShortcutSettings(core, guide)
    guide.search.set_text("ख")
    guide.filter.refilter()
    assert len(guide.filter) > 0
    assert any(row[0] == "kha" and row[1] == "ख" for row in guide.filter)
    guide.try_field.set_text("ka")
    assert "क्" in guide.result.get_text()
    settings.roman.set_text("k;")
    settings.nepali.set_text("क्")
    settings.save()
    guide.try_field.set_text("k;")
    assert guide.result.get_text() == "क्"
    guide.composer.close()
    core.close()
    window = Gtk.Window(title="Nepali Phonetic integration test")
    widget = editor()
    widget.set_property("im-module", "ibus")
    window.add(widget)
    window.show_all()
    window.present()
    widget.grab_focus()
    try:
        wait_for(lambda: widget.get_realized() and widget.has_focus())
        start = time.monotonic()
        wait_for(lambda: time.monotonic() - start > .5)
        keymap = Gdk.Keymap.get_for_display(widget.get_display())
        font = widget.get_pango_context().get_font_description()
        assert "Kalimati" in font.get_family(), font.to_string()

        # Send keypresses through GtkTextView's real IBus input context.
        for letter in "mero naam k;":
            event = Gdk.Event.new(Gdk.EventType.KEY_PRESS)
            event.key.window = widget.get_window(Gtk.TextWindowType.TEXT)
            event.key.send_event = True
            event.key.keyval = ord(letter)
            found, keys = keymap.get_entries_for_keyval(ord(letter))
            assert found
            event.key.hardware_keycode = keys[0].keycode
            event.key.state = Gdk.ModifierType(0)
            assert widget.im_context_filter_keypress(event.key), repr(letter)

        def committed():
            buffer = widget.get_buffer()
            return buffer.get_text(buffer.get_start_iter(), buffer.get_end_iter(), False)

        try:
            wait_for(lambda: committed() == "मेरो नाम क्")
        except AssertionError as error:
            raise AssertionError(f"GTK buffer contained {committed()!r}") from error
        print("GTK guide can search Nepali output and save k; → क्. The editor received मेरो नाम क्.")
    finally:
        window.destroy()


def check_connection(env, installed=False, gtk=False):
    IBus.init()
    bus = IBus.Bus.new_async()
    wait_for(bus.is_connected)
    component = nullcontext() if installed else subprocess.Popen(
        ["/usr/bin/python3", str(ROOT / "linux/ibus_engine.py")], env=env,
    )
    with component as server:
        try:
            if installed:
                assert any(e.get_name() == "nepali-phonetic" for e in bus.list_engines())
            else:
                # Registration on the existing IBus bus publishes a runtime engine.
                wait_for(lambda: any(
                    e.get_name() == "nepali-phonetic" for e in bus.list_active_engines()
                ))
            ctx = bus.create_input_context("nepali-input-smoke")
            caps = IBus.Capabilite
            ctx.set_capabilities(caps.PREEDIT_TEXT | caps.AUXILIARY_TEXT | caps.LOOKUP_TABLE |
                                 caps.FOCUS | caps.PROPERTY)
            committed, candidates, preedits = [], [], []
            ctx.connect("commit-text", lambda _, text: committed.append(text.get_text()))
            ctx.connect("update-preedit-text",
                        lambda _, text, pos, visible: preedits.append((text.get_text(), visible)))
            ctx.connect("update-lookup-table", lambda _, table, visible: candidates.append([
                table.get_candidate(i).get_text() for i in range(table.get_number_of_candidates())
            ]))
            ctx.focus_in()
            assert bus.set_global_engine("nepali-phonetic")

            def press(sequence):
                for letter in sequence:
                    assert ctx.process_key_event(ord(letter), 0, 0), repr(letter)

            press("mero naam ")
            wait_for(lambda: "".join(committed) == "मेरो नाम ")
            press("din")
            wait_for(lambda: bool(candidates) and candidates[-1][:2] == ["दिन", "दीन"])
            assert ("din", True) in preedits
            press("2")
            wait_for(lambda: "".join(committed).endswith("दीन"))
            press("sukrix")
            assert ctx.process_key_event(IBus.KEY_BackSpace, 0, 0)
            press("t ")
            wait_for(lambda: "".join(committed) == "मेरो नाम दीनसुक्रित ")
            press("nam")
            ctx.focus_out()
            ctx.focus_in()
            press("din ")
            wait_for(lambda: "".join(committed).endswith("सुक्रित दिन "))
            press("namaste.")
            wait_for(lambda: "".join(committed).endswith("दिन नमस्ते।"))
            press(".")
            wait_for(lambda: "".join(committed).endswith("नमस्ते।।"))
            press("ka")
            wait_for(lambda: bool(candidates) and candidates[-1] == ["क", "क्", "कँ", "कं", "ka"])
            press("2")
            wait_for(lambda: "".join(committed).endswith("।।क्"))
            press("ka3")
            wait_for(lambda: "".join(committed).endswith("क्" + "कँ"))

            ctx.set_content_type(IBus.InputPurpose.PASSWORD, 0)
            assert not ctx.process_key_event(ord("n"), 0, 0)
            ctx.set_content_type(IBus.InputPurpose.FREE_FORM, 0)
            shift_control = IBus.ModifierType.SHIFT_MASK | IBus.ModifierType.CONTROL_MASK
            assert ctx.process_key_event(IBus.KEY_space, 0, shift_control)
            assert not ctx.process_key_event(ord("n"), 0, 0)
            assert not ctx.process_key_event(ord("."), 0, 0)
            print("IBus smoke passed for preedit, candidates, commits, focus, and literal modes.")
            if gtk:
                assert ctx.process_key_event(IBus.KEY_space, 0, shift_control)
                ctx.focus_out()
                check_gtk_editor()
        finally:
            if server is not None:
                server.terminate()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", type=Path, help="test an installed component from this staged tree")
    parser.add_argument("--gtk", action="store_true", help="also test a GTK text view on a display")
    args = parser.parse_args()
    stage = args.stage
    if not os.environ.get("DBUS_SESSION_BUS_ADDRESS"):
        raise SystemExit("Run with dbus-run-session -- /usr/bin/python3 tests/ibus_smoke.py")
    with tempfile.TemporaryDirectory() as directory:
        env = dict(os.environ, IBUS_ADDRESS=f"unix:path={directory}/ibus",
                   IBUS_ADDRESS_FILE=f"{directory}/address", XDG_CACHE_HOME=directory, XDG_CONFIG_HOME=directory,
                   NEPALI_INPUT_LEARNING="0", GIO_USE_VFS="local")
        if stage:
            # Use the staged component and adapt its prefix to the disposable installation.
            component = ElementTree.parse(stage / "usr/share/ibus/component/nepali-phonetic.xml")
            engine = stage.resolve() / "usr/lib/nepali-input/ibus_engine.py"
            component.find("exec").text = f'/usr/bin/python3 "{engine}" --ibus'
            components = Path(directory) / "components"
            components.mkdir()
            component.write(components / "nepali-phonetic.xml", encoding="utf-8")
            env["IBUS_COMPONENT_PATH"] = str(components)
        if args.gtk:
            env["IBUS_ENABLE_SYNC_MODE"] = "1"
        os.environ.update(env)
        with subprocess.Popen(["ibus-daemon", "--single", "--address", env["IBUS_ADDRESS"],
                               "--cache", "none", "--emoji-extension", "disable"], env=env) as daemon:
            try:
                until = time.monotonic() + 5
                while not Path(f"{directory}/ibus").exists():
                    if daemon.poll() is not None or time.monotonic() >= until:
                        raise AssertionError("IBus daemon did not start")
                    time.sleep(.02)
                check_connection(env, installed=bool(stage), gtk=args.gtk)
            finally:
                daemon.terminate()


if __name__ == "__main__":
    main()
