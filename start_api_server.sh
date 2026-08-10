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
