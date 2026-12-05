# Subtitle review checklist

Run after generating `.srt`, before handoff. Goal: convey meaning in the fewest words the eye needs. Rule: if removing a word keeps the meaning, remove it. Readability beats brevity when they conflict. Append new words to the tables below (living word bank).

Edit the `.srt` text only. Keep timestamps. When merging two cues, use the first start and the last end, then renumber. When moving words between neighbouring cues, leave both time ranges as they are unless the move is large.

## 1. Filler words (คำติดปาก): almost always delete

เนี่ย · แบบว่า · แบบ (vague) · คือ / ก็คือ (as stall, not "means/is") · นะครับ / นะคะ (keep only if politeness matters) · ก็ (non-contrastive) · อ่ะ / อะ · อืม / เอ่อ / เอิ่ม · ครับผม / จ้ะ

"คือส้มเนี่ย...มันก็อร่อยดีนะครับ" -> "ส้มอร่อยดี"

Your fillers:

## 2. Redundant words (คำฟุ่มเฟือย): trim

| Redundant | Trim to |
|---|---|
| ทำการ + verb | verb alone ("ทำการตรวจสอบ" -> "ตรวจสอบ") |
| มีความ + adj | adj ("มีความสวยงาม" -> "สวยงาม") |
| ในความเป็นจริงแล้วนั้น | จริง ๆ |
| มีจำนวนทั้งหมด | drop before number |
| เป็นอย่างมาก / มาก ๆ เลยทีเดียว | มาก |
| ทำให้เกิดการ + noun | simplify |
| เป็นสิ่งที่ | often drop |
| | |

## 3. Stop words: high over-trim risk, when in doubt keep

Drop only if the line stays natural and unambiguous: ซึ่ง (loose clause link) · ที่ (NOT before defined noun) · อัน · มา/ไป (trailing, no motion) · กัน (implied) · ก็ (non-contrastive) · ของ (obvious possessive) · โดย / ซึ่งก็.

"ระบบที่ทำงานได้ดี" -> keep "ที่".

## 4. Mistranslated terms

Fix on sight. Add recurring ones to [MISHEARD_FIXES.txt](MISHEARD_FIXES.txt). Use `?>` there for context-dependent words (e.g. "โคตร" is sometimes real slang) and fix those by hand.

Spelling preference, not auto-fixed:

| Heard | Use |
|---|---|
| โมเดล / โมเด็ล | keep consistent |
| พรอม / พล็อม | prompt / พร้อมต์ |
| | |

## 5. Chunk boundary errors

Each line must read as a complete thought **alone** (viewer has no lookahead). Never split:

- Subject from verb: "...แล้ว User" | "สามารถเข้ามาดู" -> "User สามารถเข้ามาดูบทเรียน"
- Auxiliary/modal from main verb: "เราอาจจะ" | "ถูกใจ 3 หน้า" -> merge
- Multi-word term/brand: `Vibe Coding`, `Claude Code`, "VibeKit เป็น Vibe Coding" | "Template"
- Verb mid-word or from object: "แก้" | "ไขฟังก์ชั่น" -> "แก้ไขฟังก์ชั่น"

Stranded connectors at line edge: ส่วน, แล้วก็ -> cut or merge.

**Mechanical pre-check first**: the script warns about cues ending in a bare bound prefix (`ความ`, `ข้อ`, `การ`, `ผู้`, `นัก`, `ชนิด`, `ประเภท`, `ด้าน`, `ฝ่าย`). Also search for known multi-word terms split across consecutive cues.

Acceptable soft trailing (no fix): line ends in `อย่าง`, `ถ้า`, classifier before proper noun (`ตัว VibeKit`), `เป็น` awaiting complement.

**Then manual read**: cover the neighbours and read one line. Not parseable or reads like a typo -> merge or move stray words.

If a term keeps splitting, add a rule for it to MISHEARD_FIXES.txt (`Vibe Coding => Vibe Coding`): a matched term is kept in one cue.

## Quick reference

| # | Category | Action | Over-trim risk |
|---|---|---|---|
| 1 | Filler | delete | low |
| 2 | Redundant | trim | low |
| 3 | Stop words | trim only if natural | high |
| 4 | Mistranslated | correct + add to `MISHEARD_FIXES.txt` | low |
| 5 | Chunk boundary | re-merge / move words | medium |
