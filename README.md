# Grab

A small, pretty desktop front-end for [yt-dlp](https://github.com/yt-dlp/yt-dlp).
Paste one or more links, pick a quality preset and output folder, and hit
**Download**. Each link gets its own live row with a progress bar, speed, ETA
and status.

Works with **YouTube**, **Facebook**, **Instagram**, **TikTok** and ~1,800
other sites. Login support (browser cookies or `cookies.txt`) covers private /
group Facebook videos, Instagram, and age-restricted or region-locked content.

![screenshot](screenshots/grab.png)

## Features

- Paste multiple links at once (one per line)
- Quality presets: best MP4, up-to-1080p MP4, audio → MP3, audio (best)
- Live progress bars with speed + ETA
- **Login** dropdown (Firefox, LibreWolf, Chrome, Chromium, Brave, Edge, Opera,
  Vivaldi, or a `cookies.txt` file) for private/age-restricted videos
- Optional **launch at startup**
- Per-link Open / Retry / Cancel

## Requirements

- Python 3 with **PySide6**
- `yt-dlp` (any recent version)
- `ffmpeg`

## Install

### Coverage matrix

| Distro family              | Format     | Command                                          |
| -------------------------- | ---------- | ------------------------------------------------ |
| Debian / Ubuntu / Mint     | `.deb`     | `sudo apt install ./grab_1.0.0_all.deb`          |
| Fedora                     | `.rpm`     | `sudo dnf install ./grab-1.0.0-1.noarch.rpm`     |
| RHEL / Rocky / Alma        | `.rpm`     | `sudo dnf install ./grab-1.0.0-1.noarch.rpm`     |
| openSUSE Leap / Tumbleweed | `.rpm`     | `sudo zypper install ./grab-1.0.0-1.noarch.rpm`  |
| Arch / Manjaro / Endeavour | `PKGBUILD` | `makepkg -si` (from `arch/`)                     |
| NixOS / Nix                | flake      | `nix run github:VanguardArts/grab`               |
| Universal                  | Flatpak    | see `packaging/flatpak/`                         |
| Universal (portable)       | AppImage   | see `scripts/build-appimage.sh`                  |
| Any Linux (no root)        | portable   | `./install.sh`                                   |

Prebuilt `.deb` and `.rpm` are attached to each
[GitHub release](https://github.com/VanguardArts/grab/releases).

### Portable (any distro, no root)

```bash
./install.sh            # installs to ~/.local
./install.sh --autostart   # also launch at login
PREFIX=/usr/local ./install.sh   # install system-wide
./uninstall.sh          # removes it
```

Then run `grab`, or launch **Grab** from your app menu.

### Launch at startup

Three equivalent ways:

```bash
./scripts/enable-autostart.sh    # or ./scripts/disable-autostart.sh
make autostart                   # or `make no-autostart`
```

…or toggle the in-app **"Launch at startup"** checkbox.

## Login for private / age-restricted videos

Select a browser from the **Login** dropdown before downloading. Grab reads
cookies straight from that browser (Firefox, LibreWolf, Chrome, …). For
LibreWolf, Grab auto-discovers the `~/.librewolf` profile; if that fails, export
your cookies to a `cookies.txt` file (the *"cookies.txt file…"* option) — many
browser extensions can do this.

## Building from source

```bash
make icons        # rasterize packaging/grab.svg into hicolor PNGs (needs cairosvg)
make screenshots  # render screenshots (needs PySide6)
make deb          # build build/deb/grab_1.0.0_all.deb
make rpm          # build build/rpm/*.rpm
```

## License

[MIT](LICENSE) — © 2026 Vanguard Arts SRL.

## Support

<https://vanguardarts.vip/> — contact via the form at
<https://vanguardarts.vip/contact>.
