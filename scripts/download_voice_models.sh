#!/usr/bin/env bash
# Download voice-model assets for Josh Tutor.
# Run once on the Mac Studio after `scripts/setup.sh`.
#
# Installs:
#   - faster-whisper (STT) + auto-downloads distil-large-v3 on first use
#   - silero-vad (VAD) — the package ships the ONNX model
#   - kokoro-onnx (TTS) + kokoro-v1.0.onnx + voices-v1.0.bin under ./models/
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT"

if [ ! -d backend/.venv ]; then
  echo "error: backend/.venv not found; run scripts/setup.sh first" >&2
  exit 1
fi
# shellcheck disable=SC1091
. backend/.venv/bin/activate

echo "==> installing voice deps"
pip install --upgrade \
  "faster-whisper>=1.0,<2.0" \
  "silero-vad>=5.0,<6.0" \
  "kokoro-onnx>=0.4,<1.0" \
  "onnxruntime>=1.17,<2.0" \
  "numpy>=1.26,<3.0"

mkdir -p models
cd models

KOKORO_MODEL_URL="${KOKORO_MODEL_URL:-https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx}"
KOKORO_VOICES_URL="${KOKORO_VOICES_URL:-https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin}"

for asset in kokoro-v1.0.onnx voices-v1.0.bin; do
  if [ ! -s "$asset" ]; then
    url_var="KOKORO_${asset/kokoro-v1.0.onnx/MODEL_URL}"
    url_var="${url_var/voices-v1.0.bin/VOICES_URL}"
    url="${!url_var}"
    echo "==> downloading $asset"
    curl -fL --retry 3 -o "$asset" "$url"
  else
    echo "  · $asset already present"
  fi
done

cd "$REPO_ROOT"

echo
echo "==> priming faster-whisper (will download the model on first transcribe)"
python -c "from faster_whisper import WhisperModel; m = WhisperModel('distil-large-v3', compute_type='int8'); print('ok')" || {
  echo "warn: faster-whisper model download failed; will retry on first request"
}

echo
echo "==> priming silero-vad"
python -c "from silero_vad import load_silero_vad; load_silero_vad(); print('ok')" || {
  echo "warn: silero-vad model download failed; energy fallback will be used"
}

echo
echo "==> done — voice stack ready"
echo "    TTS model:   $REPO_ROOT/models/kokoro-v1.0.onnx"
echo "    TTS voices:  $REPO_ROOT/models/voices-v1.0.bin"
echo "    STT: faster-whisper (distil-large-v3, int8)"
echo "    VAD: silero-vad"
