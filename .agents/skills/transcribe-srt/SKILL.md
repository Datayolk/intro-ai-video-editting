---
name: transcribe-srt
description: Transcribe .mp3, .mp4 and other audio or video files into .srt subtitle files with the Gemini API, using the key in .env. Use this whenever the user wants a transcript with timestamps, subtitles, captions or an SRT from a recording, clip or footage, including Thai requests such as "ถอดเสียง", "ถอดคลิป", "ทำซับ" or "ทำคำบรรยาย", even if they do not mention Gemini or SRT.
---

# Transcribe to SRT

`scripts/transcribe.py` does the whole job: extracts audio with ffmpeg, sends it to `gemini-3.5-transcribe`, and builds subtitles from the word-level timestamps the model returns. Run the script rather than transcribing or writing timestamps yourself, because hand-written timings drift out of sync.

## Requirements

- Python 3.9+ and `ffmpeg` (`brew install ffmpeg`). No pip packages.
- `GEMINI_API_KEY` in a `.env` file at the project root. `GOOGLE_API_KEY` also works, and the shell environment is the fallback. If there is no key, ask the user to add it to `.env` themselves. Do not print the key or ask them to paste it into the chat.

## Run

Paths below are relative to this skill's folder; use its full path when running from the project root.

```bash
python3 scripts/transcribe.py path/to/video.mp4
```

This writes `video.srt` and `video.words.json` beside the input.

| Option | Use |
|---|---|
| `-l th-TH` | Language hint, repeatable (`-l th-TH -l en-US`). Omit to auto-detect. |
| `-o out.srt` / `--output-dir subs/` | Choose where output goes. |
| `--max-chars 42` | Visible characters per cue. About 20-25 suits vertical short video. |
| `--max-duration 6` | Longest cue in seconds. |
| `--pause 0.6` | Silence that starts a new cue. |
| `--speakers` | Prefix cues with speaker labels. Labels can change between parts of files longer than one chunk. |
| `--chunk-minutes 15` | Audio per request (max 25). Long files are split at silences automatically. |
| `--fixes my.txt` | Extra misheard-word rules for one project, repeatable. |
| `--no-fixes` | Skip misheard-word rules. |
| `--force` | Overwrite an existing `.srt`. Confirm first, since the user may have edited it by hand. |

Several files can be passed at once.

## Change cue length without paying again

The `.words.json` file holds the transcription. Feed it back in to rebuild the subtitles with no API call:

```bash
python3 scripts/transcribe.py video.words.json --max-chars 22 --force
```

## Misheard words

[references/MISHEARD_FIXES.txt](references/MISHEARD_FIXES.txt) is applied on every run (`wrong => right` replaces, `wrong ?> right` only warns). The file header explains the format. The `.words.json` keeps the original transcription, so after adding a rule, rebuild from it at no API cost.

## After running

1. Read [references/review-checklist.md](references/review-checklist.md) and review the `.srt` against all five categories, starting with the `review` warnings the script printed. Edit the text and cue boundaries as the checklist describes.
2. Add recurring mishears to `MISHEARD_FIXES.txt` so the next run catches them.
3. Report the file path, cue count and what you changed. Point out names or numbers you are unsure of.

Rebuilding with `--force` overwrites reviewed edits, so settle cue options and fix rules before reviewing, or write to a new file with `-o`.

## Privacy

Audio is sent to Google's Gemini API (the request asks not to store the interaction). Mention this if the recording looks confidential.
