#!/usr/bin/env python3
"""Render a screenshot of the main window offscreen."""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import app  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402


def main():
    out_dir = os.path.join(ROOT, "screenshots")
    os.makedirs(out_dir, exist_ok=True)

    qapp = QApplication(sys.argv)
    win = app.MainWindow()
    win.resize(820, 640)
    win.url_input.setPlainText(
        "https://www.youtube.com/watch?v=dQw4w9WgXcQ\n"
        "https://www.facebook.com/61558725299703/videos/1021711897646948"
    )
    # Neutral path so the screenshot never embeds a real home/username path.
    win.outdir_edit.setText("~/Videos")
    win.show()
    for _ in range(3):
        qapp.processEvents()

    pix = win.grab()
    path = os.path.join(out_dir, "grab.png")
    pix.save(path)
    print(f"saved {path} ({pix.width()}x{pix.height()})")


if __name__ == "__main__":
    main()
