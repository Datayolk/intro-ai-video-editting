---
name: create-storyboard
description: Plan a video from the footage and assets in this project and produce a storyboard with theme, captions, 3 different hook types (from a database of 100 viral hook formulas), thumbnails and a shot-by-shot table (visual, sound, subtitle, transition). Use this whenever the user asks for a storyboard, shot list, hook ideas for their footage, an edit plan for a short or video, or says in Thai "ทำ storyboard", "วางโครงคลิป", "คิด hook", "ทำสตอรี่บอร์ด", even if they do not list all the parts.
---

# Create storyboard

You make the creative decisions and write them into `storyboard.json`. The scripts check them against the real files and render `storyboard.md` and a preview `index.html`. This keeps timecodes and file names honest: a storyboard that points at footage or sounds that do not exist cannot be edited.

Needs Python 3.9+ and `ffmpeg`. Paths below are relative to this skill's folder; run the scripts from the project root using their full path.

## Steps

1. **Inventory.** `python3 scripts/inventory.py` lists footage, images and sounds under `assets/` and writes contact sheets to `storyboards/_inventory/`. Open each contact sheet image and look at it, so visuals are described from what is actually there.
2. **No footage?** Say so and ask whether to wait for footage or plan a graphics-only storyboard (shots with `duration` and no `source`; thumbnails still need an image or video).
3. **Speech.** Read the `.srt` beside each video; the story and hooks come from what is really said. Transcription belongs to another skill, so do not transcribe here. If a video with speech has no `.srt`, tell the user which files are missing one and wait.
4. **Brief.** Use what the user already told you about audience, platform, length and call to action. Ask only if the footage does not make the topic or goal clear. Default: Thai, 9:16 short, under 60 seconds per version.
5. **Write** `storyboards/<name>/storyboard.json`, starting from [references/storyboard.template.json](references/storyboard.template.json). Replace every placeholder. Do not overwrite an existing storyboard without asking.
6. **Build.** `python3 scripts/build.py storyboards/<name>/storyboard.json`. Fix every error, consider every warning, run again.
7. **Look** at the images in `storyboards/<name>/frames/` to confirm each shot shows what its `visual` says. Fix times that miss.
8. **Report** the paths of `storyboard.md` and `index.html`, which hook you recommend and why, and anything the user still has to film or provide.

## The five parts

**Theme.** One look for the whole clip: name, mood, aspect, font, 2-4 hex colors (last one is the accent), and a music file or `null`.

**Caption.** Post text for Facebook, Instagram, YouTube (title and body) and TikTok. Do not invent prices, links, numbers or promises; ask or leave them out.

**Hook, 3 different types.** Build every hook from a formula in [references/hook-database.md](references/hook-database.md): 100 formulas in 10 categories (curiosity gap, contrarian, authority and proof, emotional, listicle, question, story, negation, specificity, confession). Read it before writing hooks.

- Put the formula ID in `formula` (for example `"021"`). The three hooks must come from three different categories.
- Pick formulas the footage can back up. Numbers, results, tests, quotes, confessions and personal history must come from the `.srt` or from the user. The examples in the database are illustrations, not facts to reuse. If a strong formula needs a fact you do not have, ask, or pick another.
- Fill the formula in natural spoken language (Thai by default); keep its structure, not a word-for-word translation. Check the Platform column against where the clip will be posted.
- Mix jobs: at least one stop-scroll hook (question, negation, specificity) and one retention hook (story, confession, emotional).
- Each has its opening line, why it works for this audience, its own opening shot or shots (aim for about 3-8 seconds, no greeting) and its own thumbnail. All three lead into the same `body`, so each must read naturally into the first body shot. With footage, prefer lines the speaker really says; mark anything new as `voiceover` so the user knows to record it.
- The body must deliver what each hook promises. Do not use a formula as clickbait for something the video never shows.

**Thumbnail.** One per hook: a short headline (about 2-6 words, not a copy of the spoken line), what the picture shows, and the frame (`source` + `at`). The preview overlays the headline on the frame; it is a mockup, not the final cover art.

**Storyboard.** Every shot needs all four:

| Field | Content |
|---|---|
| Visual | `visual` (framing, crop, zoom, on-screen graphics), optional `headline`, and `source` with `in`/`out` (video) or `duration` (image or graphic) |
| Sound | `sound.voice`: `original`, `voiceover` (with `script`) or `none`; optional `sfx` file list and `note` |
| Subtitle | `"auto"` takes the lines in that time range from the video's `.srt`; or a list of lines; `[]` if mute |
| Transition | how the shot leaves: `cut`, `jump-cut`, `fade`, `dissolve`, `whip-pan`, `zoom`, `slide`, `wipe`, `glitch`, `none`; optional `sfx` and `note` |

Cut on sentence boundaries, using `.srt` times. Pick sounds by searching `assets/sfx/SFX-INDEX.md` and use exact file paths. Use sound effects where something changes on screen, not on every cut, and keep music well under speech. Some libraries include meme audio or tracks that need credit; follow the notes in the index and tell the user.
