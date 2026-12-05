"""Small ffmpeg helpers shared by inventory.py and build.py."""

import json
import subprocess

VIDEO = {".mp4", ".mov", ".m4v", ".webm", ".mkv"}
IMAGE = {".jpg", ".jpeg", ".png", ".webp", ".gif"}
AUDIO = {".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg"}


class MediaError(Exception):
    pass


def run(command):
    try:
        result = subprocess.run(command, capture_output=True, text=True, errors="replace")
    except FileNotFoundError:
        raise MediaError(f"{command[0]} not found (macOS: brew install ffmpeg)")
    if result.returncode != 0:
        raise MediaError("\n".join(result.stderr.strip().splitlines()[-3:]))
    return result.stdout


def probe(path):
    data = json.loads(run(["ffprobe", "-v", "error", "-show_streams", "-show_format",
                           "-of", "json", str(path)]))
    streams = data.get("streams", [])
    video = next((s for s in streams if s.get("codec_type") == "video"), {})
    width, height = video.get("width"), video.get("height")
    rotation = next((d["rotation"] for d in video.get("side_data_list", []) if "rotation" in d), 0)
    if abs(int(rotation)) % 180 == 90:
        width, height = height, width
    try:
        duration = float(data["format"]["duration"])
    except (KeyError, ValueError):
        raise MediaError("no duration")
    return {"duration": duration, "width": width, "height": height,
            "audio": any(s.get("codec_type") == "audio" for s in streams)}


def grab_frame(source, at, target, width=540):
    seek = ["-ss", f"{max(at, 0):.3f}"] if source.suffix.lower() in VIDEO else []
    target.unlink(missing_ok=True)
    run(["ffmpeg", "-nostdin", "-v", "error", "-y", *seek, "-i", str(source),
         "-vf", f"scale={width}:-2", "-frames:v", "1", "-update", "1", str(target)])
    if not target.is_file():
        raise MediaError(f"no frame at {at:.2f}s in {source.name}")


def seconds(value):
    """Accept 12.5, "12.5", "00:12.5" or "00:00:12,500"."""
    if isinstance(value, (int, float)):
        return float(value)
    total = 0.0
    for part in str(value).strip().replace(",", ".").split(":"):
        total = total * 60 + float(part)
    return total


def clock(value):
    minutes, secs = divmod(round(value, 1), 60)
    return f"{int(minutes):02}:{secs:04.1f}"
