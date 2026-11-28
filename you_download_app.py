"""
You-Download desktop app (PySide6).

Run:    python you_download_app.py
Build:  build.bat  ->  dist\\YouDownload.exe
"""

import os
import re
import sys
from pathlib import Path

# A windowed .exe has no console, so sys.stdout / sys.stderr are None.
# Give them somewhere harmless to write before yt-dlp is imported.
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w", encoding="utf-8")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w", encoding="utf-8")

from PySide6.QtCore import QObject, QSettings, Qt, QThread, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices, QFont, QGuiApplication, QIcon, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication, QButtonGroup, QCheckBox, QFileDialog, QFrame, QHBoxLayout,
    QLabel, QLineEdit, QMainWindow, QMessageBox, QProgressBar, QPushButton,
    QRadioButton, QSizePolicy, QVBoxLayout, QWidget,
)

import downloader

APP_NAME = "You-Download"

YOUTUBE_RE = re.compile(
    r"^(https?://)?(www\.)?(youtube\.com/watch\?v=[\w-]+|youtu\.be/[\w-]+)([&?][^\s]*)?$",
    re.IGNORECASE,
)


def resource_path(name: str) -> Path:
    """Path to a file bundled with the app (works in the .exe and from source)."""
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return base / name


# --------------------------------------------------------------------------
# Background worker
# --------------------------------------------------------------------------

class DownloadWorker(QObject):
    """Runs one download on a background thread and reports back via signals."""

    event = Signal(dict)
    finished = Signal(bool, str, str)  # success, message, saved file path

    def __init__(self, url: str, output_dir: str, fmt: str):
        super().__init__()
        self.url = url
        self.output_dir = output_dir
        self.fmt = fmt
        self._cancelled = False

    def cancel(self):
        self._cancelled = True

    @Slot()
    def run(self):
        try:
            path = downloader.download_video(
                self.url, self.output_dir, self.fmt,
                on_event=self.event.emit,
                is_cancelled=lambda: self._cancelled,
            )
            self.finished.emit(True, "", str(path))
        except downloader.Cancelled:
            self.finished.emit(False, "Download cancelled.", "")
        except Exception as exc:  # show any yt-dlp / ffmpeg error to the user
            message = str(exc).replace("ERROR: ", "").strip() or exc.__class__.__name__
            self.finished.emit(False, f"Download failed: {message}", "")


# --------------------------------------------------------------------------
# Main window
# --------------------------------------------------------------------------

STYLE = """
QWidget#root { background: #eef2f6; }
QFrame#card {
    background: #ffffff;
    border: 1px solid #dde3ea;
    border-radius: 14px;
}
QLabel#title { font-size: 22pt; font-weight: 700; color: #20242a; }
QLabel#subtitle { color: #66707a; }
QLabel#fieldLabel { font-weight: 600; color: #20242a; }
QLabel#muted { color: #66707a; }
QLineEdit {
    padding: 9px 11px;
    border: 1px solid #c9d2dc;
    border-radius: 8px;
    background: #ffffff;
    selection-background-color: #20242a;
}
QLineEdit:focus { border: 1px solid #20242a; }
QLineEdit[readOnly="true"] { background: #f5f7fa; color: #3b434c; }
QPushButton {
    padding: 8px 16px;
    border: 1px solid #c9d2dc;
    border-radius: 8px;
    background: #ffffff;
    color: #20242a;
}
QPushButton:hover { background: #f1f4f7; }
QPushButton:disabled { color: #9aa3ad; background: #f5f7fa; }
QPushButton#primary {
    background: #20242a;
    color: #ffffff;
    border: 1px solid #20242a;
    font-weight: 600;
    padding: 10px 26px;
}
QPushButton#primary:hover { background: #343a42; }
QPushButton#primary:disabled { background: #7d848c; border-color: #7d848c; }
QRadioButton, QCheckBox { spacing: 8px; color: #20242a; }
QProgressBar {
    border: none;
    border-radius: 4px;
    background: #d6dde5;
    max-height: 8px;
}
QProgressBar::chunk { background: #20242a; border-radius: 4px; }
QFrame#status { border-radius: 10px; padding: 4px; }
QFrame#status[kind="working"] { background: #eef3fb; border: 1px solid #c9d8ef; }
QFrame#status[kind="success"] { background: #ecf8f0; border: 1px solid #b9e2c6; }
QFrame#status[kind="error"]   { background: #fdeeee; border: 1px solid #f1c3c3; }
QLabel#warning {
    background: #fff6e0;
    border: 1px solid #f0d9a0;
    border-radius: 8px;
    padding: 8px 10px;
    color: #6b5212;
}
"""


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(APP_NAME)
        self.setMinimumWidth(620)

        self.settings = QSettings("You-Download", "You-Download")
        self.thread = None
        self.worker = None
        self.last_file = None

        root = QWidget(objectName="root")
        self.setCentralWidget(root)
        outer = QVBoxLayout(root)
        outer.setContentsMargins(22, 22, 22, 22)

        card = QFrame(objectName="card")
        outer.addWidget(card)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(28, 26, 28, 26)
        layout.setSpacing(14)

        # Header
        title = QLabel(APP_NAME, objectName="title")
        subtitle = QLabel("Paste a YouTube link, pick a format, and download.",
                          objectName="subtitle")
        layout.addWidget(title)
        layout.addWidget(subtitle)

        # Missing tools warning
        missing = downloader.missing_tools()
        if missing:
            notes = []
            if "ffmpeg" in missing or "ffprobe" in missing:
                notes.append("<b>FFmpeg</b> was not found. MP3 conversion and merging "
                             "video with audio won't work.")
            if "deno" in missing:
                notes.append("<b>Deno</b> was not found. YouTube downloads may fail.")
            files = ", ".join(f"{name}.exe" for name in missing)
            warning = QLabel("<br>".join(notes) + f"<br>Install it, or place {files} "
                             "in the same folder as this app.", objectName="warning")
            warning.setWordWrap(True)
            warning.setTextFormat(Qt.RichText)
            layout.addWidget(warning)

        # URL
        layout.addWidget(QLabel("YouTube URL", objectName="fieldLabel"))
        url_row = QHBoxLayout()
        self.url_edit = QLineEdit(placeholderText="https://www.youtube.com/watch?v=...")
        self.url_edit.setClearButtonEnabled(True)
        self.url_edit.returnPressed.connect(self.start_download)
        self.paste_button = QPushButton("Paste")
        self.paste_button.clicked.connect(self.paste_url)
        url_row.addWidget(self.url_edit, 1)
        url_row.addWidget(self.paste_button)
        layout.addLayout(url_row)

        # Format
        format_row = QHBoxLayout()
        format_row.setSpacing(22)
        format_row.addWidget(QLabel("Download as", objectName="fieldLabel"))
        self.mp4_radio = QRadioButton("MP4  (video)")
        self.mp3_radio = QRadioButton("MP3  (audio only)")
        self.mp4_radio.setChecked(True)  # MP4 is always the default
        self.format_group = QButtonGroup(self)
        self.format_group.addButton(self.mp4_radio)
        self.format_group.addButton(self.mp3_radio)
        format_row.addWidget(self.mp4_radio)
        format_row.addWidget(self.mp3_radio)
        format_row.addStretch(1)
        layout.addLayout(format_row)

        # Save folder
        layout.addWidget(QLabel("Save to", objectName="fieldLabel"))
        folder_row = QHBoxLayout()
        default_dir = str(Path.home() / "Downloads")
        saved_dir = self.settings.value("output_dir", default_dir)
        self.folder_edit = QLineEdit(saved_dir if Path(saved_dir).is_dir() else default_dir)
        self.folder_edit.setReadOnly(True)
        self.folder_edit.setFocusPolicy(Qt.NoFocus)  # changed via the button only
        self.folder_edit.setToolTip(self.folder_edit.text())
        self.change_folder_button = QPushButton("Change...")
        self.change_folder_button.clicked.connect(self.choose_folder)
        folder_row.addWidget(self.folder_edit, 1)
        folder_row.addWidget(self.change_folder_button)
        layout.addLayout(folder_row)

        # Buttons
        button_row = QHBoxLayout()
        self.open_when_done = QCheckBox("Open folder when finished")
        self.open_when_done.setChecked(self.settings.value("open_when_done", True, type=bool))
        self.open_when_done.toggled.connect(
            lambda on: self.settings.setValue("open_when_done", on))
        self.download_button = QPushButton("Download", objectName="primary")
        self.download_button.setDefault(True)
        self.download_button.clicked.connect(self.start_download)
        self.cancel_button = QPushButton("Cancel")
        self.cancel_button.clicked.connect(self.cancel_download)
        self.cancel_button.hide()
        button_row.addWidget(self.open_when_done)
        button_row.addStretch(1)
        button_row.addWidget(self.cancel_button)
        button_row.addWidget(self.download_button)
        layout.addLayout(button_row)

        # Status / progress
        self.status_frame = QFrame(objectName="status")
        status_layout = QVBoxLayout(self.status_frame)
        status_layout.setContentsMargins(14, 12, 14, 12)
        status_layout.setSpacing(8)
        self.status_label = QLabel()
        self.status_label.setWordWrap(True)
        self.status_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.progress_bar = QProgressBar(textVisible=False)
        self.progress_bar.setRange(0, 1000)
        self.detail_label = QLabel(objectName="muted")
        result_row = QHBoxLayout()
        self.show_file_button = QPushButton("Show in folder")
        self.show_file_button.clicked.connect(self.show_last_file)
        result_row.addStretch(1)
        result_row.addWidget(self.show_file_button)
        status_layout.addWidget(self.status_label)
        status_layout.addWidget(self.progress_bar)
        status_layout.addWidget(self.detail_label)
        status_layout.addLayout(result_row)
        layout.addWidget(self.status_frame)
        self.status_frame.hide()

        layout.addStretch(1)
        QShortcut(QKeySequence("Escape"), self, activated=self.cancel_download)
        self.resize(660, self.sizeHint().height())

    # ---- helpers -------------------------------------------------------

    def selected_format(self) -> str:
        return "mp3" if self.mp3_radio.isChecked() else "mp4"

    def set_busy(self, busy: bool):
        for widget in (self.url_edit, self.paste_button, self.mp4_radio, self.mp3_radio,
                       self.change_folder_button, self.download_button):
            widget.setEnabled(not busy)
        self.download_button.setText("Downloading..." if busy else "Download")
        self.cancel_button.setVisible(busy)
        self.cancel_button.setEnabled(busy)

    def show_status(self, message: str, kind: str, progress: dict = None):
        self.status_frame.show()
        self.status_frame.setProperty("kind", kind)
        self.status_frame.style().unpolish(self.status_frame)
        self.status_frame.style().polish(self.status_frame)
        self.status_label.setText(message)
        self.show_file_button.setVisible(kind == "success" and bool(self.last_file))

        if progress and progress.get("percent") is not None:
            self.progress_bar.show()
            self.progress_bar.setRange(0, 1000)
            self.progress_bar.setValue(int(progress["percent"] * 10))
            parts = []
            stream = progress.get("stream")
            if stream == "converting":
                parts.append("converting")
            elif stream:
                parts.append(f"{stream} stream")
            parts.append(f"{progress['percent']:.1f}%")
            if progress.get("total"):
                parts.append(f"{progress['downloaded']} of {progress['total']}")
            if progress.get("speed"):
                parts.append(progress["speed"])
            if progress.get("eta"):
                parts.append(f"ETA {progress['eta']}")
            self.detail_label.setText("  ·  ".join(parts))
            self.detail_label.show()
        elif kind == "working" and progress is None and self.progress_bar.isVisible():
            # Keep the bar visible between steps (e.g. merging), but make it busy.
            self.progress_bar.setRange(0, 0)
            self.detail_label.hide()
        else:
            self.progress_bar.hide()
            self.detail_label.hide()

    # ---- actions -------------------------------------------------------

    @Slot()
    def paste_url(self):
        text = QGuiApplication.clipboard().text().strip()
        if text:
            self.url_edit.setText(text)
            self.url_edit.setFocus()

    @Slot()
    def choose_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Choose download folder",
                                                  self.folder_edit.text())
        if folder:
            self.folder_edit.setText(str(Path(folder)))
            self.folder_edit.setToolTip(str(Path(folder)))
            self.settings.setValue("output_dir", str(Path(folder)))

    @Slot()
    def start_download(self):
        if self.thread is not None:
            return

        url = self.url_edit.text().strip()
        if not url:
            self.show_status("Please enter a YouTube URL.", "error")
            return
        if not url.startswith(("http://", "https://")):
            url = "https://" + url
        if not YOUTUBE_RE.match(url):
            self.show_status("Please enter a valid YouTube URL.", "error")
            return

        fmt = self.selected_format()
        self.last_file = None
        self.set_busy(True)
        self.progress_bar.hide()
        self.show_status(f"Starting {fmt.upper()} download. This may take a while...", "working")

        self.thread = QThread(self)
        self.worker = DownloadWorker(url, self.folder_edit.text(), fmt)
        self.worker.moveToThread(self.thread)
        self.thread.started.connect(self.worker.run)
        self.worker.event.connect(self.on_event)
        self.worker.finished.connect(self.on_finished)
        self.worker.finished.connect(self.thread.quit)
        self.thread.finished.connect(self.worker.deleteLater)
        self.thread.finished.connect(self.on_thread_done)
        self.thread.start()

    @Slot()
    def cancel_download(self):
        if self.worker is not None and self.cancel_button.isEnabled():
            self.worker.cancel()
            self.cancel_button.setEnabled(False)
            self.show_status("Cancelling...", "working")

    @Slot(dict)
    def on_event(self, event: dict):
        if event.get("type") == "progress":
            if event.get("stream") == "converting":
                message = self.status_label.text()  # keep the "Converting..." message
            else:
                name = f"\"{event['title']}\"" if event.get("title") else "video"
                message = f"Downloading {name} as {event.get('format', '')}..."
            self.show_status(message, "working", event)
        elif event.get("type") == "status":
            self.show_status(event.get("message", ""), "working", None)

    @Slot(bool, str, str)
    def on_finished(self, success: bool, message: str, path: str):
        self.progress_bar.setRange(0, 1000)
        if success:
            self.last_file = path
            saved = Path(path)
            self.show_status(f"Download completed!\n{saved.name}\nSaved in: {saved.parent}",
                             "success")
            if self.open_when_done.isChecked():
                QDesktopServices.openUrl(QUrl.fromLocalFile(str(saved.parent)))
        else:
            self.show_status(message, "error")

    @Slot()
    def on_thread_done(self):
        self.thread.deleteLater()
        self.thread = None
        self.worker = None
        self.set_busy(False)
        self.url_edit.setFocus()

    @Slot()
    def show_last_file(self):
        if not self.last_file:
            return
        path = Path(self.last_file)
        if sys.platform == "win32" and path.exists():
            # Open Explorer with the file selected.
            import subprocess
            subprocess.Popen(["explorer", "/select,", str(path)])
        else:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(path.parent)))

    def closeEvent(self, event):
        if self.thread is not None:
            answer = QMessageBox.question(
                self, APP_NAME, "A download is still running. Cancel it and quit?")
            if answer != QMessageBox.Yes:
                event.ignore()
                return
            self.worker.cancel()
            self.thread.quit()
            self.thread.wait(5000)
        event.accept()


def main():
    if sys.platform == "win32":
        # Show our own icon in the taskbar instead of the generic Python one.
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("YouDownload.App")
        except Exception:
            pass

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setStyle("Fusion")
    app.setFont(QFont("Segoe UI", 10))
    app.setStyleSheet(STYLE)
    icon = resource_path("icon.ico")
    if icon.exists():
        app.setWindowIcon(QIcon(str(icon)))

    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
