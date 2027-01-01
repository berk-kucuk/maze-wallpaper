<div align="center">

<img src="assets/maze-wallpaper.svg" alt="Maze Wallpaper" width="128"/>

# MAZE WALLPAPER

**Live wallpapers and media mode for the Maze Linux desktop**

*Static & live wallpapers · Your own videos · Now playing on the desktop · Synced lyrics · Active blur*

*Developed for [Maze Linux](https://github.com/berk-kucuk/MazeLinux)*

---

[![Python](https://img.shields.io/badge/Python-3.11%2B-blue?style=flat-square&logo=python)](https://python.org)
[![PyQt6](https://img.shields.io/badge/app-PyQt6-green?style=flat-square)](https://pypi.org/project/PyQt6/)
[![Plasma](https://img.shields.io/badge/plugin-KDE%20Plasma%206-1d99f3?style=flat-square&logo=kde)](https://kde.org/plasma-desktop)
[![Platform](https://img.shields.io/badge/Platform-Linux-orange?style=flat-square&logo=linux)](https://kernel.org)
[![License](https://img.shields.io/badge/License-GPL3-lightgrey?style=flat-square)](LICENSE)

</div>

---

![Maze Wallpaper](screenshots/gallery.png)

---

## What is Maze Wallpaper?

Maze Wallpaper is the Maze Linux desktop's wallpaper. It has two parts:

- **A Plasma wallpaper plugin** (`com.mazelinux.wallpaper`) that draws the desktop. It shows still images, GIFs and looping videos, blurs the desktop when a window has focus, and shows what you are listening to.
- **An app** where you choose a wallpaper, add your own videos and images, and set up media mode.

It ships as the default on Maze Linux: `maze-branding` depends on it, and new users start on it.

<table>
<tr>
<td width="50%"><img src="screenshots/desktop-widget.png" alt="Corner widget with lyrics"/></td>
<td width="50%"><img src="screenshots/desktop-fullscreen.png" alt="Full-screen cover with scrolling lyrics"/></td>
</tr>
<tr>
<td align="center"><sub><b>Corner widget</b>: your wallpaper stays and a card shows what is playing</sub></td>
<td align="center"><sub><b>Full screen</b>: the cover becomes the wallpaper and the lyrics scroll beside it</sub></td>
</tr>
</table>

---

## Features

### Wallpapers
- **Every Maze Linux wallpaper**, both still and animated, read from `maze-branding`. KDE's stock wallpapers are left out of the list.
- **Your own wallpapers:** MP4, WebM, MKV, MOV, GIF, PNG, JPEG, WebP and more. Add them with **+ Add your own**, by dropping files onto the window, or with `maze-wallpaper file.mp4` (Dolphin's *Open with* works too).
- **Your originals are never touched.** Imports are copied into `~/.local/share/maze-wallpaper/library`. Anything you install through Plasma's *Get New Wallpapers* is listed as well.
- **Wallpaper packs:** a set of wallpapers shown in turn, cross-fading every few minutes (1 min to 1 hour, under *Settings → Wallpaper packs*). A pack is an ordinary KPackage wallpaper with two or more images in `contents/slides/`, shown in name order; keep `contents/images/` too, so Plasma's own image plugin and the lock screen still have a picture.
- **Live preview:** the panel beside the grid plays the actual video or GIF, not a thumbnail.
- **Awareness wallpapers:** the optional `maze-wallpaper-awareness` package adds wallpapers for causes. They have a coloured frame, and hovering over one or selecting it explains what it stands for.
- Filters for *Static*, *Live* and *My wallpapers*, plus search.

### Media mode
Whatever is playing in Spotify, YouTube, a browser or any other MPRIS player shows up on the desktop.

| Placement | What you get |
|---|---|
| **Corner widget** | A frosted-glass card in the corner of your choice, over your wallpaper. It shows the cover, the track, the artist, bars that move while music plays, and a progress line. The size is adjustable. |
| **Full screen** | The cover replaces the wallpaper while music plays. There are three styles: blurred backdrop, full-bleed cover, or cover on black (OLED). |

- **High-resolution covers.** Browsers pass a small copy of the artwork; YouTube comes through at 336×188. A small helper fetches the full 1280×720 thumbnail from the video id, and Spotify covers at up to 2000×2000.
- **Follows what is actually playing.** A playing player always wins over a paused one, even when the paused one's window has focus.
- **Gets out of the way.** When playback stops the wallpaper comes back. You can also hide it as soon as playback pauses.

### Lyrics (opt-in)
- Time-synced lyrics from [LRCLIB](https://lrclib.net), an open lyrics database.
- **Full screen:** the cover moves to the left and the lyrics scroll beside it. The current line is lit; the rest fade with distance.
- **Corner widget:** the line being sung and the next one appear under the card.
- **Video titles are cleaned up.** "Artist - Song (Official Video) [4K]" becomes "Song" by "Artist" for the lookup. If only unsynced lyrics exist, they advance with the song's progress.
- **Holds up to fast skipping.** Only the song that stays gets looked up, requests for songs you skipped past are cancelled, every screen shares one lookup, and a failed request (LRCLIB sometimes answers 503 under load) is retried after 2, 5 and 15 s instead of being remembered as "no lyrics".

### Active blur
- **Blur on focus:** while a window has focus, the desktop blurs, and so does the media card.
- **Dim without losing the picture:** dimming is a black veil rather than a brightness shift, so Maze's mostly-black wallpapers stay visible instead of collapsing to black.
- **Live preview:** blur and dim strength are set with a preview of your own wallpaper.

### Performance
- **Pauses when hidden:** live wallpapers pause behind maximized or fullscreen windows, or whenever any window has focus (you choose). A paused wallpaper uses no CPU or GPU.
- **Per screen:** each screen pauses on its own. A fullscreen video on one monitor does not stop the wallpaper on the other.
- **Nothing hidden keeps running:** the full-screen cover pauses the wallpaper under it.
- **Pauses behind active blur:** once the blur has covered the desktop, a still frame looks the same as a moving one, so the video stops until the blur lifts.

### Power
- **Profiles:** *High performance* (always moving, smoothest), *Balanced* (the default: stops whenever you cannot really see it) and *Power saver* (moves only on an idle desktop, on mains power). Change any single option and the profile shows as *Custom*.
- **Laptops:** play live wallpapers only while plugged in, or pause on battery below a charge you choose (20% by default).
- **System power profile:** optionally pause while Plasma is in its power-saver profile.
- **Media widget motion:** *Smooth* eases its bars every frame, which keeps the desktop redrawing at the screen's refresh rate while music plays; *Light* steps them a few times a second for a fraction of the cost; *Still* does not move them at all.

### Desktop pet (opt-in)
A small pixel creature that lives on your desktop. Switch it on in the *Pet* tab.
- **Six to choose from:** *Paytak*, a penguin chick, for Linux; *Bip*, a small robot with a screen for a face; *Mino*, the Minotaur as a calf, with Ariadne's ball of yarn; the *Minotaur* himself; *Shade*, a hooded spirit of going unseen; and *Echo*, the labyrinth's old keeper. Each one's story is told in the app.
- **Three are playful and three are serious.** Paytak, Bip and Mino are the playful ones, and the next two points are about them. The Minotaur, Shade and Echo never dance, play or chase a ball. They patrol, and each has eight kinds of work of its own. The Minotaur hones his axe, stands guard with it, builds walls, lowers a gate, forges, lifts weights, lights a torch and filters packets like a firewall. Shade sends messages from relay to relay, writes in cipher, wipes away its footprints, blinds a camera, shreds files, steps through a portal, burns a note after reading and hides among decoys. Echo reads in an old book, seals chests, lets its runes circle, watches a neural network think, scans files, copies a backup block by block, writes the chronicle and minds the hourglass. When pacman gets to work the Minotaur checks packets and Echo scans files. They react to the cursor: the Minotaur dares it, Shade creeps up on it and freezes whenever it moves, and Echo comes to study it. From the menu you can have them stand guard on a spot, or take their trial: dodge the Minotaur's charges, click Shade before it is gone, or repeat the order of Echo's stones. They also have a temper. Clicking, stroking, throwing or shaking them off a window uses up their patience: first a look with red eyes, then an outburst. The Minotaur charges at the cursor, Shade appears right beside it, and Echo throws embers and turns its back. They stay cross for a while, or until they are fed.
- **You can play with it:** click it, stroke it, pick it up and throw it, throw its ball. Right-click for the menu: food, a dance, something to watch, and two games: tag with your cursor, and hide and seek, in which the pet runs off, climbs and slips behind a window, below the edge of the screen or under a box. Find it within 75 seconds. Records are kept.
- **It keeps itself busy.** It works on a laptop, watches a terminal, opens packages, explains its bug to a rubber duck, chats with a small robot, catches bugs, locks its keys in a safe, repairs a computer, finds the way through a labyrinth, reads, drinks coffee, plays the guitar and throws paper planes. While pacman installs something it unpacks the parcel along with it, and when a laptop's battery runs low it gets tired too. These come in random order with quiet spells in between, and none repeats before the rest have been. The rest of the time it wanders, naps, sits about, plays with its ball, and dances a little when music plays. All six have three temperaments, from calm to playful, and all but Echo mostly sleep when you leave the computer.
- **Your choice where it lives:** *only on the desktop*, where windows cover it, or *on top of windows*, where it climbs onto them and walks along their edges. It hides during fullscreen films and games.
- **It plays with your windows** when it lives on top of them: it sits on their edges, hides behind them and peeks out, knocks on new ones, holds on while you drag one and falls off if you shake it. Mino lets its yarn down over the edge and the Minotaur bumps into them. It never closes, minimizes or moves a window; a bumped one trembles for a fifth of a second and returns to its exact place, never the one you are using, and this can be switched off.
- **Shade and Echo notice what the system is doing.** Shade leaves no dust, only a shadow that fades at once, and vanishes to another corner when clicked. It pulls down its hood and turns half transparent in a Maze Ghost session, while Entropy Shield is connected through Tor or I2P, and while Tor Browser is open. Echo never dozes off by itself: it keeps watch and follows the cursor. Its eyes burn brighter while a local model (Ollama, which Maze AI uses) is answering or the processor is above 80 %, and it takes cover when Maze Guard records an incident.
- **Runs apart from the desktop,** in its own process. If it fails, Plasma does not notice; while it is off, nothing runs.

### Interface
- Frameless window in the shared Maze visual language, OLED dark and light.
- English and Turkish, switched live from the title bar.
- One click from any wallpaper to *Show what's playing in the corner*.
- **Lock screen** has its own tab:
  - its design, one of Maze's four (*Side panel*, *Corner*, *Focus*, *Card*) or Plasma's, with a preview of each (needs `maze-branding`; changing between Plasma's and Maze's takes effect at the next login),
  - its wallpaper: the same as the desktop, or one of its own. Videos play if you want them to, always without sound; otherwise their first frame is shown,
  - when the clock shows, and whether music controls do,
  - keeping the screen on and the computer awake while it is locked. This works only while plugged in, and closing the lid or pressing a sleep button still puts it to sleep.

  The clock, music and wallpaper choices are Plasma's own settings, so *System Settings → Screen Locking* shows them too.
- **Login screen** has one as well: the same four designs for SDDM, chosen apart from the lock screen. It is shared by everyone on the computer, so changing it asks for an administrator's password.

<table>
<tr>
<td width="50%"><img src="screenshots/media.png" alt="Media tab"/></td>
<td width="50%"><img src="screenshots/settings.png" alt="Settings tab"/></td>
</tr>
<tr>
<td align="center"><sub>Media: previews drawn with your wallpaper and the cover that is playing</sub></td>
<td align="center"><sub>Settings: active blur with a live preview</sub></td>
</tr>
</table>

---

## Requirements

- **Desktop:** KDE Plasma 6
- **Python:** 3.11+ with PyQt6 (on Maze Linux, from `maze-python`)
- **Required:** `qt6-multimedia`, `qt6-declarative`, `plasma-workspace`, `kconfig`, `layer-shell-qt` (the desktop pet)
- **Optional:** `ffmpeg` (video thumbnails and lock-screen stills), `qt6-multimedia-ffmpeg` (H.264, HEVC, VP9 and AV1 playback)

---

## Installation

### From the Maze repository

**On Maze Linux** it is already installed; `maze-branding` pulls it in. To install it separately:

```bash
sudo pacman -S maze-wallpaper
```

**On Arch Linux and Arch-based distributions**, add the repository once:

1. Import and trust the Maze signing key:

   ```bash
   curl -O https://repo.mazelinux.com.tr/packages/mazelinux.gpg
   gpg --show-keys --with-fingerprint mazelinux.gpg
   sudo pacman-key --add mazelinux.gpg
   sudo pacman-key --lsign-key 7C4D515A6B930CB04794CEF6147C8159B3E2EE5F
   ```

   The fingerprint `gpg` prints must be `7C4D 515A 6B93 0CB0 4794  CEF6 147C 8159 B3E2 EE5F`.

2. Add the repository to the end of `/etc/pacman.conf`:

   ```ini
   [mazelinux]
   SigLevel = Required DatabaseOptional
   Server = https://repo.mazelinux.com.tr/packages
   Server = https://repo2.mazelinux.com.tr/packages
   ```

3. Sync and install:

   ```bash
   sudo pacman -Syu maze-wallpaper
   ```

Remove it with `sudo pacman -Rns maze-wallpaper`.

### Build from source

```bash
sudo pacman -S --needed base-devel git
git clone https://github.com/berk-kucuk/maze-wallpaper.git
cd maze-wallpaper
./build-pkg.sh
sudo pacman -U dist-pkg/maze-wallpaper-*-any.pkg.tar.zst
```

The script runs the test suite and `qmllint`, builds the package into `./dist-pkg/`, and stops. It never installs anything and never asks for a password.

`maze-python` (the shared Python runtime) comes from the Maze repository, so add the repository first (steps 1–2 above).

### After installing

Plasma keeps a loaded wallpaper plugin in memory, so restart the shell once after an install or upgrade:

```bash
systemctl --user restart plasma-plasmashell
```

### Running from a source checkout

```bash
./install-plugin.sh      # link the plugin into ~/.local/share/plasma/wallpapers
python3 main.py
```

The link takes precedence over an installed package. Remove it with `./install-plugin.sh --remove` before installing the package.

---

## Architecture

```
┌───────────────────────────────────────────┐   ┌──────────────────────────────┐
│  App  (PyQt6, your user)                  │   │  Media helper (background)   │
│  library · import · previews · settings   │   │  MPRIS ──► high-res covers   │
└──────────────┬────────────────────────────┘   └──────────────┬───────────────┘
               │ org.kde.PlasmaShell.evaluateScript            │ ~/.cache/maze-wallpaper/hires/
               ▼                                               ▼
┌──────────────────────────────────────────────────────────────────────────────┐
│  Plasma wallpaper plugin  com.mazelinux.wallpaper  (QML, inside plasmashell) │
│                                                                              │
│   image / GIF / video ──┐                                                    │
│   corner widget ────────┼──► one blur layer ──► dim veil ──► the desktop     │
│   full-screen cover ────┘          ▲                                         │
│        ▲            ▲              │ TasksModel (this screen's windows)      │
│        │            └── lyrics ◄── lrclib.net (opt-in)                       │
│        └── Plasma's MPRIS model (Spotify, browsers, mpv…)                    │
└──────────────────────────────────────────────────────────────────────────────┘
```

- **The app writes settings and nothing else.** It configures the plugin through Plasma scripting, the same interface `maze-apply-wallpaper` uses. Every desktop it changes is marked with `[MazeLinux] WallpaperApplied=1`, so the login script never resets your choice.
- **The plugin reads MPRIS through Plasma's own model**, the one the media player widget uses, so Spotify needs no setup. It picks the player itself instead of following Plasma's choice, which tracks the focused window.
- **The helper exists because the plugin cannot see page addresses.** Plasma's QML MPRIS model does not expose `xesam:url`. The helper fetches the better image into a cache directory, under a name both sides compute: `md5(artUrl + "\n" + title)`.
- **The pet is a separate process** (`mazewallpaper/pet`). `brain.py` and the parts it is made of (`windows.py`, `hide.py`, `hobbies.py`, `cloaked.py`, `stern.py`, `trials.py`) decide what it does and know nothing about Qt; `signals.py` reads the state of the system for Shade and Echo; `app.py` shows it in one see-through layer-shell window that lets every click through except those on the pet. A small KWin script tells it where the cursor and the windows are, which no Wayland program can see by itself. The sprites are drawn by `tools/make_pets.py`.
- **The lock screen never gets the desktop's plugin.** Plasma's greeter crashes when a wallpaper's main file cannot be loaded, and what you are listening to has no business there. Pictures go through Plasma's stock Image plugin. Videos go through `com.mazelinux.wallpaper.lock`, whose main file only shows the video's first frame; the player is loaded apart from it, so if it fails the still stays. It stops playing while the screen is off.
- **Keeping the screen on is a setting, not a request.** PowerDevil ignores requests to keep the screen on once it is locked, so the app changes *turn off screen when locked* for AC power and puts the old value back when you switch it off. Sleep is held back by the background helper, only while locked.

---

## Privacy

Maze Wallpaper makes no network requests unless you turn on a feature that needs one.

| When | Request | Sends |
|---|---|---|
| Media mode is on and a YouTube video plays | `i.ytimg.com` | The video id, to fetch its thumbnail. Firefox has already loaded the same image. |
| Media mode is on and Spotify plays | `i.scdn.co` | The cover id Spotify itself published |
| **Lyrics** is on (off by default) | `lrclib.net` | The artist, title, album and length of what is playing |

There is no account, no analytics, and no telemetry. Media mode reads what is playing locally over D-Bus.

While the desktop pet is on, a KWin script tells it the cursor's position and the position and size of windows. Window titles and contents are never sent, and nothing leaves the computer or is stored.

Two of the pets look at a little more, and only while they are the one chosen. Shade reads Entropy Shield's state file (connected or not, and through what) and checks whether you run a `tor` process of your own. Echo reads the processor's load, how much of it Ollama uses, and the level of new entries in Maze Guard's incident journal, not who or what they are about. This too stays in memory and goes nowhere.

---

## Configuration

The app's own settings are in `~/.config/maze-wallpaper/settings.json`. The plugin's keys live in Plasma's desktop config, where the app writes them. They can also be edited from *Configure Desktop and Wallpaper*. The pet's game records are in `~/.local/share/maze-wallpaper/pet.json`.

| Key | Description |
|---|---|
| `Kind` / `Source` | `image` \| `animated` \| `video`, and the file to show |
| `FillMode` | `0` stretch, `1` fit, `2` crop |
| `PauseMode` | `0` never, `1` behind maximized/fullscreen windows, `2` whenever a window has focus |
| `Muted` / `Volume` / `PlaybackRate` | Video sound and speed |
| `ActiveBlur` / `BlurRadius` / `ActiveDim` | Blur on focus, its strength (8–64 px) and the dim veil (%) |
| `MediaMode` | Show what is playing |
| `MediaPlacement` | `0` corner widget, `1` full screen |
| `MediaCorner` / `MediaWidgetSize` | Widget corner (`0` top right, `1` top left, `2` bottom right, `3` bottom left) and size (%) |
| `MediaStyle` | Full screen: `0` blurred backdrop, `1` full-bleed cover, `2` cover on black |
| `MediaShowInfo` / `MediaOnlyPlaying` | Track text under the cover; hide while paused |
| `MediaLyrics` | Lyrics from lrclib.net |

From the command line:

```bash
maze-wallpaper --list                                          # every wallpaper and its id
maze-wallpaper --apply system:/usr/share/wallpapers/Maze-Path  # set one
maze-wallpaper --media on                                      # media mode on/off
maze-wallpaper --pet on                                        # call the desktop pet, or send it away
```

---

## Debugging

The plugin writes one line to the journal whenever what media mode shows changes. The line includes the player and its state, the placement, which layer is on screen, and the lyrics:

```bash
journalctl --user -o cat | grep maze-wallpaper:
```

```
maze-wallpaper: player=Spotify status=2 art=…b273e395… mode=true placement=0 fullscreen=false/false widget=true/true lyrics=59s
```

---

## Testing

```bash
python3 tests/test_core.py
python3 tests/test_pet.py
```

The tests need neither Plasma nor D-Bus. Most cover the places where the app and the plugin must agree:

- every setting must exist in the plugin's `main.xml` and `config.qml`;
- the cache key for high-resolution covers must match the plugin's formula;
- the desktop pet, in `tests/test_pet.py`: it never stands still for long, never leaves the screen, follows its windows, comes round to every hobby, the serious ones never dance and do lose their temper, it can always be found when it hides, and Shade and Echo react to what they should and nothing else;
- the system wallpaper filter must list only Maze's own packages.

The rest check settings migration, YouTube id parsing, imports that must never leave the library folder, and the two translation tables staying in step. `./build-pkg.sh` also runs `qmllint` on the plugin and the pet.

---

## License

Copyright © 2026 Berk Küçük

GPL3. See [LICENSE](LICENSE).

---

<div align="center">
<sub>Part of the Maze suite · Built for KDE Plasma 6 · Tested on Arch Linux</sub>
</div>
