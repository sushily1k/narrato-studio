![Chatterbox Turbo Image](./Chatterbox-Turbo.jpg)

# Chatterbox TTS — Apple Silicon Audiobook Edition

[![listen demo samples](https://img.shields.io/badge/listen-demo_samples-blue)](https://resemble-ai.github.io/chatterbox_turbo_demopage/)
[![Discord](https://img.shields.io/discord/1377773249798344776?label=join%20discord&logo=discord&style=flat)](https://discord.gg/rJq9cRJBJ6)

This is a fork of [Resemble AI's Chatterbox TTS](https://github.com/resemble-ai/chatterbox) with:

- **Apple Silicon GPU support** — uses the M-series GPU (MPS) instead of running on CPU only
- **Audiobook web UI** — convert long-form text (books, articles, scripts) to speech in a browser
- **CLI batch generator** — convert an entire book of `.txt` chapters to WAV files automatically overnight
- **Manuscript processor** — clean a Markdown book manuscript into TTS-ready script files

**License:** MIT — free for personal and commercial use.

---

## Table of Contents

1. [What you need before starting](#1-what-you-need-before-starting)
2. [Installation](#2-installation)
3. [Preparing your reference voice](#3-preparing-your-reference-voice)
4. [Tool A — Quick single-clip TTS (Web UI)](#4-tool-a--quick-single-clip-tts-web-ui)
5. [Tool B — Audiobook generator (Web UI)](#5-tool-b--audiobook-generator-web-ui)
6. [Tool C — CLI batch generator (command line)](#6-tool-c--cli-batch-generator-command-line)
7. [Tool D — Manuscript processor](#7-tool-d--manuscript-processor)
8. [Troubleshooting](#8-troubleshooting)
9. [Credits](#9-credits)

---

## 1. What you need before starting

### Hardware
- A Mac with an **Apple Silicon chip** (M1, M2, M3, or M4). This fork is optimised for the M-series GPU.
- At least **16 GB unified RAM** recommended (8 GB will work but may be slow).
- The model weights download automatically on first run (~2 GB). You need a working internet connection the first time.

### Software
You need three things installed on your Mac before you start:

#### a) Homebrew (Mac package manager)
Open **Terminal** (press `Cmd + Space`, type `Terminal`, press Enter) and run:
```bash
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
```
Follow the on-screen prompts. If it's already installed you'll see `brew` already installed.

#### b) Python 3.11
```bash
brew install python@3.11
```
Verify it worked:
```bash
python3.11 --version
# Should print: Python 3.11.x
```

#### c) Git
```bash
brew install git
```
Verify:
```bash
git --version
# Should print: git version 2.x.x
```

---

## 2. Installation

Every command below should be typed into **Terminal** exactly as shown.

### Step 1 — Clone the repository

This downloads the project code to your Mac:
```bash
git clone https://github.com/sushily1k/chatterbox-tts-m2.git
```

Move into the project folder:
```bash
cd chatterbox-tts-m2
```

### Step 2 — Create a virtual environment

A virtual environment keeps this project's dependencies isolated from the rest of your system:
```bash
python3.11 -m venv venv
```

Activate it (you must do this every time you open a new Terminal window):
```bash
source venv/bin/activate
```

You'll know it's active when your Terminal prompt starts with `(venv)`.

### Step 3 — Install dependencies

```bash
pip install -e .
```

This installs all required Python packages. It may take 3–5 minutes the first time.

### Step 4 — Set the MPS fallback environment variable

This allows PyTorch to silently fall back to CPU for any operations not yet supported on the Apple GPU:
```bash
export PYTORCH_ENABLE_MPS_FALLBACK=1
```

> **Tip:** To avoid typing this every time, add it to your shell profile:
> ```bash
> echo 'export PYTORCH_ENABLE_MPS_FALLBACK=1' >> ~/.zshrc
> ```

### Step 5 — Verify the device is detected

```bash
python3.11 -c "import torch; print('MPS:', torch.backends.mps.is_available())"
# Should print: MPS: True
```

If it prints `False`, your Mac may not support MPS (requires macOS 12.3 or later and an M-series chip).

---

## 3. Preparing your reference voice

All tools in this project use **voice cloning** — they replicate the voice in a short audio clip you provide.

### Requirements for the reference clip
- **Length:** At least 5 seconds, ideally 10–30 seconds
- **Format:** MP3, WAV, M4A, or FLAC — MP3 is fine
- **Content:** Clear speech in the target voice, no background music or noise
- **Language:** English (the model is English-only)

### How to record a good reference clip
1. Use your phone's Voice Memos app, or QuickTime Player on your Mac (`File → New Audio Recording`)
2. Sit in a quiet room, speak naturally at your normal pace
3. Read any paragraph of text — something like the first paragraph of a book chapter works well
4. Save or export as MP3

The better the recording quality, the more accurately the generated audio will match the voice.

---

## 4. Tool A — Quick single-clip TTS (Web UI)

Use this for short texts (under ~250 characters) or to quickly test a voice.

### Start the app
Make sure your virtual environment is active (`source venv/bin/activate`), then:
```bash
python gradio_tts_turbo_app.py
```

Open your browser and go to **http://localhost:7860**

### How to use it
1. Type or paste your text into the text box (keep it short — under 250 characters for best results)
2. Upload your reference voice clip in the **Reference Audio File** field
3. Click **Generate**
4. The audio plays in the browser and can be downloaded

### Stop the app
Press `Ctrl + C` in the Terminal window where it's running.

---

## 5. Tool B — Audiobook generator (Web UI)

Use this for longer text — chapters, articles, or anything that won't fit in a single TTS call. It splits the text into sentence-sized chunks automatically and stitches them together.

### Start the app
```bash
python gradio_audiobook_app.py
```

Open your browser and go to **http://localhost:7860**

### How to use it
1. **Text input** — paste your text into the large text box, or click **Upload a .txt file** to load a file from your Mac. The uploaded file takes priority over pasted text.
2. **Reference Voice** — upload your reference voice clip (must be longer than 5 seconds)
3. **Chunking & Silence Settings** — leave these at defaults to start:
   - *Max chars per chunk:* 230 — keeps each TTS call short enough to avoid quality issues
   - *Silence between sentences:* 0.40 sec
   - *Silence between paragraphs:* 1.50 sec
4. Click **Generate Audiobook**
5. A progress bar shows each chunk being processed
6. When done, the audio plays in the browser and a **Download WAV** link appears

### Stop the app
Press `Ctrl + C` in the Terminal.

---

## 6. Tool C — CLI batch generator (command line)

Use this to convert an entire folder of `.txt` chapter files to WAV automatically — no browser needed. Ideal for running overnight or for large batches. The model loads once and processes every chapter in sequence.

### Prepare your script files

Each chapter should be its own `.txt` file. Name the files so they sort in the correct order:
```
01_introduction.txt
02_chapter_one.txt
03_chapter_two.txt
...
```

The files are processed in alphabetical order, so the numbering prefix controls the sequence. Use zero-padded numbers (`01`, `02`, ... `10`, `11`) so `10` doesn't sort before `2`.

Files should be plain text — no Markdown, no formatting symbols. If you have a Markdown manuscript, see [Tool D](#7-tool-d--manuscript-processor) first.

### Basic command

Replace the paths with your actual folders and reference file:
```bash
python generate_audiobook_cli.py \
    --scripts-dir /path/to/your/script_files \
    --reference   /path/to/your/voice.mp3 \
    --output-dir  /path/to/output_wav
```

A WAV file is created for each `.txt` file, with the same base name, in the output directory. The output directory is created automatically if it doesn't exist.

### Resume after an interruption

If the process is stopped (power cut, crash, you pressed Ctrl+C), re-run the exact same command with `--resume` added:
```bash
python generate_audiobook_cli.py \
    --scripts-dir /path/to/your/script_files \
    --reference   /path/to/your/voice.mp3 \
    --output-dir  /path/to/output_wav \
    --resume
```

`--resume` checks the output directory and skips any chapter that already has a matching `.wav` file. Only the remaining chapters are processed.

### Process only specific chapters

```bash
# Only chapters 4, 7, and 21:
python generate_audiobook_cli.py \
    --scripts-dir /path/to/scripts \
    --reference   /path/to/voice.mp3 \
    --output-dir  /path/to/output_wav \
    --only 04,07,21

# From chapter 10 onwards:
python generate_audiobook_cli.py \
    --scripts-dir /path/to/scripts \
    --reference   /path/to/voice.mp3 \
    --output-dir  /path/to/output_wav \
    --start 10

# Chapters 4 through 8:
python generate_audiobook_cli.py \
    --scripts-dir /path/to/scripts \
    --reference   /path/to/voice.mp3 \
    --output-dir  /path/to/output_wav \
    --start 04 --end 08
```

The `--start` and `--end` values are matched against the beginning of the filename. So `--start 10` matches `10_chapter_ten.txt`.

### Run it in the background (so you can close Terminal)

```bash
nohup python generate_audiobook_cli.py \
    --scripts-dir /path/to/scripts \
    --reference   /path/to/voice.mp3 \
    --output-dir  /path/to/output_wav \
    --resume > audiobook.log 2>&1 &

echo "Started. PID: $!"
```

- `nohup` keeps the process running even if you close Terminal
- `> audiobook.log 2>&1` saves all output to a log file called `audiobook.log` in the current folder
- `&` runs it in the background
- The PID (process ID) is printed so you can stop it later if needed

### How to monitor progress (tail the log)

Open a new Terminal window and run:
```bash
tail -f audiobook.log
```

`tail -f` shows the last few lines of the log file and updates live as new lines are added. Press `Ctrl + C` to stop watching (this does not stop the generation process).

Example of what you'll see while it's running:
```
════════════════════════════════════════════════════════════
  Chatterbox Audiobook Batch Generator
  Device    : Apple Silicon GPU (MPS)
  Scripts   : /path/to/scripts  (44 files)
  Reference : voice.mp3
  Output    : /path/to/output_wav
  Chunk size: 230 chars  |  Silences: 0.4s / 1.5s
════════════════════════════════════════════════════════════

Loading Chatterbox-Turbo model …
Model loaded in 14.3s

  Converting .mp3 → WAV …
Preparing reference voice: voice.mp3 …
Voice reference ready.

[ 1/44] SKIP (already exists): 01_introduction.wav
[ 2/44] 02_chapter_one.txt
    chunk   1/87  Chapter One. The beginning of the story…
    chunk   2/87  The next sentence follows here…  ETA 18m42s
    chunk   3/87  And so the story continues…  ETA 18m30s
```

- **SKIP** means the chapter already had a WAV file (resume mode)
- **chunk X/Y** shows progress within the current chapter
- **ETA** is the estimated time remaining for the current chapter

When a chapter finishes:
```
    done  12.4 min audio  |  680s wall  |  RTF 0.91x  |  87/87 chunks ok
```

- `12.4 min audio` — how long the generated audio is
- `680s wall` — how long it took to generate
- `RTF 0.91x` — real-time factor: generating at 91% of real-time speed (close to 1x is normal on MPS)
- `87/87 chunks ok` — all chunks succeeded, no failures

### How to stop the background process

```bash
# Find the process:
pgrep -f generate_audiobook_cli

# Stop it (replace 12345 with the actual PID):
kill 12345
```

Next time you run with `--resume`, it will pick up where it left off.

### Final summary

At the end of a completed batch:
```
════════════════════════════════════════════════════════════
  DONE
  Generated : 44 file(s)  (533.0 min of audio)
  Skipped   : 0 file(s)
  Failed    : 0 file(s)
  Wall time : 8h22m10s  (avg RTF 0.91x)
  Output    : /path/to/output_wav
════════════════════════════════════════════════════════════
```

### All available options

| Option | Default | Description |
|--------|---------|-------------|
| `--scripts-dir DIR` | required | Folder containing numbered `.txt` script files |
| `--reference AUDIO` | required | Reference voice clip — MP3, WAV, M4A, or FLAC, must be > 5 seconds |
| `--output-dir DIR` | required | Folder where output `.wav` files are written (created if it doesn't exist) |
| `--resume` | off | Skip `.txt` files that already have a matching `.wav` in the output folder |
| `--start PREFIX` | — | Start from the first file whose name begins with this prefix (e.g. `21`) |
| `--end PREFIX` | — | Stop after the last file whose name begins with this prefix (e.g. `31`) |
| `--only PREFIXES` | — | Comma-separated filename prefixes to process (e.g. `04,07,21`) |
| `--chunk-size N` | 230 | Max characters per TTS chunk. Lower = safer quality, more pauses. |
| `--sent-silence SEC` | 0.40 | Silence gap inserted between sentences (seconds) |
| `--para-silence SEC` | 1.50 | Silence gap inserted between paragraphs (seconds) |
| `--temperature` | 0.8 | Controls variation in the voice. Higher = more expressive but less stable. |
| `--top-p` | 0.95 | Sampling parameter — leave at default unless you know what you're doing |
| `--top-k` | 1000 | Sampling parameter — leave at default |
| `--rep-penalty` | 1.2 | Penalises repeated phrases. Increase slightly if you hear looping. |
| `--min-p` | 0.0 | Min-P sampling threshold (0 = disabled) |
| `--seed` | 42 | Random seed for reproducibility. Set to `0` for a different result each run. |

---

## 7. Tool D — Manuscript processor

If your source material is a Markdown (`.md`) book manuscript, this tool converts it into clean, TTS-ready `.txt` files — one per chapter.

It handles:
- Stripping Markdown formatting (`**bold**`, `_italic_`, `# headings`, etc.)
- Removing tables and fill-in worksheets (replaces with a short spoken note)
- Removing URLs and bare domain names
- Converting bullet lists to spoken prose or numbered sequences
- Condensing legal boilerplate
- Numbering output files so they sort correctly for the CLI batch generator

### How to use it

1. Open `process_manuscript.py` in any text editor
2. Near the top, set the `INPUT` path to your Markdown manuscript file and `OUTPUT_DIR` to where you want the `.txt` files saved
3. Run it:
```bash
python process_manuscript.py
```

The script prints a summary of every file it creates, any sections it skipped, and a word count. The output files are ready to feed directly into the CLI batch generator.

---

## 8. Troubleshooting

### "MPS: False" when checking the device
- Make sure you're on macOS 12.3 (Monterey) or later: Apple menu → About This Mac
- Make sure you have an Apple Silicon Mac (M1/M2/M3/M4), not an Intel Mac
- Try updating macOS

### "reference audio must be longer than 5 seconds"
Your reference voice clip is too short. Record a longer clip — aim for at least 10 seconds of continuous speech.

### The generated voice sounds wrong or robotic
- Use a cleaner reference recording (quiet room, no background noise)
- Try a longer reference clip (20–30 seconds)
- Lower the `--temperature` to `0.6` for more stable output

### The process was killed or crashed mid-run
Just re-run the exact same command with `--resume` — it will skip completed chapters and continue from where it stopped.

### Audio quality degrades toward the end of a long chapter
This happens when individual text chunks are too long. Lower `--chunk-size` from `230` to `180` or `150`.

### "pip: command not found"
Make sure your virtual environment is active. You should see `(venv)` at the start of your Terminal prompt. If not, run:
```bash
source venv/bin/activate
```

### Port 7860 is already in use
Another instance of the app is running. Find and stop it:
```bash
lsof -ti :7860 | xargs kill
```

---

## 9. Credits

- **[Resemble AI](https://resemble.ai)** — creators of the original Chatterbox TTS model (MIT License)
- **[Hugging Face](https://huggingface.co)** — model hosting via `from_pretrained()`
- **[PyTorch MPS](https://developer.apple.com/metal/pytorch/)** — Apple Silicon GPU backend
- This fork adds Apple Silicon support, audiobook tooling, and the manuscript processor

### Original model citation
```
@misc{chatterboxtts2025,
  author       = {{Resemble AI}},
  title        = {{Chatterbox-TTS}},
  year         = {2025},
  howpublished = {\url{https://github.com/resemble-ai/chatterbox}},
  note         = {GitHub repository}
}
```
