"""The app's own settings, in ~/.config/maze-wallpaper/settings.json.

`Behaviour` mirrors the plugin's kcfg keys one-to-one (see
plasma/.../contents/config/main.xml): the app keeps its own copy so the
choices survive switching to another wallpaper plugin and back.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field, fields, replace
from pathlib import Path

from mazewallpaper.core import paths

PAUSE_NEVER, PAUSE_MAXIMIZED, PAUSE_FOCUSED = 0, 1, 2
FILL_STRETCH, FILL_FIT, FILL_CROP = 0, 1, 2
MEDIA_BLURRED, MEDIA_FULL, MEDIA_OLED = 0, 1, 2
PLACE_WIDGET, PLACE_FULLSCREEN = 0, 1
CORNER_TOP_RIGHT, CORNER_TOP_LEFT, CORNER_BOTTOM_RIGHT, CORNER_BOTTOM_LEFT = range(4)
ANIM_OFF, ANIM_LIGHT, ANIM_SMOOTH = 0, 1, 2

# Bumped when a default changes in a way existing users should get too.
#   2: blur 48 → 32 and dim 25 → 10 (dark Maze wallpapers went black);
#      language defaults to English.
SCHEMA = 2

# Kept in lock.json beside settings.json: a program of a version before 1.10
# that still runs after an update (the desktop pet) rewrites settings.json
# without the keys it does not know, and lock_off_before must not be lost.
_LOCK_KEYS = ("lock_live", "lock_awake", "lock_off_before")


@dataclass
class Behaviour:
    FillMode: int = FILL_CROP
    Muted: bool = True
    Volume: int = 50
    PlaybackRate: float = 1.0
    PauseMode: int = PAUSE_MAXIMIZED
    ActiveBlur: bool = True
    BlurRadius: int = 32
    ActiveDim: int = 10
    MediaMode: bool = False
    MediaPlacement: int = PLACE_WIDGET
    MediaCorner: int = CORNER_TOP_RIGHT
    MediaWidgetSize: int = 100
    MediaStyle: int = MEDIA_BLURRED
    MediaShowInfo: bool = True
    MediaLyrics: bool = False
    # Fetch a sharper cover from YouTube's / Spotify's image servers (audit
    # WP1). Off by default: it asks Google or Spotify for the track by id,
    # directly from this machine — for a video watched through Tor Browser,
    # that is exactly what Tor kept from them.
    MediaHiresCovers: bool = False
    MediaOnlyPlaying: bool = False
    # ── power ── (see PROFILES below)
    PauseOnBlur: bool = True        # freeze the live wallpaper behind active blur
    MediaAnimations: int = ANIM_LIGHT
    PauseOnBattery: bool = False    # laptops: play only while plugged in
    BatteryThreshold: int = 20      # laptops: pause on battery below this %, 0 = never
    FollowPowerProfile: bool = False  # pause while the system is in power-saver
    # ── wallpaper packs ──
    SlideInterval: int = 600        # seconds each image of a slideshow stays up


# Power profiles are presets over the power keys above, not a setting of their
# own: the profile shown is whichever preset the keys match, and any other mix
# is "custom". So a hand-edited config, or one changed from Plasma's own dialog,
# can never disagree with what the app shows.
PROFILE_PERFORMANCE, PROFILE_BALANCED, PROFILE_SAVER, PROFILE_CUSTOM = (
    "performance", "balanced", "saver", "custom")
PROFILES: dict[str, dict] = {
    # Always moving, as smooth as the screen allows.
    PROFILE_PERFORMANCE: dict(PauseMode=PAUSE_NEVER, PauseOnBlur=False, MediaAnimations=ANIM_SMOOTH,
                              PauseOnBattery=False, BatteryThreshold=0, FollowPowerProfile=False),
    # Moves while you can see it; stops behind windows and blur, and when a
    # laptop runs low.
    PROFILE_BALANCED: dict(PauseMode=PAUSE_MAXIMIZED, PauseOnBlur=True, MediaAnimations=ANIM_LIGHT,
                           PauseOnBattery=False, BatteryThreshold=20, FollowPowerProfile=False),
    # Moves only on an idle desktop, on mains power, outside power-saver.
    PROFILE_SAVER: dict(PauseMode=PAUSE_FOCUSED, PauseOnBlur=True, MediaAnimations=ANIM_OFF,
                        PauseOnBattery=True, BatteryThreshold=20, FollowPowerProfile=True),
}


def profile_of(b: "Behaviour") -> str:
    for name, keys in PROFILES.items():
        if all(getattr(b, k) == v for k, v in keys.items()):
            return name
    return PROFILE_CUSTOM


# The desktop pet (mazewallpaper/pet). Not part of Behaviour: the pet is its own
# process and reads this file, so Plasma never needs to know about it.
PET_CHARACTERS = ("penguin", "robot", "mino", "minotaur", "shade", "echo")
PET_SIZES = (2, 3, 4, 5)            # screen pixels per pixel of the drawing
PET_CALM, PET_NORMAL, PET_PLAYFUL = 0, 1, 2


@dataclass
class PetSettings:
    enabled: bool = False
    character: str = PET_CHARACTERS[0]
    size: int = 2
    above: bool = False             # walk over windows; False: windows cover it
    activity: int = PET_NORMAL
    shake: bool = True              # windows tremble when the Minotaur hits them
    screen: str = ""                # output name; "" is the primary screen

    def __post_init__(self):
        if self.character not in PET_CHARACTERS:
            self.character = PET_CHARACTERS[0]
        if self.size not in PET_SIZES:
            self.size = 2
        if self.activity not in (PET_CALM, PET_NORMAL, PET_PLAYFUL):
            self.activity = PET_NORMAL


@dataclass
class Settings:
    current_id: str = ""
    lock_screen: bool = False
    lock_live: bool = False         # videos move on the lock screen
    lock_awake: bool = False        # no sleep, screen on, while locked and plugged in
    lock_off_before: str = ""       # Plasma's screen-off time before lock_awake
    language: str = "en"
    theme: str = "dark"
    schema: int = SCHEMA
    behaviour: Behaviour = field(default_factory=Behaviour)
    pet: PetSettings = field(default_factory=PetSettings)
    # set by from_dict when an older file was upgraded; not saved
    migrated: bool = field(default=False, compare=False, repr=False)

    @classmethod
    def from_dict(cls, data: dict) -> "Settings":
        """Unknown keys are dropped and missing ones defaulted, so an old or
        hand-edited file never stops the app from starting."""
        known = {f.name for f in fields(cls)} - {"behaviour", "pet", "migrated", "schema"}
        s = cls(**{k: v for k, v in data.items() if k in known})
        b = data.get("behaviour") or {}
        bknown = {f.name: f.type for f in fields(Behaviour)}
        defaults = Behaviour()
        for k, v in b.items():
            if k in bknown and type(v) is type(getattr(defaults, k)):
                setattr(s.behaviour, k, v)
            elif k == "PlaybackRate" and isinstance(v, int):
                s.behaviour.PlaybackRate = float(v)
        p, pdefaults = data.get("pet"), PetSettings()
        if isinstance(p, dict):
            s.pet = PetSettings(**{f.name: p[f.name] for f in fields(PetSettings)
                                   if type(p.get(f.name)) is type(getattr(pdefaults, f.name))})
        if data.get("schema", 1) < 2:
            s.behaviour.BlurRadius = defaults.BlurRadius
            s.behaviour.ActiveDim = defaults.ActiveDim
            s.language = "en"
        s.migrated = data.get("schema", 1) < SCHEMA
        s.schema = SCHEMA
        return s


def _lock_file() -> Path:
    return paths.SETTINGS_FILE.with_name("lock.json")


def load() -> Settings:
    try:
        s = Settings.from_dict(json.loads(paths.SETTINGS_FILE.read_text(encoding="utf-8")))
    except (OSError, ValueError, TypeError):
        s = Settings()
    try:
        lock = json.loads(_lock_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return s
    if isinstance(lock, dict):
        for k in _LOCK_KEYS:
            if type(lock.get(k)) is type(getattr(s, k)):
                setattr(s, k, lock[k])
    return s


def _write(path: Path, data: dict) -> None:
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    tmp.replace(path)


def save(s: Settings) -> None:
    paths.SETTINGS_FILE.parent.mkdir(parents=True, exist_ok=True)
    data = asdict(s)
    data.pop("migrated", None)
    # settings.json last: the background helper watches its time only.
    _write(_lock_file(), {k: data.pop(k) for k in _LOCK_KEYS})
    _write(paths.SETTINGS_FILE, data)


def update_pet(**changes) -> Settings:
    """Change only the pet's part of the file, keeping everything else as it
    is on disk. For the pet's own process and the command line."""
    s = load()
    s.pet = replace(s.pet, **changes)
    save(s)
    return s
