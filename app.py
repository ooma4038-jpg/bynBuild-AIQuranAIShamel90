import os
import shutil
import tempfile
from urllib.parse import urlparse

from flask import Flask, jsonify, request, send_file, send_from_directory
from yt_dlp import YoutubeDL
from yt_dlp.utils import DownloadError

app = Flask(__name__, static_folder="static")

ALLOWED_HOSTS = (
    "youtube.com", "youtu.be",
    "facebook.com", "fb.watch",
    "instagram.com",
)


def host_allowed(url: str) -> bool:
    try:
        parsed = urlparse(url)
        host = (parsed.hostname or "").lower()
    except ValueError:
        return False
    if parsed.scheme not in ("http", "https"):
        return False
    return any(host == h or host.endswith("." + h) for h in ALLOWED_HOSTS)


def build_options(fmt: str, folder: str) -> dict:
    opts = {
        "outtmpl": os.path.join(folder, "%(title).80s.%(ext)s"),
        "noplaylist": True,
        "quiet": True,
        "restrictfilenames": False,
    }
    if fmt == "mp3":
        opts["format"] = "bestaudio/best"
        opts["postprocessors"] = [{
            "key": "FFmpegExtractAudio",
            "preferredcodec": "mp3",
            "preferredquality": "192",
        }]
    else:
        opts["format"] = "bv*[ext=mp4]+ba[ext=m4a]/b[ext=mp4]/bv*+ba/b"
        opts["merge_output_format"] = "mp4"
    return opts


@app.get("/")
def index():
    return send_from_directory("static", "index.html")


@app.post("/api/download")
def download():
    data = request.get_json(silent=True) or {}
    url = (data.get("url") or "").strip()
    fmt = data.get("format", "mp4")

    if fmt not in ("mp4", "mp3"):
        return jsonify(error="الصيغة غير مدعومة. اختر MP4 أو MP3."), 400
    if not host_allowed(url):
        return jsonify(error="الرابط غير مدعوم. الصق رابطًا من يوتيوب أو فيسبوك أو إنستغرام."), 400

    folder = tempfile.mkdtemp(prefix="dl_")
    try:
        with YoutubeDL(build_options(fmt, folder)) as ydl:
            ydl.download([url])
        files = os.listdir(folder)
        wanted = [f for f in files if f.lower().endswith("." + fmt)]
        if not wanted:
            raise FileNotFoundError
        path = os.path.join(folder, wanted[0])
        response = send_file(path, as_attachment=True, download_name=wanted[0])
        response.call_on_close(lambda: shutil.rmtree(folder, ignore_errors=True))
        return response
    except DownloadError:
        shutil.rmtree(folder, ignore_errors=True)
        return jsonify(error="تعذّر التحميل. تأكد أن الرابط عام وصحيح، وأن المحتوى متاح."), 422
    except FileNotFoundError:
        shutil.rmtree(folder, ignore_errors=True)
        return jsonify(error="لم يُنتَج الملف. تأكد من تثبيت ffmpeg."), 500


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
