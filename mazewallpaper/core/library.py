"""The wallpaper library: what can be shown, and the user's own imports.

Two sources, merged into one list:

  system   Maze Linux's own KPackage wallpapers in /usr/share/wallpapers, plus
           anything the user installed into ~/.local/share/wallpapers
           (Plasma's "Get New Wallpapers"). A package with two or more
           images in contents/slides/ is a wallpaper pack: a slideshow.
  user     files the user imported, copied into ~/.local/share/maze-wallpaper/library

KDE's stock wallpapers (Next, Air, Horos…) share /usr/share/wallpapers with
Maze's; they are left out, since this is Maze's wallpaper app. Anyone who
wants one can still add the file themselves.

Every entry has a stable `id` so the app can remember which one is on screen
across restarts and rescans.
"""
from __future__ import annotations

import json
import re
import shutil
from dataclasses import dataclass
from pathlib import Path

from mazewallpaper.core import paths

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".avif", ".jxl", ".tif", ".tiff"}
ANIMATED_EXTS = {".gif"}
VIDEO_EXTS = {".mp4", ".webm", ".mkv", ".mov", ".m4v", ".avi", ".ogv"}
IMPORTABLE_EXTS = IMAGE_EXTS | ANIMATED_EXTS | VIDEO_EXTS

KIND_IMAGE = "image"
KIND_ANIMATED = "animated"
KIND_VIDEO = "video"
KIND_SLIDESHOW = "slideshow"

ORIGIN_SYSTEM = "system"
ORIGIN_USER = "user"


@dataclass(frozen=True)
class Cause:
    """What a wallpaper wants to draw attention to ("X-Maze-Cause" in a Maze
    package's metadata.json). Each text is (language, text) pairs, "en" first."""
    title: tuple[tuple[str, str], ...]
    text: tuple[tuple[str, str], ...]
    link: str = ""
    color: str = "#3ba7e6"   # of the frame; sky blue unless the package says otherwise

    @staticmethod
    def _pick(pairs: tuple[tuple[str, str], ...], lang: str) -> str:
        table = dict(pairs)
        return table.get(lang) or table.get("en", "")

    def title_in(self, lang: str) -> str:
        return self._pick(self.title, lang)

    def text_in(self, lang: str) -> str:
        return self._pick(self.text, lang)


@dataclass(frozen=True)
class Wallpaper:
    id: str
    name: str
    kind: str      # image | animated | video | slideshow
    source: str    # absolute path (a slideshow's: its cover, the first slide)
    origin: str    # system | user
    slides: str = ""   # slideshow: the folder of images it cycles through
    cause: Cause | None = None

    @property
    def is_live(self) -> bool:
        """Moving pictures. A slideshow is a series of stills, not live."""
        return self.kind in (KIND_ANIMATED, KIND_VIDEO)

    @property
    def removable(self) -> bool:
        return self.origin == ORIGIN_USER




def kind_for(path: Path) -> str | None:
    ext = path.suffix.lower()
    if ext in VIDEO_EXTS:
        return KIND_VIDEO
    if ext in ANIMATED_EXTS:
        return KIND_ANIMATED
    if ext in IMAGE_EXTS:
        return KIND_IMAGE
    return None


_SIZE_RE = re.compile(r"^(\d+)x(\d+)$")


def _best_package_image(images_dir: Path) -> Path | None:
    """Pick the file Plasma would: the largest landscape image in the package.

    KPackage wallpapers name their files by resolution ("2560x1440.png").
    Portrait variants exist for phones and are skipped unless nothing else is
    there. Animated files win over stills, since a package that bothers to ship
    a GIF means it.
    """
    best: tuple[int, Path] | None = None
    fallback: Path | None = None
    for f in images_dir.iterdir():
        if not f.is_file() or kind_for(f) is None:
            continue
        fallback = fallback or f
        m = _SIZE_RE.match(f.stem)
        w, h = (int(m.group(1)), int(m.group(2))) if m else (0, 0)
        if h > w:
            continue
        score = w * h + (10**12 if f.suffix.lower() in ANIMATED_EXTS else 0)
        if best is None or score > best[0]:
            best = (score, f)
    return best[1] if best else fallback


def package_slides(pkg: Path) -> list[Path]:
    """The images of a wallpaper pack (contents/slides/), in name order —
    the order the plugin shows them in. Fewer than two is not a pack."""
    d = pkg / "contents" / "slides"
    if not d.is_dir():
        return []
    found = sorted((f for f in d.iterdir() if f.is_file() and kind_for(f) == KIND_IMAGE),
                   key=lambda f: f.name)
    return found if len(found) >= 2 else []


MAZE_AUTHOR = "Maze Linux"
# Only the system-wide directory is filtered; the user's own wallpaper
# directory is theirs and is shown whole.
_FILTERED_ROOTS = (Path("/usr/share/wallpapers"),)


def _package_json(pkg: Path) -> dict:
    try:
        data = json.loads((pkg / "metadata.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _package_meta(data: dict) -> dict:
    meta = data.get("KPlugin")
    return meta if isinstance(meta, dict) else {}


def _localized(d: dict, key: str) -> tuple[tuple[str, str], ...]:
    """"Title" and "Title[tr]" → (("en", …), ("tr", …)), as KPlugin spells it."""
    out = []
    for k, v in d.items():
        m = re.fullmatch(re.escape(key) + r"(?:\[(\w+)\])?", k)
        if m and isinstance(v, str) and v.strip():
            out.append((m.group(1) or "en", v.strip()))
    return tuple(sorted(out, key=lambda p: (p[0] != "en", p[0])))


def package_cause(data: dict) -> Cause | None:
    """Only Maze's own packages can carry one: the frame is Maze speaking."""
    d = data.get("X-Maze-Cause")
    if not isinstance(d, dict) or not is_maze_package(_package_meta(data)):
        return None
    title, text = _localized(d, "Title"), _localized(d, "Text")
    if "en" not in dict(title) or "en" not in dict(text):
        return None
    link, color = d.get("Link"), d.get("Color")
    return Cause(title, text, link if isinstance(link, str) and link.startswith("https://") else "",
                 color if isinstance(color, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", color) else Cause.color)


def _package_name(meta: dict, pkg: Path) -> str:
    return str(meta.get("Name") or pkg.name.replace("-", " "))


def is_maze_package(meta: dict) -> bool:
    """maze-branding marks every wallpaper with the author "Maze Linux"."""
    return any(isinstance(a, dict) and a.get("Name") == MAZE_AUTHOR
               for a in (meta.get("Authors") or []))


def scan_system(dirs=paths.SYSTEM_WALLPAPER_DIRS, filtered=_FILTERED_ROOTS) -> list[Wallpaper]:
    found: list[Wallpaper] = []
    seen: set[str] = set()
    for root in dirs:
        if not root.is_dir():
            continue
        maze_only = root in filtered
        for entry in sorted(root.iterdir(), key=lambda p: p.name.lower()):
            slides: list[Path] = []
            cause = None
            if entry.is_dir():
                images = entry / "contents" / "images"
                slides = package_slides(entry)
                if not images.is_dir() and not slides:
                    continue
                data = _package_json(entry)
                meta = _package_meta(data)
                if maze_only and not is_maze_package(meta):
                    continue
                f = slides[0] if slides else _best_package_image(images)
                name = _package_name(meta, entry)
                cause = package_cause(data)
            elif entry.is_file() and kind_for(entry) in (KIND_IMAGE, KIND_ANIMATED):
                if maze_only:
                    continue   # loose files carry no author; not Maze's
                f, name = entry, entry.stem
            else:
                continue
            if f is None:
                continue
            wid = f"system:{entry}"
            if wid in seen:
                continue
            seen.add(wid)
            if slides:
                found.append(Wallpaper(wid, name, KIND_SLIDESHOW, str(f), ORIGIN_SYSTEM,
                                       str(slides[0].parent), cause))
            else:
                found.append(Wallpaper(wid, name, kind_for(f), str(f), ORIGIN_SYSTEM,
                                       cause=cause))
    return found


def scan_user(library_dir: Path = paths.LIBRARY_DIR) -> list[Wallpaper]:
    if not library_dir.is_dir():
        return []
    out = []
    for f in sorted(library_dir.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True):
        kind = kind_for(f)
        if f.is_file() and kind:
            out.append(Wallpaper(f"user:{f.name}", _display_name(f), kind, str(f), ORIGIN_USER))
    return out


def _display_name(f: Path) -> str:
    return re.sub(r"[_\-]+", " ", f.stem).strip() or f.name


def scan_all() -> list[Wallpaper]:
    """User imports first (that is what someone opening the app just added),
    then the system packages."""
    return scan_user() + scan_system()


def _unique_target(library_dir: Path, name: str) -> Path:
    safe = re.sub(r"[^\w.\- ]+", "_", name).strip() or "wallpaper"
    target = library_dir / safe
    stem, suffix = target.stem, target.suffix
    n = 2
    while target.exists():
        target = library_dir / f"{stem} ({n}){suffix}"
        n += 1
    return target


def import_file(src: Path, library_dir: Path = paths.LIBRARY_DIR) -> Wallpaper:
    """Copy `src` into the library and return its entry.

    Raises ValueError for a file type the plugin cannot show, and OSError when
    the copy fails (disk full, unreadable source).
    """
    src = Path(src)
    kind = kind_for(src)
    if kind is None:
        raise ValueError(f"unsupported file type: {src.suffix or src.name}")
    if not src.is_file():
        raise FileNotFoundError(src)
    library_dir.mkdir(parents=True, exist_ok=True)
    target = _unique_target(library_dir, src.name)
    shutil.copy2(src, target)
    return Wallpaper(f"user:{target.name}", _display_name(target), kind, str(target), ORIGIN_USER)


def remove(wp: Wallpaper, library_dir: Path = paths.LIBRARY_DIR) -> None:
    """Delete a user import. System packages are never touched."""
    if not wp.removable:
        raise PermissionError(f"{wp.id} is not a user wallpaper")
    path = Path(wp.source).resolve()
    if path.parent != library_dir.resolve():
        raise PermissionError(f"{path} is outside the library")
    path.unlink(missing_ok=True)
