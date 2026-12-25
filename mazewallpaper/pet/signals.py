"""What Shade and Echo notice about the system: whether the session is
anonymous, whether the machine is thinking hard, and whether Maze Guard has
raised an alert. Everything is read from files this user may read anyway;
nothing is kept and nothing leaves the computer.
"""
from __future__ import annotations

import json
import os
import pwd
import time
from pathlib import Path

PROC = Path("/proc")
MODEL_NAMES = ("ollama", "llama-server")    # what runs Maze AI's local models
MODEL_CORES = 0.25          # a loaded model that waits uses next to nothing
BUSY = 0.8                  # of the whole processor
RESCAN = 10.0               # seconds between two looks for new processes
STALE = 10.0                # an alert from before the last look is no news


class Processes:
    """The running programs with one of these names. Going through all of
    /proc takes a moment, so it is not done every time."""

    def __init__(self, names: tuple[str, ...], own: bool = False, proc: Path = PROC):
        self.names, self.own, self.proc = names, own, proc
        self._pids: list[str] = []
        self._at: float | None = None

    def pids(self) -> list[str]:
        now = time.monotonic()
        if self._at is None or now - self._at >= RESCAN:
            self._at = now
            self._pids = [d for d in os.listdir(self.proc) if d.isdigit()]
        self._pids = [p for p in self._pids if self._is_one(p)]
        return self._pids

    def _is_one(self, pid: str) -> bool:
        d = self.proc / pid
        try:
            return (d / "comm").read_text().strip() in self.names and (not self.own or d.stat().st_uid == os.getuid())
        except (OSError, ValueError):
            return False


class Privacy:
    """Is this an anonymous session: a Maze Ghost login, Entropy Shield
    connected through Tor or I2P, or a Tor Browser (which runs a Tor of its
    own, as the user)? The system's Tor service alone says nothing."""

    def __init__(self, runtime: Path | None = None, proc: Path = PROC):
        self.state = (runtime or Path(os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}")) \
            / "entropy-shield" / "state.json"
        self._tor = Processes(("tor",), own=True, proc=proc)
        try:
            self.ghost = pwd.getpwuid(os.getuid()).pw_name == "ghost"
        except KeyError:
            self.ghost = False

    def on(self) -> bool:
        return self.ghost or self._shield() or bool(self._tor.pids())

    def _shield(self) -> bool:
        try:
            d = json.loads(self.state.read_text(encoding="utf-8"))
            if d["state"] != "connected":
                return False
            os.kill(int(d["pid"]), 0)       # left over from a crash otherwise
            # "Tor · DNSCrypt"; with a VPN it is a place, and Toronto is one.
            return bool({"Tor", "I2P"} & {s.strip() for s in str(d["where"]).split("·")})
        except (OSError, ValueError, KeyError, TypeError):
            return False


class Effort:
    """Is a local model answering, or the processor nearly full?"""

    def __init__(self, proc: Path = PROC):
        self.proc = proc
        self._models = Processes(MODEL_NAMES, proc=proc)
        self._last: tuple[float, dict[str, int], int, int] | None = None

    def _ticks(self, pid: str) -> int:
        # After the name in brackets, which may itself hold spaces.
        f = (self.proc / pid / "stat").read_text().rpartition(")")[2].split()
        return int(f[11]) + int(f[12])

    def on(self) -> bool:
        used = {}
        for pid in self._models.pids():
            try:
                used[pid] = self._ticks(pid)
            except (OSError, ValueError, IndexError):
                pass
        try:
            cpu = [int(v) for v in (self.proc / "stat").read_text().split("\n", 1)[0].split()[1:9]]
        except (OSError, ValueError):
            return False
        now, total, idle = time.monotonic(), sum(cpu), cpu[3] + cpu[4]
        last, self._last = self._last, (now, used, total, idle)
        if last is None or total <= last[2] or now <= last[0]:
            return False
        model = sum(v - last[1][p] for p, v in used.items() if p in last[1])
        return model / os.sysconf("SC_CLK_TCK") / (now - last[0]) >= MODEL_CORES \
            or 1 - (idle - last[3]) / (total - last[2]) >= BUSY


class GuardAlerts:
    """Maze Guard adds a line to its journal for every incident. Only the
    level is looked at, never who or what it was."""

    def __init__(self, journal: Path | None = None):
        self.journal = journal or Path(os.environ.get("MAZE_DATA_DIR") or Path.home() / ".local/share/maze-guard") / "incidents.log"
        self._size: int | None = None
        self._at = 0.0

    def new(self) -> bool:
        now = time.monotonic()
        fresh, self._at = now - self._at < STALE, now
        try:
            size = self.journal.stat().st_size
        except OSError:
            size = 0
        old, self._size = self._size, size
        if old is None or not fresh or size == old:
            return False
        try:
            with open(self.journal, "rb") as f:
                f.seek(old if size > old else 0)        # shorter: a new file was begun
                lines = f.read(1 << 18).splitlines()
        except OSError:
            return False
        for line in lines:
            try:
                if json.loads(line).get("level") in ("suspicious", "dangerous"):
                    return True
            except (ValueError, AttributeError):
                pass
        return False
