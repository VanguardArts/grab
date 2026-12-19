#!/usr/bin/env python3
"""Grab — a small desktop front-end for yt-dlp.

Paste one or more links (YouTube, Facebook, Instagram, TikTok and ~1,800 other
sites), pick a quality preset, output folder and optional login, then hit
Download.  Each link gets its own row with a live progress bar, speed, ETA and
status.  Under the hood it shells out to `yt-dlp`.

Cross-platform: runs on Linux, Windows and macOS.  If `yt-dlp` is missing, Grab
prompts to install it automatically (official standalone binary).  Login for
private / age-restricted content is supported via browser cookies or a
`cookies.txt` file.
"""

import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import threading
import urllib.request

from PySide6.QtCore import Qt, QSettings, QStandardPaths, QThread, QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QFont
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

APP_NAME = "Grab"
APP_VERSION = "1.2.0"
ORG_NAME = "Grab"

FORMATS = {
    "Best quality (MP4)": ["-f", "bv*+ba/b", "--merge-output-format", "mp4"],
    "Up to 1080p (MP4)": [
        "-f", "bv*[height<=1080]+ba/b[height<=1080]/b",
        "--merge-output-format", "mp4",
    ],
    "Audio → MP3": ["-x", "--audio-format", "mp3", "--audio-quality", "0"],
    "Audio (best)": ["-f", "ba/b"],
}

OUT_TEMPLATE = "%(title).150B [%(id)s].%(ext)s"

# "No login" is index 0; the rest map to yt-dlp browser keys (or special-cased).
LOGIN_OPTIONS = [
    "No login",
    "Firefox",
    "LibreWolf",
    "Google Chrome",
    "Chromium",
    "Brave",
    "Microsoft Edge",
    "Opera",
    "Vivaldi",
    "cookies.txt file…",
]

LOGIN_TO_BROWSER = {
    "Firefox": "firefox",
    "Google Chrome": "chrome",
    "Chromium": "chromium",
    "Brave": "brave",
    "Microsoft Edge": "edge",
    "Opera": "opera",
    "Vivaldi": "vivaldi",
}

RE_PROGRESS = re.compile(r"\[download\]\s+([\d.]+)%")
RE_SPEED = re.compile(r"at\s+([\d.]+\s*\S+/s)")
RE_ETA = re.compile(r"ETA\s+([\d:]+)")
RE_DEST = re.compile(r"Destination:\s+(.+)")
RE_MERGED = re.compile(r'Merging formats into "(.+)"')
RE_ERROR = re.compile(r"^\s*ERROR:\s*(.*)", re.M)
RE_URL = re.compile(r"https?://\S+")


# ---------------------------------------------------------------------------
# Dependency discovery + auto-install (cross-platform)
# ---------------------------------------------------------------------------

YTDLP_BASE = "https://github.com/yt-dlp/yt-dlp/releases/latest/download"


def _is_windows():
    return os.name == "nt" or sys.platform.startswith("win")


def _is_macos():
    return sys.platform == "darwin"


def _ytdlp_asset_name():
    if _is_windows():
        return "yt-dlp.exe"
    if _is_macos():
        return "yt-dlp_macos"
    return "yt-dlp"


def _ytdlp_install_dest():
    if _is_windows():
        base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
        return os.path.join(base, "grab", "yt-dlp.exe")
    return os.path.expanduser("~/.local/bin/yt-dlp")


def _executable(path):
    if not path or not os.path.isfile(path):
        return False
    if _is_windows():
        return True
    return os.access(path, os.X_OK)


def find_ytdlp() -> str:
    """Return an absolute path to yt-dlp, or "" if not found."""
    p = shutil.which("yt-dlp")
    if p:
        return p
    candidates = [_ytdlp_install_dest()]
    if not _is_windows():
        candidates += [
            os.path.expanduser("~/.local/bin/yt-dlp"),
            "/usr/local/bin/yt-dlp",
            "/opt/homebrew/bin/yt-dlp",
            "/usr/bin/yt-dlp",
        ]
    for c in candidates:
        if _executable(c):
            return c
    return ""


def find_ffmpeg() -> str:
    return shutil.which("ffmpeg") or ""


def install_ytdlp():
    """Download the official standalone yt-dlp binary. Returns (ok, message)."""
    url = f"{YTDLP_BASE}/{_ytdlp_asset_name()}"
    dest = _ytdlp_install_dest()
    try:
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        req = urllib.request.Request(url, headers={"User-Agent": "grab"})
        with urllib.request.urlopen(req, timeout=180) as resp, open(dest, "wb") as f:
            while True:
                chunk = resp.read(65536)
                if not chunk:
                    break
                f.write(chunk)
    except Exception as e:  # noqa: BLE001
        return False, str(e)

    if not _is_windows():
        try:
            os.chmod(dest, 0o755)
        except OSError:
            pass

    try:
        subprocess.run([dest, "--version"], capture_output=True, timeout=60, check=True)
    except Exception as e:  # noqa: BLE001
        return False, f"Downloaded, but it failed to run: {e}"
    return True, dest


def _parse_version(s: str):
    s = (s or "").strip().lstrip("vV")
    return tuple(int(p) for p in re.findall(r"\d+", s))


def _version_newer(a: str, b: str) -> bool:
    pa, pb = _parse_version(a), _parse_version(b)
    if not pa:
        return False
    return pa > pb


def _latest_release_tag(owner: str, repo: str) -> str:
    url = f"https://api.github.com/repos/{owner}/{repo}/releases/latest"
    req = urllib.request.Request(
        url, headers={"User-Agent": "grab", "Accept": "application/vnd.github+json"}
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return data.get("tag_name", "")


def _ytdlp_installed_version() -> str:
    exe = find_ytdlp()
    if not exe:
        return ""
    try:
        out = subprocess.run([exe, "--version"], capture_output=True, text=True, timeout=30)
        return (out.stdout or "").strip().splitlines()[-1].strip()
    except Exception:  # noqa: BLE001
        return ""


def _librewolf_profile_roots():
    if _is_windows():
        appdata = os.environ.get("APPDATA", "")
        return [
            os.path.join(appdata, "librewolf", "Profiles"),
            os.path.join(appdata, "LibreWolf", "Profiles"),
            os.path.join(appdata, "librewolf"),
        ]
    if _is_macos():
        home = os.path.expanduser("~")
        return [
            os.path.join(home, "Library", "Application Support", "LibreWolf", "Profiles"),
            os.path.join(home, "Library", "Application Support", "librewolf"),
            os.path.join(home, ".librewolf"),
        ]
    return [os.path.expanduser("~/.librewolf")]


def find_librewolf_profile():
    """Locate the default LibreWolf profile dir (Firefox-compatible)."""
    for base in _librewolf_profile_roots():
        for candidate in (base, os.path.join(base, "Profiles")):
            if not os.path.isdir(candidate):
                continue
            for name in sorted(os.listdir(candidate)):
                p = os.path.join(candidate, name)
                if os.path.isdir(p) and (
                    name.endswith(".default")
                    or os.path.exists(os.path.join(p, "cookies.sqlite"))
                ):
                    return p
    return None


# ---------------------------------------------------------------------------
# Cookies
# ---------------------------------------------------------------------------

def resolve_cookies(option: str, cookies_file: str) -> list:
    if option == "No login":
        return []
    if option == "cookies.txt file…":
        if cookies_file and os.path.isfile(cookies_file):
            return ["--cookies", cookies_file]
        return []
    if option == "LibreWolf":
        prof = find_librewolf_profile()
        if prof:
            return ["--cookies-from-browser", f"firefox:{prof}"]
        return []
    browser = LOGIN_TO_BROWSER.get(option)
    if browser:
        return ["--cookies-from-browser", browser]
    return []


# ---------------------------------------------------------------------------
# Autostart (cross-platform)
# ---------------------------------------------------------------------------

def _quote(s: str) -> str:
    if _is_windows():
        return '"' + s.replace('"', '\\"') + '"'
    return shlex.quote(s)


def autostart_exec() -> str:
    if getattr(sys, "frozen", False):
        return _quote(sys.executable)
    grab = shutil.which("grab")
    if grab:
        return grab
    return f"{_quote(sys.executable)} {_quote(os.path.abspath(__file__))}"


def _xdg_autostart_path():
    return os.path.expanduser("~/.config/autostart/grab.desktop")


def _mac_launchagent_path():
    return os.path.expanduser(
        "~/Library/LaunchAgents/com.vanguardarts.grab.plist"
    )


def _set_autostart_xdg(enabled):
    path = _xdg_autostart_path()
    if enabled:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            f.write(
                "[Desktop Entry]\n"
                "Type=Application\n"
                f"Name={APP_NAME}\n"
                f"Exec={autostart_exec()}\n"
                "X-GNOME-Autostart-enabled=true\n"
            )
    elif os.path.exists(path):
        os.remove(path)


def _set_autostart_mac(enabled):
    path = _mac_launchagent_path()
    if enabled:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        argv = shlex.split(autostart_exec())
        args_xml = "".join(
            f"<string>{s.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')}</string>"
            for s in argv
        )
        with open(path, "w") as f:
            f.write(
                '<?xml version="1.0" encoding="UTF-8"?>\n'
                '<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" '
                '"http://www.apple.com/DTDs/PropertyList-1.0.dtd">\n'
                '<plist version="1.0">\n<dict>\n'
                "    <key>Label</key><string>com.vanguardarts.grab</string>\n"
                "    <key>ProgramArguments</key><array>\n"
                f"        {args_xml}\n"
                "    </array>\n"
                "    <key>RunAtLoad</key><true/>\n"
                "</dict>\n</plist>\n"
            )
    elif os.path.exists(path):
        os.remove(path)


def _set_autostart_win(enabled):
    import winreg

    key_path = r"Software\Microsoft\Windows\CurrentVersion\Run"
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_SET_VALUE) as k:
        if enabled:
            winreg.SetValueEx(k, "Grab", 0, winreg.REG_SZ, autostart_exec())
        else:
            try:
                winreg.DeleteValue(k, "Grab")
            except FileNotFoundError:
                pass


def set_autostart(enabled: bool):
    if _is_windows():
        _set_autostart_win(enabled)
    elif _is_macos():
        _set_autostart_mac(enabled)
    else:
        _set_autostart_xdg(enabled)


def is_autostart_enabled() -> bool:
    if _is_windows():
        try:
            import winreg
            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Run",
            ) as k:
                winreg.QueryValueEx(k, "Grab")
            return True
        except OSError:
            return False
    if _is_macos():
        return os.path.exists(_mac_launchagent_path())
    return os.path.exists(_xdg_autostart_path())


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def extract_urls(text: str) -> list:
    seen, out = set(), []
    for m in RE_URL.finditer(text):
        u = m.group(0).rstrip(".,;:!?()[]'\"")
        if u not in seen:
            seen.add(u)
            out.append(u)
    return out


def default_download_dir() -> str:
    for loc in (QStandardPaths.MoviesLocation, QStandardPaths.DownloadLocation):
        p = QStandardPaths.writableLocation(loc)
        if p:
            return p
    return str(QStandardPaths.writableLocation(QStandardPaths.HomeLocation))


class DownloadWorker(QThread):
    progress = Signal(int, str, str)
    status = Signal(str)
    title = Signal(str)
    done = Signal(bool, str)

    def __init__(self, url, outdir, fmt_key, cookies_args=None, parent=None):
        super().__init__(parent)
        self.url = url
        self.outdir = outdir
        self.fmt_args = FORMATS.get(fmt_key, FORMATS["Best quality (MP4)"])
        self.cookies_args = cookies_args or []
        self._proc = None
        self._cancelled = threading.Event()

    def cancel(self):
        self._cancelled.set()
        if self._proc and self._proc.poll() is None:
            try:
                self._proc.terminate()
            except OSError:
                pass

    def run(self):
        ytdlp = find_ytdlp()
        if not ytdlp:
            self.done.emit(False, "yt-dlp not found")
            return

        cmd = [
            ytdlp, self.url,
            "--no-colors", "--newline", "--no-warnings",
            *self.cookies_args,
            "-o", os.path.join(self.outdir, OUT_TEMPLATE),
            *self.fmt_args,
        ]

        popen_kwargs = {}
        if _is_windows():
            popen_kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)

        final_name = ""
        try:
            self._proc = subprocess.Popen(
                cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, bufsize=1, errors="replace", **popen_kwargs,
            )
        except OSError as e:
            self.done.emit(False, f"Failed to start yt-dlp: {e}")
            return

        self.status.emit("Starting…")
        error_msg = ""

        for line in self._proc.stdout:
            line = line.rstrip("\n")
            if not line:
                continue

            m = RE_PROGRESS.search(line)
            if m:
                pct = float(m.group(1))
                sp = RE_SPEED.search(line)
                et = RE_ETA.search(line)
                self.progress.emit(
                    int(pct), sp.group(1) if sp else "", et.group(1) if et else ""
                )
                continue

            md = RE_DEST.search(line)
            if md:
                self.title.emit(os.path.basename(md.group(1).strip()))
                continue

            mm = RE_MERGED.search(line)
            if mm:
                nm = os.path.basename(mm.group(1).strip())
                final_name = nm
                self.title.emit(nm)
                continue

            em = RE_ERROR.search(line)
            if em:
                error_msg = em.group(1)

            if line.startswith("["):
                tag = line.split("]", 1)[0] + "]"
                self.status.emit(tag.strip("[]") or "Working…")

        rc = self._proc.wait()

        if self._cancelled.is_set():
            self.progress.emit(0, "", "")
            self.done.emit(False, "Cancelled")
            return
        if rc != 0:
            msg = error_msg or f"yt-dlp exited with code {rc}"
            low = msg.lower()
            if "login" in low or "cookies" in low or "private" in low:
                msg += "  (tip: enable a browser login, or use cookies.txt)"
            if "403" in msg or "forbidden" in low or "http error" in low:
                msg += "  (your yt-dlp may be outdated — use 'Check for updates')"
            self.done.emit(False, msg)
            return

        self.progress.emit(100, "", "")
        self.done.emit(True, os.path.join(self.outdir, final_name) if final_name else "")


class InstallerThread(QThread):
    """Runs a blocking install function off the UI thread."""

    result = Signal(bool, str)

    def __init__(self, fn, parent=None):
        super().__init__(parent)
        self.fn = fn

    def run(self):
        ok, msg = self.fn()
        self.result.emit(ok, msg)


class UpdateCheckThread(QThread):
    """Checks GitHub for the latest Grab and yt-dlp versions."""

    result = Signal(bool, dict)

    def run(self):
        info = {"grab_current": APP_VERSION}
        try:
            info["grab_latest"] = _latest_release_tag("VanguardArts", "grab")
            info["ytdlp_current"] = _ytdlp_installed_version()
            info["ytdlp_latest"] = _latest_release_tag("yt-dlp", "yt-dlp")
            info["grab_update"] = _version_newer(info["grab_latest"], info["grab_current"])
            info["ytdlp_update"] = _version_newer(info["ytdlp_latest"], info["ytdlp_current"])
            self.result.emit(True, info)
        except Exception as e:  # noqa: BLE001
            self.result.emit(False, {"error": str(e)})


class UpdateDialog(QDialog):
    """Shows update status for both Grab and yt-dlp, with per-item actions."""

    def __init__(self, info, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Check for updates")
        self.setMinimumWidth(440)
        self.do_ytdlp = False
        self.do_grab = False
        self._build(info)

    def _build(self, info):
        v = QVBoxLayout(self)
        v.setSpacing(12)

        ytdlp_label = QLabel(self._line(
            "yt-dlp", info.get("ytdlp_current"), info.get("ytdlp_latest"),
            info.get("ytdlp_update"),
        ))
        ytdlp_label.setWordWrap(True)
        v.addWidget(ytdlp_label)

        grab_label = QLabel(self._line(
            "Grab", info.get("grab_current"), info.get("grab_latest"),
            info.get("grab_update"),
        ))
        grab_label.setWordWrap(True)
        v.addWidget(grab_label)

        btns = QDialogButtonBox()
        if info.get("ytdlp_update"):
            b = btns.addButton("Update yt-dlp", QDialogButtonBox.ActionRole)
            b.clicked.connect(lambda: self._choose("ytdlp"))
        if info.get("grab_update"):
            b = btns.addButton("Get Grab", QDialogButtonBox.ActionRole)
            b.clicked.connect(lambda: self._choose("grab"))
        close = btns.addButton(QDialogButtonBox.Close)
        close.clicked.connect(self.reject)
        v.addWidget(btns)

    @staticmethod
    def _line(name, current, latest, update):
        if update:
            have = current or "not installed"
            return f"{name}: update available — {latest} (you have {have})"
        return f"{name}: up to date ({current or 'n/a'})"

    def _choose(self, which):
        if which == "ytdlp":
            self.do_ytdlp = True
        else:
            self.do_grab = True
        self.accept()


class DownloadRow(QWidget):
    def __init__(self, url, outdir, fmt_key, cookies_args=None, parent=None):
        super().__init__(parent)
        self.url = url
        self.outdir = outdir
        self.fmt_key = fmt_key
        self.cookies_args = cookies_args or []
        self.final_path = ""
        self.ok = False
        self.running = True

        self._build_ui()

        self.worker = DownloadWorker(url, outdir, fmt_key, self.cookies_args)
        self.worker.progress.connect(self._on_progress)
        self.worker.status.connect(self._on_status)
        self.worker.title.connect(self._on_title)
        self.worker.done.connect(self._on_done)

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(10, 8, 10, 8)
        root.setSpacing(6)

        top = QHBoxLayout()
        top.setSpacing(8)
        self.title_label = QLabel(self._short(self.url))
        self.title_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.title_label.setToolTip(self.url)
        top.addWidget(self.title_label, 1)

        self.action_btn = QPushButton("✕")
        self.action_btn.setObjectName("secondary")
        self.action_btn.setFixedWidth(30)
        self.action_btn.setToolTip("Cancel")
        self.action_btn.clicked.connect(self._on_action)
        top.addWidget(self.action_btn)
        root.addLayout(top)

        self.bar = QProgressBar()
        self.bar.setRange(0, 100)
        self.bar.setValue(0)
        root.addWidget(self.bar)

        self.status_label = QLabel("Queued…")
        self.status_label.setObjectName("status")
        root.addWidget(self.status_label)

    @staticmethod
    def _short(s: str, n: int = 70) -> str:
        return s if len(s) <= n else s[: n - 1] + "…"

    def _on_progress(self, pct, speed, eta):
        self.bar.setValue(pct)
        bits = [f"{pct}%"]
        if speed:
            bits.append(speed)
        if eta and eta != "Unknown":
            bits.append("ETA " + eta)
        self.status_label.setText(" · ".join(bits))

    def _on_status(self, text):
        if self.running:
            self.status_label.setText(text)

    def _on_title(self, name):
        self.title_label.setText(self._short(name))
        self.title_label.setToolTip(name)

    def _on_done(self, ok, message):
        self.running = False
        self.ok = ok
        if ok:
            self.bar.setValue(100)
            self.final_path = message
            self.status_label.setText("Done")
            self.status_label.setStyleSheet("color: #6cdf8c;")
            self.action_btn.setText("↗")
            self.action_btn.setToolTip("Open file")
        else:
            self.status_label.setText("Failed: " + str(message or "unknown error"))
            self.status_label.setStyleSheet("color: #ff7a7a;")
            self.action_btn.setText("↻")
            self.action_btn.setToolTip("Retry")

    def _on_action(self):
        if self.running:
            self.worker.cancel()
        elif self.ok and self.final_path and os.path.exists(self.final_path):
            QDesktopServices.openUrl(QUrl.fromLocalFile(self.final_path))
        elif self.ok:
            QDesktopServices.openUrl(QUrl.fromLocalFile(self.outdir))
        else:
            self.retry()

    def retry(self):
        main = self.window()
        if hasattr(main, "retry_row"):
            main.retry_row(self)

    def start(self):
        self.worker.start()


class MainWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"{APP_NAME} v{APP_VERSION}")
        self.resize(780, 660)
        self.setMinimumSize(620, 500)
        self._rows = []
        self.cookies_file = ""
        self._installer = None
        self._update_thread = None
        self._pending_download = False
        self._ffmpeg_warned = False

        self._build_ui()
        self._apply_style()
        self._restore_settings()

        # Check dependencies once the window is up.
        QTimer.singleShot(250, self._check_dependencies)

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(12)

        header = QHBoxLayout()
        title = QLabel(APP_NAME)
        f = QFont(self.font())
        f.setPointSize(18)
        f.setBold(True)
        title.setFont(f)
        header.addWidget(title)
        subtitle = QLabel(f"paste a link, hit download  ·  v{APP_VERSION}")
        subtitle.setObjectName("muted")
        header.addWidget(subtitle)
        header.addStretch(1)
        self.update_btn = QPushButton("Check for updates")
        self.update_btn.setObjectName("secondary")
        self.update_btn.clicked.connect(self._check_updates)
        header.addWidget(self.update_btn)
        self.folder_btn = QPushButton("Open folder")
        self.folder_btn.setObjectName("secondary")
        self.folder_btn.clicked.connect(self._open_folder)
        header.addWidget(self.folder_btn)
        root.addLayout(header)

        self.url_input = QPlainTextEdit()
        self.url_input.setPlaceholderText(
            "Paste one or more links — YouTube · Facebook · Instagram · TikTok · … "
            "(one per line)"
        )
        self.url_input.setMinimumHeight(72)
        root.addWidget(self.url_input)

        opts = QHBoxLayout()
        opts.setSpacing(8)
        self.fmt_combo = QComboBox()
        for key in FORMATS:
            self.fmt_combo.addItem(key)
        opts.addWidget(self.fmt_combo, 1)
        self.outdir_edit = QLineEdit(default_download_dir())
        opts.addWidget(self.outdir_edit, 2)
        self.browse_btn = QPushButton("Browse…")
        self.browse_btn.setObjectName("secondary")
        self.browse_btn.clicked.connect(self._browse)
        opts.addWidget(self.browse_btn)
        root.addLayout(opts)

        login = QHBoxLayout()
        login.setSpacing(8)
        login.addWidget(QLabel("Login:"))
        self.login_combo = QComboBox()
        for o in LOGIN_OPTIONS:
            self.login_combo.addItem(o)
        self.login_combo.currentTextChanged.connect(self._on_login_changed)
        login.addWidget(self.login_combo)
        self.login_hint = QLabel("")
        self.login_hint.setObjectName("muted")
        login.addWidget(self.login_hint, 1)
        self.autostart_cb = QCheckBox("Launch at startup")
        self.autostart_cb.toggled.connect(self._on_autostart_toggled)
        login.addWidget(self.autostart_cb)
        root.addLayout(login)

        actions = QHBoxLayout()
        self.download_btn = QPushButton("Download")
        self.download_btn.clicked.connect(self._download)
        actions.addWidget(self.download_btn, 2)
        self.stop_btn = QPushButton("Stop all")
        self.stop_btn.setObjectName("secondary")
        self.stop_btn.clicked.connect(self._stop_all)
        actions.addWidget(self.stop_btn)
        self.clear_btn = QPushButton("Clear")
        self.clear_btn.setObjectName("secondary")
        self.clear_btn.clicked.connect(self._clear)
        actions.addWidget(self.clear_btn)
        root.addLayout(actions)

        self.list = QListWidget()
        self.list.setSelectionMode(QListWidget.NoSelection)
        root.addWidget(self.list, 1)

        self.status_bar = QLabel("Ready")
        self.status_bar.setObjectName("muted")
        root.addWidget(self.status_bar)

    def _apply_style(self):
        self.setStyleSheet(
            """
            QWidget { background: #1e1f26; color: #e7e7ef; font-size: 13px; }
            QLabel#muted { color: #8a8b98; }
            QLabel#status { color: #aeb0c0; }
            QPlainTextEdit, QLineEdit, QComboBox {
                background: #2a2b34; border: 1px solid #3a3b48;
                border-radius: 6px; padding: 7px; color: #e7e7ef;
                selection-background-color: #4a6cf7;
            }
            QPlainTextEdit:focus, QLineEdit:focus, QComboBox:focus {
                border: 1px solid #4a6cf7;
            }
            QComboBox::drop-down { border: none; width: 24px; }
            QComboBox QAbstractItemView {
                background: #2a2b34; border: 1px solid #3a3b48;
                selection-background-color: #4a6cf7; color: #e7e7ef;
            }
            QCheckBox { spacing: 6px; }
            QCheckBox::indicator {
                width: 16px; height: 16px; border: 1px solid #3a3b48;
                border-radius: 4px; background: #2a2b34;
            }
            QCheckBox::indicator:checked { background: #4a6cf7; }
            QPushButton {
                background: #4a6cf7; border: none; border-radius: 6px;
                padding: 9px 16px; color: white; font-weight: 600;
            }
            QPushButton:hover { background: #5a7cfb; }
            QPushButton:pressed { background: #3a5ce0; }
            QPushButton#secondary {
                background: #34353f; color: #d4d5e0; font-weight: 500;
            }
            QPushButton#secondary:hover { background: #40424e; }
            QProgressBar {
                background: #2a2b34; border: 1px solid #3a3b48;
                border-radius: 5px; text-align: center; height: 18px;
            }
            QProgressBar::chunk { background: #4a6cf7; border-radius: 4px; }
            QListWidget { background: #17181e; border-radius: 8px; border: 1px solid #2a2b34; }
            """
        )

    # -- dependency checks ------------------------------------------------

    def _check_dependencies(self):
        if find_ytdlp():
            self._maybe_warn_ffmpeg()
            return
        self._prompt_install_ytdlp()

    def _maybe_warn_ffmpeg(self):
        if self._ffmpeg_warned or find_ffmpeg():
            return
        self._ffmpeg_warned = True
        QMessageBox.information(
            self, APP_NAME,
            "ffmpeg was not found.\n\n"
            "It is required for merging video + audio and for MP3 extraction.\n\n"
            "You can install it later — downloading the highest-quality MP4 or "
            "audio-only will still work in the meantime.",
        )

    def _prompt_install_ytdlp(self):
        ret = QMessageBox.question(
            self, APP_NAME,
            "yt-dlp was not found.\n\n"
            "It is required to download videos. Install it automatically now?\n\n"
            "This downloads the official standalone yt-dlp binary to:\n"
            f"{_ytdlp_install_dest()}",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes,
        )
        if ret != QMessageBox.Yes:
            self._set_status("yt-dlp missing — downloads will fail until installed.")
            return
        self._set_status("Installing yt-dlp…")
        self._installer = InstallerThread(self._safe_install_ytdlp)
        self._installer.result.connect(self._on_install_done)
        self._installer.start()

    @staticmethod
    def _safe_install_ytdlp():
        try:
            return install_ytdlp()
        except Exception as e:  # noqa: BLE001
            return False, str(e)

    def _on_install_done(self, ok, message):
        if ok:
            self._set_status("yt-dlp installed.")
            QMessageBox.information(self, APP_NAME, "yt-dlp installed successfully.")
            self._maybe_warn_ffmpeg()
            if self._pending_download:
                self._pending_download = False
                self._download()
        else:
            self._set_status("yt-dlp install failed.")
            QMessageBox.critical(
                self, APP_NAME,
                "Could not install yt-dlp automatically:\n\n"
                f"{message}\n\n"
                "Install it manually, e.g.:\n"
                "    python3 -m pip install -U yt-dlp\n"
                "or download from https://github.com/yt-dlp/yt-dlp/releases",
            )

    # -- updates ----------------------------------------------------------

    def _check_updates(self):
        self._set_status("Checking for updates…")
        self._update_thread = UpdateCheckThread()
        self._update_thread.result.connect(self._on_update_check_done)
        self._update_thread.start()

    def _on_update_check_done(self, ok, info):
        self._set_status("Ready")
        if not ok:
            QMessageBox.warning(
                self, APP_NAME,
                "Couldn't check for updates:\n"
                + str(info.get("error", "network error")),
            )
            return
        dlg = UpdateDialog(info, self)
        dlg.exec()
        if dlg.do_ytdlp:
            self._start_ytdlp_update()
        if dlg.do_grab:
            QDesktopServices.openUrl(
                QUrl("https://github.com/VanguardArts/grab/releases/latest")
            )

    def _start_ytdlp_update(self):
        self._set_status("Updating yt-dlp…")
        self._installer = InstallerThread(self._safe_install_ytdlp)
        self._installer.result.connect(self._on_update_done)
        self._installer.start()

    def _on_update_done(self, ok, message):
        if ok:
            self._set_status("yt-dlp up to date.")
            QMessageBox.information(self, APP_NAME, "yt-dlp updated to the latest version.")
        else:
            self._set_status("yt-dlp update failed.")
            QMessageBox.critical(self, APP_NAME, f"yt-dlp update failed:\n\n{message}")

    # -- settings ---------------------------------------------------------

    def _restore_settings(self):
        s = QSettings()
        d = s.value("output_dir")
        if d and os.path.isdir(str(d)):
            self.outdir_edit.setText(str(d))
        login = s.value("login")
        if login:
            idx = self.login_combo.findText(str(login))
            if idx >= 0:
                self.login_combo.setCurrentIndex(idx)
        cf = s.value("cookies_file")
        if cf and os.path.isfile(str(cf)):
            self.cookies_file = str(cf)
        self.autostart_cb.setChecked(is_autostart_enabled())
        self._refresh_login_hint()

    def _refresh_login_hint(self):
        opt = self.login_combo.currentText()
        if opt == "LibreWolf":
            prof = find_librewolf_profile()
            self.login_hint.setText(f"profile: {prof}" if prof else "no LibreWolf profile found")
        elif opt == "cookies.txt file…":
            self.login_hint.setText(self.cookies_file or "no file chosen")
        else:
            self.login_hint.setText("")

    def _on_login_changed(self, opt):
        if opt == "cookies.txt file…":
            f, _ = QFileDialog.getOpenFileName(
                self, "Choose cookies.txt", os.path.expanduser("~"),
                "Cookies (*.txt);;All files (*)",
            )
            if f:
                self.cookies_file = f
            else:
                self.login_combo.setCurrentIndex(0)
                self.cookies_file = ""
        self._refresh_login_hint()
        self._save_settings()

    def _on_autostart_toggled(self, checked):
        set_autostart(checked)
        self._set_status("Launch at startup " + ("enabled" if checked else "disabled"))

    def _save_settings(self):
        s = QSettings()
        s.setValue("output_dir", self.outdir_edit.text())
        s.setValue("login", self.login_combo.currentText())
        s.setValue("cookies_file", self.cookies_file)

    # -- actions ----------------------------------------------------------

    def _browse(self):
        d = QFileDialog.getExistingDirectory(
            self, "Choose download folder", self.outdir_edit.text()
        )
        if d:
            self.outdir_edit.setText(d)

    def _open_folder(self):
        d = self.outdir_edit.text() or default_download_dir()
        if os.path.isdir(d):
            QDesktopServices.openUrl(QUrl.fromLocalFile(d))

    def _current_cookies_args(self):
        return resolve_cookies(self.login_combo.currentText(), self.cookies_file)

    def _download(self):
        if not find_ytdlp():
            self._pending_download = True
            self._prompt_install_ytdlp()
            return

        urls = extract_urls(self.url_input.toPlainText())
        if not urls:
            QMessageBox.information(self, APP_NAME, "Paste at least one link first.")
            return

        outdir = self.outdir_edit.text().strip() or default_download_dir()
        if not os.path.isdir(outdir):
            try:
                os.makedirs(outdir, exist_ok=True)
            except OSError as e:
                QMessageBox.critical(self, APP_NAME, f"Can't create folder:\n{e}")
                return

        fmt_key = self.fmt_combo.currentText()
        cookies = self._current_cookies_args()
        new_rows = []
        for u in urls:
            if any(r.url == u and r.running for r in self._rows):
                continue
            row = DownloadRow(u, outdir, fmt_key, cookies)
            item = QListWidgetItem()
            item.setSizeHint(row.sizeHint())
            self.list.addItem(item)
            self.list.setItemWidget(item, row)
            self._rows.append(row)
            new_rows.append(row)

        if not new_rows:
            self._set_status("Nothing new to download (links already queued).")
            return

        self._save_settings()
        self._set_status(f"Downloading {len(new_rows)} item(s) into {outdir}")
        for r in new_rows:
            r.start()

    def _stop_all(self):
        for r in self._rows:
            if r.running:
                r.worker.cancel()

    def _clear(self):
        self._stop_all()
        self.list.clear()
        self._rows.clear()
        self._set_status("Ready")

    def retry_row(self, row: DownloadRow):
        if row.running:
            return
        new = DownloadRow(row.url, row.outdir, row.fmt_key, row.cookies_args)
        for i in range(self.list.count()):
            it = self.list.item(i)
            if self.list.itemWidget(it) is row:
                self.list.setItemWidget(it, new)
                it.setSizeHint(new.sizeHint())
                try:
                    self._rows[self._rows.index(row)] = new
                except ValueError:
                    self._rows.append(new)
                break
        new.start()

    def _set_status(self, text):
        self.status_bar.setText(text)

    def closeEvent(self, event):
        self._stop_all()
        self._save_settings()
        event.accept()


def main():
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(APP_VERSION)
    app.setOrganizationName(ORG_NAME)
    win = MainWindow()
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
