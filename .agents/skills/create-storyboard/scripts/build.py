#!/usr/bin/env python3
"""Check storyboard.json against the project assets, then write storyboard.md and index.html.

Needs Python 3.9+ and ffmpeg. No third-party packages.
"""

import argparse
import html
import json
import os
import re
import sys
import unicodedata
from pathlib import Path
from urllib.parse import quote

import media

HOOK_DATABASE = Path(__file__).resolve().parent.parent / "references" / "hook-database.md"
CATEGORY_THAI = {
    "01": "ช่องว่างความอยากรู้", "02": "สวนกระแส", "03": "ความน่าเชื่อถือ / หลักฐาน",
    "04": "กระตุ้นอารมณ์", "05": "ลิสต์ / รวมของมีค่า", "06": "คำถาม", "07": "เล่าเรื่อง",
    "08": "ปฏิเสธ / ทลายความเชื่อ", "09": "ตัวเลขเจาะจง", "10": "สารภาพเรื่องส่วนตัว",
}
CAPTIONS = {"facebook": ["body"], "instagram": ["body"], "youtube": ["title", "body"], "tiktok": ["body"]}
VOICES = {"original", "voiceover", "none"}
TRANSITIONS = {"cut", "jump-cut", "fade", "dissolve", "whip-pan", "zoom", "slide", "wipe", "glitch", "none"}
MAX_LINE = 42


def obj(value):
    return value if isinstance(value, dict) else {}


def items(value):
    return value if isinstance(value, list) else []


def width(text):
    return sum(1 for c in text if unicodedata.category(c) not in ("Mn", "Me", "Cf"))


def read_srt(path):
    cues = []
    for block in re.split(r"\n\s*\n", path.read_text(encoding="utf-8-sig").replace("\r", "")):
        lines = block.strip().split("\n")
        for i, line in enumerate(lines):
            if "-->" in line:
                start, end = (media.seconds(part.split()[0]) for part in line.split("-->"))
                text = " ".join(lines[i + 1:]).strip()
                if text:
                    cues.append((start, end, text))
                break
    return cues


def load_hooks(path=HOOK_DATABASE):
    """Read formula id -> category and formula text from the hook database tables."""
    formulas, category = {}, None
    for line in path.read_text(encoding="utf-8").splitlines():
        heading = re.match(r"## Category (\d+)\s*\W\s*(.+)", line)
        if heading:
            category = (heading[1], heading[2].strip())
            continue
        row = re.match(r"\|\s*(\d{3})\s*\|([^|]+)\|", line)
        if row and category:
            formulas[row[1]] = {"category": category[0], "name": category[1], "formula": row[2].strip()}
    return formulas


def hook_type(hook):
    found = hook["_formula"]
    return f"{found['name']} ({CATEGORY_THAI.get(found['category'], found['name'])})"


class Board:
    def __init__(self, root):
        self.root = root
        self.errors, self.warnings = [], []
        self._probes = {}

    def need(self, holder, keys, where):
        for key in keys:
            value = holder.get(key)
            if not isinstance(value, str) or not value.strip():
                self.errors.append(f"{where}: '{key}' is required")

    def file(self, name, where):
        if not isinstance(name, str) or not name:
            self.errors.append(f"{where}: file path must be text")
            return None
        path = (self.root / name).resolve()
        if self.root not in path.parents:
            self.errors.append(f"{where}: path must stay inside the project: {name}")
        elif not path.is_file():
            self.errors.append(f"{where}: file not found: {name}")
        else:
            return path
        return None

    def probe(self, path):
        if path not in self._probes:
            self._probes[path] = media.probe(path)
        return self._probes[path]

    def timed_source(self, shot, where):
        """Resolve source, in, out and duration of a shot into shot['_...'] fields."""
        source = shot.get("source")
        path = self.file(source, where) if source else None
        shot["_path"] = path
        try:
            if path and path.suffix.lower() in media.VIDEO:
                start, end = media.seconds(shot["in"]), media.seconds(shot["out"])
                length = self.probe(path)["duration"]
                if not 0 <= start < end <= length + 0.1:
                    self.errors.append(f"{where}: in/out {start:.1f}-{end:.1f}s is outside "
                                       f"{source} (length {length:.1f}s)")
                    shot["_path"] = None
                shot["_in"], shot["_out"], shot["_length"] = start, end, max(end - start, 0)
            else:
                shot["_length"] = media.seconds(shot["duration"])
                if shot["_length"] <= 0:
                    self.errors.append(f"{where}: duration must be above 0")
        except KeyError as missing:
            self.errors.append(f"{where}: {missing} is required "
                               "(video needs in and out; image or graphic needs duration)")
            shot["_length"], shot["_path"] = 0, None
        except (ValueError, media.MediaError) as error:
            self.errors.append(f"{where}: {error}")
            shot["_length"], shot["_path"] = 0, None

    def subtitles(self, shot, where):
        value = shot.get("subtitle")
        if value == "auto":
            if "_in" not in shot or not shot["_path"]:
                self.errors.append(f"{where}: subtitle 'auto' needs a video source with valid in/out")
                return []
            srt = (self.file(shot["srt"], where) if shot.get("srt")
                   else shot["_path"].with_suffix(".srt"))
            if not srt or not srt.is_file():
                self.errors.append(f"{where}: no .srt for {shot['source']}")
                return []
            lines = [text for start, end, text in read_srt(srt)
                     if shot["_in"] <= (start + end) / 2 < shot["_out"]]
            if not lines:
                self.warnings.append(f"{where}: no speech in this range of {srt.name}")
        elif isinstance(value, list) and all(isinstance(v, str) for v in value):
            lines = [v for v in value if v.strip()]
        else:
            self.errors.append(f"{where}: 'subtitle' must be \"auto\" or a list of lines ([] if mute)")
            return []
        for line in lines:
            if width(line) > MAX_LINE:
                self.warnings.append(f"{where}: subtitle longer than {MAX_LINE} characters: {line}")
        return lines

    def shot(self, shot, where, seen):
        if not isinstance(shot, dict):
            self.errors.append(f"{where}: each shot must be an object")
            return
        self.need(shot, ["id", "visual"], where)
        name = str(shot.get("id", "?"))
        where = f"shot {name}"
        if not re.fullmatch(r"[A-Za-z0-9_-]+", name):
            self.errors.append(f"{where}: id may only use letters, digits, - and _")
        if name.lower() in seen:
            self.errors.append(f"{where}: duplicate id")
        seen.add(name.lower())
        self.timed_source(shot, where)

        sound = obj(shot.get("sound"))
        if sound.get("voice") not in VOICES:
            self.errors.append(f"{where}: sound.voice must be one of {sorted(VOICES)}")
        if sound.get("voice") == "voiceover":
            self.need(sound, ["script"], f"{where} sound")
        for effect in items(sound.get("sfx")):
            self.file(effect, where)

        shot["_subtitle"] = self.subtitles(shot, where)

        transition = obj(shot.get("transition"))
        if transition.get("type") not in TRANSITIONS:
            self.errors.append(f"{where}: transition.type must be one of {sorted(TRANSITIONS)}")
        if transition.get("sfx"):
            self.file(transition["sfx"], where)

    def check(self, data):
        theme = obj(data.get("theme"))
        self.need(data, ["title"], "storyboard")
        self.need(theme, ["name", "mood", "font", "aspect"], "theme")
        colors = items(theme.get("colors"))
        if not colors or not all(isinstance(c, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", c) for c in colors):
            self.errors.append("theme: 'colors' must be a list like [\"#111111\", \"#ffcc00\"]")
        if "music" not in theme:
            self.errors.append("theme: 'music' is required (a file path, or null for none)")
        elif theme["music"]:
            self.file(theme["music"], "theme music")

        captions = obj(data.get("captions"))
        for platform, keys in CAPTIONS.items():
            self.need(obj(captions.get(platform)), keys, f"captions.{platform}")

        seen = set()
        hooks = items(data.get("hooks"))
        if len(hooks) != 3:
            self.errors.append(f"hooks: exactly 3 are required, found {len(hooks)}")
        formulas = load_hooks()
        used = set()
        for number, hook in enumerate(hooks, 1):
            where = f"hook {number}"
            hook = obj(hook)
            self.need(hook, ["formula", "line", "why"], where)
            if hook.get("formula"):
                found = formulas.get(str(hook["formula"]))
                if not found:
                    self.errors.append(f"{where}: formula '{hook['formula']}' is not in "
                                       f"{HOOK_DATABASE.name} (use an id such as \"021\")")
                elif found["category"] in used:
                    self.errors.append(f"{where}: another hook already uses category "
                                       f"'{found['name']}'; the 3 hooks must be different types")
                else:
                    used.add(found["category"])
                    hook["_formula"] = found
            thumb = obj(hook.get("thumbnail"))
            self.need(thumb, ["headline", "visual", "source"], f"{where} thumbnail")
            thumb["_path"] = self.file(thumb["source"], f"{where} thumbnail") if thumb.get("source") else None
            if thumb["_path"]:
                suffix = thumb["_path"].suffix.lower()
                if suffix not in media.VIDEO | media.IMAGE:
                    self.errors.append(f"{where} thumbnail: source must be a video or image")
                    thumb["_path"] = None
                elif suffix in media.VIDEO:
                    try:
                        thumb["_at"] = media.seconds(thumb["at"])
                        if not 0 <= thumb["_at"] < self.probe(thumb["_path"])["duration"]:
                            raise ValueError("'at' is outside the video")
                    except (KeyError, ValueError, media.MediaError) as error:
                        self.errors.append(f"{where} thumbnail: needs a valid 'at' time ({error})")
                        thumb["_path"] = None
            shots = items(hook.get("shots"))
            if not shots:
                self.errors.append(f"{where}: needs at least one shot")
            for shot in shots:
                self.shot(shot, where, seen)
            length = sum(obj(s).get("_length", 0) for s in shots)
            if length > 8:
                self.warnings.append(f"{where}: opening runs {length:.1f}s; viewers decide in the first seconds")

        body = items(data.get("body"))
        if not body:
            self.errors.append("body: needs at least one shot")
        for shot in body:
            self.shot(shot, "body", seen)


# ---------------------------------------------------------------- output

def frames(board, data, folder):
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.glob("*.jpg"):
        old.unlink()
    for number, hook in enumerate(data["hooks"], 1):
        thumb = hook["thumbnail"]
        thumb["_image"] = folder / f"thumbnail-{number}.jpg"
        media.grab_frame(thumb["_path"], thumb.get("_at", 0), thumb["_image"], width=720)
    for shot in [s for h in data["hooks"] for s in h["shots"]] + data["body"]:
        path = shot["_path"]
        if path and path.suffix.lower() in media.VIDEO | media.IMAGE:
            shot["_image"] = folder / f"shot-{shot['id']}.jpg"
            at = shot["_in"] + min(shot["_length"] / 2, 1.0) if "_in" in shot else 0
            media.grab_frame(path, at, shot["_image"], width=360)


def source_label(shot):
    if not shot.get("source"):
        return "graphic (no footage)"
    if "_in" in shot:
        return f"{shot['source']} {media.clock(shot['_in'])}-{media.clock(shot['_out'])}"
    return shot["source"]


def sound_lines(shot):
    sound = shot["sound"]
    lines = [f"voice: {sound['voice']}"]
    if sound.get("script"):
        lines.append(f"script: {sound['script']}")
    lines += [f"sfx: {s}" for s in sound.get("sfx") or []]
    if sound.get("note"):
        lines.append(sound["note"])
    return lines


def transition_lines(shot):
    t = shot["transition"]
    return [t["type"]] + [f"sfx: {t['sfx']}" for _ in [0] if t.get("sfx")] + ([t["note"]] if t.get("note") else [])


def rows(shots):
    """Yield (start on the timeline, shot)."""
    clock = 0.0
    for shot in shots:
        yield clock, shot
        clock += shot["_length"]


def cell(lines):
    return "<br>".join(str(line).replace("|", "\\|").replace("\n", "<br>") for line in lines) or "-"


def markdown(data, folder, warnings):
    def rel(path):
        return quote(os.path.relpath(path, folder))

    theme = data["theme"]
    out = [f"# {data['title']}", "", "## 1. Theme", "",
           f"- **Name:** {theme['name']}", f"- **Mood:** {theme['mood']}",
           f"- **Aspect:** {theme['aspect']}", f"- **Font:** {theme['font']}",
           f"- **Colors:** {', '.join(theme['colors'])}",
           f"- **Music:** {theme['music'] or 'none'}", "", "## 2. Caption", ""]
    for platform, keys in CAPTIONS.items():
        out += [f"### {platform.title()}", ""]
        for key in keys:
            out += [f"**{key.title()}**", "", "```text", data["captions"][platform][key], "```", ""]
    out += ["## 3. Hooks (3 types)", "", "| # | Type | Formula | Opening line | Why it works |",
            "|---|---|---|---|---|"]
    for n, hook in enumerate(data["hooks"], 1):
        out.append(f"| {n} | {hook_type(hook)} | #{hook['formula']} {cell([hook['_formula']['formula']])} | "
                   f"{cell([hook['line']])} | {cell([hook['why']])} |")
    out += ["", "## 4. Thumbnail", ""]
    for n, hook in enumerate(data["hooks"], 1):
        thumb = hook["thumbnail"]
        out += [f"### Hook {n}: {thumb['headline']}", "",
                f"![thumbnail {n}]({rel(thumb['_image'])})", "", thumb["visual"], ""]
    out += ["## 5. Storyboard", ""]
    sections = [(f"Hook {n} opening ({h['_formula']['name']})", h["shots"]) for n, h in enumerate(data["hooks"], 1)]
    sections.append(("Body (shared by all hooks)", data["body"]))
    for title, shots in sections:
        total = sum(s["_length"] for s in shots)
        out += [f"### {title}: {total:.1f}s", "",
                "| Shot | Time | Visual | Sound | Subtitle | Transition (out) |",
                "|---|---|---|---|---|---|"]
        for start, shot in rows(shots):
            picture = f"<img src=\"{rel(shot['_image'])}\" width=\"140\">" if shot.get("_image") else ""
            visual = [shot["visual"], source_label(shot)]
            if shot.get("headline"):
                visual.insert(0, f"**{shot['headline']}**")
            out.append(f"| {shot['id']} | {media.clock(start)}-{media.clock(start + shot['_length'])} | "
                       f"{picture}{'<br>' if picture else ''}{cell(visual)} | {cell(sound_lines(shot))} | "
                       f"{cell(shot['_subtitle'])} | {cell(transition_lines(shot))} |")
        out.append("")
    if warnings:
        out += ["## Warnings", ""] + [f"- {w}" for w in warnings] + [""]
    return "\n".join(out)


STYLE = """
body{margin:0;padding:24px;font-family:var(--font),'Noto Sans Thai',sans-serif;background:#f6f6f4;color:#161616;line-height:1.5}
main{max-width:1100px;margin:auto}h2{margin-top:40px;border-bottom:3px solid var(--accent)}
.row{display:flex;gap:16px;flex-wrap:wrap}.card{background:#fff;border-radius:12px;padding:14px;box-shadow:0 1px 4px #0002}
.thumb{width:240px}.frame{position:relative;aspect-ratio:var(--aspect);background:#222;border-radius:8px;overflow:hidden}
.frame img{width:100%;height:100%;object-fit:cover}.frame b{position:absolute;left:8px;right:8px;bottom:18%;text-align:center;
font-size:24px;color:#fff;text-shadow:0 2px 8px #000,0 0 3px #000}
pre{white-space:pre-wrap;font:inherit;background:#f1f1ee;padding:10px;border-radius:8px}
.scroll{overflow-x:auto}table{border-collapse:collapse;width:100%;background:#fff}td,th{border:1px solid #ddd;padding:8px;vertical-align:top;text-align:left}
td img{width:130px;display:block;border-radius:6px}audio{width:200px;display:block}.swatch{display:inline-block;width:26px;height:26px;border-radius:50%;margin-right:6px;border:1px solid #0003}
small{color:#666;word-break:break-all}
"""


def page(data, folder, root, warnings):
    e = lambda v: html.escape(str(v))
    rel = lambda p: e(quote(os.path.relpath(p, folder)))
    player = lambda name: f"<small>{e(name)}</small><audio controls preload=\"none\" src=\"{rel(root / name)}\"></audio>"
    theme = data["theme"]
    ratio = theme["aspect"].replace(":", "/") if re.fullmatch(r"\d+:\d+", theme["aspect"]) else "9/16"
    font = re.sub(r"[^\w \-]", "", theme["font"])
    out = ["<!doctype html><html lang=\"th\"><head><meta charset=\"utf-8\">",
           "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">",
           f"<title>{e(data['title'])}</title><style>:root{{--accent:{theme['colors'][-1]};"
           f"--aspect:{ratio};--font:'{font}'}}{STYLE}</style></head><body><main>",
           f"<h1>{e(data['title'])}</h1><h2>1. Theme</h2><div class=\"card\"><p><b>{e(theme['name'])}</b>: "
           f"{e(theme['mood'])}</p><p>{e(theme['aspect'])} · {e(theme['font'])}</p><p>"]
    out += [f"<span class=\"swatch\" style=\"background:{c}\" title=\"{c}\"></span>" for c in theme["colors"]]
    out.append("</p>" + (player(theme["music"]) if theme["music"] else "<p>no music</p>") + "</div>")
    out.append("<h2>2. Caption</h2><div class=\"row\">")
    for platform, keys in CAPTIONS.items():
        out.append(f"<div class=\"card\" style=\"flex:1 1 240px\"><h3>{platform.title()}</h3>")
        out += [f"<small>{key}</small><pre>{e(data['captions'][platform][key])}</pre>" for key in keys]
        out.append("</div>")
    out.append("</div><h2>3. Hooks</h2><div class=\"row\">")
    for n, hook in enumerate(data["hooks"], 1):
        out.append(f"<div class=\"card\" style=\"flex:1 1 280px\"><small>Hook {n} · {e(hook_type(hook))}</small>"
                   f"<h3>{e(hook['line'])}</h3><p>{e(hook['why'])}</p>"
                   f"<small>#{e(hook['formula'])} {e(hook['_formula']['formula'])}</small></div>")
    out.append("</div><h2>4. Thumbnail</h2><div class=\"row\">")
    for n, hook in enumerate(data["hooks"], 1):
        thumb = hook["thumbnail"]
        out.append(f"<div class=\"card thumb\"><div class=\"frame\"><img src=\"{rel(thumb['_image'])}\" alt=\"\">"
                   f"<b>{e(thumb['headline'])}</b></div><p>Hook {n}: {e(thumb['visual'])}</p></div>")
    out.append("</div><h2>5. Storyboard</h2>")
    sections = [(f"Hook {n} opening ({h['_formula']['name']})", h["shots"]) for n, h in enumerate(data["hooks"], 1)]
    sections.append(("Body (shared by all hooks)", data["body"]))
    for title, shots in sections:
        out.append(f"<h3>{e(title)}: {sum(s['_length'] for s in shots):.1f}s</h3><div class=\"scroll\"><table><tr>"
                   "<th>Shot</th><th>Visual</th><th>Sound</th><th>Subtitle</th><th>Transition (out)</th></tr>")
        for start, shot in rows(shots):
            picture = f"<img src=\"{rel(shot['_image'])}\" alt=\"\">" if shot.get("_image") else ""
            headline = f"<b>{e(shot['headline'])}</b><br>" if shot.get("headline") else ""
            sound = "<br>".join(e(x) for x in sound_lines(shot) if not x.startswith("sfx: "))
            sound += "".join("<br>" + player(s) for s in shot["sound"].get("sfx") or [])
            transition = shot["transition"]
            move = e(transition["type"]) + (f"<br>{e(transition['note'])}" if transition.get("note") else "")
            move += player(transition["sfx"]) if transition.get("sfx") else ""
            out.append(f"<tr><td><b>{e(shot['id'])}</b><br>{media.clock(start)}<br>{shot['_length']:.1f}s</td>"
                       f"<td>{picture}{headline}{e(shot['visual'])}<br><small>{e(source_label(shot))}</small></td>"
                       f"<td>{sound}</td><td>{'<br>'.join(map(e, shot['_subtitle'])) or '-'}</td><td>{move}</td></tr>")
        out.append("</table></div>")
    if warnings:
        out.append("<h2>Warnings</h2><ul>" + "".join(f"<li>{e(w)}</li>" for w in warnings) + "</ul>")
    out.append("</main></body></html>")
    return "".join(out)


def main():
    parser = argparse.ArgumentParser(description="Build storyboard.md and index.html from storyboard.json.")
    parser.add_argument("storyboard", help="path to storyboard.json")
    parser.add_argument("--root", default=".", help="project root that asset paths start from")
    parser.add_argument("--check", action="store_true", help="validate only, write nothing")
    args = parser.parse_args()

    root = Path(args.root).resolve()
    source = Path(args.storyboard).resolve()
    try:
        data = json.loads(source.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        sys.exit(f"error: cannot read {source}: {error}")
    if not isinstance(data, dict):
        sys.exit("error: storyboard.json must contain an object")

    board = Board(root)
    try:
        board.check(data)
        for warning in board.warnings:
            print(f"warning: {warning}")
        if board.errors:
            for error in board.errors:
                print(f"error: {error}", file=sys.stderr)
            sys.exit(f"{len(board.errors)} error(s); nothing written")
        if args.check:
            print("storyboard is valid")
            return
        folder = source.parent
        frames(board, data, folder / "frames")
        (folder / "storyboard.md").write_text(markdown(data, folder, board.warnings), encoding="utf-8")
        (folder / "index.html").write_text(page(data, folder, root, board.warnings), encoding="utf-8")
    except (media.MediaError, OSError) as error:
        sys.exit(f"error: {error}")
    print(f"wrote {folder / 'storyboard.md'}\nwrote {folder / 'index.html'}")


if __name__ == "__main__":
    main()
