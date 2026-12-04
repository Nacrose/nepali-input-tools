"""Verify that the platform library loads and exposes the typing engine."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "linux"))

from core import Core, Key, default_library
from preeti import to_unicode


with TemporaryDirectory(prefix="nepali-engine-") as directory:
    aliases = Path(directory) / "नाम.tsv"
    aliases.write_text("k;\tक्\n", encoding="utf-8")
    engine = Core(default_library(), None, aliases)
    composer = engine.composer()
    try:
        output = []
        for letter in "mero naam k;":
            assert composer.key(Key.CHARACTER, ord(letter))
            output.append(composer.commit)
        assert "".join(output) == "मेरो नाम क्"
        assert composer.reverse_keys("ङ्ग") == [["ng", "ङ्"], ["ga", "ग"]]
        assert to_unicode("df]/Ë") == "मोरङ्ग"
    finally:
        composer.close()
        engine.close()
