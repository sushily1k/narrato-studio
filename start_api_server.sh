#!/bin/bash
# Chatterbox TTS — OpenAI-compatible API server launcher
#
# Starts a local HTTP server on port 8765 that OpenClaw (or any OpenAI TTS
# compatible client) can use as a speech provider.
#
# OpenClaw setup:
#   TTS base URL : http://host.docker.internal:8765/v1
#   API key      : chatterbox  (any non-empty value)
#   Model        : chatterbox
#   Voice        : default  (or the name of any file in the voices/ directory)

REPO_DIR="$(cd "$(dirname "$0")" && pwd)"
export PYTORCH_ENABLE_MPS_FALLBACK=1

# Ceiling on the Metal allocator's heap, as a fraction of what MPS reports as
# safe for this process (recommended_max_memory: 24.96 GB on a 32 GB M2 Max).
#
# It has to be set here, before torch loads: the MPS allocator reads it once,
# at init, and never again.
#
# Why it exists. PyTorch's default ratio is 1.7, so the allocator may reserve
# 42 GB on a 32 GB machine before it is obliged to free anything. Under
# sentence-length work it never came close. Under scene-length chunks it does —
# api/core/tts.py records the measurement: the driver pool jumps from 3.5 GB to
# 36 GB on the FIRST long chunk while live usage stays flat at 3.4 GB. That is
# allocator caching, exactly as that comment says, and it is also 36 GB the OS
# has to find somewhere. On 2026-08-16 it found it in swap — 33.9 GB of a
# 34.8 GB swap file — after which every sampling step faulted from disk and a
# render fell from 8 steps/sec to 19 SECONDS per step. A ~150x collapse that
# looks like a hung server and is actually paging.
#
# `empty_cache()` after every chunk does not prevent it, and a full model reset
# was measured returning 7% of the pool. The heap only stays small if it is
# never allowed to grow, which is what this ratio does.
#
# BOTH ratios have to move together. Torch keeps a low watermark as well — the
# level at which the allocator starts freeing cached blocks — and it defaults
# to 1.4. Set the high one below it and torch does not cap anything: it refuses
# to initialise MPS at all, with
#
#   RuntimeError: invalid low watermark ratio 1.4
#
# on the first torch.mps call, which would take the server down on boot rather
# than making it leaner. Verified on 2026-08-16, torch 2.6.0.
#
# The pair here: start recycling at 0.5 (~12 GB), hard stop at 0.7 (~17 GB),
# against 3.4 GB of measured live usage. If a chunk ever genuinely needs more,
# torch raises "MPS backend out of memory" — measured, with both set, the
# allocator stops dead at the ceiling instead of reserving past it — and this
# server already classifies that as BackendExhaustedError -> 503 retry-after-
# reset rather than as bad input. Override without editing the file:
#   PYTORCH_MPS_LOW_WATERMARK_RATIO=0.9 PYTORCH_MPS_HIGH_WATERMARK_RATIO=1.0 ./start_api_server.sh
export PYTORCH_MPS_LOW_WATERMARK_RATIO="${PYTORCH_MPS_LOW_WATERMARK_RATIO:-0.5}"
export PYTORCH_MPS_HIGH_WATERMARK_RATIO="${PYTORCH_MPS_HIGH_WATERMARK_RATIO:-0.7}"

source "$REPO_DIR/venv/bin/activate"

# Install uvicorn and fastapi if not already present
pip install uvicorn fastapi --quiet

echo ""
echo "  Chatterbox TTS API Server"
echo "  ─────────────────────────────────────────────────"
echo "  Listening on  : http://127.0.0.1:8765 (localhost only)"
echo "  OpenClaw URL  : http://host.docker.internal:8765/v1"
echo "  Voices folder : $REPO_DIR/voices/"
echo ""
echo "  To add a voice: copy a WAV or MP3 file to the voices/ folder."
echo "  The filename (without extension) is the voice name."
echo "  e.g.  voices/sushil.mp3  → use voice name 'sushil' in OpenClaw"
echo ""
echo "  Press Ctrl+C to stop."
echo ""

python "$REPO_DIR/chatterbox_api_server.py" \
    --voices-dir "$REPO_DIR/voices" \
    --default-voice default \
    --host 127.0.0.1 \
    --port 8765
