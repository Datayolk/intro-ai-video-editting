#!/usr/bin/env python3
"""Transcribe audio or video files to SRT subtitles with the Gemini API.

Needs Python 3.9+ and ffmpeg. No third-party packages.
"""

import argparse
import base64
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unicodedata
import urllib.error
import urllib.request
from pathlib import Path

API_URL = "https://generativelanguage.googleapis.com/v1beta/interactions"
DEFAULT_MODEL = "gemini-3.5-transcribe"
KEY_NAMES = ("GEMINI_API_KEY", "GOOGLE_API_KEY")
# The API allows 30 minutes with word timestamps, and inline audio must keep the
# request under 20 MB. 25 minutes of 64 kbps mono MP3 satisfies both.
MAX_CHUNK_MINUTES = 25
SENTENCE_END = (".", "?", "!", "。", "？", "！", "…")
CLAUSE_END = (",", ";", ":", "、", "，")
DEFAULT_FIXES = Path(__file__).resolve().parent.parent / "references" / "MISHEARD_FIXES.txt"
BOUND_PREFIXES = {"ความ", "ข้อ", "การ", "ผู้", "นัก", "ชนิด", "ประเภท", "ด้าน", "ฝ่าย"}


class TranscribeError(Exception):
    pass


# ---------------------------------------------------------------- API key

def read_env_file(path):
    values = {}
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name, value = line.split("=", 1)
        name = name.strip()
        if name.startswith("export "):
            name = name[len("export "):].strip()
        value = value.strip()
        if value[:1] in ("'", '"'):
            value = value[1:].split(value[0], 1)[0]
        else:
            value = value.split(" #", 1)[0].strip()
        values[name] = value
    return values


def find_api_key(env_file, input_path):
    """Return (key, source). A .env file wins over the shell environment."""
    if env_file:
        candidates = [Path(env_file)]
        if not candidates[0].is_file():
            raise TranscribeError(f"env file not found: {env_file}")
    else:
        candidates = []
        for start in (Path.cwd(), input_path.resolve().parent, Path(__file__).resolve().parent):
            candidates.extend(folder / ".env" for folder in (start, *start.parents))
    for path in dict.fromkeys(candidates):
        if not path.is_file():
            continue
        values = read_env_file(path)
        for name in KEY_NAMES:
            if values.get(name):
                return values[name], str(path)
    if not env_file:
        for name in KEY_NAMES:
            if os.environ.get(name):
                return os.environ[name], f"environment variable {name}"
    raise TranscribeError(
        "no Gemini API key found. Add GEMINI_API_KEY=... to a .env file in the project "
        "(get a key at https://aistudio.google.com/apikey)."
    )


# ---------------------------------------------------------------- audio

def run(command):
    result = subprocess.run(command, capture_output=True, text=True, errors="replace")
    if result.returncode != 0:
        tail = "\n".join(result.stderr.strip().splitlines()[-5:])
        raise TranscribeError(f"{command[0]} failed:\n{tail}")
    return result


def extract_audio(source, target):
    # aresample pads a late-starting audio track so subtitle times match the video.
    run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(source), "-map", "0:a:0",
         "-af", "aresample=async=1:first_pts=0", "-ac", "1", "-ar", "16000", str(target)])


def duration_of(path):
    out = run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
               "-of", "default=nw=1:nk=1", str(path)]).stdout.strip()
    return float(out)


def find_silences(path):
    log = run(["ffmpeg", "-nostdin", "-hide_banner", "-i", str(path),
               "-af", "silencedetect=noise=-32dB:d=0.4", "-f", "null", "-"]).stderr
    starts = [float(x) for x in re.findall(r"silence_start: (-?[\d.]+)", log)]
    ends = [float(x) for x in re.findall(r"silence_end: (-?[\d.]+)", log)]
    return [(s + e) / 2 for s, e in zip(starts, ends)]


def plan_chunks(total, limit, silences):
    """Split [0, total] into pieces no longer than limit, cutting in silence if possible."""
    chunks, start = [], 0.0
    while total - start > limit:
        target = start + limit
        window = [s for s in silences if target - min(90, limit / 4) <= s <= target]
        cut = max(window) if window else target
        chunks.append((start, cut))
        start = cut
    chunks.append((start, total))
    return chunks


def encode_chunk(wav, start, end, target):
    run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-ss", f"{start:.3f}", "-t", f"{end - start:.3f}",
         "-i", str(wav), "-c:a", "libmp3lame", "-b:a", "64k", str(target)])


# ---------------------------------------------------------------- Gemini

def request_transcript(audio, key, model, languages, speakers):
    mode = {"type": "verbatim", "timestamp_granularities": ["word"]}
    if speakers:
        mode["diarization_mode"] = "speaker"
    config = {"mode": mode}
    if languages:
        config["language_codes"] = languages
    body = json.dumps({
        "model": model,
        "store": False,
        "input": [{"type": "audio", "mime_type": "audio/mp3",
                   "data": base64.b64encode(audio.read_bytes()).decode("ascii")}],
        "generation_config": {"transcription_config": config},
    }).encode("utf-8")

    attempts = 4
    for attempt in range(1, attempts + 1):
        request = urllib.request.Request(
            API_URL, data=body,
            headers={"x-goog-api-key": key, "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(request, timeout=600) as response:
                return json.load(response)
        except urllib.error.HTTPError as error:
            detail = error.read().decode("utf-8", "replace")[:800]
            retryable = error.code == 429 or error.code >= 500
            message = f"Gemini API returned HTTP {error.code}: {detail}"
        except (urllib.error.URLError, TimeoutError, ConnectionError) as error:
            retryable = True
            message = f"could not reach the Gemini API: {error}"
        if not retryable or attempt == attempts:
            raise TranscribeError(message)
        wait = 5 * 2 ** (attempt - 1)
        print(f"  attempt {attempt} failed, retrying in {wait}s", file=sys.stderr)
        time.sleep(wait)


def seconds(value):
    return float(str(value).rstrip("s") or 0)


def parse_words(response, offset):
    """Turn one API response into words with absolute times and original spacing."""
    if response.get("status") != "completed":
        raise TranscribeError(f"transcription did not complete (status: {response.get('status')})")
    words = []
    for step in response.get("steps", []):
        for content in step.get("content", []):
            if content.get("type") != "text":
                continue
            raw = content.get("text", "").encode("utf-8")
            notes = [a for a in content.get("annotations", []) if a.get("type") == "word_info"]
            if raw.strip() and not notes:
                raise TranscribeError("the model returned text without word timestamps")
            previous_end = None
            for note in notes:
                text = note.get("text", "").strip()
                if not text:
                    continue
                begin, end = note.get("start_index"), note.get("end_index")
                space = None
                if previous_end is not None and begin is not None:
                    # start_index and end_index are UTF-8 byte offsets into the full text.
                    space = any(chr(b).isspace() for b in raw[previous_end:begin])
                previous_end = end
                start = seconds(note.get("start_offset", 0))
                words.append({
                    "text": text,
                    "start": round(offset + start, 3),
                    "end": round(offset + max(start, seconds(note.get("end_offset", start))), 3),
                    "space": space,
                    "speaker": note.get("speaker"),
                })
    return words


def transcribe(source, args):
    key, where = find_api_key(args.env_file, source)
    print(f"  API key from {where}", file=sys.stderr)
    with tempfile.TemporaryDirectory() as folder:
        wav = Path(folder) / "audio.wav"
        extract_audio(source, wav)
        total = duration_of(wav)
        limit = args.chunk_minutes * 60
        chunks = plan_chunks(total, limit, find_silences(wav) if total > limit else [])
        words = []
        for number, (start, end) in enumerate(chunks, 1):
            print(f"  transcribing part {number}/{len(chunks)} "
                  f"({start / 60:.1f}-{end / 60:.1f} min)", file=sys.stderr)
            piece = Path(folder) / f"part{number}.mp3"
            encode_chunk(wav, start, end, piece)
            response = request_transcript(piece, key, args.model, args.language, args.speakers)
            words.extend(parse_words(response, start))
    return words


# ---------------------------------------------------------------- misheard words

def load_fixes(paths):
    """Read 'wrong => right' (replace) and 'wrong ?> right' (warn) lines."""
    rules = []
    for path in paths:
        for number, line in enumerate(Path(path).read_text(encoding="utf-8-sig").splitlines(), 1):
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            match = re.fullmatch(r"(.+?)\s+([=?]>)\s+(.+)", line)
            if not match:
                raise TranscribeError(f"{path} line {number}: expected 'wrong => right' or 'wrong ?> right'")
            wrong, arrow, right = match.groups()
            rules.append((wrong, right, arrow == "=>"))
    return rules


def find_term(words, term, begin):
    """Find term as whole words from index begin. Returns (first, last, trailing punctuation)."""
    wanted = "".join(term.split())
    for first in range(begin, len(words)):
        seen = ""
        for last in range(first, len(words)):
            seen += "".join(words[last]["text"].split())
            if seen.startswith(wanted):
                rest = seen[len(wanted):]
                if all(unicodedata.category(c).startswith("P") for c in rest):
                    return first, last, rest
                break
            if not wanted.startswith(seen):
                break
    return None


def apply_fixes(words, rules):
    """Replace misheard terms. A matched term becomes one word, so it is never split."""
    words, count = list(words), 0
    for wrong, right, replace in rules:
        if not replace:
            continue
        begin = 0
        while found := find_term(words, wrong, begin):
            first, last, rest = found
            merged = dict(words[first], text=right + rest, end=words[last]["end"])
            count += join(words[first:last + 1]) != merged["text"]
            words[first:last + 1] = [merged]
            begin = first + 1
    return words, count


def review_notes(cues, rules):
    notes = []
    for number, cue in enumerate(cues, 1):
        words = cue["words"]
        for wrong, right, replace in rules:
            if not replace and find_term(words, wrong, 0):
                notes.append(f"cue {number}: check '{wrong}' (could be '{right}'): {cue['text']}")
        if words[-1]["text"] in BOUND_PREFIXES:
            notes.append(f"cue {number}: ends in bound prefix '{words[-1]['text']}': {cue['text']}")
    return notes


# ---------------------------------------------------------------- subtitles

def is_thai_like(char):
    return "฀" <= char <= "໿" or "぀" <= char <= "ヿ" or "一" <= char <= "鿿"


def separator(left, word):
    a, b = left[-1], word["text"][0]
    if word["space"]:
        return " "
    # Gemini sometimes glues Latin words to Thai ones; a space reads better.
    if (is_thai_like(a) and b.isascii() and b.isalnum()) or (a.isascii() and a.isalnum() and is_thai_like(b)):
        return " "
    if word["space"] is False or is_thai_like(a) or is_thai_like(b):
        return ""
    return " "


def join(words):
    text = ""
    for word in words:
        text += (separator(text, word) if text else "") + word["text"]
    return text


def width(text):
    """Visible length: Thai vowels and tone marks stacked above or below take no room."""
    return sum(1 for char in text if unicodedata.category(char) not in ("Mn", "Me", "Cf"))


def split_long(words, max_chars, max_duration):
    """Recursively cut an oversized run at its most natural point."""
    total = width(join(words))
    if len(words) < 2 or (total <= max_chars and words[-1]["end"] - words[0]["start"] <= max_duration):
        return [words]

    def score(i):
        left, right = words[:i], words[i:]
        points = min(max(right[0]["start"] - left[-1]["end"], 0), 1.0) * 5
        if left[-1]["text"].endswith(CLAUSE_END):
            points += 2
        if separator(left[-1]["text"], right[0]) == " ":
            points += 1
        balance = abs(width(join(left)) - width(join(right))) / max(total, 1)
        return points - balance * 3

    cut = max(range(1, len(words)), key=score)
    return split_long(words[:cut], max_chars, max_duration) + split_long(words[cut:], max_chars, max_duration)


def build_cues(words, max_chars, max_duration, pause):
    runs, current = [], []
    for word in words:
        if current:
            last = current[-1]
            if (word["start"] - last["end"] >= pause
                    or last["text"].endswith(SENTENCE_END)
                    or word["speaker"] != last["speaker"]):
                runs.append(current)
                current = []
        current.append(word)
    if current:
        runs.append(current)

    cues, speaker = [], None
    for run_words in runs:
        for group in split_long(run_words, max_chars, max_duration):
            text = join(group)
            if group[0]["speaker"] and group[0]["speaker"] != speaker:
                speaker = group[0]["speaker"]
                text = f"[{speaker}] {text}"
            cues.append({"start": group[0]["start"], "end": group[-1]["end"], "text": text,
                         "words": group})

    # Give very short cues time to be read, without overlapping the next one.
    for index, cue in enumerate(cues):
        cue["end"] = max(cue["end"], cue["start"] + 1.0)
        if index + 1 < len(cues):
            cue["end"] = min(cue["end"], cues[index + 1]["start"])
        cue["end"] = max(cue["end"], cue["start"] + 0.001)
    return cues


def timestamp(value):
    ms = int(round(value * 1000))
    hours, ms = divmod(ms, 3_600_000)
    minutes, ms = divmod(ms, 60_000)
    secs, ms = divmod(ms, 1000)
    return f"{hours:02}:{minutes:02}:{secs:02},{ms:03}"


def to_srt(cues):
    return "".join(
        f"{n}\n{timestamp(c['start'])} --> {timestamp(c['end'])}\n{c['text']}\n\n"
        for n, c in enumerate(cues, 1))


# ---------------------------------------------------------------- CLI

def process(source, args):
    if not source.is_file():
        raise TranscribeError("file not found")
    from_words = source.name.endswith(".words.json")
    stem = source.name[:-len(".words.json")] if from_words else source.stem
    if args.output:
        target = Path(args.output)
    else:
        target = (Path(args.output_dir) if args.output_dir else source.parent) / f"{stem}.srt"
    if target.exists() and not args.force:
        raise TranscribeError(f"{target} already exists (use --force to overwrite)")

    if from_words:
        words = json.loads(source.read_text(encoding="utf-8"))
    else:
        words = transcribe(source, args)
    if not words:
        raise TranscribeError("no speech detected, nothing written")

    target.parent.mkdir(parents=True, exist_ok=True)
    if not from_words:
        cache = target.with_suffix(".words.json")
        cache.write_text(json.dumps(words, ensure_ascii=False, indent=1), encoding="utf-8")
    words, fixed = apply_fixes(words, args.rules)
    cues = build_cues(words, args.max_chars, args.max_duration, args.pause)
    target.write_text(to_srt(cues), encoding="utf-8")
    print(f"{target} ({len(cues)} cues, {fixed} misheard fixes)")
    for note in review_notes(cues, args.rules):
        print(f"  review {note}")


def main():
    parser = argparse.ArgumentParser(description="Transcribe .mp3/.mp4 (or other media) to .srt with Gemini.")
    parser.add_argument("inputs", nargs="+", help="media files, or .words.json files to re-cut without the API")
    parser.add_argument("-o", "--output", help="output .srt path (single input only)")
    parser.add_argument("--output-dir", help="folder for .srt files (default: beside each input)")
    parser.add_argument("-l", "--language", action="append", metavar="CODE",
                        help="language hint such as th-TH or en-US; repeatable (default: auto-detect)")
    parser.add_argument("--speakers", action="store_true", help="label speakers")
    parser.add_argument("--max-chars", type=int, default=42, help="visible characters per cue (default 42)")
    parser.add_argument("--max-duration", type=float, default=6.0, help="seconds per cue (default 6)")
    parser.add_argument("--pause", type=float, default=0.6, help="silence that starts a new cue (default 0.6s)")
    parser.add_argument("--chunk-minutes", type=float, default=15,
                        help=f"audio sent per request (default 15, max {MAX_CHUNK_MINUTES})")
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--env-file", help="read the API key from this file only")
    parser.add_argument("--fixes", action="append", default=[], metavar="FILE",
                        help="extra misheard-word file, applied after the skill's own; repeatable")
    parser.add_argument("--no-fixes", action="store_true", help="skip all misheard-word rules")
    parser.add_argument("--force", action="store_true", help="overwrite existing .srt")
    args = parser.parse_args()

    if args.output and len(args.inputs) > 1:
        parser.error("--output works with one input; use --output-dir")
    if not 0 < args.chunk_minutes <= MAX_CHUNK_MINUTES:
        parser.error(f"--chunk-minutes must be above 0 and at most {MAX_CHUNK_MINUTES}")
    if args.max_chars < 1 or args.max_duration <= 0:
        parser.error("--max-chars and --max-duration must be positive")
    missing = [tool for tool in ("ffmpeg", "ffprobe") if not shutil.which(tool)]
    if missing and not all(i.endswith(".words.json") for i in args.inputs):
        parser.error(f"{', '.join(missing)} not found (macOS: brew install ffmpeg)")

    try:
        paths = [DEFAULT_FIXES] if DEFAULT_FIXES.is_file() else []
        args.rules = [] if args.no_fixes else load_fixes(paths + args.fixes)
    except (TranscribeError, OSError, ValueError) as error:
        parser.error(str(error))

    failed = 0
    for name in args.inputs:
        print(f"{name}:", file=sys.stderr)
        try:
            process(Path(name), args)
        except (TranscribeError, OSError, ValueError) as error:
            failed += 1
            print(f"error: {name}: {error}", file=sys.stderr)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
