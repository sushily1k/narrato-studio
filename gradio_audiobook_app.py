"""
Chatterbox Turbo — Audiobook Generator
Converts long-form text (books, articles, scripts) to speech.

Key features:
  - Sentence-aware chunking: each chunk stays under ~230 chars so the model
    never hits the max_gen_len=1000 speech-token cap mid-sentence.
  - Paragraph silence: adds longer pauses at paragraph breaks.
  - Apple Silicon MPS, CUDA, or CPU — auto-detected.
  - Paste text or upload a .txt file.
  - Downloads the result as a WAV file.
"""
import os
import re
import random
import tempfile
import numpy as np
import torch
import soundfile as sf
import gradio as gr
from chatterbox.tts_turbo import ChatterboxTurboTTS

# Enable MPS fallback so unsupported ops silently run on CPU instead of crashing.
os.environ.setdefault("PYTORCH_ENABLE_MPS_FALLBACK", "1")

# ── Device detection ──────────────────────────────────────────────────────────
if torch.cuda.is_available():
    DEVICE = "cuda"
    _gpu_name = torch.cuda.get_device_name(0)
    DEVICE_LABEL = f"CUDA — {_gpu_name}"
elif torch.backends.mps.is_available():
    DEVICE = "mps"
    DEVICE_LABEL = "Apple Silicon GPU (MPS)"
else:
    DEVICE = "cpu"
    DEVICE_LABEL = "CPU"

print(f"[audiobook] Using device: {DEVICE_LABEL}")


# ── Text chunking ─────────────────────────────────────────────────────────────
def split_into_chunks(text: str, max_chars: int = 230) -> list[tuple[str, bool]]:
    """
    Return (chunk_text, is_paragraph_end) pairs.

    Strategy:
      1. Split on double newlines → paragraphs.
      2. Within each paragraph, split on sentence-ending punctuation.
      3. Pack sentences into chunks under max_chars.
      4. Sentences longer than max_chars are split at commas.
    """
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    paragraphs = re.split(r"\n{2,}", text.strip())
    sent_re = re.compile(r"(?<=[.!?])\s+")
    result: list[tuple[str, bool]] = []

    for p_idx, para in enumerate(paragraphs):
        para = " ".join(para.split())  # collapse soft newlines / extra spaces
        if not para:
            continue
        is_last_para = p_idx == len(paragraphs) - 1
        sentences = [s.strip() for s in sent_re.split(para) if s.strip()]
        current = ""

        for s_idx, sentence in enumerate(sentences):
            is_last_sent = s_idx == len(sentences) - 1

            if len(sentence) > max_chars:
                # Flush whatever we have
                if current:
                    result.append((current.strip(), False))
                    current = ""
                # Split long sentence on commas
                parts = [p.strip() for p in re.split(r"(?<=,)\s+", sentence) if p.strip()]
                sub = ""
                for part in parts:
                    if len(sub) + len(part) + 1 <= max_chars:
                        sub += (" " if sub else "") + part
                    else:
                        if sub:
                            result.append((sub.strip(), False))
                        sub = part
                if sub:
                    current = sub  # carry forward; gets closed by next sentence or end-of-para
            elif len(current) + len(sentence) + 1 <= max_chars:
                current += (" " if current else "") + sentence
            else:
                if current:
                    result.append((current.strip(), False))
                current = sentence

        if current:
            result.append((current.strip(), not is_last_para))

    return [(c, b) for c, b in result if c]


# ── Helpers ───────────────────────────────────────────────────────────────────
def set_seed(seed: int):
    torch.manual_seed(seed)
    if DEVICE == "cuda":
        torch.cuda.manual_seed(seed)
        torch.cuda.manual_seed_all(seed)
    random.seed(seed)
    np.random.seed(seed)


def load_model():
    print(f"Loading Chatterbox-Turbo on {DEVICE_LABEL}...")
    model = ChatterboxTurboTTS.from_pretrained(DEVICE)
    print("Model ready.")
    return model


# ── Audiobook generation ──────────────────────────────────────────────────────
def generate_audiobook(
    model,
    text,
    txt_file,
    audio_prompt_path,
    temperature,
    seed_num,
    min_p,
    top_p,
    top_k,
    repetition_penalty,
    do_norm_loudness,
    chunk_size,
    sentence_silence_s,
    paragraph_silence_s,
    progress=gr.Progress(track_tqdm=True),
):
    if model is None:
        raise gr.Error("Model is still loading — please wait a moment and try again.")

    # Prefer uploaded .txt file over pasted text
    if txt_file is not None:
        with open(txt_file, "r", encoding="utf-8", errors="replace") as fh:
            text = fh.read()

    if not text or not text.strip():
        raise gr.Error("Please paste some text or upload a .txt file.")

    if not audio_prompt_path:
        raise gr.Error("A reference voice file is required (must be > 5 seconds).")

    if seed_num != 0:
        set_seed(int(seed_num))

    # Prepare voice conditionals once — reused across all chunks.
    progress(0, desc="Preparing voice reference...")
    try:
        model.prepare_conditionals(audio_prompt_path, norm_loudness=do_norm_loudness)
    except AssertionError as exc:
        raise gr.Error(str(exc))
    except Exception as exc:
        raise gr.Error(f"Failed to process reference audio: {exc}")

    chunks = split_into_chunks(text, max_chars=int(chunk_size))
    if not chunks:
        raise gr.Error("Could not parse any text chunks. Check your input.")

    total = len(chunks)
    print(f"\n[audiobook] Generating {total} chunks on {DEVICE_LABEL}")

    sent_sil = np.zeros(int(model.sr * sentence_silence_s), dtype=np.float32)
    para_sil = np.zeros(int(model.sr * paragraph_silence_s), dtype=np.float32)
    segments: list[np.ndarray] = []
    failed = 0

    for i, (chunk, is_para_end) in enumerate(chunks):
        preview = chunk[:70] + ("..." if len(chunk) > 70 else "")
        progress((i + 1) / total, desc=f"[{i + 1}/{total}] {preview}")
        print(f"  [{i + 1}/{total}] {preview}")

        try:
            wav = model.generate(
                chunk,
                audio_prompt_path=None,   # conditionals already prepared above
                temperature=temperature,
                min_p=min_p,
                top_p=top_p,
                top_k=int(top_k),
                repetition_penalty=repetition_penalty,
                norm_loudness=do_norm_loudness,
            )
            segments.append(wav.squeeze(0).numpy().astype(np.float32))
            del wav
            if i < total - 1:
                segments.append(para_sil if is_para_end else sent_sil)
        except Exception as exc:
            print(f"  WARNING: chunk {i + 1} failed — {exc}. Inserting silence.")
            failed += 1
            if i < total - 1:
                segments.append(sent_sil)
        finally:
            if DEVICE == "mps":
                torch.mps.empty_cache()

    if not segments:
        raise gr.Error("All chunks failed. Check the terminal for error details.")

    combined = np.concatenate(segments)

    # Save to a temp WAV — returned as a downloadable file
    tmp = tempfile.NamedTemporaryFile(suffix=".wav", delete=False, prefix="audiobook_")
    sf.write(tmp.name, combined, model.sr)

    ok = total - failed
    status = f"Done — {ok}/{total} chunks generated, {len(combined)/model.sr:.1f}s of audio."
    if failed:
        status += f" ({failed} chunk(s) skipped — see terminal for details.)"
    print(f"\n[audiobook] {status}")

    return (model.sr, combined), tmp.name, status


# ── Gradio UI ─────────────────────────────────────────────────────────────────
CSS = """
.device-pill {
    display: inline-block; padding: 3px 12px; border-radius: 20px;
    background: #d1fae5; color: #065f46; font-weight: 700; font-size: 13px;
}
.status { font-family: monospace; font-size: 13px; background: #f8fafc;
          border-radius: 6px; padding: 8px 12px; }
"""

with gr.Blocks(title="Chatterbox Audiobook") as demo:
    gr.Markdown(f"# 📖 Chatterbox Turbo — Audiobook Generator")
    gr.Markdown(
        f"**Active device:** `{DEVICE_LABEL}`  \n"
        "Converts long-form text to speech using sentence-aware chunking. "
        "Paste your text or upload a `.txt` file. "
        "Provide a reference voice clip **(> 5 seconds)** for voice cloning."
    )

    model_state = gr.State(None)

    with gr.Row():
        # ── Left column: inputs ───────────────────────────────────────────────
        with gr.Column(scale=3):
            text_input = gr.Textbox(
                label="Text to convert (paste here)",
                placeholder="Paste your book chapter, article, or script here…",
                lines=14,
                max_lines=60,
            )
            txt_upload = gr.File(
                label="Or upload a .txt file  (overrides pasted text when provided)",
                file_types=[".txt"],
                file_count="single",
            )
            ref_audio = gr.Audio(
                sources=["upload", "microphone"],
                type="filepath",
                label="Reference Voice  (must be > 5 seconds)",
                value="https://storage.googleapis.com/chatterbox-demo-samples/prompts/female_random_podcast.wav",
            )
            run_btn = gr.Button("🎙 Generate Audiobook", variant="primary", size="lg")

        # ── Right column: outputs ─────────────────────────────────────────────
        with gr.Column(scale=3):
            audio_out = gr.Audio(label="Generated Audio", type="numpy")
            wav_out = gr.File(label="Download WAV")
            status_out = gr.Textbox(
                label="Status", interactive=False, elem_classes=["status"]
            )

    # ── Chunking & silence settings ───────────────────────────────────────────
    with gr.Accordion("Chunking & Silence Settings", open=True):
        gr.Markdown(
            "_Smaller chunks = more natural pauses, safer quality. "
            "Larger chunks = fewer pauses but may degrade for very long sentences._"
        )
        with gr.Row():
            chunk_size = gr.Slider(
                100, 350, value=230, step=10,
                label="Max chars per chunk"
            )
            sent_sil = gr.Slider(
                0.0, 2.0, value=0.40, step=0.05,
                label="Silence between sentences (sec)"
            )
            para_sil = gr.Slider(
                0.5, 5.0, value=1.50, step=0.25,
                label="Silence between paragraphs (sec)"
            )

    # ── Advanced generation settings ──────────────────────────────────────────
    with gr.Accordion("Voice & Generation Settings", open=False):
        with gr.Row():
            seed_num = gr.Number(value=0, label="Seed (0 = random)")
            temp = gr.Slider(0.05, 2.0, step=0.05, value=0.8, label="Temperature")
            top_p = gr.Slider(0.0, 1.0, step=0.01, value=0.95, label="Top P")
        with gr.Row():
            top_k = gr.Slider(0, 1000, step=10, value=1000, label="Top K")
            rep_pen = gr.Slider(1.0, 2.0, step=0.05, value=1.2, label="Repetition Penalty")
            min_p = gr.Slider(0.0, 1.0, step=0.01, value=0.0, label="Min P")
            norm_loud = gr.Checkbox(value=True, label="Normalize reference loudness (−27 LUFS)")

    # ── Wire up events ─────────────────────────────────────────────────────────
    demo.load(fn=load_model, inputs=[], outputs=model_state)

    run_btn.click(
        fn=generate_audiobook,
        inputs=[
            model_state, text_input, txt_upload, ref_audio,
            temp, seed_num, min_p, top_p, top_k, rep_pen,
            norm_loud, chunk_size, sent_sil, para_sil,
        ],
        outputs=[audio_out, wav_out, status_out],
    )


if __name__ == "__main__":
    demo.queue(max_size=5, default_concurrency_limit=1).launch(
        server_name="0.0.0.0",
        share=False,
        css=CSS,
    )
