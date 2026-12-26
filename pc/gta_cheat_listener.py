#!/usr/bin/env python3
"""
GTA Cheat Pad - PC listener (Windows).

Receives cheat words from the Android app and types them into the
focused window (GTA V story mode) using the Windows SendInput API via
ctypes. Standard library only - no pip installs needed.

Three connection modes:
- USB (default, safest): binds 127.0.0.1 only; the app reaches it
  through an ADB reverse tunnel (adb reverse tcp:8080 tcp:8080,
  device -> PC). Nothing on the network can reach the listener.
- Bluetooth (--bluetooth, v2.6, best-effort): RFCOMM/SPP server
  (standard SPP UUID 00001101-0000-1000-8000-00805F9B34FB,
  channel 1) for an already-paired phone/tablet. No PIN (pairing
  is the trust step); locks to the first device address that sends
  a valid PING/cheat. Pair PC <-> phone first in Windows Bluetooth
  settings, then choose Bluetooth mode in the app and select this
  PC. Untested on real Windows Bluetooth - see README limitations
  (Python stdlib cannot register an SDP service record).
- WiFi (--wifi): binds 0.0.0.0 so the app can connect directly over
  your home WiFi to this PC's LAN IP address - no USB cable or adb
  needed. Use ONLY on a trusted home WiFi network. WiFi mode has a
  one-connection restriction (see below), and only the allowlisted
  cheat words below are ever typed - everything else is ignored.

One-connection restriction (WiFi / network mode only):
- By default the listener locks to the first device IP that sends a
  valid PING or cheat word. Later connections from any other IP are
  rejected with "ERR locked to another device". Reconnects from the
  locked IP are always allowed (the app opens a new socket per tap).
  Unknown words and bad-PIN attempts do NOT lock the listener.
- --allow-ip <ip>: pre-lock to that one device IP from the start
  (overrides first-device learning).
- Random pairing PIN (WiFi default): every WiFi-mode start generates
  a fresh random 6-digit PIN (secrets module) and shows it in a big
  boxed banner on the PC. Every line must be "PIN <code> <WORD>"
  (also "PIN <code> PING") with that PIN entered in the app. A wrong
  or missing PIN is rejected with "ERR bad PIN" and does not lock.
  After 5 wrong-PIN attempts from one IP (before locking), that IP
  is blocked for the rest of the session. Restarting the listener
  generates a NEW random PIN and clears the lock/block list.
- --pin <code>: use this fixed PIN instead of a random one.
- --no-pin: disable the PIN in WiFi mode (warning shown; not
  recommended). Plain words are then accepted; a PIN prefix sent by
  the app anyway is accepted and ignored (logged as a note).
- To change the locked device, restart the listener (Ctrl+C, then
  run it again) and connect from the new device first, or restart
  with a different --allow-ip.
- Auto-reconnect (v2.0): reconnects from the locked IP with the
  correct PIN are always accepted (the app opens a new socket per
  tap / after a WiFi drop) and logged as "[reconnect] ...". No
  listener restart is needed unless the device IP or PIN changed.

Combo buttons (v2.0):
- One line can request several cheats in order:
  "COMBO:TOOLUP,TURTLE,PAINKILLER" (WiFi: "PIN <code> COMBO:..."
  with the usual PIN prefix). Max 10 words, comma-separated, no
  spaces needed. Every word is allowlist-validated BEFORE any
  typing: if any word is unknown/empty, nothing is typed and the
  reply is "ERR COMBO invalid: <word>". On success each cheat is
  typed as its own full console sequence, in order, with an
  800 ms gap after the previous sequence ends (--combo-delay-ms)
  so GTA V registers each one; the reply, sent after the last
  cheat, is "OK COMBO <n> <WORD1,WORD2,...>".
- Plain sequential lines also work: several newline-terminated
  lines on one connection are processed in order with one reply
  per line, and rapid sequential connections queue in order. The
  same 800 ms minimum gap is enforced between any two cheat
  sequences, however they arrive.
- USB/localhost mode applies neither the IP lock nor the PIN (it is
  reachable only through the ADB tunnel), but PIN-prefixed lines are
  still accepted there. The IP lock is a one-device restriction, not
  strong authentication - keep using trusted home WiFi, and set a
  PIN if other people use that network.

Usage:
    python gta_cheat_listener.py [--port 8080] [--dry-run] [--no-console]
        [--console-key-mode scancode|vk|both] [--console-delay-ms 0]
        [--no-wake] [--wake-delay-ms 200]
    python gta_cheat_listener.py --wifi [--port 8080]
        [--allow-ip 192.168.1.50] [--pin 123456 | --no-pin] [--no-qr]
        (default WiFi: random 6-digit pairing PIN shown on PC, plus
        a scannable QR code containing IP + port + PIN)
    python gta_cheat_listener.py --host 127.0.0.1 [--port 8080]
    python gta_cheat_listener.py --bluetooth [--no-auto-update]
    python gta_cheat_listener.py --selftest

--wifi:     bind 0.0.0.0 (all network interfaces) for WiFi mode and
            print this PC's LAN IP address(es) to enter in the app.
--host:     bind a specific address instead (default 127.0.0.1 for
            USB safety). If both --wifi and --host are given, the
            explicit --host address is bound, with WiFi-mode banner
            and security warning still shown.
--allow-ip: WiFi mode only: accept only this device IP (pre-locked).
--pin:      WiFi mode only: require this fixed PIN instead of the
            default random 6-digit pairing PIN.
--no-pin:   WiFi mode only: no PIN required (not recommended).
--no-qr:    WiFi mode only: do not show the pairing QR code at
            startup. By default the listener prints a QR code
            (pure-Python stdlib encoder in this file, byte mode,
            error correction M) encoding
            gtacheatpad://pair?ip=<PC LAN IP>&port=<port>&pin=<PIN>
            (the &pin= part is omitted with --no-pin) so the app
            can scan it instead of typing IP/PIN. The payload text
            is always printed under the QR as a fallback.
--combo-delay-ms: minimum gap in ms between the end of one cheat
            console sequence and the start of the next (default
            800). Applies inside COMBO lines and between rapid
            sequential cheat requests.

By default each cheat is sent as the full GTA V PC console sequence:
Left Ctrl wake key, grave/tilde key (~) to open the cheat console,
the cheat word, then Enter to activate it. While a controller is the
active input, GTA V ignores the first synthetic keyboard event, so
the console did not open on a single tap - but a second press (any
key, then ~) worked. The harmless Left Ctrl press wakes keyboard
input first; it is fully released before ~ is sent, so no modifier
is held during typing. The grave key is sent as a hardware scan-code
event (scan code 0x29) and held down for 100 ms.

--no-console: type only the cheat word (you open the console / press
            Enter yourself).
--console-key-mode: how the grave/tilde console key is sent:
            scancode (default, scan code 0x29), vk (virtual key
            VK_OEM_3), or both (scan-code event then virtual-key
            event is NOT used - see README; both sends one event
            carrying wVk + wScan). Try vk if scancode does not open
            the console on your keyboard layout.
--console-delay-ms: pause after the console key before typing the
            cheat word (default 0 ms - no pause). Set e.g. 350 if
            the console opens too slowly at low frame rates.
--no-wake:  do not send the Left Ctrl wake key before the console
            key (use if you play keyboard/mouse only and do not
            need it; also disables wake in --no-console mode).
--wake-delay-ms: pause after the wake key before the console key
            (default 200 ms).
--dry-run:  log what would be typed without sending keystrokes
            (also used automatically on non-Windows for testing).

Status + console commands (v2.4):
- A status file, cheatpad-status.txt next to this script, is
  updated on start, device lock, connect, disconnect, each cheat
  and stop: mode, bind address, PC LAN IP(s), port, whether a PIN
  is required (the PIN value itself is NEVER written to the file),
  locked device IP, last connection IP, valid connection count,
  last cheat + time + device, and last event + time.
- While the listener runs, type commands in its console window
  (click the window first, type the word, press Enter):
    status  show mode/IP/port/locked device/last cheat (no PIN)
    pin     reprint the pairing PIN box (WiFi mode)
    qr      reprint the pairing QR code (WiFi mode)
    update  check GitHub for a newer listener (see v2.6 below)
    help    list these commands
    quit    stop the listener cleanly (same as Ctrl+C)
  This is how you recover the PIN/QR when the listener was
  autostarted minimised (see INSTALL-AUTOSTART.bat): restore the
  window from the taskbar, then type pin or qr if the original
  banner has scrolled away. There is no system-tray icon in this
  build; the minimised console window + status file are the
  status surface (see README).
Listener version / game detection / auto-update (v2.6):
- LISTENER_VERSION is "2.6". PING now replies
  "PONG listener=2.6 game=running" or "PONG listener=2.6
  game=none" (backward compatible: old apps ignore the extra
  fields; cheat OK replies are unchanged).
- Game detection checks whether GTA5.exe, GTA5_Enhanced.exe or
  PlayGTAV.exe is running, via the Windows tasklist command
  (cached ~5 s, no psutil, no game memory is read). It only says
  the game process exists - it CANNOT reliably tell story mode
  from GTA Online. Story mode only: never use cheats in GTA
  Online (ban risk). Detection never blocks a cheat (Notepad
  testing still works); it is shown in the banner, the console
  'status' command and cheatpad-status.txt.
- Auto-update: on listener start (USB/WiFi/Bluetooth; disable
  with --no-auto-update) the listener checks
  https://raw.githubusercontent.com/Asarvath/GTA-Cheat-Pad/main/pc/listener-version.json
  (fields: version, sha256, url). If a newer version is
  published it downloads the listener script, verifies its
  SHA-256, backs the current file up to gta_cheat_listener.py.bak
  and replaces it atomically, then prints that you should restart
  the listener. The downloaded code is NEVER executed
  automatically: this session keeps running the old code until
  you restart. Short timeouts (never blocks start by more than
  ~5 s); any failure is one log line and startup continues.
  Console command 'update' checks manually at any time.
--selftest: count down 3 seconds, then send the full sequence for
            PAINKILLER once into the focused window (focus Notepad
            first: you should see `PAINKILLER followed by Enter;
            the Ctrl wake key types nothing there),
            then exit.
"""

import argparse
import ctypes
import datetime
import hashlib
import hmac
import ipaddress
import json
import os
import re
import secrets
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

LISTENER_VERSION = "2.6"
UPDATE_METADATA_URL = ("https://raw.githubusercontent.com/Asarvath/"
                       "GTA-Cheat-Pad/main/pc/listener-version.json")
UPDATE_MAX_METADATA_BYTES = 65536
UPDATE_MAX_SCRIPT_BYTES = 2 * 1024 * 1024
BLUETOOTH_SPP_UUID = "00001101-0000-1000-8000-00805F9B34FB"
BLUETOOTH_RFCOMM_CHANNEL = 1
GAME_EXE_NAMES = ("GTA5_Enhanced.exe", "GTA5.exe", "PlayGTAV.exe")
GAME_DETECT_CACHE_SECONDS = 5.0

# Only these words are ever typed. Anything else is ignored (safety).
# All 35 GTA V Enhanced PC typed cheats (same list as Legacy, carried
# over unchanged). The Black Cellphone cheat is phone-only (dialled
# in-game), not a typed word, so it is deliberately excluded.
ALLOWED = {
    "PAINKILLER", "TURTLE", "TOOLUP", "FUGITIVE", "LAWYERUP",
    "POWERUP", "HIGHEX", "INCENDIARY", "HOTHANDS", "HOPTOIT",
    "CATCHME", "GOTGILLS", "SKYDIVE", "SKYFALL", "DEADEYE",
    "SLOWMO", "LIQUOR", "FLOATER", "MAKEITRAIN", "SNOWDAY",
    "JRTALENT", "BUZZOFF", "COMET", "RAPIDGT", "VINEWOOD",
    "ROCKET", "OFFROAD", "TRASHED", "HOLEIN1", "FLYSPRAY",
    "BARNSTORM", "BANDIT", "EXTINCT", "DEATHCAR", "BUBBLES",
}

KEY_DELAY = 0.03  # seconds between keystrokes so GTA registers every letter
KEY_HOLD = 0.03   # seconds a letter key is held down
CONSOLE_KEY_HOLD = 0.10  # hold grave key 100 ms: GTA can miss a brief
                         # press while a controller is being used
ENTER_KEY_HOLD = 0.06    # hold Enter 60 ms
DEFAULT_CONSOLE_DELAY_MS = 0  # no pause after `~` (user request); raise via flag if needed
DEFAULT_WAKE_DELAY_MS = 200
PIN_LENGTH = 6  # random WiFi pairing PIN digits
MAX_PIN_ATTEMPTS = 5  # wrong PINs per IP (pre-lock) before session block
DEFAULT_COMBO_DELAY_MS = 800  # min gap between cheat sequences (combo/queue)
COMBO_MAX_WORDS = 10  # max cheats in one COMBO line
MAX_LINE_BYTES = 512  # longest accepted protocol line
WAKE_KEY_HOLD = 0.05  # hold Left Ctrl wake key 50 ms
CONSOLE_ENTER_DELAY = 0.12  # pause before Enter so the word registers
VK_OEM_3 = 0xC0   # grave/tilde key (`~), opens the GTA V cheat console
SCANCODE_GRAVE = 0x29  # hardware scan code for the grave/tilde key
VK_RETURN = 0x0D  # Enter, activates the typed cheat
VK_LCONTROL = 0xA2  # Left Ctrl wake key (harmless in GTA V)
SCANCODE_LCONTROL = 0x1D  # hardware scan code for Left Ctrl

# ---------------------------------------------------------------------------
# Status file + console commands (v2.4). Standard library only.
#
# cheatpad-status.txt sits next to this script and is rewritten on
# start / lock / connect / disconnect / cheat / stop. The pairing PIN
# value is deliberately never stored in the status state, so it can
# never leak into the file; the console "pin"/"qr" commands reprint it
# from the in-memory console context instead. Status writing is only
# enabled by main() after the listening socket is bound, so importing
# this module (or a second copy failing to bind because one is already
# running) never overwrites a running listener's status file.
# ---------------------------------------------------------------------------

_STATUS_LOCK = threading.Lock()
_STATUS_STATE = {}
_STATUS_ENABLED = False
_STATUS_WRITE_FAILED = False
_QUIT_EVENT = threading.Event()
_CONSOLE_CONTEXT = {}

_STATUS_FIELDS = [
    ("state", "state"),
    ("listener_version", "listener_version"),
    ("game", "game"),
    ("game_exe", "game_exe"),
    ("mode", "mode"),
    ("bind", "listening_on"),
    ("pc_lan_ips", "pc_lan_ips"),
    ("port", "port"),
    ("pin_required", "pin_required"),
    ("locked_device_ip", "locked_device_ip"),
    ("last_connection_ip", "last_connection_ip"),
    ("valid_connections", "valid_connections"),
    ("last_cheat", "last_cheat"),
    ("last_cheat_time", "last_cheat_time"),
    ("last_cheat_device_ip", "last_cheat_device_ip"),
    ("last_event", "last_event"),
    ("last_event_time", "last_event_time"),
    ("started", "started"),
    ("updated", "updated"),
]


def _now_text() -> str:
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def _status_file_path() -> str:
    return os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        "cheatpad-status.txt")


def _write_status_file_locked() -> None:
    """Rewrite cheatpad-status.txt. Caller must hold _STATUS_LOCK."""
    global _STATUS_WRITE_FAILED
    lines = ["GTA Cheat Pad listener status",
             "(PIN value is intentionally not stored in this file)"]
    for key, label in _STATUS_FIELDS:
        value = _STATUS_STATE.get(key)
        if isinstance(value, (list, tuple)):
            value = ", ".join(str(v) for v in value) or "none"
        if value is None or value == "":
            value = "none"
        lines.append(f"{label}: {value}")
    text = "\n".join(lines) + "\n"
    path = _status_file_path()
    try:
        tmp_path = path + ".tmp"
        with open(tmp_path, "w", encoding="utf-8") as fh:
            fh.write(text)
        os.replace(tmp_path, path)
        _STATUS_WRITE_FAILED = False
    except OSError as e:
        if not _STATUS_WRITE_FAILED:
            _STATUS_WRITE_FAILED = True
            print(f"[status] could not write {path}: {e} "
                  "(listener keeps running; check folder permissions)",
                  flush=True)


def _update_status(**fields) -> None:
    """Merge fields into the status state and rewrite the file.
    No-op until main() enables status after a successful bind."""
    if not _STATUS_ENABLED:
        return
    with _STATUS_LOCK:
        _STATUS_STATE.update(fields)
        _STATUS_STATE["updated"] = _now_text()
        if "last_event" in fields and "last_event_time" not in fields:
            _STATUS_STATE["last_event_time"] = _STATUS_STATE["updated"]
        _write_status_file_locked()


def _enable_status(initial: dict) -> None:
    global _STATUS_ENABLED
    with _STATUS_LOCK:
        _STATUS_STATE.clear()
        _STATUS_STATE.update(initial)
        _STATUS_STATE["started"] = _now_text()
        _STATUS_STATE["updated"] = _STATUS_STATE["started"]
        _STATUS_STATE["last_event_time"] = _STATUS_STATE["started"]
        _STATUS_ENABLED = True
        _write_status_file_locked()


# ---------------------------------------------------------------------------
# Game detection (v2.6). Process-name check only, via Windows tasklist:
# no psutil, no game memory reading, no injection. Cached ~5 s so PING /
# status calls do not spawn tasklist every time. This can only say a GTA
# V process exists; it cannot reliably distinguish story mode from GTA
# Online, so the story-mode-only warning stands regardless of the result.
# ---------------------------------------------------------------------------

_GAME_CACHE = {"at": 0.0, "state": "none", "exe": None}
_GAME_CACHE_LOCK = threading.Lock()


def parse_tasklist_output(text):
    """Return the matched GTA exe name in tasklist output, or None.

    Works with both `tasklist /FO CSV /NH` output
    ('"GTA5.exe","1234",...') and plain tasklist tables. Matching is
    case-insensitive and whole-name, so e.g. NotGTA5.exe does not
    count. Pure function - unit-testable with injected output."""
    if not text:
        return None
    for exe in GAME_EXE_NAMES:
        if re.search(r"(?<![\w.\-])" + re.escape(exe) + r"(?![\w.\-])",
                     text, re.IGNORECASE):
            return exe
    return None


def _run_tasklist():
    """Run Windows tasklist and return its stdout text ('' on error)."""
    kwargs = {}
    if hasattr(subprocess, "CREATE_NO_WINDOW"):
        kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
    result = subprocess.run(
        ["tasklist", "/FO", "CSV", "/NH"],
        capture_output=True, text=True, timeout=3, **kwargs)
    return result.stdout or ""


def detect_game(tasklist_output=None, platform=None, runner=None,
                now=None):
    """Return (state, exe): state is "running" or "none".

    tasklist_output / runner inject tasklist text for tests and bypass
    the cache. On non-Windows (or any tasklist failure) the result is
    ("none", None) - graceful, never an exception."""
    if tasklist_output is not None:
        exe = parse_tasklist_output(tasklist_output)
        return ("running", exe) if exe else ("none", None)
    if (platform or sys.platform) != "win32" and runner is None:
        return "none", None
    moment = time.monotonic() if now is None else now
    with _GAME_CACHE_LOCK:
        if moment - _GAME_CACHE["at"] < GAME_DETECT_CACHE_SECONDS:
            return _GAME_CACHE["state"], _GAME_CACHE["exe"]
    try:
        text = runner() if runner is not None else _run_tasklist()
        exe = parse_tasklist_output(text)
    except Exception:
        exe = None
    state = "running" if exe else "none"
    with _GAME_CACHE_LOCK:
        _GAME_CACHE.update(at=moment, state=state, exe=exe)
    return state, exe


def game_state() -> str:
    """'running' or 'none' for the PING reply (cached detection)."""
    return detect_game()[0]


def _refresh_game_status():
    """Detect the game and mirror it into the status file state."""
    state, exe = detect_game()
    _update_status(game=state, game_exe=exe)
    return state, exe


# ---------------------------------------------------------------------------
# Listener auto-update (v2.6).
#
# Metadata: pc/listener-version.json in the GitHub repo, fields
# {"version": "2.7", "sha256": "<hex of listener file>", "url": "<raw
# listener .py URL>"}. The sha256 MUST match the published listener file
# exactly; whoever publishes must recompute it after any edit to the
# listener (see README). Safety rules: only https URLs on
# raw.githubusercontent.com are fetched, the download is size-capped,
# SHA-256 is verified before anything is replaced, the old file is
# backed up to <name>.bak, replacement is atomic (os.replace), and the
# downloaded code is never executed automatically - the running session
# keeps the old code and the user restarts the listener when ready.
# ---------------------------------------------------------------------------

def parse_version(text):
    """'2.6' / 'v2.10.1' -> (2, 6) / (2, 10, 1); None if invalid."""
    if not isinstance(text, str):
        return None
    cleaned = text.strip().lstrip("vV")
    if not cleaned:
        return None
    parts = cleaned.split(".")
    numbers = []
    for part in parts:
        if not part.isdigit():
            return None
        numbers.append(int(part))
    return tuple(numbers)


def compare_versions(a, b):
    """-1 / 0 / 1 comparing dotted versions; None if either invalid.
    Missing trailing components count as 0 ('2.6' == '2.6.0')."""
    pa, pb = parse_version(a), parse_version(b)
    if pa is None or pb is None:
        return None
    width = max(len(pa), len(pb))
    pa = pa + (0,) * (width - len(pa))
    pb = pb + (0,) * (width - len(pb))
    return (pa > pb) - (pa < pb)


def is_newer_version(remote, current=LISTENER_VERSION) -> bool:
    result = compare_versions(remote, current)
    return result is not None and result > 0


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def verify_sha256(data: bytes, expected) -> bool:
    if not isinstance(expected, str):
        return False
    expected = expected.strip().lower()
    if len(expected) != 64 or any(c not in "0123456789abcdef"
                                   for c in expected):
        return False
    return hmac.compare_digest(sha256_hex(data), expected)


def apply_listener_update(data: bytes, expected_sha256: str,
                          target_path: str) -> str:
    """Verify + install downloaded listener bytes over target_path.

    Returns the backup path (<target>.bak, '' if there was no existing
    file). Raises ValueError on hash mismatch (nothing touched) and
    OSError on filesystem failure (original left in place). The new
    file is written to a temp file in the same folder and moved over
    the target with os.replace, so a crash mid-write cannot leave a
    half-written listener."""
    if not verify_sha256(data, expected_sha256):
        raise ValueError("SHA-256 mismatch - download not trusted, "
                         "nothing replaced")
    target_path = os.path.abspath(target_path)
    folder = os.path.dirname(target_path)
    tmp_path = os.path.join(
        folder, f".{os.path.basename(target_path)}.update-{os.getpid()}.tmp")
    backup_path = target_path + ".bak"
    try:
        with open(tmp_path, "wb") as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
        if os.path.exists(target_path):
            shutil.copyfile(target_path, backup_path)
        else:
            backup_path = ""
        os.replace(tmp_path, target_path)
    except BaseException:
        try:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)
        except OSError:
            pass
        raise
    return backup_path


def _fetch_bytes(url, timeout, max_bytes, opener=None):
    """GET url -> bytes (size-capped). opener(url, timeout) may return
    bytes or a response object with .read(n), for tests."""
    if opener is not None:
        result = opener(url, timeout)
        if isinstance(result, (bytes, bytearray)):
            data = bytes(result)
        else:
            with result as response:
                data = response.read(max_bytes + 1)
    else:
        request = urllib.request.Request(
            url, headers={"User-Agent":
                          f"GTA-Cheat-Pad-listener/{LISTENER_VERSION}"})
        with urllib.request.urlopen(request, timeout=timeout) as response:
            data = response.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise ValueError(f"download larger than {max_bytes} bytes")
    return data


def _is_allowed_update_url(url) -> bool:
    if not isinstance(url, str):
        return False
    parsed = urllib.parse.urlparse(url)
    return (parsed.scheme == "https"
            and parsed.hostname == "raw.githubusercontent.com")


def check_for_update(metadata_url=UPDATE_METADATA_URL,
                     current_version=LISTENER_VERSION,
                     target_path=None, timeout=2.5, opener=None,
                     log=print):
    """Check GitHub for a newer listener; download+verify+replace if so.

    Returns a dict {"status": ..., ...} where status is one of
    "up-to-date", "updated", "error". Never raises and never executes
    downloaded code: on "updated" the caller keeps running the old code
    and the user restarts the listener. Two fetches at `timeout` each
    bound the startup delay to roughly 2x timeout (~5 s default)."""
    if target_path is None:
        target_path = os.path.abspath(__file__)
    try:
        if not _is_allowed_update_url(metadata_url):
            raise ValueError("update metadata URL is not an allowed "
                             "raw.githubusercontent.com https URL")
        raw = _fetch_bytes(metadata_url, timeout,
                           UPDATE_MAX_METADATA_BYTES, opener=opener)
        metadata = json.loads(raw.decode("utf-8"))
        if not isinstance(metadata, dict):
            raise ValueError("update metadata is not a JSON object")
        remote_version = metadata.get("version")
        expected_sha = metadata.get("sha256")
        script_url = metadata.get("url")
        if parse_version(remote_version) is None:
            raise ValueError(f"bad version in update metadata: "
                             f"{remote_version!r}")
        if not is_newer_version(remote_version, current_version):
            log(f"[update] listener v{current_version} is up to date "
                f"(published: v{remote_version})")
            return {"status": "up-to-date", "version": remote_version}
        if not _is_allowed_update_url(script_url):
            raise ValueError("update script URL is not an allowed "
                             "raw.githubusercontent.com https URL")
        log(f"[update] listener v{remote_version} available "
            f"(running v{current_version}) - downloading...")
        data = _fetch_bytes(script_url, timeout,
                            UPDATE_MAX_SCRIPT_BYTES, opener=opener)
        backup = apply_listener_update(data, expected_sha, target_path)
        log(f"[update] updated listener file to v{remote_version} "
            f"(SHA-256 verified; previous version backed up to "
            f"{backup or 'none'}).")
        log("[update] RESTART the listener to use the new version - "
            "this session keeps running the old code.")
        return {"status": "updated", "version": remote_version,
                "backup": backup}
    except Exception as e:
        log(f"[update] update check failed, continuing with "
            f"v{current_version}: {e}")
        return {"status": "error", "error": str(e)}


# ---------------------------------------------------------------------------
# Bluetooth mode (v2.6, best-effort). RFCOMM server socket via the Python
# standard library (AF_BLUETOOTH / BTPROTO_RFCOMM) on the standard SPP
# service UUID / channel 1. Pairing in Windows Bluetooth settings is the
# trust step, so no PIN; the first device address to send a valid
# PING/cheat locks the listener (same one-device rule as WiFi).
# Limitation: stdlib sockets cannot register an SDP service record, and
# this has not been tested on real Windows Bluetooth - see README.
# ---------------------------------------------------------------------------

def bluetooth_support():
    """(available, reason). Guard only: creates and closes a socket,
    never binds, so it is safe to call anywhere (including tests)."""
    if not hasattr(socket, "AF_BLUETOOTH"):
        return False, ("this Python has no AF_BLUETOOTH socket support "
                       f"(platform: {sys.platform})")
    if not hasattr(socket, "BTPROTO_RFCOMM"):
        return False, ("this Python has no BTPROTO_RFCOMM Bluetooth "
                       f"support (platform: {sys.platform})")
    try:
        probe = socket.socket(socket.AF_BLUETOOTH, socket.SOCK_STREAM,
                              socket.BTPROTO_RFCOMM)
        probe.close()
    except OSError as e:
        return False, (f"Bluetooth socket could not be created: {e} "
                       "(is Bluetooth turned on and an adapter present?)")
    return True, "AF_BLUETOOTH/RFCOMM available"


def create_bluetooth_server(channel=BLUETOOTH_RFCOMM_CHANNEL):
    """Create + bind + listen an RFCOMM server socket. Raises
    RuntimeError with a clear message if Bluetooth is unavailable."""
    available, reason = bluetooth_support()
    if not available:
        raise RuntimeError(reason)
    server = socket.socket(socket.AF_BLUETOOTH, socket.SOCK_STREAM,
                           socket.BTPROTO_RFCOMM)
    try:
        server.bind(("", channel))
        server.listen(1)  # one client at a time
    except OSError as e:
        server.close()
        raise RuntimeError(
            f"could not listen on Bluetooth RFCOMM channel {channel}: "
            f"{e} (is Bluetooth on, and is another copy of the "
            "listener already running?)") from e
    server.settimeout(0.5)
    return server


def _status_summary_lines() -> list:
    _refresh_game_status()
    with _STATUS_LOCK:
        state = dict(_STATUS_STATE)
    def show(key):
        value = state.get(key)
        if isinstance(value, (list, tuple)):
            return ", ".join(str(v) for v in value) or "none"
        return "none" if value is None or value == "" else str(value)
    return [
        "[status] GTA Cheat Pad listener",
        f"[status] state: {show('state')}   mode: {show('mode')}   "
        f"listener: v{LISTENER_VERSION}",
        f"[status] game: {show('game')}"
        + (f" ({show('game_exe')})"
           if state.get('game') == 'running' and state.get('game_exe')
           else "")
        + " (process check only - cannot tell story mode from "
          "GTA Online; story mode only)", 
        f"[status] listening on: {show('bind')}   "
        f"PC LAN IP(s): {show('pc_lan_ips')}",
        f"[status] PIN required: {show('pin_required')} "
        "(type 'pin' or 'qr' to see the pairing PIN/QR)",
        f"[status] locked device IP: {show('locked_device_ip')}   "
        f"last connection IP: {show('last_connection_ip')}   "
        f"valid connections: {show('valid_connections')}",
        f"[status] last cheat: {show('last_cheat')} "
        f"at {show('last_cheat_time')} "
        f"from {show('last_cheat_device_ip')}",
        f"[status] last event: {show('last_event')} "
        f"at {show('last_event_time')}",
        f"[status] status file: {_status_file_path()}",
    ]


def print_pin_box(pin: str) -> None:
    print(" +" + "-" * 52 + "+")
    print(" |" + " " * 52 + "|")
    print(" |" + f"PAIRING PIN:  {pin}".center(52) + "|")
    print(" |" + "Enter this PIN in the app (WiFi mode),".center(52) + "|")
    print(" |" + "then tap TEST CONNECTION.".center(52) + "|")
    print(" |" + " " * 52 + "|")
    print(" +" + "-" * 52 + "+", flush=True)


def _console_help() -> None:
    print("[console] commands (type in this window, press Enter):")
    print("[console]   status  mode/IP/port/locked device/last cheat")
    print("[console]   pin     reprint the pairing PIN (WiFi mode)")
    print("[console]   qr      reprint the pairing QR code (WiFi mode)")
    print("[console]   update  check GitHub for a newer listener")
    print("[console]   help    this list")
    print("[console]   quit    stop the listener (same as Ctrl+C)",
          flush=True)


def _run_console_command(command: str, context: dict) -> None:
    if command == "status":
        for line in _status_summary_lines():
            print(line, flush=True)
    elif command == "help":
        _console_help()
    elif command == "update":
        result = check_for_update()
        if result.get("status") == "updated":
            print("[console] update downloaded and verified - type "
                  "'quit', then start the listener again to use it.",
                  flush=True)
        _update_status(last_event=f"manual update check: "
                                  f"{result.get('status')}")
    elif command == "quit":
        print("[console] quit requested - stopping listener...",
              flush=True)
        _QUIT_EVENT.set()
    elif command in ("pin", "qr"):
        if not context.get("network_mode"):
            if context.get("mode") == "bluetooth":
                print("[console] Bluetooth mode: no pairing PIN or QR "
                      "(pair in Windows Bluetooth settings, then "
                      "select this PC in the app).", flush=True)
            else:
                print("[console] USB mode: no pairing PIN or QR "
                      "(localhost/ADB tunnel only).", flush=True)
            return
        pin = context.get("pin")
        lan_ips = context.get("lan_ips") or []
        port = context.get("port")
        if command == "pin":
            if pin:
                kind = "random, new every listener start" \
                    if context.get("pin_is_random") else "fixed (--pin)"
                print(f"[console] pairing PIN ({kind}):", flush=True)
                print_pin_box(pin)
            else:
                print("[console] PIN is DISABLED on this listener "
                      "(--no-pin). PC IP(s): "
                      f"{', '.join(lan_ips) or 'unknown'} port {port}.",
                      flush=True)
            if lan_ips:
                print(f"[console] enter PC IP {lan_ips[0]} "
                      f"(port {port}) in the app.", flush=True)
        else:  # qr
            if lan_ips:
                print("[console] pairing QR (scan with the app):",
                      flush=True)
                print_pairing_qr(pairing_payload(lan_ips[0], port, pin))
            else:
                print("[console] no LAN IP detected, so no QR. Run "
                      "'ipconfig', then enter that IPv4 address, "
                      f"port {port} and the PIN (type 'pin') in "
                      "the app manually.", flush=True)
    elif command:
        print(f"[console] unknown command {command!r} - "
              "type 'help' for status/pin/qr/update/help/quit.",
              flush=True)


def _console_command_loop(context: dict) -> None:
    """Daemon thread: read console commands from stdin.

    Ends quietly on EOF (stdin closed / no console), so autostart
    and piped launches are unaffected. Commands take effect between
    cheat requests; 'quit' is noticed by the accept loop within
    its 0.5 s timeout once no connection is being handled."""
    stdin = sys.stdin
    if stdin is None:
        return
    try:
        while not _QUIT_EVENT.is_set():
            line = stdin.readline()
            if not line:  # EOF
                return
            command = line.strip().lower().split()
            if command:
                _run_console_command(command[0], context)
    except (OSError, ValueError):
        return


def _start_console_thread(context: dict) -> None:
    _CONSOLE_CONTEXT.clear()
    _CONSOLE_CONTEXT.update(context)
    thread = threading.Thread(target=_console_command_loop,
                              args=(_CONSOLE_CONTEXT,),
                              name="cheatpad-console", daemon=True)
    thread.start()

# ---------------------------------------------------------------------------
# QR code generation (v2.0 QR pairing) - pure Python standard library.
#
# The user's PC has no qrcode/segno library and must not need one, so
# this is a small self-contained QR encoder: byte mode, error
# correction level M, versions 1-10 chosen automatically (the pairing
# payload is ~55 bytes = version 4, 33x33 modules). It implements
# Reed-Solomon error correction over GF(256), block interleaving,
# function patterns, all 8 masks with penalty scoring, and format /
# version information. Verified during development by decoding the
# generated matrices with an independent decoder (zxing-cpp) - the
# pairing payload and versions 1/3/4/6/9/10 all decoded exactly.
# ---------------------------------------------------------------------------

# (ec_codewords_per_block, [(num_blocks, data_codewords_per_block), ...])
_EC_M = {
    1: (10, [(1, 16)]),
    2: (16, [(1, 28)]),
    3: (26, [(1, 44)]),
    4: (18, [(2, 32)]),
    5: (24, [(2, 43)]),
    6: (16, [(4, 27)]),
    7: (18, [(4, 31)]),
    8: (22, [(2, 38), (2, 39)]),
    9: (22, [(3, 36), (2, 37)]),
    10: (26, [(4, 43), (1, 44)]),
}
_ALIGNMENT = {
    1: [], 2: [6, 18], 3: [6, 22], 4: [6, 26], 5: [6, 30],
    6: [6, 34], 7: [6, 22, 38], 8: [6, 24, 42], 9: [6, 26, 46],
    10: [6, 28, 50],
}
_REMAINDER_BITS = {1: 0, 2: 7, 3: 7, 4: 7, 5: 7, 6: 7, 7: 0, 8: 0, 9: 0, 10: 0}


def _gf_mul(x, y):
    z = 0
    for i in range(7, -1, -1):
        z = (z << 1) ^ ((z >> 7) * 0x11D)
        if ((y >> i) & 1) != 0:
            z ^= x
    return z


def _rs_divisor(degree):
    result = [0] * (degree - 1) + [1]
    root = 1
    for _ in range(degree):
        for j in range(len(result)):
            result[j] = _gf_mul(result[j], root)
            if j + 1 < len(result):
                result[j] ^= result[j + 1]
        root = _gf_mul(root, 0x02)
    return result


def _rs_remainder(data, divisor):
    result = [0] * len(divisor)
    for b in data:
        factor = b ^ result.pop(0)
        result.append(0)
        for (i, coef) in enumerate(divisor):
            result[i] ^= _gf_mul(coef, factor)
    return result


def _data_capacity_bits(version):
    ec, groups = _EC_M[version]
    data_cw = sum(n * d for n, d in groups)
    return data_cw * 8


def _encode_data_codewords(payload: bytes, version: int):
    capacity_bits = _data_capacity_bits(version)
    count_bits = 8 if version <= 9 else 16
    bits = []

    def append(value, length):
        for i in range(length - 1, -1, -1):
            bits.append((value >> i) & 1)

    append(0b0100, 4)  # byte mode
    append(len(payload), count_bits)
    for b in payload:
        append(b, 8)
    if len(bits) > capacity_bits:
        raise ValueError("payload too long for version")
    append(0, min(4, capacity_bits - len(bits)))  # terminator
    append(0, (-len(bits)) % 8)  # pad to byte boundary
    pad = 0xEC
    while len(bits) < capacity_bits:
        append(pad, 8)
        pad ^= 0xEC ^ 0x11
    codewords = []
    for i in range(0, len(bits), 8):
        byte = 0
        for bit in bits[i:i + 8]:
            byte = (byte << 1) | bit
        codewords.append(byte)
    return codewords


def _interleave_with_ecc(data_codewords, version):
    ec_len, groups = _EC_M[version]
    divisor = _rs_divisor(ec_len)
    blocks = []
    k = 0
    for num_blocks, data_len in groups:
        for _ in range(num_blocks):
            block = data_codewords[k:k + data_len]
            k += data_len
            blocks.append((block, _rs_remainder(block, divisor)))
    result = []
    for i in range(max(len(b[0]) for b in blocks)):
        for block, _ in blocks:
            if i < len(block):
                result.append(block[i])
    for i in range(ec_len):
        for _, ecc in blocks:
            result.append(ecc[i])
    return result


class _QrMatrix:
    def __init__(self, version):
        self.version = version
        self.size = version * 4 + 17
        self.modules = [[False] * self.size for _ in range(self.size)]
        self.is_function = [[False] * self.size for _ in range(self.size)]

    def set_function(self, x, y, dark):
        if 0 <= x < self.size and 0 <= y < self.size:
            self.modules[y][x] = dark
            self.is_function[y][x] = True

    def draw_function_patterns(self):
        size = self.size
        # Timing patterns
        for i in range(size):
            self.set_function(6, i, i % 2 == 0)
            self.set_function(i, 6, i % 2 == 0)
        # Finder patterns
        for cx, cy in ((3, 3), (size - 4, 3), (3, size - 4)):
            for dy in range(-4, 5):
                for dx in range(-4, 5):
                    dist = max(abs(dx), abs(dy))
                    self.set_function(cx + dx, cy + dy,
                                      dist != 2 and dist != 4)
        # Alignment patterns
        centers = _ALIGNMENT[self.version]
        for cy in centers:
            for cx in centers:
                if ((cx == centers[0] and cy == centers[0]) or
                        (cx == centers[0] and cy == centers[-1]) or
                        (cx == centers[-1] and cy == centers[0])):
                    continue  # overlaps a finder pattern
                for dy in range(-2, 3):
                    for dx in range(-2, 3):
                        self.set_function(cx + dx, cy + dy,
                                          max(abs(dx), abs(dy)) != 1)
        # Reserve format information (drawn for real per mask trial)
        self.draw_format_bits(0)
        if self.version >= 7:
            self.draw_version_bits()

    def draw_format_bits(self, mask):
        # EC level M indicator bits = 0b00
        data = (0b00 << 3) | mask
        rem = data
        for _ in range(10):
            rem = (rem << 1) ^ ((rem >> 9) * 0x537)
        bits = ((data << 10) | rem) ^ 0x5412

        def get_bit(i):
            return ((bits >> i) & 1) != 0

        size = self.size
        # First copy
        for i in range(6):
            self.set_function(8, i, get_bit(i))
        self.set_function(8, 7, get_bit(6))
        self.set_function(8, 8, get_bit(7))
        self.set_function(7, 8, get_bit(8))
        for i in range(9, 15):
            self.set_function(14 - i, 8, get_bit(i))
        # Second copy
        for i in range(8):
            self.set_function(size - 1 - i, 8, get_bit(i))
        for i in range(8, 15):
            self.set_function(8, size - 15 + i, get_bit(i))
        self.set_function(8, size - 8, True)  # dark module

    def draw_version_bits(self):
        rem = self.version
        for _ in range(12):
            rem = (rem << 1) ^ ((rem >> 11) * 0x1F25)
        bits = (self.version << 12) | rem
        size = self.size
        for i in range(18):
            dark = ((bits >> i) & 1) != 0
            self.set_function(size - 11 + i % 3, i // 3, dark)
            self.set_function(i // 3, size - 11 + i % 3, dark)

    def place_data(self, codewords):
        bits = []
        for byte in codewords:
            for i in range(7, -1, -1):
                bits.append((byte >> i) & 1)
        bits.extend([0] * _REMAINDER_BITS[self.version])
        i = 0
        size = self.size
        right = size - 1
        while right >= 1:
            if right == 6:
                right = 5
            for vert in range(size):
                for j in range(2):
                    x = right - j
                    upward = ((right + 1) & 2) == 0
                    y = size - 1 - vert if upward else vert
                    if not self.is_function[y][x]:
                        self.modules[y][x] = i < len(bits) and bits[i] == 1
                        i += 1
            right -= 2
        assert i == len(bits), (i, len(bits))

    def apply_mask(self, mask):
        for y in range(self.size):
            for x in range(self.size):
                if self.is_function[y][x]:
                    continue
                if mask == 0:
                    invert = (x + y) % 2 == 0
                elif mask == 1:
                    invert = y % 2 == 0
                elif mask == 2:
                    invert = x % 3 == 0
                elif mask == 3:
                    invert = (x + y) % 3 == 0
                elif mask == 4:
                    invert = (x // 3 + y // 2) % 2 == 0
                elif mask == 5:
                    invert = (x * y) % 2 + (x * y) % 3 == 0
                elif mask == 6:
                    invert = ((x * y) % 2 + (x * y) % 3) % 2 == 0
                else:  # mask == 7
                    invert = ((x + y) % 2 + (x * y) % 3) % 2 == 0
                if invert:
                    self.modules[y][x] = not self.modules[y][x]

    def penalty(self):
        size = self.size
        m = self.modules
        result = 0
        lines = [row[:] for row in m]
        lines += [[m[y][x] for y in range(size)] for x in range(size)]
        for line in lines:
            # Rule 1: runs of >=5 same colour
            run_color = line[0]
            run_len = 1
            for cell in line[1:]:
                if cell == run_color:
                    run_len += 1
                else:
                    if run_len >= 5:
                        result += 3 + (run_len - 5)
                    run_color, run_len = cell, 1
            if run_len >= 5:
                result += 3 + (run_len - 5)
            # Rule 3: finder-like pattern with 4-module light surround
            text = "".join("1" if c else "0" for c in line)
            for pat in ("00001011101", "10111010000"):
                start = 0
                while True:
                    idx = text.find(pat, start)
                    if idx < 0:
                        break
                    result += 40
                    start = idx + 1
        # Rule 2: 2x2 blocks of same colour
        for y in range(size - 1):
            for x in range(size - 1):
                if m[y][x] == m[y][x + 1] == m[y + 1][x] == m[y + 1][x + 1]:
                    result += 3
        # Rule 4: dark-module proportion
        dark = sum(sum(1 for c in row if c) for row in m)
        total = size * size
        k = (abs(dark * 20 - total * 10) + total - 1) // total - 1
        result += max(0, k) * 10
        return result


def _qr_matrix(text: str):
    """Return (version, modules) for text in byte mode, EC level M.
    modules is a list of rows of bools (True = dark), no quiet zone."""
    payload = text.encode("utf-8")
    version = None
    for v in range(1, 11):
        count_bits = 8 if v <= 9 else 16
        if 4 + count_bits + 8 * len(payload) <= _data_capacity_bits(v):
            version = v
            break
    if version is None:
        raise ValueError("payload too long for QR version 10-M byte mode")
    data_cw = _encode_data_codewords(payload, version)
    all_cw = _interleave_with_ecc(data_cw, version)
    best = None
    best_penalty = None
    for mask in range(8):
        qr = _QrMatrix(version)
        qr.draw_function_patterns()
        qr.place_data(all_cw)
        qr.apply_mask(mask)
        qr.draw_format_bits(mask)
        p = qr.penalty()
        if best_penalty is None or p < best_penalty:
            best, best_penalty = qr, p
    return version, best.modules


def pairing_payload(ip: str, port: int, pin) -> str:
    """QR pairing payload the app scans: IP + port (+ PIN if set)."""
    payload = f"gtacheatpad://pair?ip={ip}&port={port}"
    if pin:
        payload += f"&pin={pin}"
    return payload


def _qr_terminal_lines(text: str, unicode_blocks: bool = True) -> list:
    """Render text as QR terminal lines with a 4-module quiet zone.

    Unicode mode packs two vertical modules per character cell using
    half-block characters (scannable size, roughly square modules).
    ASCII fallback uses two characters per module horizontally.
    Raises ValueError if the payload is too long to encode.
    """
    _version, modules = _qr_matrix(text)
    size = len(modules)
    quiet = 4
    total = size + 2 * quiet

    def dark(x, y):
        if quiet <= x < quiet + size and quiet <= y < quiet + size:
            return modules[y - quiet][x - quiet]
        return False

    lines = []
    if unicode_blocks:
        for y in range(0, total, 2):
            row = []
            for x in range(total):
                top = dark(x, y)
                bottom = dark(x, y + 1) if y + 1 < total else False
                row.append("\u2588" if top and bottom else
                           "\u2580" if top else
                           "\u2584" if bottom else " ")
            lines.append("".join(row))
    else:
        for y in range(total):
            lines.append("".join("##" if dark(x, y) else "  "
                                 for x in range(total)))
    return lines


def _enable_windows_ansi() -> None:
    """Enable ANSI colour processing on the Windows console so the QR
    code prints black-on-white regardless of the console theme.
    Best effort: silently does nothing if unavailable."""
    if sys.platform != "win32":
        return
    try:
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        handle = kernel32.GetStdHandle(-11)  # STD_OUTPUT_HANDLE
        mode = ctypes.c_uint32()
        if kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
            # ENABLE_VIRTUAL_TERMINAL_PROCESSING = 0x0004
            kernel32.SetConsoleMode(handle, mode.value | 0x0004)
    except Exception:
        pass


def print_pairing_qr(payload: str) -> bool:
    """Print the pairing QR (black on white) plus payload text.
    Returns True if the QR was printed; on any failure the payload
    text is still printed prominently for manual entry."""
    try:
        lines = _qr_terminal_lines(payload, unicode_blocks=True)
    except ValueError:
        print(" (Pairing payload too long for a QR code - enter the")
        print("  IP, port and PIN in the app manually.)")
        print(f" Pairing payload: {payload}", flush=True)
        return False
    _enable_windows_ansi()
    print(" Scan with the app's QR pairing scanner:")
    try:
        for line in lines:
            # Black foreground on white background, reset per line.
            print("\x1b[30;47m" + line + "\x1b[0m")
    except UnicodeEncodeError:
        # Console encoding cannot show block characters: ASCII QR.
        for line in _qr_terminal_lines(payload, unicode_blocks=False):
            print(line)
    print(f" Pairing payload: {payload}", flush=True)
    return True


# ---------------------------------------------------------------------------
# Win32 INPUT structures.
#
# These MUST match the Windows SDK layout exactly, including the full union.
# The union's largest member is MOUSEINPUT, so on 64-bit Windows
# sizeof(INPUT) is 40 bytes (28 on 32-bit). An earlier version defined the
# union with only KEYBDINPUT, giving sizeof(INPUT) == 32 on x64; SendInput
# then rejected every call (returned 0, ERROR_INVALID_PARAMETER) and no
# keystrokes were ever delivered, even though the log claimed "typed".
#
# Field types are plain ctypes equivalents of the SDK types so the layout
# can also be sanity-checked on non-Windows:
#   WORD = c_ushort, DWORD = c_ulong (4 bytes on Windows; c_uint32 used
#   here so it is 4 bytes everywhere), LONG = c_long (4 bytes on Windows;
#   c_int32 used here), ULONG_PTR = c_size_t (pointer-sized).
# ---------------------------------------------------------------------------

WORD = ctypes.c_ushort
DWORD = ctypes.c_uint32
LONG = ctypes.c_int32
ULONG_PTR = ctypes.c_size_t


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", LONG),
        ("dy", LONG),
        ("mouseData", DWORD),
        ("dwFlags", DWORD),
        ("time", DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", WORD),
        ("wScan", WORD),
        ("dwFlags", DWORD),
        ("time", DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [
        ("uMsg", DWORD),
        ("wParamL", WORD),
        ("wParamH", WORD),
    ]


class _INPUT_UNION(ctypes.Union):
    _fields_ = [
        ("mi", MOUSEINPUT),
        ("ki", KEYBDINPUT),
        ("hi", HARDWAREINPUT),
    ]


class INPUT(ctypes.Structure):
    _anonymous_ = ("u",)
    _fields_ = [("type", DWORD), ("u", _INPUT_UNION)]


INPUT_KEYBOARD = 1
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_SCANCODE = 0x0008
MAPVK_VK_TO_VSC = 0


def _last_error_text() -> str:
    """'error 87: The parameter is incorrect.' style text (Windows)."""
    code = ctypes.get_last_error()
    try:
        msg = ctypes.FormatError(code).strip()
    except Exception:
        msg = "unknown error"
    return f"error {code}: {msg}"


def type_word_windows(word: str, console: bool = True,
                      console_key_mode: str = "scancode",
                      console_delay_ms: int = DEFAULT_CONSOLE_DELAY_MS,
                      wake: bool = True,
                      wake_delay_ms: int = DEFAULT_WAKE_DELAY_MS) -> bool:
    """Type `word` using Win32 SendInput. Returns True only if every
    keystroke was actually inserted; logs the Win32 error otherwise."""
    # use_last_error=True so ctypes.get_last_error() is reliable.
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.SendInput.argtypes = [ctypes.c_uint, ctypes.POINTER(INPUT),
                                 ctypes.c_int]
    user32.SendInput.restype = ctypes.c_uint
    user32.MapVirtualKeyW.argtypes = [ctypes.c_uint, ctypes.c_uint]
    user32.MapVirtualKeyW.restype = ctypes.c_uint

    expected = 40 if ctypes.sizeof(ctypes.c_void_p) == 8 else 28
    if ctypes.sizeof(INPUT) != expected:
        print(f"[error] sizeof(INPUT) is {ctypes.sizeof(INPUT)}, expected "
              f"{expected} - SendInput would reject keystrokes. "
              "Please report this.", flush=True)
        return False

    def send_key(vk: int, key_up: bool, label: str = "",
                 scancode_only: bool = False,
                 scancode: int = 0,
                 include_scan: bool = True) -> bool:
        inp = INPUT()
        inp.type = INPUT_KEYBOARD
        if scancode_only:
            # Pure scan-code event: wVk = 0, KEYEVENTF_SCANCODE set.
            # GTA V reads DirectInput-style scan codes for the console
            # key; macro tools commonly open the console this way.
            inp.ki.wVk = 0
            inp.ki.wScan = scancode
            inp.ki.dwFlags = KEYEVENTF_SCANCODE | (
                KEYEVENTF_KEYUP if key_up else 0)
        else:
            inp.ki.wVk = vk
            # Include the hardware scan code as well as the virtual
            # key: some games (GTA V included) read scan codes, while
            # normal apps like Notepad use the virtual key. Sending
            # both is the standard, compatible combination.
            inp.ki.wScan = (user32.MapVirtualKeyW(vk, MAPVK_VK_TO_VSC)
                            if include_scan else 0)
            inp.ki.dwFlags = KEYEVENTF_KEYUP if key_up else 0
        inp.ki.time = 0
        inp.ki.dwExtraInfo = 0
        inserted = user32.SendInput(1, ctypes.byref(inp),
                                    ctypes.sizeof(INPUT))
        if inserted != 1:
            print(f"[error] SendInput inserted {inserted} of 1 events "
                  f"for key {label or hex(vk)!r} ({'up' if key_up else 'down'}): "
                  f"{_last_error_text()}", flush=True)
            return False
        return True

    ok = True

    def press(vk: int, label: str, hold: float = KEY_HOLD,
              scancode_only: bool = False, scancode: int = 0,
              include_scan: bool = True) -> None:
        nonlocal ok
        if not send_key(vk, key_up=False, label=label,
                        scancode_only=scancode_only, scancode=scancode,
                        include_scan=include_scan):
            ok = False
        time.sleep(hold)  # hold key down so game polling catches it
        if not send_key(vk, key_up=True, label=label,
                        scancode_only=scancode_only, scancode=scancode,
                        include_scan=include_scan):
            ok = False
        time.sleep(KEY_DELAY)

    if wake:
        # 0. Wake keyboard input. While a controller is the active
        #    input, GTA V ignores the first synthetic keyboard
        #    event, so a lone `~` never opened the console; any
        #    key first (Ctrl/Enter/letters), then `~`, worked.
        #    Left Ctrl is harmless in GTA V. press() releases it
        #    fully before we continue, so Ctrl is never held
        #    during the console key or cheat typing.
        press(VK_LCONTROL, "Left Ctrl (wake)", hold=WAKE_KEY_HOLD)
        time.sleep(max(0, wake_delay_ms) / 1000.0)
    if console:
        # 1. Open GTA V's cheat console with the grave/tilde key.
        #    Sent ONCE only: a second press would toggle it closed.
        #    Default is a pure scan-code event held for 100 ms,
        #    because a brief virtual-key press can be missed by
        #    GTA V while a controller is in use.
        if console_key_mode == "scancode":
            press(0, "`~ (console, scan code 0x29)",
                  hold=CONSOLE_KEY_HOLD,
                  scancode_only=True, scancode=SCANCODE_GRAVE)
        elif console_key_mode == "vk":
            press(VK_OEM_3, "`~ (console, virtual key only)",
                  hold=CONSOLE_KEY_HOLD, include_scan=False)
        else:  # "both": one event carrying wVk + mapped wScan
            press(VK_OEM_3, "`~ (console, vk+scan)",
                  hold=CONSOLE_KEY_HOLD)
        time.sleep(max(0, console_delay_ms) / 1000.0)
    # 2. Type the cheat word (virtual key code for A-Z = ASCII code).
    for ch in word:
        press(ord(ch), ch)
    if console:
        # 3. Enter activates the cheat.
        time.sleep(CONSOLE_ENTER_DELAY)
        press(VK_RETURN, "Enter", hold=ENTER_KEY_HOLD)
    return ok


def type_word(word: str, dry_run: bool, console: bool = True,
              console_key_mode: str = "scancode",
              console_delay_ms: int = DEFAULT_CONSOLE_DELAY_MS,
              wake: bool = True,
              wake_delay_ms: int = DEFAULT_WAKE_DELAY_MS) -> bool:
    """Send a cheat (or log it in dry-run). True on success.

    Default sends: Left Ctrl (wake keyboard input while controller
    is active), `~` (open GTA cheat console), the word, then Enter.
    With console=False, wake (unless disabled) then only the word.
    """
    seq = f"`~ + {word} + Enter" if console else word
    if wake:
        seq = f"Ctrl(wake) + {seq}"
    detail = (f" (console key: {console_key_mode}, held 100 ms, "
              f"{console_delay_ms} ms pause"
              + (f"; wake pause {wake_delay_ms} ms" if wake else "")
              + ")") if console else (
              f" (wake pause {wake_delay_ms} ms)" if wake else "")
    if dry_run or sys.platform != "win32":
        print(f"[dry-run] would type: {seq}{detail}", flush=True)
        return True
    print(f"[cheat] sending {seq}{detail} to focused window...",
          flush=True)
    if type_word_windows(word, console=console,
                         console_key_mode=console_key_mode,
                         console_delay_ms=console_delay_ms,
                         wake=wake, wake_delay_ms=wake_delay_ms):
        print(f"[cheat] {word} sent ({seq})", flush=True)
        return True
    print(f"[error] {word} was NOT typed - see SendInput error above. "
          "Common causes: GTA/Notepad running as administrator while "
          "this listener is not (run the START-CHEAT-PAD*.bat file "
          "as administrator too), or antivirus blocking synthetic "
          "input.",
          flush=True)
    return False


def _type_cheat_queued(word: str, dry_run: bool, console: bool = True,
                       console_key_mode: str = "scancode",
                       console_delay_ms: int = DEFAULT_CONSOLE_DELAY_MS,
                       wake: bool = True,
                       wake_delay_ms: int = DEFAULT_WAKE_DELAY_MS,
                       combo_delay_ms: int = DEFAULT_COMBO_DELAY_MS,
                       timing=None) -> bool:
    """Type one cheat, enforcing the minimum gap since the previous
    cheat sequence ended. This is the queue that makes combos (and
    rapid sequential taps/lines) register one by one in GTA V: the
    listener is single-threaded, so requests are typed strictly in
    arrival order, each starting at least combo_delay_ms after the
    previous sequence finished. timing is a dict shared across
    requests: {"last_cheat_end": monotonic timestamp}."""
    if timing is not None and combo_delay_ms > 0:
        last_end = timing.get("last_cheat_end")
        if last_end is not None:
            wait = last_end + combo_delay_ms / 1000.0 - time.monotonic()
            if wait > 0:
                print(f"[queue] waiting {int(wait * 1000)} ms before "
                      f"{word} so GTA registers the previous cheat",
                      flush=True)
                time.sleep(wait)
    ok = type_word(word, dry_run=dry_run, console=console,
                   console_key_mode=console_key_mode,
                   console_delay_ms=console_delay_ms,
                   wake=wake, wake_delay_ms=wake_delay_ms)
    if timing is not None:
        timing["last_cheat_end"] = time.monotonic()
    return ok


def handle(word: str, dry_run: bool, console: bool = True,
           console_key_mode: str = "scancode",
           console_delay_ms: int = DEFAULT_CONSOLE_DELAY_MS,
           wake: bool = True,
           wake_delay_ms: int = DEFAULT_WAKE_DELAY_MS,
           combo_delay_ms: int = DEFAULT_COMBO_DELAY_MS,
           timing=None, source_ip=None) -> str:
    word = word.strip().upper()
    device = f"device {source_ip}" if source_ip else "device"
    if not word:
        return "IGNORED empty"
    if word == "PING":
        state, exe = detect_game()
        print(f"[ping] {device}: connection test OK "
              f"(listener v{LISTENER_VERSION}, game: {state}"
              + (f" {exe}" if exe else "") + ")", flush=True)
        _update_status(game=state, game_exe=exe,
                       last_event=f"PING from {source_ip or 'unknown'}")
        # Backward compatible: old apps see the leading PONG and
        # ignore the extra listener=/game= fields.
        return f"PONG listener={LISTENER_VERSION} game={state}"
    if word not in ALLOWED:
        print(f"[ignored] {device}: unknown word: {word!r}", flush=True)
        return "IGNORED unknown"
    print(f"[cheat] {device}: {word} requested", flush=True)
    if _type_cheat_queued(word, dry_run, console=console,
                          console_key_mode=console_key_mode,
                          console_delay_ms=console_delay_ms,
                          wake=wake, wake_delay_ms=wake_delay_ms,
                          combo_delay_ms=combo_delay_ms, timing=timing):
        _update_status(
            last_cheat=word, last_cheat_time=_now_text(),
            last_cheat_device_ip=source_ip,
            last_event=f"cheat {word} "
                       f"{'logged (dry-run)' if dry_run or sys.platform != 'win32' else 'sent'} "
                       f"for {source_ip or 'unknown'}")
        if dry_run or sys.platform != "win32":
            return f"OK {word} (dry-run)"
        return f"OK {word}"
    _update_status(last_event=f"cheat {word} FAILED to type "
                              f"for {source_ip or 'unknown'}")
    return f"ERR {word} not typed (see PC listener log)"


def parse_combo(combo_text: str):
    """Parse the word list after COMBO: -> (words, error_reply).

    Exactly one of the two is meaningful: on success error_reply is
    None and words is the validated allowlisted list; on failure
    words is None and NOTHING must be typed (all-or-nothing, so a
    combo never half-fires because of one bad word)."""
    words = [w.strip().upper() for w in combo_text.split(",")]
    if not words or all(not w for w in words):
        return None, "ERR COMBO empty"
    if len(words) > COMBO_MAX_WORDS:
        return None, f"ERR COMBO too many (max {COMBO_MAX_WORDS})"
    for word in words:
        if word not in ALLOWED:
            return None, f"ERR COMBO invalid: {word or '(empty)'}"
    return words, None


def handle_combo(words, dry_run: bool, console: bool = True,
                 console_key_mode: str = "scancode",
                 console_delay_ms: int = DEFAULT_CONSOLE_DELAY_MS,
                 wake: bool = True,
                 wake_delay_ms: int = DEFAULT_WAKE_DELAY_MS,
                 combo_delay_ms: int = DEFAULT_COMBO_DELAY_MS,
                 timing=None, source_ip=None) -> str:
    """Type a validated combo in order, one full console sequence
    per cheat, combo_delay_ms gap between sequences."""
    device = f"device {source_ip}" if source_ip else "device"
    print(f"[combo] {device}: {len(words)} cheats: "
          f"{','.join(words)}", flush=True)
    for index, word in enumerate(words, 1):
        print(f"[combo] {device}: {index}/{len(words)} {word}",
              flush=True)
        if not _type_cheat_queued(
                word, dry_run, console=console,
                console_key_mode=console_key_mode,
                console_delay_ms=console_delay_ms,
                wake=wake, wake_delay_ms=wake_delay_ms,
                combo_delay_ms=combo_delay_ms, timing=timing):
            _update_status(
                last_event=f"combo {','.join(words)} FAILED at {word} "
                           f"for {source_ip or 'unknown'}")
            return (f"ERR COMBO {word} not typed "
                    f"({index - 1}/{len(words)} done; see PC listener log)")
    reply = f"OK COMBO {len(words)} {','.join(words)}"
    if dry_run or sys.platform != "win32":
        reply += " (dry-run)"
    print(f"[combo] {device}: done: {reply}", flush=True)
    _update_status(
        last_cheat="COMBO:" + ",".join(words),
        last_cheat_time=_now_text(),
        last_cheat_device_ip=source_ip,
        last_event=f"combo {','.join(words)} "
                   f"{'logged (dry-run)' if dry_run or sys.platform != 'win32' else 'sent'} "
                   f"for {source_ip or 'unknown'}")
    return reply


def process_request(raw: str, source_ip: str, locked_ip,
                    network_mode: bool, pin,
                    dry_run: bool, failed_pin_attempts=None,
                    console: bool = True,
                    console_key_mode: str = "scancode",
                    console_delay_ms: int = DEFAULT_CONSOLE_DELAY_MS,
                    wake: bool = True,
                    wake_delay_ms: int = DEFAULT_WAKE_DELAY_MS,
                    combo_delay_ms: int = DEFAULT_COMBO_DELAY_MS,
                    timing=None, session=None,
                    is_new_connection: bool = True):
    """Apply the one-connection restriction + PIN check, then handle.

    Returns (reply, locked_ip). locked_ip is the device IP the
    listener is locked to after this request (None = not locked yet);
    it only changes when, in network mode, a not-yet-locked listener
    receives a valid PING or cheat word (with a correct PIN, if one
    is configured) - that sender becomes the one allowed device.

    Protocol lines (one per line, newline-terminated):
      "WORD" | "PING" | "COMBO:WORD1,WORD2,..." (max 10 words)
      each optionally PIN-prefixed in WiFi mode:
      "PIN <pin> WORD" | "PIN <pin> PING" |
      "PIN <pin> COMBO:WORD1,WORD2,..."
    ("COMBO WORD1,WORD2" with a space is also accepted.)
    Replies: "PONG listener=<v> game=running|none", "OK <WORD>", "OK COMBO <n> <WORD1,WORD2,...>",
    "ERR bad PIN", "ERR locked to another device",
    "ERR COMBO invalid: <word>" (nothing typed), "IGNORED ...".
    In USB/localhost mode (network_mode False) no IP lock and no PIN
    are enforced, but PIN-prefixed lines are accepted. The supplied
    PIN value is never logged.
    failed_pin_attempts is a dict {ip: count} mutated in place for
    the wrong-PIN rate limit (network mode, before locking only).
    timing/session are dicts shared across requests (cheat queue gap
    and reconnect counting); is_new_connection is False for the 2nd+
    line on one socket so reconnects are counted per connection.
    """
    tokens = raw.strip().split()
    pin_supplied = None
    malformed_pin = False
    word = None
    combo_words = None
    combo_error = None
    rest = tokens
    if tokens and tokens[0].upper() == "PIN":
        if len(tokens) >= 3:
            pin_supplied = tokens[1]
            rest = tokens[2:]
        else:
            malformed_pin = True
            rest = []
    if rest and rest[0].upper().startswith("COMBO:"):
        # Joining the rest also tolerates spaces after commas.
        combo_words, combo_error = parse_combo("".join(rest)[len("COMBO:"):])
    elif rest and rest[0].upper() == "COMBO" and len(rest) >= 2:
        combo_words, combo_error = parse_combo("".join(rest[1:]))
    elif len(rest) == 1:
        word = rest[0].upper()
    elif pin_supplied is not None and rest:
        # "PIN <pin> <junk junk>": malformed, and never log the raw
        # line because it contains a PIN value.
        malformed_pin = True

    # 1. One-connection lock: once locked (first valid device, or
    #    --allow-ip), every other IP is rejected outright.
    if network_mode and locked_ip is not None and source_ip != locked_ip:
        print(f"[rejected] {source_ip}: locked to another device "
              f"({locked_ip}); restart the listener to change device",
              flush=True)
        return "ERR locked to another device", locked_ip

    # 2. PIN check (network mode with a PIN configured: random by
    #    default, fixed with --pin). A bad or missing PIN never locks
    #    the listener to that sender. Constant-time comparison.
    if network_mode and pin:
        if failed_pin_attempts is None:
            failed_pin_attempts = {}
        if (locked_ip is None
                and failed_pin_attempts.get(source_ip, 0)
                >= MAX_PIN_ATTEMPTS):
            print(f"[rejected] {source_ip}: blocked after "
                  f"{MAX_PIN_ATTEMPTS} wrong PIN attempts "
                  "(restart the listener to reset)", flush=True)
            return "ERR too many PIN attempts", locked_ip
        if (malformed_pin or pin_supplied is None
                or not hmac.compare_digest(pin_supplied, pin)):
            if locked_ip is None:
                attempts = failed_pin_attempts.get(source_ip, 0) + 1
                failed_pin_attempts[source_ip] = attempts
                print(f"[rejected] {source_ip}: bad or missing PIN "
                      f"(attempt {attempts}/{MAX_PIN_ATTEMPTS}; not "
                      "counted as the locked device)", flush=True)
                if attempts >= MAX_PIN_ATTEMPTS:
                    print(f"[blocked] {source_ip}: blocked for this "
                          "session after too many wrong PIN attempts; "
                          "restart the listener to reset", flush=True)
            else:
                print(f"[rejected] {source_ip}: bad or missing PIN",
                      flush=True)
            return "ERR bad PIN", locked_ip
        # Correct PIN from a not-yet-locked device clears its count.
        if locked_ip is None:
            failed_pin_attempts.pop(source_ip, None)
    elif pin_supplied is not None:
        # App sent a PIN but none is required here: accept and ignore
        # it, so a PIN left set in the app never breaks USB mode or a
        # listener started without --pin.
        if network_mode:
            print(f"[pin] note: {source_ip} sent a PIN but no PIN is "
                  "required on this listener; ignoring PIN",
                  flush=True)
        else:
            print(f"[pin] note: {source_ip} sent a PIN; PIN is not "
                  "required in USB mode, ignoring PIN", flush=True)

    # 3. Only a valid PING, allowlisted cheat or fully-valid combo
    #    counts for locking. Empty/unknown/malformed/invalid-combo
    #    lines are rejected/ignored without locking, as before.
    if malformed_pin:
        # Never log the raw line here: it may contain a PIN value.
        print(f"[ignored] {source_ip}: malformed PIN line "
              "(expected 'PIN <pin> <WORD>' or "
              "'PIN <pin> COMBO:<WORD>,<WORD>')", flush=True)
        return "IGNORED unknown", locked_ip
    if combo_error is not None:
        print(f"[rejected] {source_ip}: {combo_error} "
              "(combo not typed, not counted as locked device)",
              flush=True)
        return combo_error, locked_ip
    if combo_words is None and (
            word is None or (word != "PING" and word not in ALLOWED)):
        return handle(raw if word is None else word, dry_run,
                      console=console,
                      console_key_mode=console_key_mode,
                      console_delay_ms=console_delay_ms,
                      wake=wake, wake_delay_ms=wake_delay_ms,
                      combo_delay_ms=combo_delay_ms,
                      timing=timing, source_ip=source_ip), locked_ip

    # 4. First valid device in network mode becomes the locked one.
    #    Later valid connections from that same IP (correct PIN) are
    #    auto-reconnects: always accepted, counted and logged, so a
    #    WiFi drop / app restart never needs a listener restart.
    if network_mode:
        if session is None:
            session = {}
        if locked_ip is None:
            locked_ip = source_ip
            session["connections_from_locked"] = 1
            print(f"[lock] locked to device {locked_ip} (first valid "
                  "connection). Other IPs will be rejected; restart "
                  "the listener to reset / change device. "
                  "Reconnects from this IP are accepted automatically.",
                  flush=True)
            _update_status(locked_device_ip=locked_ip,
                           last_connection_ip=source_ip,
                           valid_connections=1,
                           last_event=f"locked to device {locked_ip}")
        elif is_new_connection:
            count = session.get("connections_from_locked", 0) + 1
            session["connections_from_locked"] = count
            pin_note = " + correct PIN" if pin else ""
            if count > 1:
                print(f"[reconnect] device {source_ip} reconnected "
                      f"(valid connection #{count} this session; "
                      f"same locked IP{pin_note} accepted)",
                      flush=True)
            else:
                print(f"[connect] locked device {source_ip} connected "
                      f"(first valid connection{pin_note})",
                      flush=True)
            _update_status(locked_device_ip=locked_ip,
                           last_connection_ip=source_ip,
                           valid_connections=count,
                           last_event=f"device {source_ip} connected "
                                      f"(valid connection #{count})")

    if combo_words is not None:
        return handle_combo(combo_words, dry_run, console=console,
                            console_key_mode=console_key_mode,
                            console_delay_ms=console_delay_ms,
                            wake=wake, wake_delay_ms=wake_delay_ms,
                            combo_delay_ms=combo_delay_ms,
                            timing=timing, source_ip=source_ip), locked_ip
    return handle(word, dry_run, console=console,
                  console_key_mode=console_key_mode,
                  console_delay_ms=console_delay_ms,
                  wake=wake, wake_delay_ms=wake_delay_ms,
                  combo_delay_ms=combo_delay_ms,
                  timing=timing, source_ip=source_ip), locked_ip


def handle_connection(conn, source_id, locked_ip, network_mode, pin,
                      dry_run, failed_pin_attempts, console,
                      console_key_mode, console_delay_ms, wake,
                      wake_delay_ms, combo_delay_ms, timing, session):
    """Serve one accepted connection (TCP or Bluetooth RFCOMM).

    One or more newline-terminated lines per connection (v2.0
    sequential lines): each complete line is processed in order and
    replied to immediately, so the app can send line -> read reply ->
    send next line on the same socket, send several lines at once, or
    keep using one socket per tap (the socket then closes and we see
    EOF). After the first line, wait only briefly for another line so
    an idle open socket cannot block queued connections for long.
    source_id is the device IP (TCP) or Bluetooth address (RFCOMM);
    it is the one-device lock key either way.
    Returns (locked_ip, lines_done)."""
    buffer = b""
    lines_done = 0
    conn.settimeout(5)
    while True:
        while b"\n" in buffer:
            raw_line, buffer = buffer.split(b"\n", 1)
            if len(raw_line) > MAX_LINE_BYTES:
                reply = "ERR line too long"
            else:
                reply, locked_ip = process_request(
                    raw_line.decode("utf-8", "replace"),
                    source_id, locked_ip,
                    network_mode, pin, dry_run,
                    failed_pin_attempts=failed_pin_attempts,
                    console=console,
                    console_key_mode=console_key_mode,
                    console_delay_ms=console_delay_ms,
                    wake=wake, wake_delay_ms=wake_delay_ms,
                    combo_delay_ms=combo_delay_ms,
                    timing=timing, session=session,
                    is_new_connection=(lines_done == 0))
            lines_done += 1
            try:
                conn.sendall((reply + "\n").encode("utf-8"))
            except OSError:
                buffer = b""
                break
        if len(buffer) > MAX_LINE_BYTES:
            try:
                conn.sendall(b"ERR line too long\n")
            except OSError:
                pass
            break
        conn.settimeout(5 if lines_done == 0 else 1.5)
        try:
            chunk = conn.recv(1024)
        except (socket.timeout, OSError):
            chunk = b""
            if buffer.strip():
                # Partial line with no newline (old app behaviour):
                # process it as one request.
                buffer += b"\n"
                continue
            break
        if not chunk:  # EOF: app closed after its reply
            if buffer.strip():
                buffer += b"\n"
                continue
            break
        buffer += chunk
    return locked_ip, lines_done


def selftest(dry_run: bool, console: bool = True,
             console_key_mode: str = "scancode",
             console_delay_ms: int = DEFAULT_CONSOLE_DELAY_MS,
             wake: bool = True,
             wake_delay_ms: int = DEFAULT_WAKE_DELAY_MS) -> int:
    print("Self-test: focus Notepad (or GTA V) now.")
    print(f"sizeof(INPUT) = {ctypes.sizeof(INPUT)} bytes "
          f"(expected {40 if ctypes.sizeof(ctypes.c_void_p) == 8 else 28} "
          "on this Python)")
    for n in (3, 2, 1):
        seq = "`~ + PAINKILLER + Enter" if console else "PAINKILLER"
        if wake:
            seq = f"Ctrl(wake) + {seq}"
        print(f"Sending {seq} in {n}...", flush=True)
        time.sleep(1)
    ok = type_word("PAINKILLER", dry_run, console=console,
                   console_key_mode=console_key_mode,
                   console_delay_ms=console_delay_ms,
                   wake=wake, wake_delay_ms=wake_delay_ms)
    if ok and not dry_run and sys.platform == "win32":
        print("Self-test done: in Notepad you should see `PAINKILLER "
              "followed by Enter (new line; the Ctrl wake key types "
              "nothing) - the scan-code grave "
              "key still produces a ` character there; in GTA V the "
              "cheat console should have opened and activated "
              "PAINKILLER.")
    elif ok:
        print("Self-test done (dry-run/non-Windows: nothing typed).")
    else:
        print("Self-test FAILED: keystrokes were not inserted. "
              "See the error above.")
    return 0 if ok else 1


def local_lan_ips() -> list:
    """This PC's LAN IPv4 addresses (stdlib enumeration only).

    Collects addresses for the local hostname, drops loopback and
    link-local entries, and puts private (home-network) addresses
    first. Returns [] if none can be determined.
    """
    candidates = set()
    try:
        hostname = socket.gethostname()
    except OSError:
        hostname = ""
    if hostname:
        try:
            for info in socket.getaddrinfo(hostname, None,
                                           socket.AF_INET):
                candidates.add(info[4][0])
        except OSError:
            pass
        try:
            candidates.add(socket.gethostbyname(hostname))
        except OSError:
            pass
    # Fallback/supplement: the source address the OS would use for
    # outbound traffic. A UDP "connect" sends no packets; it only
    # picks a route/interface. Helps when the hostname resolves to
    # loopback only.
    try:
        probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            probe.connect(("8.8.8.8", 80))
            candidates.add(probe.getsockname()[0])
        finally:
            probe.close()
    except OSError:
        pass
    usable = []
    for text in candidates:
        try:
            addr = ipaddress.ip_address(text)
        except ValueError:
            continue
        if addr.is_loopback or addr.is_link_local or addr.is_unspecified:
            continue
        usable.append(addr)
    # Most likely home-WiFi address first: 192.168.x.x, then other
    # private ranges, then anything else; stable order within each.
    def rank(addr):
        if addr in ipaddress.ip_network("192.168.0.0/16"):
            return 0
        if addr.is_private:
            return 1
        return 2
    usable.sort(key=lambda a: (rank(a), str(a)))
    return [str(a) for a in usable]


def is_loopback_host(host: str) -> bool:
    if host.lower() == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def run_bluetooth_listener(args, console, wake) -> int:
    """Bluetooth RFCOMM mode (v2.6, best-effort, untested on real
    Windows Bluetooth). One client at a time; same protocol lines,
    allowlist, combos and one-device lock as WiFi, but no PIN -
    Windows pairing is the trust step. The lock key is the first
    device Bluetooth address to send a valid PING/cheat; after a
    disconnect the next connection is accepted (reconnects from the
    locked address always work; other addresses are rejected until
    the listener restarts)."""
    try:
        server = create_bluetooth_server(BLUETOOTH_RFCOMM_CHANNEL)
    except RuntimeError as e:
        print(f"ERROR: Bluetooth mode unavailable: {e}")
        print("Check: Bluetooth is turned ON in Windows Settings,")
        print("this PC has a Bluetooth adapter, and the phone/tablet")
        print("is paired with this PC (Settings -> Bluetooth &")
        print("devices -> Add device). Then run this again.")
        print("USB and WiFi modes are unaffected - use")
        print("START-CHEAT-PAD.bat or START-CHEAT-PAD-WIFI.bat.")
        return 1
    locked_addr = None
    failed_pin_attempts = {}
    timing = {}
    session = {}
    game, game_exe = detect_game()
    _enable_status({
        "state": "running",
        "listener_version": LISTENER_VERSION,
        "game": game,
        "game_exe": game_exe,
        "mode": "Bluetooth" + (" (dry-run)" if args.dry_run else ""),
        "bind": f"Bluetooth RFCOMM channel {BLUETOOTH_RFCOMM_CHANNEL} "
                f"(SPP {BLUETOOTH_SPP_UUID})",
        "pc_lan_ips": [],
        "port": BLUETOOTH_RFCOMM_CHANNEL,
        "pin_required": "no (paired Bluetooth device; "
                        "one-device address lock)",
        "locked_device_ip": None,
        "last_connection_ip": None,
        "valid_connections": 0,
        "last_cheat": None,
        "last_cheat_time": None,
        "last_cheat_device_ip": None,
        "last_event": "Bluetooth listener started",
    })
    if not args.no_auto_update:
        check_for_update()
    print("=" * 56)
    print(f" GTA CHEAT PAD listener running (v{LISTENER_VERSION})")
    print(" Mode: Bluetooth (RFCOMM/SPP, best-effort)")
    print(f" Listening on RFCOMM channel {BLUETOOTH_RFCOMM_CHANNEL} "
          f"(SPP UUID {BLUETOOTH_SPP_UUID})")
    print(" Pair this PC with your phone/tablet FIRST in Windows")
    print(" Settings -> Bluetooth & devices, then in the app choose")
    print(" Bluetooth mode and select this PC. No PIN: pairing is")
    print(" the trust step. The first device to send a valid PING")
    print(" or cheat locks the listener to its Bluetooth address;")
    print(" other devices are rejected until you restart this")
    print(" listener. One client at a time; reconnects from the")
    print(" locked device are accepted automatically.")
    print(f" Game: {game}" + (f" ({game_exe})" if game_exe else "")
          + " - process check only, cannot tell story mode from")
    print("  GTA Online. STORY MODE ONLY (Online cheats = ban risk).")
    if args.allow_ip or args.pin or args.no_pin or args.no_qr or args.host:
        print(" NOTE: --wifi/--host/--port/--allow-ip/--pin/--no-pin/"
              "--no-qr do not apply in Bluetooth mode and are ignored.")
    if args.dry_run or sys.platform != "win32":
        print(" DRY-RUN mode: cheats are logged, not typed.")
    wake_part = "Ctrl(wake) + " if wake else ""
    print(" Sequence: " + (
        f"{wake_part}`~ + cheat + Enter (GTA console, key mode "
        f"{args.console_key_mode}, {args.console_delay_ms} ms pause"
        + (f", wake pause {args.wake_delay_ms} ms" if wake else "")
        + ")"
        if console else f"{wake_part}cheat word only (--no-console)"))
    print(f" Combos: COMBO:WORD1,WORD2 lines type in order with a "
          f"{args.combo_delay_ms} ms gap between cheats.")
    print(" Keep GTA V (story mode) focused, then tap a cheat")
    print(" on your Android device. Press Ctrl+C to stop.")
    print(f" Status file: {_status_file_path()}")
    print(" Console commands in this window: status / update / "
          "help / quit")
    print("=" * 56, flush=True)
    _start_console_thread({
        "network_mode": False,
        "mode": "bluetooth",
        "pin": None,
        "pin_is_random": False,
        "lan_ips": [],
        "port": BLUETOOTH_RFCOMM_CHANNEL,
    })
    try:
        while not _QUIT_EVENT.is_set():
            try:
                conn, addr = server.accept()
            except socket.timeout:
                continue
            except OSError as e:
                print(f"[bluetooth] accept failed: {e} - waiting for "
                      "the next connection (Ctrl+C to stop)",
                      flush=True)
                time.sleep(0.5)
                continue
            source = str(addr[0]) if addr else "unknown"
            print(f"[conn] Bluetooth connection from {source}",
                  flush=True)
            _update_status(last_connection_ip=source,
                           last_event=f"Bluetooth connection from "
                                      f"{source}")
            with conn:
                locked_addr, lines_done = handle_connection(
                    conn, source, locked_addr, True, None,
                    args.dry_run,
                    failed_pin_attempts=failed_pin_attempts,
                    console=console,
                    console_key_mode=args.console_key_mode,
                    console_delay_ms=args.console_delay_ms,
                    wake=wake, wake_delay_ms=args.wake_delay_ms,
                    combo_delay_ms=args.combo_delay_ms,
                    timing=timing, session=session)
            print(f"[disconnect] Bluetooth device {source} "
                  f"disconnected ({lines_done} request line(s) this "
                  "connection); waiting for the next connection",
                  flush=True)
            _update_status(last_connection_ip=source,
                           locked_device_ip=locked_addr,
                           last_event=f"Bluetooth device {source} "
                                      "disconnected")
    except KeyboardInterrupt:
        print("\nStopped. Bye!")
    finally:
        _update_status(state="stopped",
                       locked_device_ip=locked_addr,
                       last_event="Bluetooth listener stopped")
        server.close()
    if _QUIT_EVENT.is_set():
        print("Stopped. Bye!")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="GTA Cheat Pad PC listener")
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--host", default=None,
                        help="address to bind (default: 127.0.0.1, "
                             "USB/ADB-reverse mode only - not reachable "
                             "from the network)")
    parser.add_argument("--wifi", action="store_true",
                        help="WiFi mode: bind 0.0.0.0 so the app can "
                             "connect over your home WiFi to this PC's "
                             "LAN IP (no USB/adb needed). Trusted home "
                             "WiFi only. An explicit --host overrides "
                             "the bind address. One-connection "
                             "restriction applies: the first device IP "
                             "to send a valid PING/cheat locks the "
                             "listener; other IPs are rejected until "
                             "the listener is restarted.")
    parser.add_argument("--allow-ip", default=None, metavar="IP",
                        help="WiFi mode only: pre-lock the listener to "
                             "this one device IP address (e.g. "
                             "192.168.1.50); all other IPs are rejected "
                             "with 'ERR locked to another device'. "
                             "Overrides first-device learning. Ignored "
                             "in USB/localhost mode.")
    parser.add_argument("--pin", default=None, metavar="CODE",
                        help="WiFi mode only: require this FIXED PIN "
                             "instead of the default random 6-digit "
                             "pairing PIN shown on the PC at startup. "
                             "Each line must be 'PIN <code> <WORD>' "
                             "(enter the same PIN in the app). "
                             "Wrong/missing PIN is rejected with "
                             "'ERR bad PIN', does not lock the "
                             "listener, and 5 wrong attempts from one "
                             "IP block it for the session. Ignored in "
                             "USB/localhost mode.")
    parser.add_argument("--no-pin", action="store_true",
                        help="WiFi mode only: disable the pairing PIN "
                             "(NOT recommended - anyone on the WiFi "
                             "could connect first and lock the "
                             "listener). Plain words are accepted and "
                             "a PIN sent by the app is ignored. "
                             "Ignored in USB/localhost mode.")
    parser.add_argument("--no-qr", action="store_true",
                        help="WiFi mode only: do not show the pairing "
                             "QR code at startup (by default a QR "
                             "encoding gtacheatpad://pair?ip=<PC IP>"
                             "&port=<port>&pin=<PIN> is printed for "
                             "the app to scan; IP/PIN text is still "
                             "shown). Ignored in USB/localhost mode.")
    parser.add_argument("--combo-delay-ms", type=int,
                        default=DEFAULT_COMBO_DELAY_MS,
                        help="minimum gap in ms between cheat "
                             "sequences in a COMBO / rapid sequential "
                             "requests (default: 800)")
    parser.add_argument("--bluetooth", action="store_true",
                        help="Bluetooth mode (v2.6, best-effort): "
                             "RFCOMM/SPP server on channel 1 (SPP "
                             "UUID 00001101-0000-1000-8000-"
                             "00805F9B34FB) for a phone/tablet already "
                             "paired with this PC in Windows "
                             "Bluetooth settings; then select this "
                             "PC in the app's Bluetooth mode. No "
                             "PIN (pairing is the trust step); "
                             "locks to the first device address. "
                             "Cannot be combined with --wifi.")
    parser.add_argument("--no-auto-update", action="store_true",
                        help="do not check GitHub for a newer "
                             "listener at startup (v2.6; the "
                             "console 'update' command still works)")
    parser.add_argument("--dry-run", action="store_true",
                        help="log cheats without typing them")
    parser.add_argument("--selftest", action="store_true",
                        help="send `~ + PAINKILLER + Enter once after a "
                             "3s countdown, then exit (focus Notepad to "
                             "verify)")
    parser.add_argument("--no-console", action="store_true",
                        help="type only the cheat word, without the "
                             "grave/tilde console key and Enter")
    parser.add_argument("--console-key-mode",
                        choices=["scancode", "vk", "both"],
                        default="scancode",
                        help="how the grave/tilde console key is sent "
                             "(default: scancode 0x29, held 100 ms - "
                             "most reliable in GTA V, including "
                             "controller play)")
    parser.add_argument("--console-delay-ms", type=int,
                        default=DEFAULT_CONSOLE_DELAY_MS,
                        help="pause in ms after the console key before "
                             "typing the cheat word (default: 0, no pause)")
    parser.add_argument("--no-wake", action="store_true",
                        help="do not send the Left Ctrl wake key before "
                             "the console key (wake is needed when "
                             "playing with a controller: GTA V ignores "
                             "the first keyboard event)")
    parser.add_argument("--wake-delay-ms", type=int,
                        default=DEFAULT_WAKE_DELAY_MS,
                        help="pause in ms after the wake key before "
                             "the console key (default: 200)")
    args = parser.parse_args()

    if args.allow_ip is not None:
        try:
            allow_addr = ipaddress.ip_address(args.allow_ip.strip())
        except ValueError:
            parser.error(f"--allow-ip {args.allow_ip!r} is not a valid "
                         "IP address (expected e.g. 192.168.1.50)")
        if not isinstance(allow_addr, ipaddress.IPv4Address):
            parser.error("--allow-ip must be an IPv4 address "
                         "(e.g. 192.168.1.50); this listener is IPv4-only")
        args.allow_ip = str(allow_addr)
    if args.bluetooth and args.wifi:
        parser.error("--bluetooth and --wifi cannot be used together "
                     "(pick one connection mode)")
    if args.pin is not None and args.no_pin:
        parser.error("--pin and --no-pin cannot be used together")
    if args.pin is not None and (
            not args.pin or any(ch.isspace() for ch in args.pin)):
        parser.error("--pin must be a non-empty code with no spaces "
                     "(e.g. --pin 123456)")
    if args.combo_delay_ms < 0:
        parser.error("--combo-delay-ms must be 0 or more")

    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    console = not args.no_console
    wake = not args.no_wake
    if args.selftest:
        return selftest(args.dry_run, console=console,
                        console_key_mode=args.console_key_mode,
                        console_delay_ms=args.console_delay_ms,
                        wake=wake, wake_delay_ms=args.wake_delay_ms)
    if args.bluetooth:
        return run_bluetooth_listener(args, console, wake)

    # Bind address: explicit --host wins; --wifi means all interfaces;
    # otherwise loopback only, so USB mode stays unreachable from LAN.
    if args.host is not None:
        host = args.host
    elif args.wifi:
        host = "0.0.0.0"
    else:
        host = "127.0.0.1"
    # Network-exposed whenever WiFi mode is on or a non-loopback
    # address is bound: show the LAN IPs and the security warning.
    network_mode = args.wifi or not is_loopback_host(host)
    mode_name = "WiFi" if network_mode else "USB (ADB reverse tunnel)"
    # One-connection lock state (network mode only). --allow-ip
    # pre-locks; otherwise the first valid PING/cheat locks to its
    # sender IP. Restarting the listener is the only reset.
    locked_ip = args.allow_ip if network_mode else None
    # Pairing PIN (network mode only): fixed --pin wins; --no-pin
    # disables; otherwise a fresh random 6-digit PIN per start.
    pin_is_random = False
    if not network_mode or args.no_pin:
        effective_pin = None
    elif args.pin:
        effective_pin = args.pin
    else:
        effective_pin = f"{secrets.randbelow(10 ** PIN_LENGTH):0{PIN_LENGTH}d}"
        pin_is_random = True
    failed_pin_attempts = {}
    timing = {}   # cheat queue: last sequence end (combo gap)
    session = {}  # reconnect counting for the locked device

    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        server.bind((host, args.port))
    except OSError as e:
        print(f"ERROR: cannot listen on {host}:{args.port}: {e}")
        print("First check: is another copy of this listener already")
        print("running in another window? Close it, then try again.")
        print("Otherwise another app may be using this port, or Windows")
        print("may have reserved it (WinError 10013).")
        print("If needed, use a different port in BOTH places: the app's")
        print("Port field and 'set PORT=' in the START-CHEAT-PAD*.bat")
        print("file you launched (the USB .bat also passes it to the")
        print("adb reverse tunnel automatically).")
        return 1
    server.listen(16)  # queue rapid sequential connections
    # Short accept timeout so the console 'quit' command is noticed
    # promptly; queued connections are unaffected.
    server.settimeout(0.5)

    lan_ips = local_lan_ips() if network_mode else []
    if not network_mode:
        pin_required_text = "no (USB/localhost mode)"
    elif effective_pin:
        pin_required_text = ("yes (random PIN, shown in this window "
                             "only)" if pin_is_random else
                             "yes (fixed --pin)")
    else:
        pin_required_text = "no (DISABLED with --no-pin)"
    _game_at_start, _game_exe_at_start = detect_game()
    _enable_status({
        "state": "running",
        "listener_version": LISTENER_VERSION,
        "game": _game_at_start,
        "game_exe": _game_exe_at_start,
        "mode": mode_name + (" (dry-run)" if args.dry_run else ""),
        "bind": f"{host}:{args.port}",
        "pc_lan_ips": lan_ips,
        "port": args.port,
        "pin_required": pin_required_text,
        "locked_device_ip": locked_ip,
        "last_connection_ip": None,
        "valid_connections": 0,
        "last_cheat": None,
        "last_cheat_time": None,
        "last_cheat_device_ip": None,
        "last_event": ("listener started"
                       + (f", pre-locked to {locked_ip} (--allow-ip)"
                          if locked_ip else "")),
    })

    if not args.no_auto_update:
        check_for_update()
    print("=" * 56)
    print(f" GTA CHEAT PAD listener running (v{LISTENER_VERSION})")
    print(f" Mode: {mode_name}")
    print(f" Listening on {host}:{args.port}")
    _game_now, _game_exe_now = detect_game()
    print(f" Game: {_game_now}"
          + (f" ({_game_exe_now})" if _game_exe_now else "")
          + " - process check only, cannot tell story mode from")
    print("  GTA Online. STORY MODE ONLY (Online cheats = ban risk).")
    if network_mode:
        if lan_ips:
            print(" Enter this PC's IP address in the app (WiFi mode):")
            for ip in lan_ips:
                print(f"   {ip}   (port {args.port})")
            if len(lan_ips) > 1:
                print(" (Several addresses found - usually the first,")
                print("  192.168.x.x one, is your home WiFi.)")
        else:
            print(" Could not detect this PC's LAN IP automatically.")
            print(" Run 'ipconfig' in a Command Prompt and enter the")
            print(f" IPv4 Address of your WiFi adapter in the app "
                  f"(port {args.port}).")
        print(" SECURITY: WiFi mode is reachable by other devices on")
        print(" this network. Use it ONLY on a trusted home WiFi -")
        print(" never on public/shared WiFi. Only the allowlisted")
        print(f" cheat words ({len(ALLOWED)}) are ever typed; anything")
        print(" else sent to this listener is ignored.")
        print(" One-connection restriction: ON")
        if args.allow_ip:
            print(f"  Locked to device IP {args.allow_ip} only "
                  "(--allow-ip).")
            print("  Connections from any other IP are rejected.")
            print("  To allow a different device, restart the listener")
            print("  with that device's --allow-ip (or without it).")
        else:
            print("  Not locked yet: the FIRST device to send a valid")
            print("  PING or cheat (with the correct PIN) becomes the")
            print("  only allowed device;")
            print("  other IPs are then rejected. Connect from your")
            print("  device first. To change device, restart this")
            print("  listener (Ctrl+C, run again), then connect from")
            print("  the new device first.")
        if effective_pin and pin_is_random:
            print_pin_box(effective_pin)
            print("  A new random PIN is generated every time this")
            print("  listener starts. Wrong/missing PIN is rejected")
            print("  and does not lock; 5 wrong attempts from one IP")
            print("  block that IP until the listener is restarted.")
        elif effective_pin:
            print(" PIN: REQUIRED (fixed --pin set). Enter the same")
            print("  PIN in the app; wrong/missing PIN is rejected")
            print("  and does not lock the listener to that device.")
            print("  5 wrong attempts from one IP block it for the")
            print("  session (restart listener to reset).")
        else:
            print(" PIN: DISABLED (--no-pin). WARNING: anyone on this")
            print("  WiFi could connect first and lock the listener")
            print("  to their device. Remove --no-pin to get a random")
            print("  pairing PIN shown here at startup.")
        # QR pairing (v2.0): primary LAN IP + port + PIN.
        if args.no_qr:
            print(" QR pairing: not shown at startup (--no-qr); enter")
            print("  the IP, port and PIN above in the app manually,")
            print("  or type 'qr' in this window to show it on demand.")
        elif lan_ips:
            print_pairing_qr(pairing_payload(lan_ips[0], args.port,
                                             effective_pin))
            if len(lan_ips) > 1:
                print("  (QR uses the first IP above; if scanning "
                      "does not")
                print("   connect, enter another listed IP manually.)")
        else:
            print(" QR pairing: unavailable (no LAN IP detected);")
            print("  enter the IP from ipconfig and the PIN above.")
    else:
        print(" USB mode: reachable only via the ADB reverse tunnel")
        print(" (app connects to 127.0.0.1 on the device).")
        print(" One-connection lock and PIN are not applied in USB")
        print(" mode (localhost only); PIN-prefixed lines from the")
        print(" app are accepted and the PIN is ignored.")
        if args.allow_ip or args.pin or args.no_pin or args.no_qr:
            ignored = " and ".join(
                name for name, value in (("--allow-ip", args.allow_ip),
                                         ("--pin", args.pin),
                                         ("--no-pin", args.no_pin),
                                         ("--no-qr", args.no_qr)) if value)
            print(f" NOTE: {ignored} given but IGNORED in USB mode - "
                  "add --wifi to enforce it.")
    if args.dry_run or sys.platform != "win32":
        print(" DRY-RUN mode: cheats are logged, not typed.")
    wake_part = (f"Ctrl(wake) + " if wake else "")
    print(" Sequence: " + (
        f"{wake_part}`~ + cheat + Enter (GTA console, key mode "
        f"{args.console_key_mode}, {args.console_delay_ms} ms pause"
        + (f", wake pause {args.wake_delay_ms} ms" if wake else "")
        + ")"
        if console else f"{wake_part}cheat word only (--no-console)"))
    print(f" Combos: COMBO:WORD1,WORD2 lines type in order with a "
          f"{args.combo_delay_ms} ms gap between cheats.")
    print(" Keep GTA V (story mode) focused, then tap a cheat")
    print(" on your Android device. Press Ctrl+C to stop.")
    print(f" Status file: {_status_file_path()}")
    print(" Console commands in this window: status / pin / qr / "
          "update / help / quit")
    print("  (autostarted minimised? Restore this window from the")
    print("   taskbar, then type pin or qr to see the pairing info.)")
    print("=" * 56, flush=True)
    _start_console_thread({
        "network_mode": network_mode,
        "mode": "wifi" if network_mode else "usb",
        "pin": effective_pin,
        "pin_is_random": pin_is_random,
        "lan_ips": lan_ips,
        "port": args.port,
    })

    try:
        while not _QUIT_EVENT.is_set():
            try:
                conn, addr = server.accept()
            except socket.timeout:
                continue
            print(f"[conn] connection from {addr[0]}:{addr[1]}",
                  flush=True)
            _update_status(
                last_connection_ip=addr[0],
                last_event=f"connection from {addr[0]}")
            with conn:
                locked_ip, lines_done = handle_connection(
                    conn, addr[0], locked_ip, network_mode,
                    effective_pin, args.dry_run,
                    failed_pin_attempts=failed_pin_attempts,
                    console=console,
                    console_key_mode=args.console_key_mode,
                    console_delay_ms=args.console_delay_ms,
                    wake=wake, wake_delay_ms=args.wake_delay_ms,
                    combo_delay_ms=args.combo_delay_ms,
                    timing=timing, session=session)
            print(f"[disconnect] device {addr[0]} disconnected "
                  f"({lines_done} request line(s) this connection)",
                  flush=True)
            _update_status(
                last_connection_ip=addr[0],
                locked_device_ip=locked_ip,
                last_event=f"device {addr[0]} disconnected")
    except KeyboardInterrupt:
        print("\nStopped. Bye!")
    finally:
        _update_status(state="stopped",
                       locked_device_ip=locked_ip,
                       last_event="listener stopped")
        server.close()
    if _QUIT_EVENT.is_set():
        print("Stopped. Bye!")
    return 0


if __name__ == "__main__":
    sys.exit(main())
