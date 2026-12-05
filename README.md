# Intro to AI Video Editing

โปรเจกต์เริ่มต้นสำหรับทำวิดีโอด้วย AI สำหรับคนที่ไม่ใช่นักตัดต่อ ใช้ AI agent (Claude Code, Gemini CLI หรือ Codex) ช่วย 3 เรื่อง:

1. **ถอดเสียงเป็นซับ** จาก `.mp3` / `.mp4` เป็น `.srt` ด้วย Gemini API
2. **ทำ storyboard** จาก footage และ asset ในโปรเจกต์
3. **ตัดต่อ / ทำ motion graphic** ด้วย [HyperFrames](https://github.com/heygen-com/hyperframes) (เขียนวิดีโอด้วย HTML แล้ว render เป็น MP4)

AI ไม่ได้ทำวิดีโอแทนทั้งหมด แต่ช่วยตัดขั้นตอนที่ช้าออก คุณภาพยังขึ้นกับรสนิยมและ asset ของเรา

## โครงสร้าง

```text
.
├── .agents/skills/        ตัว skill จริง (Codex และ Gemini CLI อ่านจากที่นี่)
│   ├── transcribe-srt/
│   └── create-storyboard/
├── .claude/skills/        symlink ให้ Claude Code เห็น skill เดียวกัน
├── assets/
│   ├── footage/           ใส่วิดีโอของคุณที่นี่
│   └── sfx/               เสียงประกอบและเพลง ดูรายการใน SFX-INDEX.md
├── slide/                 สไลด์ประกอบการบรรยาย
├── .env.example           ตัวอย่างไฟล์ใส่ API key
├── AGENTS.md              คำแนะนำสำหรับ AI agent
├── CLAUDE.md              สำหรับ Claude Code (ดึง AGENTS.md มาใช้)
└── Guide.md               หัวข้อบทเรียน
```

## สิ่งที่ต้องติดตั้ง

คำสั่งด้านล่างสำหรับ macOS ที่มี [Homebrew](https://brew.sh) แล้ว

| โปรแกรม | ใช้ทำอะไร | จำเป็นเมื่อ |
|---|---|---|
| Python 3.9+ | รัน script ของ skill (ไม่ต้อง `pip install` อะไร) | ทำซับ, storyboard |
| FFmpeg (มี `ffprobe`) | อ่านวิดีโอ ดึงเสียง ดึงภาพ | ทุกอย่าง |
| Node.js 22+ | รัน HyperFrames และติดตั้ง CLI | ตัดต่อด้วย HyperFrames |
| AI agent อย่างน้อย 1 ตัว | สั่งงานและเรียก skill | ทุกอย่าง |
| Gemini API key | ถอดเสียง | ทำซับ |

### 1. เครื่องมือพื้นฐาน

```bash
brew install python ffmpeg node@22
```

ตรวจสอบ:

```bash
python3 --version
ffmpeg -version
ffprobe -version
node --version
```

ถ้า `node --version` ไม่เจอหลังติดตั้ง ให้ทำตามข้อความ PATH ที่ Homebrew แสดง

### 2. AI agent (เลือกอย่างน้อย 1)

```bash
npm install -g @anthropic-ai/claude-code   # Claude Code
npm install -g @google/gemini-cli          # Gemini CLI
npm install -g @openai/codex               # Codex CLI
```

แต่ละตัวต้อง login ด้วยบัญชีของคุณเองในครั้งแรกที่รัน

### 3. Gemini API key

สร้าง key ที่ <https://aistudio.google.com/apikey> แล้ว:

```bash
cp .env.example .env
```

เปิด `.env` แล้วใส่ key หลัง `GEMINI_API_KEY=`

`.env` อยู่ใน `.gitignore` แล้ว อย่า commit และอย่าวาง key ลงในแชต

### 4. ให้ Claude Code เห็น skill

รันจากโฟลเดอร์โปรเจกต์ (ข้ามบรรทัดที่มี link อยู่แล้ว):

```bash
mkdir -p .claude/skills
[ -e .claude/skills/transcribe-srt ] || ln -s ../../.agents/skills/transcribe-srt .claude/skills/transcribe-srt
[ -e .claude/skills/create-storyboard ] || ln -s ../../.agents/skills/create-storyboard .claude/skills/create-storyboard
```

- **Gemini CLI**: อ่าน `.agents/skills/` โดยตรง แต่ต้อง trust โฟลเดอร์นี้ก่อน skill ถึงจะโหลด
- **Codex**: อ่าน `.agents/skills/` โดยตรง (ยังไม่ได้ทดสอบกับโปรเจกต์นี้)
- **Windows**: คำสั่ง `ln -s` ใช้ไม่ได้ใน PowerShell ให้คัดลอกโฟลเดอร์ skill ไปไว้ใน `.claude/skills/` แทน

### 5. HyperFrames (สำหรับตัดต่อ)

```bash
npx hyperframes skills     # ติดตั้ง skill ของ HyperFrames ให้ AI agent
npx hyperframes doctor     # ตรวจว่าเครื่องพร้อมหรือยัง
```

รายการ `!` ใน `doctor` ส่วนใหญ่เป็นของเสริม เช่น Docker, whisper-cpp หรือ TTS ในเครื่อง

## วิธีใช้

เปิด AI agent ในโฟลเดอร์โปรเจกต์ แล้วพิมพ์สั่งเป็นภาษาคนได้เลย

### ขั้นที่ 1: ใส่ footage

คัดลอกวิดีโอไปไว้ใน `assets/footage/`

### ขั้นที่ 2: ทำซับ

> ถอดเสียง assets/footage/clip.mp4

หรือรัน script เอง:

```bash
python3 .agents/skills/transcribe-srt/scripts/transcribe.py assets/footage/clip.mp4 -l th-TH --max-chars 22
```

ได้ `clip.srt` และ `clip.words.json` ข้างไฟล์วิดีโอ จากนั้นตรวจซับตาม [review checklist](.agents/skills/transcribe-srt/references/review-checklist.md) คำที่ถอดผิดบ่อยให้เพิ่มใน [MISHEARD_FIXES.txt](.agents/skills/transcribe-srt/references/MISHEARD_FIXES.txt)

### ขั้นที่ 3: ทำ storyboard

> ทำ storyboard จากคลิปใน assets/footage

วิดีโอที่มีเสียงพูดต้องมี `.srt` ก่อน ผลลัพธ์อยู่ใน `storyboards/<ชื่อ>/`:

- `storyboard.md` และ `index.html` (เปิดดูใน browser)
- Theme, Caption, Hook 3 แบบจาก [ฐานข้อมูล 100 สูตร](.agents/skills/create-storyboard/references/hook-database.md), Thumbnail และตารางช็อต (Visual, Sound, Subtitle, Transition)

### ขั้นที่ 4: ตัดต่อด้วย HyperFrames

> ใช้ HyperFrames ตัดวิดีโอตาม storyboards/<ชื่อ>/storyboard.md

## สไลด์

```bash
open slide/index.html
```

เลื่อนด้วยปุ่มลูกศรบนคีย์บอร์ดหรือปุ่มลูกศรบนจอ กด `F` เต็มจอ กด `H` ซ่อนปุ่ม บางสไลด์รอไฟล์ภาพหรือวิดีโอ ดูชื่อไฟล์ใน [slide/media/README.md](slide/media/README.md) ฟอนต์โหลดจาก Google Fonts จึงควรต่ออินเทอร์เน็ต

## ข้อควรระวัง

- **ความเป็นส่วนตัว**: การทำซับจะส่งเสียงไปที่ Gemini API ของ Google อย่าใช้กับคลิปลับโดยไม่ได้รับอนุญาต
- **ค่าใช้จ่าย**: Gemini API และ AI agent อาจมีค่าใช้จ่ายตามบัญชีของคุณ
- **ลิขสิทธิ์เสียง**: เพลงของ Kevin MacLeod ต้องใส่เครดิต (CC-BY) เสียงใน `11-meme-voice/` ต้องระวังลิขสิทธิ์ ดู [SFX-INDEX.md](assets/sfx/SFX-INDEX.md) ตรวจสิทธิ์การใช้งานก่อนเผยแพร่คลิปหรือแชร์โปรเจกต์นี้ต่อ

## แหล่งอ้างอิง

| อะไร | อยู่ที่ไหน | อ้างอิง |
|---|---|---|
| ฐานข้อมูล Hook 100 สูตร | [hook-database.md](.agents/skills/create-storyboard/references/hook-database.md) | [rediumvex/viral-hooks-skill](https://github.com/rediumvex/viral-hooks-skill/blob/main/hooks-database.md) (MIT, Copyright (c) 2026 Roman Knox) ซึ่งดัดแปลงต่อจาก [social-media-hooks-database](https://github.com/jakeolschewski/social-media-hooks-database) (MIT) |
| เสียงประกอบและเพลง (SFX) | [SFX-INDEX.md](assets/sfx/SFX-INDEX.md) | [How to Use Claude to Edit and Create AI Videos (End-to-End)](https://www.youtube.com/watch?v=R9o0YiA4Bsg) |

## แก้ปัญหา

| อาการ | วิธีแก้ |
|---|---|
| `ffmpeg not found` | `brew install ffmpeg` |
| หา API key ไม่เจอ | ตรวจว่ามี `.env` ที่โฟลเดอร์โปรเจกต์ และใส่ `GEMINI_API_KEY` แล้ว |
| Claude Code ไม่เห็น skill | ทำขั้นตอนติดตั้งข้อ 4 แล้วเปิด session ใหม่ |
| `no .srt for ...` ตอนทำ storyboard | ทำซับวิดีโอนั้นก่อน |
