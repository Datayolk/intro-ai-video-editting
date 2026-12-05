# Agent guide

Intro course project on AI video editing for people who are not editors. The user usually writes in Thai mixed with English; reply in the language they use. Human setup instructions are in [README.md](README.md).

## Layout

- `.agents/skills/` holds the real skill folders. `.claude/skills/<name>` are symlinks to them, so edit only under `.agents/skills/`. A new skill needs its own symlink.
- `assets/footage/` is the user's video. Treat it as originals: never overwrite or delete.
- `assets/sfx/` is the sound library. Search `assets/sfx/SFX-INDEX.md` and use exact file paths.
- `storyboards/` is generated output.
- `slide/` is the lecture deck (static HTML, open `slide/index.html`). `slide/Script.md` is the talk script.
- `Guide.md` lists the lesson topics.

## Workflow

1. Subtitles: use the `transcribe-srt` skill.
2. Storyboard: use the `create-storyboard` skill. It reads existing `.srt` files and does not transcribe.
3. Editing and motion graphics: use HyperFrames (`npx hyperframes`, Node 22+). Its skills are installed separately with `npx hyperframes skills`; they are not stored in this repo.

Follow each skill's `SKILL.md` rather than reimplementing its steps.

## Commands

```bash
python3 .agents/skills/transcribe-srt/scripts/transcribe.py assets/footage/clip.mp4
python3 .agents/skills/create-storyboard/scripts/inventory.py
python3 .agents/skills/create-storyboard/scripts/build.py storyboards/<name>/storyboard.json
npx hyperframes doctor
```

## Conventions

- Skill scripts use the Python standard library plus `ffmpeg`/`ffprobe`. Do not add pip dependencies without asking.
- Keep skills usable by Claude Code, Gemini CLI and Codex: plain `SKILL.md` with `name` and `description`, no agent-specific tool names.
- There is no automated test suite. After changing a script, run it on a small sample file in a temporary folder.

## Safety

- The Gemini key lives in `.env`. Never print it, commit it or ask the user to paste it into chat.
- Transcription uploads audio to Google. Say so if a recording looks confidential.
- Do not overwrite an existing `.srt` or storyboard without asking; the user may have edited it.
- Do not invent facts, numbers, prices, quotes or personal stories in hooks and captions.
- Some audio needs credit (Kevin MacLeod, CC-BY) or has unclear rights (`11-meme-voice/`). Tell the user when you pick one.
