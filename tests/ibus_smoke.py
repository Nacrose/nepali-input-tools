"""Exercise the real IBus client protocol on a disposable desktop bus."""
import argparse
from contextlib import nullcontext
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from unittest.mock import patch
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


def check_gtk_guide():
    gi.require_version("Gtk", "3.0")
    from gi.repository import Gtk

    sys.path.insert(0, str(ROOT / "linux"))
    from core import Core, default_library
    from characters import Characters
    from guide import Guide, ShortcutSettings
    from preeti_tab import PreetiTab
    from preview import start_page

    assert Gtk.init_check()[0], "The GTK test needs a display"
    core = Core(default_library(), None)
    guide = Guide(core)
    settings = ShortcutSettings(core, guide)
    preeti = PreetiTab(core)
    characters = Characters(core)
    try:
        actions = []
        start = start_page(*[lambda index=index: actions.append(index) for index in range(3)])
        for button in start.get_children():
            button.clicked()
        assert actions == [0, 1, 2]
        characters.show_example()
        assert characters.chart.result.value == "ङ्ग"
        assert "ngga → ङ्ग" in characters.chart.result.keys.get_text()
        characters.chart.tiles["ि"][0].clicked()
        assert "ki → कि" in characters.chart.result.keys.get_text()
        with patch.object(Gtk.Clipboard, "get") as clipboard:
            characters.chart.result.copy.clicked()
            clipboard.return_value.set_text.assert_called_once_with("ि", -1)
        characters.chart.tiles["ज्ञ"][0].clicked()
        assert "gya → ज्ञ" in characters.chart.result.keys.get_text()
        builder = characters.builder
        builder.run_example()
        assert builder.result.value == "ङ्ग"
        assert "ngga → ङ्ग" in builder.result.keys.get_text()
        builder.vowel.set_active_id("ि")
        assert builder.result.value == "ङ्गि"
        builder.ending.set_active_id("ँ")
        assert builder.result.value == "ङ्गिँ"
        builder.ending.set_active_id("्")
        assert builder.result.value == "ङ्ग्" and not builder.vowel.get_sensitive()
        builder.ending.set_active_id("none")
        assert builder.result.value == "ङ्गि" and builder.vowel.get_sensitive()
        guide.search.set_text("ख")
        guide.filter.refilter()
        assert any(row[0] == "kha" and row[1] == "ख" for row in guide.filter)
        guide.search.set_text("ङ्ग")
        wait_for(lambda: "ngga → ङ्ग" in guide.lookup.get_text())
        assert "ng + ga → ङ् + ग" in guide.lookup.get_text()
        guide.search.set_text("मोरङ्ग")
        wait_for(lambda: "morangga → मोरङ्ग" in guide.lookup.get_text())
        guide.try_field.set_text("ka")
        assert "क्" in guide.result.get_text()
        settings.roman.set_text("k;")
        settings.nepali.set_text("क्")
        settings.save()
        guide.try_field.set_text("k;")
        assert guide.result.get_text() == "क्"
        # Preeti's extended glyph Ë represents the complete ङ्ग conjunct.
        preeti.source_buffer.set_text("df]/Ë g]kfn")
        preeti.convert_text()
        assert preeti.result == "मोरङ्ग नेपाल"
        output = preeti.output_buffer
        output.place_cursor(output.get_iter_at_offset(4))
        assert "ngga → ङ्ग" in preeti.recipe.get_text()
        output.select_range(output.get_iter_at_offset(0), output.get_iter_at_offset(6))
        assert "morangga → मोरङ्ग" in preeti.recipe.get_text()
        with patch.object(Gtk.Clipboard, "get") as clipboard:
            preeti.copy_text()
            clipboard.return_value.set_text.assert_called_once_with("मोरङ्ग नेपाल", -1)
        preeti.direction.set_active_id("to-preeti")
        assert preeti.copy.get_label() == "Copy Preeti"
        preeti.source_buffer.set_text("मोरङ्ग नेपाल")
        preeti.convert_text()
        assert preeti.result == "df]/Ë g]kfn"
        with patch.object(Gtk.Clipboard, "get") as clipboard:
            preeti.copy_text()
            clipboard.return_value.set_text.assert_called_once_with("df]/Ë g]kfn", -1)
        preeti.source_buffer.set_text("ॠ")
        preeti.convert_text()
        assert "could not be encoded" in preeti.status.get_text()
        preeti.direction.set_active_id("to-unicode")
        from preeti_tab import buffer_text
        assert buffer_text(preeti.source_buffer) == "df]/Ë g]kfn"
        preeti.source_buffer.set_text("")
        assert not preeti.copy.get_sensitive()
    finally:
        characters.composer.close()
        preeti.composer.close()
        guide.composer.close()
        core.close()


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
                check_gtk_guide()
                assert ctx.process_key_event(IBus.KEY_space, 0, shift_control)
                press("k;")
                wait_for(lambda: "".join(committed).endswith("क्" + "कँ" + "क्"))
                print("GTK guide reverse lookup and Preeti inspection passed; IBus used the shortcut saved in GTK.")
        finally:
            if server is not None:
                server.terminate()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", type=Path, help="test an installed component from this staged tree")
    parser.add_argument("--gtk", action="store_true", help="also test the GTK typing guide and shortcut editor")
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
