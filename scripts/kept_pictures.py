"""Pictures of the build before, for those that would come out the same. Drawing the towns and neighbourhoods is the longest part of the build, and few of them change in one day.

A picture is kept in .pictures/ under a name made from everything it is drawn from: its words, streets, colours, the scripts, the fonts and Pillow.
When any of that differs the name differs, and the picture is drawn anew. Without the folder they are all drawn. GitHub keeps the folder between runs."""
import functools, hashlib, os, shutil, time
from pathlib import Path
import PIL

HERE = Path(__file__).parent
KEPT = HERE.parent / '.pictures'
OLD = 2 * 86400      # seconds: a picture that no build used for so long is thrown away. In 14 days ten times as many piled up as a build uses, and each machine on GitHub fetches them all

@functools.cache
def drawing():
    """The programs and fonts that draw."""
    h = hashlib.sha256(PIL.__version__.encode())
    for f in (HERE / 'build_town_pictures.py', HERE / 'build_area_pages.py', HERE / 'build_grades.py', *sorted((HERE / 'fonts').iterdir())): h.update(f.read_bytes())
    return h.hexdigest()

def save(file, make, *of):
    """Write a picture to a file: the one kept, or what make() draws. of: everything that make() uses, as plain values."""
    name = hashlib.sha256(repr((drawing(), of)).encode()).hexdigest(); kept = KEPT / f'{name}.png'
    if kept.exists(): os.utime(kept); shutil.copyfile(kept, file); return
    KEPT.mkdir(exist_ok=True); make().save(file)
    part = KEPT / f'{name}.{os.getpid()}'; shutil.copyfile(file, part); part.replace(kept)      # never half a picture under its name

def tidy():
    """At the end of the build, when every picture that it uses has the time of today."""
    if KEPT.exists():
        for f in KEPT.iterdir():
            try:
                if time.time() - f.stat().st_mtime > OLD: f.unlink()
            except FileNotFoundError: pass      # another part of the build runs at the same time, and has just given its picture the final name
