# You-Download

A simple Windows desktop app for downloading YouTube videos as **MP4** or **MP3**.

![Youtube downloader app](image.png)

Built with:

- Python
- PySide6 (Qt) for the window
- yt-dlp for downloading
- FFmpeg for merging and converting
- PyInstaller to package it as a single `.exe`

## Features

- Paste a YouTube URL and choose **MP4** (default) or **MP3**
- Live progress: video title, format, percentage, size, speed and time remaining
- **vMix-ready MP4s:** H.264 video + AAC audio. If YouTube has no H.264
  version of a video, it is converted after downloading.
- Choose where files are saved (defaults to your Downloads folder; the app remembers your choice)
- Cancel a download at any time; partial files are cleaned up
- Opens the folder when finished, with a **Show in folder** button

## 1. Requirements

Install Python 3.10 or newer.

	winget install Python.Python.3.12

During Python installation, enable:

    Add python.exe to PATH

Install the FFmpeg package.

	winget install Gyan.FFmpeg.Shared

Install the JS runtime Deno (needed for YouTube's JavaScript challenges).

	winget install DenoLand.Deno

## 2. Build the app

Double-click:

    build.bat

This creates a build environment in `.venv-build`, installs the latest
PySide6, yt-dlp and PyInstaller, and builds:

    dist\YouDownload.exe

Optional:

    - Create a shortcut of dist\YouDownload.exe on your desktop.

    - Pin it to the Start menu or taskbar.

### Use it on another PC

Build with:

    build.bat --with-tools

This also copies `ffmpeg.exe`, `ffprobe.exe`, FFmpeg's DLLs and `deno.exe`
into `dist\`. Copy the whole `dist` folder to the other PC. Python is not
needed there.

### Keep it working

YouTube changes often. If downloads start failing, run `build.bat` again:
it always installs the latest yt-dlp before building.

## 3. Run without building (optional)

Double-click:

    run_app.bat

This runs the app directly from the Python source, which is useful while
making changes. The first run sets up `.venv-build` automatically.

## 4. Download

1. Paste a YouTube URL (or click **Paste**).
2. Choose a format:
   - **MP4** (default): H.264 video + AAC audio, which works in vMix and
     other broadcast/editing software.
   - **MP3**: audio only, 192 kbps.
3. Click **Download** (or press Enter). Press **Cancel** or Esc to stop.

Files are saved to your **Downloads** folder unless you pick another
folder with **Change...**.

## Project files

| File | Purpose |
| --- | --- |
| `you_download_app.py` | The desktop window (PySide6) |
| `downloader.py` | Download logic (yt-dlp, MP3 conversion, vMix/H.264 compatibility) |
| `build.bat` | Builds `dist\YouDownload.exe` |
| `run_app.bat` | Runs the app from source |
| `requirements.txt` | Python packages |
| `icon.ico` | App icon |

## How it works

YouDownload.exe -> downloader.py -> yt-dlp -> FFmpeg -> Downloads folder

Each download runs on a background thread, so the window stays responsive.
`downloader.py` reports progress events back to the window as yt-dlp
downloads and FFmpeg merges or converts.

`downloader.py` also works on its own from the command line:

    python downloader.py "https://www.youtube.com/watch?v=..." [output_folder] [mp4|mp3]

The app looks for FFmpeg and Deno next to the `.exe` first, then on your
PATH. If either is missing, the window shows a warning.

## Legal / platform note

Download only content that you have permission to download and use.
Respect YouTube's terms and applicable copyright law.

## Ideas for later

- Selectable video quality
- Playlist support
- A download queue
