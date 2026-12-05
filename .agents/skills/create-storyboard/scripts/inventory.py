#!/usr/bin/env python3
"""List the footage and images under assets/ and make contact sheets to look at.

Needs Python 3.9+ and ffmpeg. No third-party packages.
"""

import argparse
import hashlib
import sys
import tempfile
from pathlib import Path

import media

SHEET_COLUMNS, SHEET_ROWS = 4, 3


def contact_sheet(video, length, target):
    """Tile evenly spaced frames. Returns the time of each tile, left to right, top to bottom."""
    count = SHEET_COLUMNS * SHEET_ROWS
    times = [length * (i + 0.5) / count for i in range(count)]
    with tempfile.TemporaryDirectory() as folder:
        for i, at in enumerate(times):
            media.grab_frame(video, at, Path(folder) / f"f{i:02}.jpg", width=320)
        media.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(Path(folder) / "f%02d.jpg"),
                   "-vf", f"tile={SHEET_COLUMNS}x{SHEET_ROWS}:padding=6:color=white",
                   "-frames:v", "1", str(target)])
    return times


def main():
    parser = argparse.ArgumentParser(description="Inventory project assets for storyboarding.")
    parser.add_argument("--root", default=".", help="project root (default: current folder)")
    parser.add_argument("--assets", default="assets", help="assets folder inside the root")
    parser.add_argument("--out", default="storyboards/_inventory", help="folder for the report")
    args = parser.parse_args()

    root = Path(args.root).resolve()
    assets = root / args.assets
    if not assets.is_dir():
        sys.exit(f"error: assets folder not found: {assets}")
    out = root / args.out
    out.mkdir(parents=True, exist_ok=True)
    sfx = assets / "sfx"

    files = sorted(p for p in assets.rglob("*")
                   if p.is_file() and not p.name.startswith(".") and sfx not in p.parents)
    videos = [p for p in files if p.suffix.lower() in media.VIDEO]
    images = [p for p in files if p.suffix.lower() in media.IMAGE]
    audios = [p for p in files if p.suffix.lower() in media.AUDIO]

    lines = ["# Asset inventory", "", f"## Video ({len(videos)})", ""]
    if not videos:
        lines += [f"No video found under {args.assets}/ (sfx excluded).", ""]
    for video in videos:
        name = video.relative_to(root).as_posix()
        try:
            info = media.probe(video)
            tag = hashlib.sha1(name.encode()).hexdigest()[:6]
            sheet = out / f"{video.stem}-{tag}.jpg"
            times = contact_sheet(video, info["duration"], sheet)
        except media.MediaError as error:
            lines += [f"### {name}", "", f"Could not read: {error}", ""]
            continue
        srt = video.with_suffix(".srt")
        lines += [
            f"### {name}", "",
            f"- length {media.clock(info['duration'])}, {info['width']}x{info['height']}, "
            f"audio: {'yes' if info['audio'] else 'no'}",
            f"- subtitles: {srt.relative_to(root).as_posix() if srt.is_file() else 'none yet'}",
            f"- contact sheet: {sheet.relative_to(root).as_posix()}",
            f"- tile times ({SHEET_COLUMNS} per row): " + ", ".join(media.clock(t) for t in times), ""]

    for title, group in (("Images", images), ("Audio", audios)):
        lines += [f"## {title} ({len(group)})", ""]
        lines += [f"- {p.relative_to(root).as_posix()}" for p in group] + [""]

    lines += ["## Sound effects and music", ""]
    if sfx.is_dir():
        index = sfx / "SFX-INDEX.md"
        if index.is_file():
            lines.append(f"Search {index.relative_to(root).as_posix()} for sounds by use and length.")
        for folder in sorted(p for p in sfx.iterdir() if p.is_dir()):
            count = sum(1 for f in folder.iterdir() if f.suffix.lower() in media.AUDIO | media.VIDEO)
            lines.append(f"- {folder.relative_to(root).as_posix()}/ ({count} files)")
    else:
        lines.append("No sfx folder.")

    report = "\n".join(lines) + "\n"
    (out / "inventory.md").write_text(report, encoding="utf-8")
    print(report)


if __name__ == "__main__":
    try:
        main()
    except media.MediaError as error:
        sys.exit(f"error: {error}")
