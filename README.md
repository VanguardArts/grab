# Grab

A small, pretty desktop front-end for [yt-dlp](https://github.com/yt-dlp/yt-dlp).
Paste one or more links, pick a quality preset and output folder, and hit
**Download**. Each link gets its own live row with a progress bar, speed, ETA
and status.

Works with **YouTube**, **Facebook**, **Instagram**, **TikTok** and ~1,800
other sites. Login support (browser cookies or `cookies.txt`) covers private /
group Facebook videos, Instagram, and age-restricted or region-locked content.

Runs on **Linux**, **Windows** and **macOS**. If `yt-dlp` is missing, Grab
offers to install it automatically — no silent failures.

## Screenshots

![Grab main window](screenshots/grab.png)

## Features

- Paste multiple links at once (one per line)
- Quality presets: best MP4, up-to-1080p MP4, audio → MP3, audio (best)
- Live progress bars with speed + ETA
- **Login** dropdown (Firefox, LibreWolf, Chrome, Chromium, Brave, Edge, Opera,
  Vivaldi, or a `cookies.txt` file) for private/age-restricted videos
- Optional **launch at startup** (works on all three platforms)
- Per-link Open / Retry / Cancel
- **Auto-installs `yt-dlp`** if it's missing (asks first)
- **Check for updates** — one click checks for new versions of both Grab and yt-dlp

## Requirements

- Python 3 with **PySide6**
- `yt-dlp` (auto-installed on first run if missing)
- `ffmpeg` (recommended, for merging video+audio and MP3 — warned about if missing)

## Install

### Linux

| Distro family              | Format     | Command                                          |
| -------------------------- | ---------- | ------------------------------------------------ |
| Debian / Ubuntu / Mint     | `.deb`     | `sudo apt install ./grab_1.2.0_all.deb`          |
| Fedora                     | `.rpm`     | `sudo dnf install ./grab-1.2.0-1.noarch.rpm`     |
| RHEL / Rocky / Alma        | `.rpm`     | `sudo dnf install ./grab-1.2.0-1.noarch.rpm`     |
| openSUSE Leap / Tumbleweed | `.rpm`     | `sudo zypper install ./grab-1.2.0-1.noarch.rpm`  |
| Arch / Manjaro / Endeavour | `PKGBUILD` | `makepkg -si` (from `arch/`)                     |
| NixOS / Nix                | flake      | `nix run github:VanguardArts/grab`               |
| Universal                  | Flatpak    | see `packaging/flatpak/`                         |
| Universal (portable)       | AppImage   | see `scripts/build-appimage.sh`                  |
| Any Linux (no root)        | portable   | `./install.sh`                                   |

Prebuilt `.deb` and `.rpm` are attached to each
[GitHub release](https://github.com/VanguardArts/grab/releases).

### Windows

A ready-to-run `grab.exe` is attached to each release. Or build it yourself:

```powershell
# in PowerShell, from the repo root
./scripts/build-windows.ps1
# → dist\grab.exe
```

Or just run from source: install Python + PySide6 + yt-dlp, then
`python app.py`.

### macOS

The 1.2.0 release has no prebuilt macOS download. Build the app on a Mac:

```bash
./scripts/build-macos.sh
# → dist/Grab.app  (+ dist/Grab-macos.zip)
```

Or run from source with `python3 app.py`.

### Portable (any Linux, no root)

```bash
./install.sh              # installs to ~/.local
./install.sh --autostart  # also launch at login
PREFIX=/usr/local ./install.sh   # install system-wide
./uninstall.sh            # removes it
```

### Launch at startup

```bash
./scripts/enable-autostart.sh    # or ./scripts/disable-autostart.sh
make autostart                   # or `make no-autostart`
```

…or toggle the in-app **"Launch at startup"** checkbox (works on Linux,
Windows and macOS).

## Uninstall

### 🐧 Linux

| Format | Uninstall |
| --- | --- |
| Debian / Ubuntu / Mint (`.deb`) | `sudo apt remove grab` (or `sudo dpkg -r grab`) |
| Fedora / RHEL (`.rpm`) | `sudo dnf remove grab` |
| openSUSE (`.rpm`) | `sudo zypper remove grab` |
| Arch / Manjaro (PKGBUILD) | `sudo pacman -R grab` |
| NixOS / Nix (flake) | `nix run` is ephemeral — leaves nothing installed |
| Flatpak | `flatpak uninstall com.vanguardarts.grab` |
| AppImage | delete the `.AppImage` file |
| Portable (`./install.sh`) | `./uninstall.sh` |

### 🪟 Windows

The release is a standalone `grab.exe` — there is no installer, so just delete
the executable (and any extracted folder).

### 🍎 macOS

`Grab.app` is standalone — drag it out of **Applications** to
the Trash.


## Login for private / age-restricted videos

Select a browser from the **Login** dropdown before downloading. Grab reads
cookies straight from that browser (Firefox, LibreWolf, Chrome, …). For
LibreWolf, Grab auto-discovers the profile; if that fails, export your cookies
to a `cookies.txt` file (the *"cookies.txt file…"* option) — many browser
extensions can do this.

## Building from source

```bash
make icons        # rasterize packaging/grab.svg into hicolor PNGs (needs cairosvg)
make screenshots  # render screenshots (needs PySide6)
make deb          # build build/deb/grab_1.2.0_all.deb
make rpm          # build build/rpm/*.rpm
```

Windows / macOS builds use PyInstaller:
`./scripts/build-windows.ps1` and `./scripts/build-macos.sh`.

## License

[MIT](LICENSE) © 2026 [Vanguard Arts SRL](https://vanguardarts.vip/).

## Vanguard Arts

Grab is made by **Vanguard Arts SRL**.

- **Website:** https://vanguardarts.vip/
- **Contact and support:** https://vanguardarts.vip/contact
