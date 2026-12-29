#!/usr/bin/env python3
"""Video Downloader — PyWebView edition with modern HTML/CSS/JS UI."""

import ctypes
import ctypes.wintypes
import io
import json
import os
import re
import shutil
import sys
import tempfile
import threading
import time
import zipfile
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import urlopen, Request

import webview


# ── Windows Downloads folder detection ──────────────────────────────

def _get_downloads_folder():
    if sys.platform == "win32":
        try:
            FOLDERID_Downloads = ctypes.c_char_p(
                b"\x90\xe2\x4d\x37\x3f\x12\x65\x45\x91\x64\x39\xc4\x92\x5e\x46\x7b"
            )
            buf = ctypes.c_wchar_p()
            ctypes.windll.shell32.SHGetKnownFolderPath(
                FOLDERID_Downloads, 0, None, ctypes.byref(buf)
            )
            path = buf.value
            ctypes.windll.ole32.CoTaskMemFree(buf)
            if path and os.path.isdir(path):
                return path
        except Exception:
            pass
        try:
            import winreg
            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders"
            ) as key:
                val, _ = winreg.QueryValueEx(key, "{374DE290-123F-4565-9164-39C4925E467B}")
                expanded = os.path.expandvars(val)
                if os.path.isdir(expanded):
                    return expanded
        except Exception:
            pass
    return str(Path.home() / "Downloads")


# ── ffmpeg auto-setup ───────────────────────────────────────────────

FFMPEG_DIR = os.path.join(os.environ.get("LOCALAPPDATA", str(Path.home())), "video_dl", "ffmpeg")
FFMPEG_URL = "https://github.com/yt-dlp/FFmpeg-Builds/releases/download/latest/ffmpeg-master-latest-win64-gpl.zip"

def _find_ffmpeg():
    """Tìm ffmpeg: cùng thư mục exe → AppData → PATH."""
    if getattr(sys, "frozen", False):
        exe_dir = os.path.dirname(sys.executable)
    else:
        exe_dir = os.path.dirname(os.path.abspath(__file__))
    for d in [exe_dir, FFMPEG_DIR]:
        ff = os.path.join(d, "ffmpeg.exe")
        if os.path.isfile(ff):
            return d
    if shutil.which("ffmpeg"):
        return os.path.dirname(shutil.which("ffmpeg"))
    return None


def _download_ffmpeg(on_progress=None):
    """Tải ffmpeg từ yt-dlp builds, trả về thư mục chứa ffmpeg.exe."""
    os.makedirs(FFMPEG_DIR, exist_ok=True)
    if on_progress:
        on_progress("Đang tải ffmpeg (~200 MB, chỉ 1 lần)...")
    req = Request(FFMPEG_URL, headers={"User-Agent": "video_dl/1.0"})
    resp = urlopen(req, timeout=600)
    total = int(resp.headers.get("Content-Length", 0))
    chunks = []
    downloaded = 0
    while True:
        chunk = resp.read(1024 * 256)
        if not chunk:
            break
        chunks.append(chunk)
        downloaded += len(chunk)
        if on_progress and total:
            mb_done = downloaded / (1024 * 1024)
            mb_total = total / (1024 * 1024)
            pct = int(downloaded * 100 / total)
            on_progress(f"Đang tải ffmpeg: {mb_done:.0f}/{mb_total:.0f} MB ({pct}%)")
    data = b"".join(chunks)
    if on_progress:
        on_progress("Đang giải nén ffmpeg...")
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        for member in zf.namelist():
            basename = os.path.basename(member)
            if basename in ("ffmpeg.exe", "ffprobe.exe"):
                target = os.path.join(FFMPEG_DIR, basename)
                with zf.open(member) as src, open(target, "wb") as dst:
                    dst.write(src.read())
    if os.path.isfile(os.path.join(FFMPEG_DIR, "ffmpeg.exe")):
        return FFMPEG_DIR
    return None


def _ensure_ffmpeg(on_progress=None):
    """Đảm bảo ffmpeg có sẵn, tải nếu chưa có."""
    loc = _find_ffmpeg()
    if loc:
        return loc
    try:
        return _download_ffmpeg(on_progress)
    except Exception:
        return None


# ── yt-dlp import ───────────────────────────────────────────────────

try:
    from yt_dlp import YoutubeDL
except ImportError:
    YoutubeDL = None

try:
    import requests as req_lib
except ImportError:
    req_lib = None


# ── Tuổi Trẻ extractor ─────────────────────────────────────────────

def _is_tuoitre_video(url):
    host = urlparse(url).hostname or ""
    return host.endswith("tuoitre.vn") and "/video/" in url


def _extract_tuoitre(url):
    if req_lib is None:
        return None
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                       "AppleWebKit/537.36 (KHTML, like Gecko) "
                       "Chrome/153.0.0.0 Safari/537.36",
        "Referer": "https://tuoitre.vn/",
    }
    resp = req_lib.get(url, headers=headers, timeout=20)
    resp.raise_for_status()
    html = resp.text
    m = re.search(r'data-src="[^"]*vid=tuoitre/([^&"]+\.mp4)', html)
    if m:
        return f"https://cdn2.tuoitre.vn/{m.group(1)}"
    m = re.search(r'(https://cdn2\.tuoitre\.vn/[^\s"\']+\.mp4)', html)
    if m:
        return m.group(1)
    return None


# ── Clipboard ───────────────────────────────────────────────────────

def _read_clipboard_text():
    """Đọc text từ clipboard Windows."""
    # Khai báo kiểu rõ ràng: mặc định ctypes cắt handle 64-bit còn 32-bit.
    user32 = ctypes.WinDLL("user32")
    kernel32 = ctypes.WinDLL("kernel32")
    user32.OpenClipboard.argtypes = [ctypes.c_void_p]
    user32.GetClipboardData.argtypes = [ctypes.c_uint]
    user32.GetClipboardData.restype = ctypes.c_void_p
    kernel32.GlobalLock.argtypes = [ctypes.c_void_p]
    kernel32.GlobalLock.restype = ctypes.c_void_p
    kernel32.GlobalUnlock.argtypes = [ctypes.c_void_p]

    CF_UNICODETEXT = 13
    # Ứng dụng khác có thể đang giữ clipboard trong chốc lát
    for _ in range(5):
        if user32.OpenClipboard(None):
            break
        time.sleep(0.05)
    else:
        return ""
    try:
        handle = user32.GetClipboardData(CF_UNICODETEXT)
        if not handle:
            return ""
        ptr = kernel32.GlobalLock(handle)
        if not ptr:
            return ""
        try:
            return ctypes.wstring_at(ptr)
        finally:
            kernel32.GlobalUnlock(handle)
    finally:
        user32.CloseClipboard()


# ── Chạy yt-dlp ─────────────────────────────────────────────────────

class _ErrorLogger:
    """Giữ lại thông báo lỗi mà yt-dlp bỏ qua khi bật ignoreerrors."""

    def __init__(self):
        self.errors = []

    def debug(self, msg):
        pass

    def warning(self, msg):
        pass

    def error(self, msg):
        msg = re.sub(r"\x1b\[[0-9;]*m", "", str(msg))
        self.errors.append(msg.removeprefix("ERROR: ").strip())


def _run_ydl(url, opts, outdir):
    """Tải một link vào outdir, raise RuntimeError nếu yt-dlp báo lỗi."""
    logger = _ErrorLogger()
    run_opts = {**opts, "logger": logger, "paths": {"home": outdir}}
    with YoutubeDL(run_opts) as ydl:
        retcode = ydl.download([url])
    if retcode:
        raise RuntimeError("; ".join(logger.errors) or "yt-dlp không tải được link này")


def _run_ydl_audio(url, opts, outdir):
    """Tải và chuyển MP3 trong thư mục tạm rồi mới đưa vào outdir.

    Nếu làm thẳng trong outdir, yt-dlp sẽ dùng lại video trùng tên đã tải
    trước đó làm nguồn rồi xóa nó sau khi chuyển đổi.
    """
    os.makedirs(outdir, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".video_dl_", dir=outdir) as tmp:
        try:
            _run_ydl(url, opts, tmp)
        finally:
            # Playlist lỗi một phần vẫn giữ các bài đã xong
            for name in os.listdir(tmp):
                if name.endswith(".mp3"):
                    os.replace(os.path.join(tmp, name), os.path.join(outdir, name))


# ── PyWebView API ───────────────────────────────────────────────────

class Api:
    def __init__(self):
        self._window = None
        self._downloading = False
        self._ffmpeg_dir = None

    def set_window(self, window):
        self._window = window

    def get_downloads_folder(self):
        return _get_downloads_folder()

    def check_ffmpeg(self):
        loc = _find_ffmpeg()
        if loc:
            self._ffmpeg_dir = loc
            return json.dumps({"ok": True, "path": loc})
        return json.dumps({"ok": False})

    def install_ffmpeg(self):
        def _progress(msg):
            js = f"window._onBackend({json.dumps({'event': 'log', 'msg': '[ffmpeg] ' + msg})})"
            try:
                self._window.evaluate_js(js)
            except Exception:
                pass
        try:
            loc = _download_ffmpeg(on_progress=_progress)
            if loc:
                self._ffmpeg_dir = loc
                return json.dumps({"ok": True, "path": loc})
        except Exception as e:
            return json.dumps({"ok": False, "error": str(e)})
        return json.dumps({"ok": False, "error": "Không tải được ffmpeg"})

    def paste_clipboard(self):
        try:
            return _read_clipboard_text()
        except Exception:
            return ""

    def browse_folder(self, initial_dir):
        result = self._window.create_file_dialog(
            webview.FOLDER_DIALOG,
            directory=initial_dir
        )
        if result and len(result) > 0:
            return result[0]
        return ""

    def start_download(self, urls_json, outdir, audio_only, cookie_browser=""):
        if self._downloading:
            return json.dumps({"error": "Đang tải..."})
        if YoutubeDL is None:
            return json.dumps({"error": "yt-dlp chưa được cài đặt."})

        urls = json.loads(urls_json)
        if not urls:
            return json.dumps({"error": "Không có link nào."})

        self._downloading = True
        threading.Thread(
            target=self._do_download,
            args=(urls, outdir, audio_only, cookie_browser),
            daemon=True
        ).start()
        return json.dumps({"ok": True, "total": len(urls)})

    def _do_download(self, urls, outdir, audio_only, cookie_browser=""):
        total = len(urls)
        done = 0
        errors = 0

        def _emit(event, data):
            js = f"window._onBackend({json.dumps({'event': event, **data})})"
            try:
                self._window.evaluate_js(js)
            except Exception:
                pass

        tuoitre = [(i, u) for i, u in enumerate(urls) if _is_tuoitre_video(u)]
        normal = [(i, u) for i, u in enumerate(urls) if not _is_tuoitre_video(u)]

        def progress_hook(d):
            if d["status"] == "downloading":
                pct = d.get("_percent_str", "").strip()
                spd = d.get("_speed_str", "").strip()
                _emit("progress_detail", {"percent": pct, "speed": spd})

        ffmpeg_loc = self._ffmpeg_dir or _find_ffmpeg()
        opts = {
            "outtmpl": "%(uploader)s_%(id)s.%(ext)s",
            "restrictfilenames": True,
            "concurrent_fragment_downloads": 4,
            "retries": 5,
            "ignoreerrors": True,
            "noplaylist": False,
            "progress_hooks": [progress_hook],
            "quiet": True,
            "no_warnings": True,
        }
        if ffmpeg_loc:
            opts["ffmpeg_location"] = ffmpeg_loc
        if cookie_browser:
            opts["cookiesfrombrowser"] = (cookie_browser,)
        if audio_only:
            opts["format"] = "bestaudio/best"
            opts["postprocessors"] = [{
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": "192",
            }]
        else:
            opts["format"] = "bv*[ext=mp4]+ba[ext=m4a]/bv*+ba/b"
            opts["merge_output_format"] = "mp4"

        run = _run_ydl_audio if audio_only else _run_ydl

        # Tuổi Trẻ URLs
        for idx, tu in tuoitre:
            _emit("log", {"msg": f"[tuoitre] Đang trích xuất: {tu}"})
            try:
                mp4 = _extract_tuoitre(tu)
                if mp4:
                    _emit("log", {"msg": f"[tuoitre] → {mp4}"})
                    tt_opts = dict(opts)
                    tt_opts["http_headers"] = {"Referer": "https://tuoitre.vn/"}
                    run(mp4, tt_opts, outdir)
                    _emit("log", {"msg": f"[✓] Tải xong: {tu}"})
                else:
                    run(tu, opts, outdir)
                    _emit("log", {"msg": f"[✓] Tải xong: {tu}"})
            except Exception as e:
                _emit("log", {"msg": f"[✗] Lỗi: {e}"})
                errors += 1
            done += 1
            _emit("progress", {"done": done, "total": total})

        # Normal URLs
        for idx, nu in normal:
            _emit("log", {"msg": f"[yt-dlp] Đang tải: {nu}"})
            try:
                run(nu, opts, outdir)
                _emit("log", {"msg": f"[✓] Tải xong: {nu}"})
            except Exception as e:
                err_msg = str(e)
                if "Could not copy" in err_msg and "cookie" in err_msg.lower():
                    _emit("log", {"msg": f"[✗] Trình duyệt đang mở — hãy tắt trình duyệt rồi thử lại"})
                else:
                    _emit("log", {"msg": f"[✗] Lỗi: {e}"})
                errors += 1
            done += 1
            _emit("progress", {"done": done, "total": total})

        _emit("done", {"total": total, "errors": errors})
        self._downloading = False


# ── HTML ────────────────────────────────────────────────────────────

HTML = """<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Video Downloader</title>
<style>
*{margin:0;padding:0;box-sizing:border-box}
:root{
  --bg:#0f0f1a;
  --surface:#1a1a2e;
  --surface2:#232340;
  --border:#2d2d50;
  --text:#e2e8f0;
  --text2:#94a3b8;
  --accent:#6366f1;
  --accent2:#818cf8;
  --accent-glow:rgba(99,102,241,.25);
  --success:#22c55e;
  --error:#ef4444;
  --warning:#f59e0b;
  --radius:12px;
}
html,body{
  height:100%;
  font-family:'Segoe UI','Inter',system-ui,sans-serif;
  background:var(--bg);
  color:var(--text);
  overflow:hidden;
  user-select:none;
}
body{display:flex;flex-direction:column}

/* Header */
.header{
  padding:20px 24px 16px;
  background:linear-gradient(135deg,#1a1a2e 0%,#16213e 100%);
  border-bottom:1px solid var(--border);
  position:relative;
  overflow:hidden;
}
.header::before{
  content:'';position:absolute;top:-50%;right:-20%;
  width:300px;height:300px;
  background:radial-gradient(circle,var(--accent-glow) 0%,transparent 70%);
  pointer-events:none;
}
.header h1{
  font-size:22px;font-weight:700;
  background:linear-gradient(135deg,#c7d2fe,#818cf8);
  -webkit-background-clip:text;-webkit-text-fill-color:transparent;
  background-clip:text;
  position:relative;z-index:1;
}
.header p{font-size:12px;color:var(--text2);margin-top:4px;position:relative;z-index:1}

/* Main content */
.main{flex:1;display:flex;flex-direction:column;padding:16px 24px;gap:12px;overflow:hidden}

/* Links input */
.input-label{font-size:13px;color:var(--text2);font-weight:500;margin-bottom:4px}
.links-box{
  flex:1;min-height:120px;
  background:var(--surface);
  border:1px solid var(--border);
  border-radius:var(--radius);
  padding:12px;
  font-family:'Cascadia Code','Consolas',monospace;
  font-size:13px;
  color:var(--text);
  line-height:1.6;
  resize:none;
  outline:none;
  transition:border-color .2s,box-shadow .2s;
}
.links-box:focus{
  border-color:var(--accent);
  box-shadow:0 0 0 3px var(--accent-glow);
}
.links-box::placeholder{color:#4a5568}

/* Button row */
.btn-row{display:flex;gap:8px;flex-wrap:wrap}
.btn{
  display:inline-flex;align-items:center;gap:6px;
  padding:8px 16px;
  border:1px solid var(--border);
  border-radius:8px;
  background:var(--surface);
  color:var(--text);
  font-size:13px;font-weight:500;
  cursor:pointer;
  transition:all .15s ease;
}
.btn:hover{background:var(--surface2);border-color:var(--accent2)}
.btn:active{transform:scale(.97)}
.btn svg{width:16px;height:16px}

/* Dir row */
.dir-row{display:flex;gap:8px;align-items:center}
.dir-label{font-size:13px;color:var(--text2);white-space:nowrap}
.dir-input{
  flex:1;
  padding:8px 12px;
  background:var(--surface);
  border:1px solid var(--border);
  border-radius:8px;
  color:var(--text);
  font-size:13px;
  outline:none;
  transition:border-color .2s;
}
.dir-input:focus{border-color:var(--accent)}
.btn-browse{padding:8px 12px}

/* Checkbox */
.checkbox-row{display:flex;align-items:center;gap:8px}
.checkbox-row input[type=checkbox]{
  width:18px;height:18px;
  accent-color:var(--accent);
  cursor:pointer;
}
.checkbox-row label{font-size:13px;cursor:pointer;color:var(--text2)}

/* Download button */
.btn-download{
  padding:12px 24px;
  background:linear-gradient(135deg,var(--accent),#7c3aed);
  border:none;
  border-radius:var(--radius);
  color:#fff;
  font-size:15px;font-weight:600;
  cursor:pointer;
  transition:all .2s ease;
  box-shadow:0 4px 15px var(--accent-glow);
  position:relative;
  overflow:hidden;
}
.btn-download:hover{
  transform:translateY(-1px);
  box-shadow:0 6px 25px rgba(99,102,241,.4);
}
.btn-download:active{transform:translateY(0);box-shadow:0 2px 10px var(--accent-glow)}
.btn-download:disabled{
  opacity:.5;cursor:not-allowed;
  transform:none;box-shadow:none;
}
.btn-download .ripple{
  position:absolute;border-radius:50%;
  background:rgba(255,255,255,.3);
  transform:scale(0);animation:ripple .6s linear;
  pointer-events:none;
}
@keyframes ripple{to{transform:scale(4);opacity:0}}

/* Progress */
.progress-wrap{
  background:var(--surface);
  border-radius:8px;
  overflow:hidden;
  height:6px;
  position:relative;
}
.progress-bar{
  height:100%;
  width:0%;
  background:linear-gradient(90deg,var(--accent),#a78bfa);
  border-radius:8px;
  transition:width .3s ease;
  position:relative;
}
.progress-bar.active::after{
  content:'';position:absolute;top:0;left:0;right:0;bottom:0;
  background:linear-gradient(90deg,transparent,rgba(255,255,255,.2),transparent);
  animation:shimmer 1.5s infinite;
}
@keyframes shimmer{
  0%{transform:translateX(-100%)}
  100%{transform:translateX(100%)}
}

/* Status */
.status{
  font-size:12px;
  color:var(--text2);
  display:flex;
  align-items:center;
  gap:6px;
  min-height:20px;
}
.status .dot{
  width:8px;height:8px;
  border-radius:50%;
  background:var(--success);
  display:inline-block;
}
.status .dot.idle{background:#64748b}
.status .dot.downloading{background:var(--accent);animation:pulse 1s infinite}
.status .dot.error{background:var(--error)}
@keyframes pulse{0%,100%{opacity:1}50%{opacity:.4}}

/* Log */
.log-wrap{
  flex:1;min-height:60px;
  background:var(--surface);
  border:1px solid var(--border);
  border-radius:var(--radius);
  overflow:hidden;
  display:flex;flex-direction:column;
}
.log-header{
  padding:8px 12px;
  background:var(--surface2);
  border-bottom:1px solid var(--border);
  font-size:11px;font-weight:600;
  color:var(--text2);
  text-transform:uppercase;
  letter-spacing:.5px;
}
.log-body{
  flex:1;
  overflow-y:auto;
  padding:8px 12px;
  font-family:'Cascadia Code','Consolas',monospace;
  font-size:12px;
  line-height:1.7;
  color:var(--text2);
}
.log-body::-webkit-scrollbar{width:6px}
.log-body::-webkit-scrollbar-track{background:transparent}
.log-body::-webkit-scrollbar-thumb{background:#333;border-radius:3px}
.log-line{padding:1px 0}
.log-line.success{color:var(--success)}
.log-line.error{color:var(--error)}
.log-line.info{color:var(--accent2)}

/* Toast */
.toast{
  position:fixed;bottom:20px;left:50%;transform:translateX(-50%) translateY(80px);
  padding:10px 20px;
  background:var(--surface2);
  border:1px solid var(--border);
  border-radius:10px;
  font-size:13px;
  color:var(--text);
  box-shadow:0 8px 32px rgba(0,0,0,.4);
  opacity:0;
  transition:all .3s ease;
  z-index:999;
  pointer-events:none;
}
.toast.show{opacity:1;transform:translateX(-50%) translateY(0)}
</style>
</head>
<body>

<div class="header">
  <h1>Video Downloader</h1>
  <p>TikTok &middot; Facebook &middot; YouTube &middot; Tuổi Trẻ &middot; v.v.</p>
</div>

<div class="main">
  <div style="display:flex;flex-direction:column;flex:1;min-height:0">
    <div class="input-label">Dán link video (mỗi dòng 1 link)</div>
    <textarea class="links-box" id="linksBox"
      placeholder="https://www.tiktok.com/@user/video/...&#10;https://tuoitre.vn/video/...&#10;https://www.facebook.com/reel/..."></textarea>
  </div>

  <div class="btn-row">
    <button class="btn" onclick="pasteClipboard()">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="9" y="9" width="13" height="13" rx="2"/><path d="M5 15H4a2 2 0 01-2-2V4a2 2 0 012-2h9a2 2 0 012 2v1"/></svg>
      Dán từ clipboard
    </button>
    <button class="btn" onclick="clearLinks()">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M3 6h18M19 6v14a2 2 0 01-2 2H7a2 2 0 01-2-2V6m3 0V4a2 2 0 012-2h4a2 2 0 012 2v2"/></svg>
      Xóa
    </button>
  </div>

  <div class="dir-row">
    <span class="dir-label">Lưu vào:</span>
    <input type="text" class="dir-input" id="dirInput">
    <button class="btn btn-browse" onclick="browseFolder()">...</button>
  </div>

  <div class="checkbox-row" style="gap:16px;flex-wrap:wrap">
    <div style="display:flex;align-items:center;gap:8px">
      <input type="checkbox" id="audioOnly">
      <label for="audioOnly">Chỉ tải âm thanh (MP3)</label>
    </div>
    <div style="display:flex;align-items:center;gap:8px">
      <label for="cookieBrowser" style="font-size:13px;color:var(--text2);white-space:nowrap" title="Dùng cookie trình duyệt để tải video cần đăng nhập (FB Stories, v.v.). Tắt trình duyệt trước khi dùng.">Cookie:</label>
      <select id="cookieBrowser" style="padding:4px 8px;background:var(--surface);border:1px solid var(--border);border-radius:6px;color:var(--text);font-size:13px;outline:none;cursor:pointer" title="Tắt trình duyệt trước khi dùng">
        <option value="">Không dùng</option>
        <option value="chrome">Chrome</option>
        <option value="edge">Edge</option>
        <option value="firefox">Firefox</option>
        <option value="brave">Brave</option>
      </select>
    </div>
  </div>

  <button class="btn-download" id="btnDownload" onclick="startDownload(this, event)">
    Tải video
  </button>

  <div class="progress-wrap">
    <div class="progress-bar" id="progressBar"></div>
  </div>

  <div class="status">
    <span class="dot idle" id="statusDot"></span>
    <span id="statusText">Sẵn sàng</span>
  </div>

  <div class="log-wrap">
    <div class="log-header">Log</div>
    <div class="log-body" id="logBody"></div>
  </div>
</div>

<div class="toast" id="toast"></div>

<script>
const linksBox = document.getElementById('linksBox');
const dirInput = document.getElementById('dirInput');
const btnDownload = document.getElementById('btnDownload');
const progressBar = document.getElementById('progressBar');
const statusDot = document.getElementById('statusDot');
const statusText = document.getElementById('statusText');
const logBody = document.getElementById('logBody');
const toast = document.getElementById('toast');

// Init
window.addEventListener('pywebviewready', async () => {
  const folder = await pywebview.api.get_downloads_folder();
  dirInput.value = folder;
  // Check ffmpeg
  const ff = JSON.parse(await pywebview.api.check_ffmpeg());
  if (!ff.ok) {
    addLog('[ffmpeg] Không tìm thấy ffmpeg, đang tải tự động...', 'info');
    setStatus('Đang tải ffmpeg...', 'downloading');
    const result = JSON.parse(await pywebview.api.install_ffmpeg());
    if (result.ok) {
      addLog('[ffmpeg] Đã cài xong: ' + result.path, 'success');
      setStatus('Sẵn sàng', 'idle');
    } else {
      addLog('[ffmpeg] Lỗi: ' + (result.error || 'Không tải được'), 'error');
      addLog('[ffmpeg] Một số tính năng (MP3, merge) có thể không hoạt động', 'error');
      setStatus('Sẵn sàng (thiếu ffmpeg)', 'idle');
    }
  }
});

function showToast(msg, duration = 2500) {
  toast.textContent = msg;
  toast.classList.add('show');
  setTimeout(() => toast.classList.remove('show'), duration);
}

async function pasteClipboard() {
  const text = await pywebview.api.paste_clipboard();
  if (text) {
    linksBox.value += (linksBox.value && !linksBox.value.endsWith('\\n') ? '\\n' : '') + text.trim() + '\\n';
    showToast('Đã dán từ clipboard');
  }
}

function clearLinks() {
  linksBox.value = '';
  linksBox.focus();
}

async function browseFolder() {
  const dir = await pywebview.api.browse_folder(dirInput.value);
  if (dir) dirInput.value = dir;
}

function addLog(msg, type = '') {
  const line = document.createElement('div');
  line.className = 'log-line ' + type;
  line.textContent = msg;
  logBody.appendChild(line);
  logBody.scrollTop = logBody.scrollHeight;
}

function setStatus(text, state = 'idle') {
  statusText.textContent = text;
  statusDot.className = 'dot ' + state;
}

function setProgress(pct) {
  progressBar.style.width = pct + '%';
  if (pct > 0 && pct < 100) {
    progressBar.classList.add('active');
  } else {
    progressBar.classList.remove('active');
  }
}

async function startDownload(btn, e) {
  // Ripple effect
  const ripple = document.createElement('span');
  ripple.className = 'ripple';
  const rect = btn.getBoundingClientRect();
  ripple.style.left = (e.clientX - rect.left) + 'px';
  ripple.style.top = (e.clientY - rect.top) + 'px';
  ripple.style.width = ripple.style.height = Math.max(rect.width, rect.height) + 'px';
  btn.appendChild(ripple);
  setTimeout(() => ripple.remove(), 600);

  const raw = linksBox.value.trim();
  const urls = raw.split('\\n').map(s => s.trim()).filter(s => s && !s.startsWith('#'));
  if (!urls.length) {
    showToast('Hãy dán ít nhất 1 link video');
    return;
  }

  btnDownload.disabled = true;
  btnDownload.textContent = 'Đang tải...';
  setProgress(0);
  setStatus('Đang chuẩn bị...', 'downloading');
  logBody.innerHTML = '';

  const result = await pywebview.api.start_download(
    JSON.stringify(urls),
    dirInput.value,
    document.getElementById('audioOnly').checked,
    document.getElementById('cookieBrowser').value
  );
  const data = JSON.parse(result);
  if (data.error) {
    showToast(data.error);
    btnDownload.disabled = false;
    btnDownload.textContent = 'Tải video';
    setStatus('Lỗi', 'error');
  }
}

// Backend events
window._onBackend = function(data) {
  switch (data.event) {
    case 'log': {
      const m = data.msg;
      if (m.startsWith('[ffmpeg] Đang tải ffmpeg:')) {
        const match = m.match(/(\\d+)\\/(\\d+) MB \\((\\d+)%\\)/);
        if (match) {
          setStatus(`Đang tải ffmpeg: ${match[1]}/${match[2]} MB`, 'downloading');
          setProgress(parseInt(match[3]));
        }
        break;
      }
      if (m.startsWith('[ffmpeg] Đang giải nén')) {
        setStatus('Đang giải nén ffmpeg...', 'downloading');
        setProgress(100);
        break;
      }
      const type = m.startsWith('[✓]') ? 'success'
                 : m.startsWith('[✗]') ? 'error'
                 : m.startsWith('[tuoitre]') || m.startsWith('[yt-dlp]') || m.startsWith('[ffmpeg]') ? 'info'
                 : '';
      addLog(m, type);
      break;
    }
    case 'progress':
      const pct = Math.round((data.done / data.total) * 100);
      setProgress(pct);
      setStatus(`Đang tải ${data.done}/${data.total}...`, 'downloading');
      break;
    case 'progress_detail':
      setStatus(`Đang tải... ${data.percent}  ${data.speed}`, 'downloading');
      break;
    case 'done':
      setProgress(100);
      const ok = data.total - data.errors;
      const msg = data.errors
        ? `Tải được ${ok}/${data.total} link (${data.errors} lỗi)`
        : `Hoàn tất ${data.total} link!`;
      setStatus(msg, data.errors ? 'error' : 'idle');
      addLog('', '');
      addLog(`═══ ${msg} ═══`, data.errors ? 'error' : 'success');
      btnDownload.disabled = false;
      btnDownload.textContent = 'Tải video';
      showToast(msg);
      break;
  }
};
</script>
</body>
</html>"""


# ── Main ────────────────────────────────────────────────────────────

def main():
    api = Api()
    window = webview.create_window(
        "Video Downloader",
        html=HTML,
        width=720,
        height=640,
        min_size=(500, 500),
        js_api=api,
        background_color="#0f0f1a",
    )
    api.set_window(window)
    webview.start(debug=False)


if __name__ == "__main__":
    main()
