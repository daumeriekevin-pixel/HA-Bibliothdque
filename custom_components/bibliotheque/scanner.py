"""Parcours des dossiers vidéo. Aucun appel réseau : uniquement des fichiers."""

from __future__ import annotations

from dataclasses import dataclass
from fnmatch import fnmatchcase
import hashlib
import os
import re

VIDEO_EXTENSIONS = {
    ".mkv", ".mp4", ".avi", ".m4v", ".mov", ".wmv", ".mpg", ".mpeg",
    ".ts", ".m2ts", ".webm", ".flv", ".divx", ".iso", ".ogm",
}
IMAGE_EXTENSIONS = (".jpg", ".jpeg", ".png", ".webp")
# Noms d'affiches valables quand le dossier ne contient qu'un seul titre.
GENERIC_POSTERS = ("poster", "folder", "cover", "movie", "affiche", "jaquette")
SKIP_DIRS = {
    "sample", "samples", "extras", "extra", "trailers", "bonus",
    "featurettes", "behind the scenes", "subs", "subtitles", "lost+found",
}
# Mots à partir desquels le nom de fichier ne fait plus partie du titre.
_RELEASE_TOKENS = (
    r"2160p|1080[pi]|720p|480p|576p|4k|uhd|hdr10?|bluray|blu-ray|brrip|bdrip|"
    r"dvdrip|dvdscr|webrip|web-dl|webdl|hdtv|hdrip|hdlight|remux|x264|x265|"
    r"h264|h265|hevc|avc|xvid|divx|multi|truefrench|vostfr|subfrench|vff|vfi|"
    r"vfq|vf2|aac|ac3|dts|eac3|atmos|10bit|proper|repack|extended|unrated"
)
_YEAR_RE = re.compile(r"[\s(\[]((?:19|20)\d{2})(?=[\s)\]]|$)")
_TOKEN_RE = re.compile(rf"[\s(\[](?:{_RELEASE_TOKENS})(?=[\s)\]]|$)", re.IGNORECASE)
_BRACKETS_RE = re.compile(r"[\[(][^\])]*[\])]")


@dataclass(slots=True)
class MediaItem:
    """Un film, ou une série (dossier) avec son nombre d'épisodes."""

    id: str
    title: str
    year: int | None
    path: str  # chemin complet du fichier (ou du dossier pour une série)
    root: str  # dossier de la bibliothèque d'où vient le titre
    mtime: float
    poster: str | None = None  # chemin absolu
    poster_mtime: float = 0
    episodes: int | None = None


def display(text: str) -> str:
    """Rend affichable un nom de fichier qui n'est pas en UTF-8.

    Linux représente les octets invalides par des caractères « de substitution »
    que Home Assistant ne peut ni enregistrer ni envoyer au navigateur. Ces noms
    viennent presque toujours de Windows : on les relit en Windows-1252.
    """
    try:
        text.encode("utf-8")
    except UnicodeEncodeError:
        return text.encode("utf-8", "surrogateescape").decode("cp1252", "replace")
    return text


def clean_title(name: str) -> tuple[str, int | None]:
    """Déduit (titre, année) depuis un nom de fichier ou de dossier."""
    text = re.sub(r"[._]+", " ", display(name)).strip()
    year: int | None = None
    cut = len(text)
    matches = list(_YEAR_RE.finditer(text))
    if matches:
        # Une année entre parenthèses prime ; sinon la dernière ("Blade Runner 2049 2017").
        bracketed = [m for m in matches if m.group(0)[0] in "(["]
        match = bracketed[0] if bracketed else matches[-1]
        year = int(match.group(1))
        cut = match.start()
    token = _TOKEN_RE.search(text)
    if token and 0 < token.start() < cut:
        cut = token.start()
    title = _BRACKETS_RE.sub(" ", text[:cut])
    title = re.sub(r"\s+", " ", title).strip(" -–")
    return (title or text, year)


def _skip_dir(name: str) -> bool:
    return name[0] in ".@#" or name.lower() in SKIP_DIRS


def _excluded(name: str, exclude: tuple[str, ...]) -> bool:
    """Nom (dossier ou fichier sans extension) écarté par l'utilisateur.

    Sans tenir compte de la casse ; « * » et « ? » sont acceptés.
    """
    low = display(name).lower()
    return any(fnmatchcase(low, pattern) for pattern in exclude)


def _is_video(name: str) -> bool:
    stem, ext = os.path.splitext(name)
    if ext.lower() not in VIDEO_EXTENSIONS or name.startswith("."):
        return False
    low = stem.lower()
    return not (low == "sample" or low.endswith(("-sample", ".sample", "-trailer")))


def _item_id(path: str) -> str:
    return hashlib.sha1(path.encode("utf-8", "surrogateescape")).hexdigest()[:16]


def _listdir(
    path: str, exclude: tuple[str, ...] = ()
) -> tuple[list[os.DirEntry], list[os.DirEntry]]:
    """Retourne (dossiers, fichiers) d'un dossier ; vide s'il est illisible."""
    dirs: list[os.DirEntry] = []
    files: list[os.DirEntry] = []
    try:
        with os.scandir(path) as entries:
            for entry in entries:
                try:
                    if entry.is_dir():
                        if not _skip_dir(entry.name) and not _excluded(entry.name, exclude):
                            dirs.append(entry)
                    elif entry.is_file():
                        if not exclude or not _excluded(
                            os.path.splitext(entry.name)[0], exclude
                        ):
                            files.append(entry)
                except OSError:
                    continue
    except OSError:
        pass
    return dirs, files


def _find_poster(
    files: list[os.DirEntry], stems: list[str]
) -> tuple[str | None, float]:
    images = {
        f.name.lower(): f for f in files if f.name.lower().endswith(IMAGE_EXTENSIONS)
    }
    for stem in stems:
        for ext in IMAGE_EXTENSIONS:
            if found := images.get(f"{stem.lower()}{ext}"):
                try:
                    return found.path, found.stat().st_mtime
                except OSError:
                    continue
    return None, 0


def _mtime(entry: os.DirEntry) -> float:
    try:
        return entry.stat().st_mtime
    except OSError:
        return 0


def _scan_films(
    root: str, path: str, items: list[MediaItem], exclude: tuple[str, ...]
) -> None:
    dirs, files = _listdir(path, exclude)
    videos = [f for f in files if _is_video(f.name)]
    for video in videos:
        stem = os.path.splitext(video.name)[0]
        stems = [f"{stem}-poster", stem]
        if len(videos) == 1 and path != root:
            stems += GENERIC_POSTERS
        poster, poster_mtime = _find_poster(files, stems)
        title, year = clean_title(stem)
        items.append(
            MediaItem(
                _item_id(video.path), title, year, video.path, root,
                _mtime(video), poster, poster_mtime,
            )
        )
    for sub in dirs:
        _scan_films(root, sub.path, items, exclude)


def _count_episodes(path: str, exclude: tuple[str, ...]) -> tuple[int, float]:
    dirs, files = _listdir(path, exclude)
    count = 0
    latest = 0.0
    for entry in files:
        if _is_video(entry.name):
            count += 1
            latest = max(latest, _mtime(entry))
    for sub in dirs:
        sub_count, sub_latest = _count_episodes(sub.path, exclude)
        count += sub_count
        latest = max(latest, sub_latest)
    return count, latest


def _scan_series(root: str, items: list[MediaItem], exclude: tuple[str, ...]) -> None:
    dirs, files = _listdir(root, exclude)
    for show in dirs:
        episodes, latest = _count_episodes(show.path, exclude)
        if not episodes:
            continue
        _, show_files = _listdir(show.path)
        poster, poster_mtime = _find_poster(show_files, list(GENERIC_POSTERS))
        title, year = clean_title(show.name)
        items.append(
            MediaItem(
                _item_id(show.path), title, year, show.path, root, latest,
                poster, poster_mtime, episodes,
            )
        )
    # Vidéos posées directement à la racine : traitées comme des titres isolés.
    for video in files:
        if _is_video(video.name):
            stem = os.path.splitext(video.name)[0]
            poster, poster_mtime = _find_poster(files, [f"{stem}-poster", stem])
            title, year = clean_title(stem)
            items.append(
                MediaItem(
                    _item_id(video.path), title, year, video.path, root,
                    _mtime(video), poster, poster_mtime, 1,
                )
            )


def scan_library(
    roots: list[str], kind: str = "films", exclude: list[str] | None = None
) -> list[MediaItem]:
    """Parcourt les dossiers d'une bibliothèque.

    Lève FileNotFoundError si l'un des dossiers est absent (NAS déconnecté).
    """
    items: list[MediaItem] = []
    patterns = tuple(p.strip().lower() for p in exclude or [] if p.strip())
    for root in dict.fromkeys(os.path.normpath(r) for r in roots):
        if not os.path.isdir(root):
            raise FileNotFoundError(root)
        if kind == "series":
            _scan_series(root, items, patterns)
        else:
            _scan_films(root, root, items, patterns)
    return items


def list_folders(
    bases: tuple[str, ...] = ("/media", "/share"), depth: int = 3, max_children: int = 12
) -> list[str]:
    """Dossiers proposés dans l'écran de configuration.

    On ne descend pas dans un dossier qui a beaucoup de sous-dossiers : c'est
    une bibliothèque (un dossier par film), pas un rangement.
    """
    found: list[str] = []

    def walk(path: str, level: int) -> None:
        dirs, _ = _listdir(path)
        if level > 1 and len(dirs) > max_children:
            return
        for entry in sorted(dirs, key=lambda d: d.name.lower()):
            found.append(entry.path)
            if level < depth:
                walk(entry.path, level + 1)

    for base in bases:
        if os.path.isdir(base):
            walk(base, 1)
    return found
