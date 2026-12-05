#!/usr/bin/env python3
"""Grab — a small desktop front-end for yt-dlp.

Paste one or more links (YouTube, Facebook, Instagram, TikTok and ~1,800 other
sites), pick a quality preset, output folder and optional login, then hit
Download.  Each link gets its own row with a live progress bar, speed, ETA and
status.  Under the hood it shells out to your system `yt-dlp` binary, so any
yt-dlp update instantly benefits this app.

Login / cookies (for private & group Facebook videos, Instagram, and
age-restricted or region-locked content) can be pulled from your browser or a
`cookies.txt` file.
"""

import os
import re
import shlex
import shutil
import subprocess
import sys
import threading

from PySide6.QtCore import Qt, QSettings, QStandardPaths, QThread, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QFont
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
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


def find_ytdlp() -> str:
    return shutil.which("yt-dlp") or ""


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


def find_librewolf_profile():
    """Locate the default LibreWolf profile dir (Firefox-compatible)."""
    base = os.path.expanduser("~/.librewolf")
    if not os.path.isdir(base):
        return None
    for name in sorted(os.listdir(base)):
        p = os.path.join(base, name)
        if os.path.isdir(p) and name.endswith(".default"):
            return p
    for name in sorted(os.listdir(base)):
        p = os.path.join(base, name)
        if os.path.isdir(p) and os.path.exists(os.path.join(p, "cookies.sqlite")):
            return p
    return None


def resolve_cookies(option: str, cookies_file: str) -> list:
    """Return the yt-dlp args (possibly empty) for the chosen login option."""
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


def autostart_entry_path() -> str:
    return os.path.join(
        os.path.expanduser("~/.config/autostart"), "grab.desktop"
    )


def autostart_exec() -> str:
    grab = shutil.which("grab")
    if grab:
        return grab
    return f"{shlex.quote(sys.executable)} {shlex.quote(os.path.abspath(__file__))}"


def set_autostart(enabled: bool):
    path = autostart_entry_path()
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


def is_autostart_enabled() -> bool:
    return os.path.exists(autostart_entry_path())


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
            self.done.emit(False, "yt-dlp not found in PATH")
            return

        cmd = [
            ytdlp, self.url,
            "--no-colors", "--newline", "--no-warnings",
            *self.cookies_args,
            "-o", os.path.join(self.outdir, OUT_TEMPLATE),
            *self.fmt_args,
        ]

        final_name = ""
        try:
            self._proc = subprocess.Popen(
                cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, bufsize=1, errors="replace",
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
            self.done.emit(False, msg)
            return

        self.progress.emit(100, "", "")
        self.done.emit(True, os.path.join(self.outdir, final_name) if final_name else "")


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
        self.setWindowTitle(APP_NAME)
        self.resize(780, 640)
        self.setMinimumSize(620, 500)
        self._rows = []
        self.cookies_file = ""

        self._build_ui()
        self._apply_style()
        self._restore_settings()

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
        subtitle = QLabel("paste a link, hit download")
        subtitle.setObjectName("muted")
        header.addWidget(subtitle)
        header.addStretch(1)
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
            if prof:
                self.login_hint.setText(f"profile: {prof}")
            else:
                self.login_hint.setText("no ~/.librewolf profile found")
        elif opt == "cookies.txt file…":
            self.login_hint.setText(self.cookies_file or "no file chosen")
        elif opt == "No login":
            self.login_hint.setText("")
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
                self.login_combo.setCurrentIndex(0)  # revert to No login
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
            QMessageBox.critical(
                self, APP_NAME,
                "yt-dlp was not found on your PATH.\n"
                "Install it with:\n\n    sudo apt install yt-dlp",
            )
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
    app.setOrganizationName(ORG_NAME)
    win = MainWindow()
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
