#!/bin/bash
# Chatterbox TTS — Apple Silicon Audiobook Edition
# One-shot installer for macOS (Apple Silicon)
#
# Run this from your Terminal:
#   bash install.sh
#
# Or if you haven't cloned the repo yet, run this single line:
#   curl -fsSL https://raw.githubusercontent.com/sushily1k/chatterbox-tts-m2/master/install.sh | bash

set -e  # stop immediately if any command fails

# ── Colours ───────────────────────────────────────────────────────────────────
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
BOLD='\033[1m'
NC='\033[0m'  # reset

ok()   { echo -e "${GREEN}  ✓ $1${NC}"; }
info() { echo -e "${BLUE}  → $1${NC}"; }
warn() { echo -e "${YELLOW}  ! $1${NC}"; }
fail() { echo -e "${RED}  ✗ $1${NC}"; exit 1; }
header() { echo -e "\n${BOLD}$1${NC}"; }

# ── Banner ────────────────────────────────────────────────────────────────────
echo ""
echo -e "${BOLD}════════════════════════════════════════════════════════════${NC}"
echo -e "${BOLD}  Chatterbox TTS — Apple Silicon Audiobook Edition          ${NC}"
echo -e "${BOLD}  Installer                                                  ${NC}"
echo -e "${BOLD}════════════════════════════════════════════════════════════${NC}"
echo ""

# ── 1. Check we're on a Mac ───────────────────────────────────────────────────
header "Step 1 — Checking system"

if [[ "$(uname)" != "Darwin" ]]; then
    fail "This installer is for macOS only."
fi
ok "macOS detected"

# Check for Apple Silicon
ARCH=$(uname -m)
if [[ "$ARCH" != "arm64" ]]; then
    warn "This Mac appears to have an Intel chip (not Apple Silicon)."
    warn "The GPU acceleration features will not be available."
    warn "Generation will still work but will run on CPU only."
    echo ""
    read -p "  Continue anyway? (y/n) " -n 1 -r; echo ""
    [[ $REPLY =~ ^[Yy]$ ]] || exit 0
else
    ok "Apple Silicon chip detected ($ARCH)"
fi

# macOS version check
MACOS_VERSION=$(sw_vers -productVersion)
MACOS_MAJOR=$(echo "$MACOS_VERSION" | cut -d. -f1)
MACOS_MINOR=$(echo "$MACOS_VERSION" | cut -d. -f2)
if [[ "$MACOS_MAJOR" -lt 12 ]] || { [[ "$MACOS_MAJOR" -eq 12 ]] && [[ "$MACOS_MINOR" -lt 3 ]]; }; then
    fail "macOS 12.3 or later required for GPU support. You have $MACOS_VERSION. Please update macOS."
fi
ok "macOS $MACOS_VERSION — OK"

# ── 2. Homebrew ───────────────────────────────────────────────────────────────
header "Step 2 — Homebrew"

if command -v brew &>/dev/null; then
    ok "Homebrew already installed"
else
    info "Installing Homebrew — this may take a few minutes…"
    /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
    # Add brew to PATH for Apple Silicon (installs to /opt/homebrew)
    if [[ -f /opt/homebrew/bin/brew ]]; then
        eval "$(/opt/homebrew/bin/brew shellenv)"
    fi
    ok "Homebrew installed"
fi

# ── 3. Python 3.11 ───────────────────────────────────────────────────────────
header "Step 3 — Python 3.11"

if command -v python3.11 &>/dev/null; then
    ok "Python 3.11 already installed ($(python3.11 --version))"
else
    info "Installing Python 3.11 via Homebrew…"
    brew install python@3.11
    ok "Python 3.11 installed"
fi

# ── 4. Git ────────────────────────────────────────────────────────────────────
header "Step 4 — Git"

if command -v git &>/dev/null; then
    ok "Git already installed ($(git --version))"
else
    info "Installing Git via Homebrew…"
    brew install git
    ok "Git installed"
fi

# ── 5. Clone or locate the repository ────────────────────────────────────────
header "Step 5 — Repository"

REPO_URL="https://github.com/sushily1k/chatterbox-tts-m2.git"
INSTALL_DIR="$HOME/chatterbox-tts-m2"

# If we're already inside the repo (script run from within a clone), use that
if git -C "$(dirname "$0")" rev-parse --show-toplevel &>/dev/null 2>&1; then
    REPO_DIR="$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
    ok "Already inside repo at: $REPO_DIR"
elif [[ -d "$INSTALL_DIR/.git" ]]; then
    REPO_DIR="$INSTALL_DIR"
    info "Repo found at $REPO_DIR — pulling latest changes…"
    git -C "$REPO_DIR" pull
    ok "Repository up to date"
else
    info "Cloning repository to $INSTALL_DIR…"
    git clone "$REPO_URL" "$INSTALL_DIR"
    REPO_DIR="$INSTALL_DIR"
    ok "Repository cloned"
fi

cd "$REPO_DIR"

# ── 6. Virtual environment ────────────────────────────────────────────────────
header "Step 6 — Python virtual environment"

if [[ -d "$REPO_DIR/venv" ]]; then
    ok "Virtual environment already exists"
else
    info "Creating virtual environment…"
    python3.11 -m venv "$REPO_DIR/venv"
    ok "Virtual environment created"
fi

# Activate it for this script session
source "$REPO_DIR/venv/bin/activate"
ok "Virtual environment activated"

# ── 7. Install Python dependencies ───────────────────────────────────────────
header "Step 7 — Python dependencies"

info "Installing dependencies (this may take 3–5 minutes on first run)…"
pip install --upgrade pip --quiet
pip install -e . --quiet
ok "Dependencies installed"

# ── 8. Environment variable ───────────────────────────────────────────────────
header "Step 8 — Environment settings"

SHELL_PROFILE="$HOME/.zshrc"
MPS_LINE='export PYTORCH_ENABLE_MPS_FALLBACK=1'

if grep -qF "$MPS_LINE" "$SHELL_PROFILE" 2>/dev/null; then
    ok "MPS fallback setting already in $SHELL_PROFILE"
else
    echo "" >> "$SHELL_PROFILE"
    echo "# Chatterbox TTS — allow unsupported MPS ops to fall back to CPU" >> "$SHELL_PROFILE"
    echo "$MPS_LINE" >> "$SHELL_PROFILE"
    ok "Added MPS fallback setting to $SHELL_PROFILE"
fi

export PYTORCH_ENABLE_MPS_FALLBACK=1

# ── 9. Verify GPU detection ───────────────────────────────────────────────────
header "Step 9 — Verify GPU"

MPS_OK=$(python3.11 -c "import torch; print(torch.backends.mps.is_available())" 2>/dev/null)
if [[ "$MPS_OK" == "True" ]]; then
    ok "Apple Silicon GPU (MPS) is available — generation will use the GPU"
else
    warn "MPS not detected — generation will run on CPU (slower but still works)"
fi

# ── 10. Create a launcher script ──────────────────────────────────────────────
header "Step 10 — Creating launcher scripts"

# Audiobook UI launcher
cat > "$REPO_DIR/start_audiobook_ui.sh" << 'LAUNCHER'
#!/bin/bash
REPO_DIR="$(cd "$(dirname "$0")" && pwd)"
export PYTORCH_ENABLE_MPS_FALLBACK=1
source "$REPO_DIR/venv/bin/activate"
echo "Starting Chatterbox Audiobook UI..."
echo "Open your browser at: http://localhost:7860"
echo "Press Ctrl+C to stop."
python "$REPO_DIR/gradio_audiobook_app.py"
LAUNCHER
chmod +x "$REPO_DIR/start_audiobook_ui.sh"
ok "Created start_audiobook_ui.sh"

# CLI launcher
cat > "$REPO_DIR/run_audiobook_cli.sh" << 'LAUNCHER'
#!/bin/bash
# Usage: ./run_audiobook_cli.sh --scripts-dir /path/to/scripts --reference /path/to/voice.mp3 --output-dir /path/to/output
REPO_DIR="$(cd "$(dirname "$0")" && pwd)"
export PYTORCH_ENABLE_MPS_FALLBACK=1
source "$REPO_DIR/venv/bin/activate"
python "$REPO_DIR/generate_audiobook_cli.py" "$@"
LAUNCHER
chmod +x "$REPO_DIR/run_audiobook_cli.sh"
ok "Created run_audiobook_cli.sh"

# ── Done ──────────────────────────────────────────────────────────────────────
echo ""
echo -e "${BOLD}════════════════════════════════════════════════════════════${NC}"
echo -e "${GREEN}${BOLD}  Installation complete!${NC}"
echo -e "${BOLD}════════════════════════════════════════════════════════════${NC}"
echo ""
echo -e "  Project installed at: ${BOLD}$REPO_DIR${NC}"
echo ""
echo -e "  ${BOLD}To start the Audiobook web UI:${NC}"
echo -e "    $REPO_DIR/start_audiobook_ui.sh"
echo -e "    Then open: http://localhost:7860"
echo ""
echo -e "  ${BOLD}To run the CLI batch generator:${NC}"
echo -e "    $REPO_DIR/run_audiobook_cli.sh \\"
echo -e "        --scripts-dir /path/to/scripts \\"
echo -e "        --reference   /path/to/voice.mp3 \\"
echo -e "        --output-dir  /path/to/output_wav \\"
echo -e "        --resume"
echo ""
echo -e "  ${BOLD}For full instructions:${NC}"
echo -e "    cat $REPO_DIR/Install_info.txt"
echo ""
echo -e "  ${BOLD}Note:${NC} Open a new Terminal window before running the tools"
echo -e "  so your shell picks up the new environment settings."
echo ""
