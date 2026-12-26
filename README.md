# GTA Cheat Pad

Tap a cheat button on your Android tablet/phone and it is typed
instantly into GTA V on your Windows PC, over USB cable or the same
Wi-Fi. A small Python listener on the PC receives the cheat word and
types the full cheat-console sequence (Ctrl wake key, `~`, cheat
word, Enter) into the focused game window. The listener only ever
types words from a fixed allowlist of the 35 GTA V typed cheats —
anything else is ignored.

Features: all 35 GTA V Enhanced/Legacy typed cheats with artwork
tiles, pinned favourites frozen at top, search, combos, auto
PAINKILLER, cooldown timers, voice commands, QR pairing with a
random PIN, one-device lock, saved PCs, themes, stats,
export/import, and in-app updates from this repo.

**Story mode only.** Never use cheats in GTA Online — ban risk.
Cheats disable achievements/trophies for that session (normal GTA V
rule). The APK is signed with the project permanent release key for personal install, not Play Store.

## In-app updates (v2.6+)

This repo is the update server. On the `main` branch:

- `update/version.json` — latest versionCode/versionName, chunk
  count, SHA-256 of the APK, and release notes.
- `update/chunk-000.b64`, `chunk-001.b64`, ... — the APK split into
  ~900 KB base64 text chunks (text-only publishing; no binary
  releases).

The app checks
`https://raw.githubusercontent.com/Asarvath/GTA-Cheat-Pad/main/update/version.json`
on launch (and via **Check for updates** in the tools bar). If a
newer versionCode is published it shows an update banner; tapping
**Download & Install** downloads the chunks, base64-decodes them,
verifies the SHA-256 against `version.json`, and opens the Android
installer. Android still asks you to allow installs from the app
(once) and to confirm every install — nothing installs silently.

Chicken-and-egg: v2.1 is the first version with the updater, so it
must be installed manually once. The `version.json` published with
v2.1 has the same versionCode as the installed app, so no update
prompt appears until a newer version (v2.2+) is published here.

## Publishing a new version

1. Build the APK with a higher versionCode.
2. Run `make_publish.py --version-code N --version-name X.Y
   --notes "..."` to regenerate `publish/update/` chunks +
   `version.json` from the new APK.
3. Push `publish/update/*` to `update/` on `main` (delete stale
   higher-numbered chunk files from the previous version if the new
   APK needs fewer chunks), and `publish/README-update.md` to
   `README.md`.
