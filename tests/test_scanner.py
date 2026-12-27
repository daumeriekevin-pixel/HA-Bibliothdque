import pytest

from custom_components.bibliotheque.scanner import clean_title, list_folders, scan_library


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("Inception (2010)", ("Inception", 2010)),
        ("The.Matrix.1999.1080p.BluRay.x264-GRP", ("The Matrix", 1999)),
        ("Blade.Runner.2049.2017.MULTI.2160p", ("Blade Runner 2049", 2017)),
        ("2001 A Space Odyssey (1968) [1080p]", ("2001 A Space Odyssey", 1968)),
        ("Le_Fabuleux_Destin_d'Amélie_Poulain", ("Le Fabuleux Destin d'Amélie Poulain", None)),
        ("Dune MULTI VFF 1080p", ("Dune", None)),
        ("1917 (2019)", ("1917", 2019)),
        ("Intouchables - 2011", ("Intouchables", 2011)),
    ],
)
def test_clean_title(name, expected):
    assert clean_title(name) == expected


def touch(path, data=b"x"):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def test_scan_films(tmp_path):
    touch(tmp_path / "Inception (2010)" / "Inception (2010).mkv")
    touch(tmp_path / "Inception (2010)" / "Poster.JPG")
    touch(tmp_path / "Inception (2010)" / "Sample" / "sample.mkv")
    touch(tmp_path / "Dune.2021.1080p.mkv")
    touch(tmp_path / "Dune.2021.1080p-poster.jpg")
    touch(tmp_path / "Avatar.avi")
    touch(tmp_path / "notes.txt")
    touch(tmp_path / "@eaDir" / "Avatar.avi" / "thumb.mkv")
    touch(tmp_path / "#recycle" / "old.mkv")
    touch(tmp_path / "Saga" / "A (2001).mp4")
    touch(tmp_path / "Saga" / "B (2002).mp4")
    touch(tmp_path / "Saga" / "poster.jpg")  # ambigu : ne doit servir à personne

    items = {i.title: i for i in scan_library([str(tmp_path)])}
    assert set(items) == {"Inception", "Dune", "Avatar", "A", "B"}
    assert items["Inception"].year == 2010
    assert items["Inception"].poster.endswith("Poster.JPG")
    assert items["Dune"].poster.endswith("Dune.2021.1080p-poster.jpg")
    assert items["Avatar"].poster is None
    assert items["A"].poster is None
    assert len({i.id for i in items.values()}) == 5


def test_scan_series(tmp_path):
    touch(tmp_path / "Dark" / "Saison 1" / "Dark.S01E01.mkv")
    touch(tmp_path / "Dark" / "Saison 1" / "Dark.S01E02.mkv")
    touch(tmp_path / "Dark" / "folder.jpg")
    touch(tmp_path / "Vide" / "readme.txt")
    items = scan_library([str(tmp_path)], "series")
    assert len(items) == 1
    assert (items[0].title, items[0].episodes) == ("Dark", 2)
    assert items[0].poster.endswith("folder.jpg")


def test_missing_folder(tmp_path):
    with pytest.raises(FileNotFoundError):
        scan_library([str(tmp_path / "absent")])


def test_several_folders(tmp_path):
    touch(tmp_path / "a" / "Film.mkv")
    touch(tmp_path / "b" / "Film.mkv")
    items = scan_library([str(tmp_path / "a"), str(tmp_path / "b"), str(tmp_path / "a")])
    assert len(items) == 2 and len({i.id for i in items}) == 2
    with pytest.raises(FileNotFoundError):
        scan_library([str(tmp_path / "a"), str(tmp_path / "zzz")])


def test_list_folders(tmp_path):
    for i in range(30):
        touch(tmp_path / "Films" / f"Film {i}" / "f.mkv")
    touch(tmp_path / "NAS" / "Series" / "Dark" / "e.mkv")
    touch(tmp_path / "NAS" / "Films" / "x.mkv")
    found = [p[len(str(tmp_path)):] for p in list_folders((str(tmp_path),))]
    assert found == ["/Films", "/NAS", "/NAS/Films", "/NAS/Series", "/NAS/Series/Dark"]


def test_exclude_patterns(tmp_path):
    touch(tmp_path / "Ratings Bumpers" / "a.mkv")
    touch(tmp_path / "Dune" / "Dune.mkv")
    touch(tmp_path / "Extrait.mkv")
    assert [i.title for i in scan_library([str(tmp_path)], exclude=["*BUMPERS", " extrait "])] == ["Dune"]
    assert len(scan_library([str(tmp_path)], "series", ["dune"])) == 2
