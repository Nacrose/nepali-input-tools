"""Load and atomically save the user's shortcut table."""
import os
from tempfile import NamedTemporaryFile

MAX_BYTES = 65_536


def load(path, validate):
    try:
        with path.open("rb") as source:
            data = source.read(MAX_BYTES + 1)
    except FileNotFoundError:
        return {}
    if len(data) > MAX_BYTES:
        raise ValueError("The shortcut file is too large.")
    rows = {}
    for line in data.decode("utf-8").splitlines():
        roman, _, nepali = line.partition("\t")
        if not validate(roman, nepali):
            raise ValueError("Fix the invalid entry in aliases.tsv before saving.")
        if roman in rows:
            raise ValueError(f"Remove the duplicate shortcut {roman!r} from aliases.tsv.")
        rows[roman] = nepali
    return rows


def save(path, rows):
    data = "".join(f"{roman}\t{nepali}\n" for roman, nepali in sorted(rows.items())).encode("utf-8")
    if len(data) > MAX_BYTES:
        raise ValueError("The shortcut file is too large.")
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as target:
        temporary = target.name
        try:
            target.write(data)
            target.flush()
            os.fsync(target.fileno())
            target.close()
            os.replace(temporary, path)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)
