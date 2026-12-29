"""The pictures kept between builds are cleared while other parts of the build still save theirs."""
import os, pathlib, time
import kept_pictures as K

def test_clearing_goes_on_when_another_part_of_the_build_renames_its_picture(tmp_path, monkeypatch):
    monkeypatch.setattr(K, 'KEPT', tmp_path); old, new, part = tmp_path / 'a.png', tmp_path / 'b.png', tmp_path / 'c.2425'
    for f in (old, new, part): f.write_bytes(b'x')
    os.utime(old, (time.time() - K.OLD - 60,) * 2); listed = list(tmp_path.iterdir()); part.replace(tmp_path / 'c.png')
    monkeypatch.setattr(pathlib.Path, 'iterdir', lambda self: iter(listed)); K.tidy()      # as if the renaming came right after the listing
    assert sorted(os.listdir(tmp_path)) == ['b.png', 'c.png']
